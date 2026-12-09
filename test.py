#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import base64
import hashlib
import json
import os
import re
import shutil
import sys
import textwrap
import time

import requests as plain_requests

for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)
os.environ.setdefault("TERM", "xterm-256color")

BANNER = [
    " ██████╗   █████╗ ██╗  ██╗██╗██████╗ ",
    " ██╔══██╗ ██╔══██╗██║ ██╔╝██║██╔══██╗",
    " ██████╔╝ ███████║█████╔╝ ██║██████╔╝",
    " ██╔══██╗ ██╔══██║██╔═██╗ ██║██╔══██╗",
    " ██║  ██║ ██║  ██║██║  ██╗██║██████╔╝",
    " ╚═╝  ╚═╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═════╝ ",
]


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
RED = _c("\033[38;5;196m")
BLOOD = _c("\033[38;5;88m")
GREEN = _c("\033[38;5;46m")
PALE = _c("\033[38;5;120m")
AMBER = _c("\033[38;5;214m")
CYAN = GREEN
MAG = RED
DEEP = BLOOD
WHITE = _c("\033[38;5;231m")
GOLD = _c("\033[38;5;220m")
GOLD2 = _c("\033[38;5;214m")
GOLD3 = _c("\033[38;5;178m")
GR = _c("\033[92m")
RD = _c("\033[91m")
YLW = _c("\033[93m")

BGRAD = [
    _c("\033[38;5;196m"),
    _c("\033[38;5;203m"),
    _c("\033[38;5;208m"),
    _c("\033[38;5;40m"),
    _c("\033[38;5;46m"),
    _c("\033[38;5;35m"),
]
GGRAD = [
    _c("\033[38;5;196m"),
    _c("\033[38;5;208m"),
    _c("\033[38;5;214m"),
    _c("\033[38;5;208m"),
    _c("\033[38;5;203m"),
    _c("\033[38;5;160m"),
]

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

IS_TERMUX = "com.termux" in os.environ.get("PREFIX", "")
BASE = os.path.dirname(os.path.abspath(__file__))
DEBUG_LOG = os.path.join(BASE, "rakib_debug.log")
LIC_FILE = os.path.join(BASE, ".rakib_license.json")
APPROVED_CACHE = os.path.join(BASE, ".approved_cache.txt")
APPROVED_URL = (
    "https://raw.githubusercontent.com/QuickFindSolution/"
    "FB_BULK_CREATE/refs/heads/main/Approved.txt"
)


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


def _rand_tok(n=8):
    return base64.b64encode(os.urandom(n)).decode().rstrip("=").replace("+", "-").replace("/", "_")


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


# ============================ license gate ============================
PRICES = (
    ("7 DAYS", "2.0$"),
    ("15 DAYS", "3.0$"),
    ("30 DAYS", "5.0$"),
)
USDT_BEP20 = "0xdc3ed85702a553475636eebb7a260b1718101756"
NETWORK_NOTE = "USDT (BEP20)"
OWNER = "@TurabAhmmed"
DEFAULT_DAYS = 7


def _prow(a, b, c):
    seg1 = " %-9s" % a
    seg2 = "%-9s" % b
    seg3 = c
    total = len(seg1) + len(seg2) + len(seg3)
    w(
        B + RED + " |" + R + B + AMBER + seg1 + R + B + GREEN + seg2 + R + B + PALE + seg3 + R
        + " " * max(0, CW - total) + B + RED + "|" + R
    )


def _kv(k, v, vcol=YLW):
    line = " %-7s: %s" % (k, v)
    w(
        B + RED + " |" + R + B + GREEN + (" %-7s: " % k) + R + B + vcol + v + R
        + " " * max(0, CW - len(line)) + B + RED + "|" + R
    )


def _bline(text, col):
    w(
        B + col + " |" + R + B + col + "  " + text + R
        + " " * max(0, CW - len(text) - 2) + B + col + "|" + R
    )


def dev_fingerprint():
    src = []
    try:
        src.append(os.uname().nodename)
    except Exception:
        pass
    for p in ("/sys/class/net/wlan0/address", "/sys/class/net/eth0/address"):
        try:
            with open(p) as f:
                v = f.read().strip()
            if v:
                src.append(v)
        except Exception:
            pass
    for prop in ("ro.serialno", "ro.boot.serialno", "ro.product.model", "ro.product.device"):
        try:
            v = os.popen("getprop %s 2>/dev/null" % prop).read().strip()
            if v:
                src.append(v)
        except Exception:
            pass
    raw = "|".join(x for x in src if x)
    if not raw:
        p = os.path.join(BASE, ".device_id")
        try:
            with open(p) as f:
                raw = f.read().strip()
        except Exception:
            raw = ""
        if not raw:
            raw = _rand_tok(16)
            try:
                with open(p, "w") as f:
                    f.write(raw)
                chmod600(p)
            except Exception:
                pass
    return raw


def make_key():
    h = hashlib.sha256(("RAKIB-TOOLS::" + dev_fingerprint()).encode("utf-8")).digest()
    b32 = base64.b32encode(h).decode().replace("=", "")
    return "RAKIB-TOOLS-%s_%s" % (b32[:10], b32[10:17])


def fetch_approved():
    try:
        r = plain_requests.get(
            APPROVED_URL,
            timeout=12,
            headers={"User-Agent": "curl/8.0", "Cache-Control": "no-cache"},
        )
        if r.status_code == 200 and r.text:
            try:
                with open(APPROVED_CACHE, "w", encoding="utf-8") as f:
                    f.write(r.text)
                chmod600(APPROVED_CACHE)
            except Exception:
                pass
            return r.text
    except Exception as e:
        dlog("approved fetch %s" % type(e).__name__)
    try:
        with open(APPROVED_CACHE, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


def parse_approved(txt, key):
    ku = (key or "").strip().upper()
    if not ku:
        return None
    for line in (txt or "").splitlines():
        line = line.strip().strip(",")
        if not line or line.startswith("#"):
            continue
        parts = [p for p in re.split(r"[|,;\t ]+", line) if p.strip()]
        if not parts or parts[0].strip().upper() != ku:
            continue
        days = 0
        for p in parts[1:]:
            m = re.search(r"(\d+)", p)
            if m:
                days = int(m.group(1))
                break
        return days if days > 0 else DEFAULT_DAYS
    return None


def lic_load():
    try:
        with open(LIC_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def lic_save(d):
    try:
        with open(LIC_FILE, "w") as f:
            json.dump(d, f, indent=1)
        chmod600(LIC_FILE)
    except Exception:
        pass


def lic_left(rec):
    try:
        return int(float(rec.get("expires", 0)) - time.time())
    except Exception:
        return 0


def gate_screen(key, status="WAITING", expires=None):
    global WIDTH, CW
    WIDTH = _tw()
    CW = min(WIDTH, 44)
    clr()
    for ln, c in zip(BANNER, BGRAD):
        w(B + c + ln + R)
    w()
    w(B + GREEN + "  T  O  O  L" + R + DEEP + "  |  " + R + PALE + "activation" + R)
    rule("-", WIDTH + 2, DEEP)
    w()
    _edge("+", "-", "+", RED)
    _hrow("SUBSCRIPTION REQUIRED TO USE THIS TOOL", RED)
    _edge("+", "-", "+", RED)
    _hrow("PRICE LIST", GREEN)
    _edge("+", "-", "+", RED)
    for a, b in PRICES:
        _prow(a, b, "")
    _edge("+", "-", "+", RED)
    _kv("NETWORK", NETWORK_NOTE, GREEN)
    _kv("BEP20", USDT_BEP20 + "  (SEND USDT)")
    _edge("+", "-", "+", RED)
    _kv("INBOX", OWNER, GREEN)
    _edge("+", "-", "+", RED)
    _kv("YOUR KEY", key, GREEN)
    _edge("+", "-", "+", RED)
    w()
    for ln in textwrap.wrap(
        "send this key to the owner  ·  unlocks automatically within ~1 min",
        WIDTH,
    ):
        w(DIM + "  " + ln + R)
    w()
    if status in ("MATCHED", "GRANTED"):
        _edge("+", "-", "+", GREEN)
        _bline("KEY MATCHED", GREEN)
        _edge("+", "-", "+", GREEN)
        w()
    if status == "GRANTED":
        _edge("+", "-", "+", GREEN)
        _bline("ACCESS GRANTED", GREEN)
        _edge("+", "-", "+", GREEN)
        w()
    if expires:
        left = max(0, int((float(expires) - time.time()) // 86400))
        w(
            DEEP + "  expires " + R + YLW + time.strftime("%d.%m.%Y", time.localtime(expires))
            + R + DEEP + "  ·  " + R + YLW + "%d day(s) left" % left + R
        )
        w()
    elif status == "WAITING":
        w(B + YLW + "  checking approved list..." + R)
    elif status == "NOTFOUND":
        w(B + RD + "  key not approved yet" + R)


def gate():
    key = make_key()
    rec = lic_load()
    if rec.get("key") == key and lic_left(rec) > 0:
        return True
    while True:
        gate_screen(key, "WAITING")
        found = None
        for _ in range(12):
            found = parse_approved(fetch_approved(), key)
            if found is not None:
                break
            time.sleep(5)
        if found is not None:
            now = time.time()
            exp = now + int(found) * 86400
            lic_save({"key": key, "activated": now, "days": int(found), "expires": exp})
            gate_screen(key, "GRANTED", exp)
            w(DEEP + "  Enter to continue..." + R)
            try:
                input()
            except EOFError:
                pass
            return True
        gate_screen(key, "NOTFOUND")
        w()
        try:
            c = input(B + MAG + "  Enter = check again, q = quit : " + R).strip().lower()
        except EOFError:
            c = "q"
        if c == "q":
            clr()
            w(B + RD + "\n  key not approved. bye.\n" + R)
            sys.exit(0)


# ============================ launcher ============================
def launcher_menu():
    clr()
    for ln, c in zip(BANNER, GGRAD):
        w(B + c + ln + R)
    w()
    w(B + GOLD + "      T  O  O  L" + R)
    w(B + GOLD2 + "   ACTIVATION PANEL" + R)
    w()
    w(B + GOLD3 + "  " + "=" * WIDTH + R)
    items = [
        ("1", CYAN, "license status"),
        ("2", GR, "re-check key"),
        ("0", RD, "exit"),
    ]
    _edge("+", "-", "+", DEEP)
    _grid(items)
    _edge("+", "-", "+", DEEP)
    w()
    try:
        return input(B + GOLD + "  > choose : " + R).strip().lower()
    except EOFError:
        return "0"


def show_license_status():
    key = make_key()
    rec = lic_load()
    exp = rec.get("expires")
    gate_screen(key, "GRANTED" if lic_left(rec) > 0 else "NOTFOUND", exp)
    pause()


def main():
    w(B + GR + "  Rakib TOOL starting..." + R)
    if IS_TERMUX:
        try:
            os.system("termux-wake-lock >/dev/null 2>&1")
        except Exception:
            pass
    gate()
    while True:
        c = launcher_menu()
        if c == "1":
            show_license_status()
        elif c == "2":
            if os.path.exists(LIC_FILE):
                try:
                    os.remove(LIC_FILE)
                except Exception:
                    pass
            gate()
        elif c == "0":
            clr()
            w(B + GOLD + "\n  bye\n" + R)
            sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        w(B + RD + "\n\n  stopped.\n" + R)
        sys.exit(0)
