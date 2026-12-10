<?php
// RatTara payment endpoint: plans / order / claim
// Flow: client asks for an order -> server gives an exact USDT amount ->
// customer pays on Binance -> customer sends the Binance transaction ID ->
// server checks Binance -> server creates the license and returns its key.

ob_start();
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

const ORDER_LIFETIME_SECONDS = 3600;     // customer has 60 min to pay and claim
const BINANCE_CACHE_SECONDS  = 15;       // never call Binance more often than this
const BINANCE_LOOKBACK_MS    = 4500000;  // 75 min
const ALLOWED_ORDER_TYPES    = ['C2C', 'PAY'];
const CURRENCY               = 'USDT';

// Plans: code => [label, days, base price in USDT]
const PLANS = [
    '15D' => ['15 DAYS', 15, '3.10'],
    '30D' => ['30 DAYS', 30, '4.50'],
];

function out(int $code, array $data): void
{
    if (ob_get_length()) { ob_clean(); }   // drop stray output (e.g. blank line in config.php)
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    exit;
}

function fail(int $http, string $code, string $message, array $extra = []): void
{
    out($http, array_merge(['success' => false, 'code' => $code, 'message' => $message], $extra));
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    fail(405, 'method', 'POST method required.');
}

require_once __DIR__ . '/config.php';
$secrets = require __DIR__ . '/pay_secrets.php';

// ---------------------------------------------------------------- input
if (stripos($_SERVER['CONTENT_TYPE'] ?? '', 'application/json') !== 0) {
    fail(415, 'content_type', 'Content-Type must be application/json.');
}
if ((int)($_SERVER['CONTENT_LENGTH'] ?? 0) > 4096) {
    fail(413, 'too_large', 'Request is too large.');
}
$input = json_decode(file_get_contents('php://input', false, null, 0, 4097) ?: '', true);
if (!is_array($input)) {
    fail(400, 'bad_json', 'Invalid JSON request.');
}

$ip = $_SERVER['REMOTE_ADDR'] ?? '';
if (!filter_var($ip, FILTER_VALIDATE_IP)) {
    fail(400, 'bad_ip', 'Invalid client address.');
}

$action   = is_string($input['action'] ?? null) ? $input['action'] : '';
$deviceId = is_string($input['device_id'] ?? null) ? trim($input['device_id']) : '';
if (!preg_match('/^[A-Za-z0-9._:-]{8,191}$/', $deviceId)) {
    fail(400, 'bad_device', 'Invalid device ID.');
}

// ---------------------------------------------------------------- helpers
function attemptsCount(PDO $pdo, string $kind, string $ip, string $deviceId, int $minutes): array
{
    $q = $pdo->prepare("SELECT COUNT(*) FROM pay_attempts WHERE kind = ? AND ip_address = ?
                        AND created_at > NOW() - INTERVAL $minutes MINUTE");
    $q->execute([$kind, $ip]);
    $byIp = (int)$q->fetchColumn();

    $q = $pdo->prepare("SELECT COUNT(*) FROM pay_attempts WHERE kind = ? AND device_id = ?
                        AND created_at > NOW() - INTERVAL $minutes MINUTE");
    $q->execute([$kind, $deviceId]);
    return [$byIp, (int)$q->fetchColumn()];
}

function addAttempt(PDO $pdo, string $kind, string $ip, string $deviceId): void
{
    $pdo->prepare("INSERT INTO pay_attempts (ip_address, device_id, kind) VALUES (?, ?, ?)")
        ->execute([$ip, $deviceId, $kind]);
    // Keep the table small.
    if (random_int(1, 50) === 1) {
        $pdo->exec("DELETE FROM pay_attempts WHERE created_at < NOW() - INTERVAL 1 DAY");
    }
}

function alertOwner(array $secrets, string $text): void
{
    error_log('RatTara pay alert: ' . $text);
    $token = $secrets['telegram_bot_token'] ?? '';
    $chat  = $secrets['telegram_chat_id'] ?? '';
    if ($token === '' || $chat === '') { return; }
    $ch = curl_init("https://api.telegram.org/bot{$token}/sendMessage");
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => ['chat_id' => $chat, 'text' => "RatTara: " . $text],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 5,
    ]);
    curl_exec($ch);
    curl_close($ch);
}

/** Signed call to Binance Pay history. Returns list of records or null on failure. */
function binanceFetch(array $secrets): ?array
{
    $nowMs = (int)round(microtime(true) * 1000);
    $query = http_build_query([
        'startTimestamp' => $nowMs - BINANCE_LOOKBACK_MS,
        'endTimestamp'   => $nowMs,
        'limit'          => 100,
        'recvWindow'     => 10000,
        'timestamp'      => $nowMs,
    ]);
    $sig = hash_hmac('sha256', $query, $secrets['binance_api_secret']);
    $ch = curl_init('https://api.binance.com/sapi/v1/pay/transactions?' . $query . '&signature=' . $sig);
    curl_setopt_array($ch, [
        CURLOPT_HTTPHEADER => ['X-MBX-APIKEY: ' . $secrets['binance_api_key']],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 12,
        CURLOPT_SSL_VERIFYPEER => true,
    ]);
    $body = curl_exec($ch);
    $http = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    $json = is_string($body) ? json_decode($body, true) : null;
    if ($http !== 200 || !is_array($json) || ($json['code'] ?? '') !== '000000' || !is_array($json['data'] ?? null)) {
        error_log('RatTara Binance fetch failed: HTTP ' . $http . ' ' . substr((string)$body, 0, 300));
        return null;
    }
    return $json['data'];
}

/** Cached wrapper: at most one Binance call per BINANCE_CACHE_SECONDS. */
function binanceRecords(PDO $pdo, array $secrets): ?array
{
    $q = $pdo->query("SELECT payload, (fetched_at > NOW() - INTERVAL " . BINANCE_CACHE_SECONDS . " SECOND) AS fresh
                      FROM pay_binance_cache WHERE id = 1");
    $row = $q->fetch();
    if ($row && (int)$row['fresh'] === 1) {
        $cached = json_decode($row['payload'], true);
        if (is_array($cached)) { return $cached; }
    }

    $records = binanceFetch($secrets);
    if ($records === null) {
        return null;
    }
    $pdo->prepare("INSERT INTO pay_binance_cache (id, fetched_at, payload) VALUES (1, NOW(), ?)
                   ON DUPLICATE KEY UPDATE fetched_at = NOW(), payload = VALUES(payload)")
        ->execute([json_encode($records)]);
    return $records;
}

// ---------------------------------------------------------------- actions
try {

    // ---- plans: list plans + where to pay (no database writes)
    if ($action === 'plans') {
        $plans = [];
        foreach (PLANS as $code => [$label, $days, $price]) {
            $plans[] = ['code' => $code, 'label' => $label, 'days' => $days, 'price' => $price, 'currency' => CURRENCY];
        }
        out(200, [
            'success' => true,
            'plans' => $plans,
            'pay_id' => $secrets['binance_pay_id'] ?? '',
            'currency' => CURRENCY,
        ]);
    }

    // ---- order: create (or reuse) a pending order with a unique exact amount
    if ($action === 'order') {
        $planCode = is_string($input['plan'] ?? null) ? $input['plan'] : '';
        if (!isset(PLANS[$planCode])) {
            fail(400, 'bad_plan', 'Unknown plan.');
        }
        [$label, $days, $price] = PLANS[$planCode];
        $nowMs = (int)round(microtime(true) * 1000);

        [$byIp, $byDev] = attemptsCount($pdo, 'order', $ip, $deviceId, 10);
        if ($byIp >= 40 || $byDev >= 8) {
            fail(429, 'throttled', 'Too many requests. Please wait a few minutes.');
        }

        $pdo->beginTransaction();

        // Expire old pending orders.
        $pdo->prepare("UPDATE pay_orders SET status = 'expired' WHERE status = 'pending' AND expires_ms < ?")
            ->execute([$nowMs]);

        // Reuse this device's live order for the same plan.
        $q = $pdo->prepare("SELECT order_ref, amount, expires_ms FROM pay_orders
                            WHERE device_id = ? AND plan_code = ? AND status = 'pending' AND expires_ms >= ?
                            ORDER BY id DESC LIMIT 1 FOR UPDATE");
        $q->execute([$deviceId, $planCode, $nowMs]);
        $order = $q->fetch();

        if (!$order) {
            addAttempt($pdo, 'order', $ip, $deviceId);

            // Pick an amount nobody else is currently waiting on: price + 0.0001..0.0099
            $amount = null;
            for ($i = 0; $i < 40; $i++) {
                $candidate = number_format((float)$price + random_int(1, 99) / 10000, 4, '.', '');
                $q = $pdo->prepare("SELECT COUNT(*) FROM pay_orders WHERE status = 'pending' AND amount = ?");
                $q->execute([$candidate]);
                if ((int)$q->fetchColumn() === 0) { $amount = $candidate; break; }
            }
            if ($amount === null) {
                $pdo->rollBack();
                fail(503, 'busy', 'Server is busy. Please try again in a minute.');
            }

            $ref = strtoupper(bin2hex(random_bytes(10)));
            $expiresMs = $nowMs + ORDER_LIFETIME_SECONDS * 1000;
            $pdo->prepare("INSERT INTO pay_orders (order_ref, device_id, plan_code, days, amount, status, created_ms, expires_ms)
                           VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)")
                ->execute([$ref, $deviceId, $planCode, $days, $amount, $nowMs, $expiresMs]);
            $order = ['order_ref' => $ref, 'amount' => $amount, 'expires_ms' => $expiresMs];
        }
        $pdo->commit();

        out(200, [
            'success' => true,
            'order_ref' => $order['order_ref'],
            'amount' => number_format((float)$order['amount'], 4, '.', ''),
            'currency' => CURRENCY,
            'plan' => $label,
            'pay_id' => $secrets['binance_pay_id'] ?? '',
            'expires_in' => max(0, (int)(($order['expires_ms'] - $nowMs) / 1000)),
        ]);
    }

    // ---- claim: customer sends the Binance transaction ID
    if ($action === 'claim') {
        $ref = is_string($input['order_ref'] ?? null) ? strtoupper(trim($input['order_ref'])) : '';
        $txn = is_string($input['txn_id'] ?? null) ? trim($input['txn_id']) : '';
        if (!preg_match('/^[A-F0-9]{20}$/', $ref)) {
            fail(400, 'bad_order', 'Invalid order.');
        }
        if (!preg_match('/^[A-Za-z0-9]{6,64}$/', $txn)) {
            fail(400, 'bad_txn', 'Transaction ID looks wrong. Copy it again from Binance.');
        }

        [$byIp, $byDev] = attemptsCount($pdo, 'claim_fail', $ip, $deviceId, 10);
        if ($byIp >= 60 || $byDev >= 8) {
            fail(429, 'throttled', 'Too many wrong attempts. Please wait 10 minutes.');
        }

        $nowMs = (int)round(microtime(true) * 1000);

        $q = $pdo->prepare("SELECT * FROM pay_orders WHERE order_ref = ? AND device_id = ? LIMIT 1");
        $q->execute([$ref, $deviceId]);
        $order = $q->fetch();
        if (!$order) {
            addAttempt($pdo, 'claim_fail', $ip, $deviceId);
            fail(404, 'no_order', 'Order not found. Start the purchase again.');
        }
        if ($order['status'] === 'paid') {
            fail(409, 'already_paid', 'This order is already paid.');
        }
        if ($order['status'] !== 'pending' || (int)$order['expires_ms'] < $nowMs) {
            fail(410, 'expired', 'This order expired. Start the purchase again.');
        }

        // Transaction ID already used?
        $q = $pdo->prepare("SELECT 1 FROM payments WHERE transaction_id = ? LIMIT 1");
        $q->execute([$txn]);
        if ($q->fetchColumn()) {
            addAttempt($pdo, 'claim_fail', $ip, $deviceId);
            fail(409, 'txn_used', 'This transaction ID was already used.');
        }

        $records = binanceRecords($pdo, $secrets);
        if ($records === null) {
            fail(503, 'binance_down', 'Could not reach the payment checker. Try again in a minute.');
        }

        $found = null;
        foreach ($records as $r) {
            if (is_array($r) && (string)($r['transactionId'] ?? '') === $txn) { $found = $r; break; }
        }
        if ($found === null) {
            // Not a "wrong guess" penalty: payments can take a moment to show up.
            fail(404, 'not_found', 'Payment not found yet. Wait a minute and try again.');
        }

        $paid     = (float)($found['amount'] ?? 0);
        $currency = strtoupper((string)($found['currency'] ?? ''));
        $type     = strtoupper((string)($found['orderType'] ?? ''));
        $timeMs   = (int)($found['transactionTime'] ?? 0);
        $expected = (float)$order['amount'];

        if ($paid <= 0 || !in_array($type, ALLOWED_ORDER_TYPES, true) || $currency !== CURRENCY) {
            addAttempt($pdo, 'claim_fail', $ip, $deviceId);
            fail(422, 'wrong_type', 'That transaction is not a ' . CURRENCY . ' payment to us.');
        }
        if ($timeMs < (int)$order['created_ms'] - 30000 || $timeMs > (int)$order['expires_ms'] + 60000) {
            addAttempt($pdo, 'claim_fail', $ip, $deviceId);
            fail(422, 'wrong_time', 'That payment was made outside this order time. Start a new purchase.');
        }
        if ($paid + 0.00005 < $expected) {
            addAttempt($pdo, 'claim_fail', $ip, $deviceId);
            alertOwner($secrets, sprintf('UNDERPAYMENT txn %s: got %.4f, expected %.4f (order %s)', $txn, $paid, $expected, $ref));
            fail(422, 'underpaid',
                sprintf('You sent %.4f %s but the price is %.4f. Contact the owner with your transaction ID.', $paid, CURRENCY, $expected));
        }

        // ---- Payment is good: create customer, license, device, payment in ONE transaction.
        $pdo->beginTransaction();

        $q = $pdo->prepare("SELECT status FROM pay_orders WHERE id = ? FOR UPDATE");
        $q->execute([$order['id']]);
        if ($q->fetchColumn() !== 'pending') {
            $pdo->rollBack();
            fail(409, 'already_paid', 'This order is already paid.');
        }

        $licenseKey = strtoupper(bin2hex(random_bytes(24)));   // same format licenses.php makes
        $keyHash    = hash('sha256', $licenseKey);
        $days       = (int)$order['days'];
        $planName   = $days . ' Days';

        $pdo->prepare("INSERT INTO customers (name, email, phone) VALUES (?, ?, NULL)")
            ->execute(['Binance ' . substr($txn, -6), 'binance-' . strtolower(substr($ref, 0, 12)) . '@customers.invalid']);
        $customerId = (int)$pdo->lastInsertId();

        $pdo->prepare("INSERT INTO licenses (customer_id, license_key_hash, plan_name, status, starts_at, expires_at, max_devices)
                       VALUES (?, ?, ?, 'active', NOW(), NOW() + INTERVAL ? DAY, 1)")
            ->execute([$customerId, $keyHash, $planName, $days]);
        $licenseId = (int)$pdo->lastInsertId();

        try {
            $pdo->prepare("INSERT INTO payments (customer_id, license_id, amount, currency, payment_method, transaction_id, status, paid_at)
                           VALUES (?, ?, ?, ?, 'Other', ?, 'completed', NOW())")
                ->execute([$customerId, $licenseId, $paid, CURRENCY, $txn]);
        } catch (PDOException $e) {
            if ($pdo->inTransaction()) { $pdo->rollBack(); }
            if ((string)$e->getCode() === '23000') {      // UNIQUE hit: someone else used it a moment ago
                fail(409, 'txn_used', 'This transaction ID was already used.');
            }
            throw $e;
        }

        $pdo->prepare("UPDATE pay_orders SET status = 'paid', txn_id = ?, license_id = ? WHERE id = ?")
            ->execute([$txn, $licenseId, $order['id']]);

        $pdo->prepare("INSERT INTO audit_logs (admin_id, action, target_type, target_id, details, ip_address)
                       VALUES (NULL, 'binance_payment', 'license', ?, ?, ?)")
            ->execute([$licenseId, sprintf('Auto-activated %s for %.4f %s, txn %s', $planName, $paid, CURRENCY, $txn), $ip]);

        $pdo->commit();

        alertOwner($secrets, sprintf('SALE: %s, %.4f %s, txn %s', $planName, $paid, CURRENCY, $txn));

        // The client now saves this key and uses the normal api.php activation.
        out(200, [
            'success' => true,
            'message' => 'Payment confirmed. Subscription activated.',
            'license_key' => $licenseKey,
            'plan' => $planName,
        ]);
    }

    fail(400, 'bad_action', 'Unknown action.');

} catch (Throwable $e) {
    if (isset($pdo) && $pdo->inTransaction()) { $pdo->rollBack(); }
    error_log('RatTara pay.php error: ' . $e->getMessage());
    fail(500, 'server_error', 'Internal server error.');
}
