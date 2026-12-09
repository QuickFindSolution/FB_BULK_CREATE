#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RatTara License Client  (Termux / Linux / Windows)

Install:
    pip install requests rich

Run:
    python rattara_license.py

Talks to:  https://rattarasms.com/admin/api.php
Theme:     matches the RatTara admin panel (dark navy + violet).
"""

import hashlib
import hmac
import json
import os
import platform
import secrets
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import requests
    from rich import box
    from rich.align import Align
    from rich.console import Console, Group
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text
except ImportError:
    print("Missing packages. Install them with:")
    print("    pip install rich requests")
    sys.exit(1)

# --------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------
API_URL = "https://rattarasms.com/admin/api.php"
APP_VERSION = "1.1.0"
TIMEOUT_SECONDS = 20
CLOCK_TOLERANCE = 600  # seconds allowed between server clock and this device
DATA_FILE = Path(__file__).resolve().with_name(".rattara_device.json")

# Colours = same palette as the admin panel
BG = "#090d1b"
PANEL = "#11182b"
LINE = "#26304a"
VIOLET = "#a78bfa"
VIOLET_SOFT = "#c4b5fd"
TEXT = "#f4f5ff"
MUTED = "#aab3c8"
GREEN = "#4ade80"
RED = "#f87171"
AMBER = "#fbbf24"

console = Console()


# --------------------------------------------------------------------------
# Local storage (device id + remembered license key)
# --------------------------------------------------------------------------
def load_data():
    try:
        if DATA_FILE.exists():
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_data(data):
    try:
        DATA_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(DATA_FILE, 0o600)
        except OSError:
            pass
        return True
    except OSError:
        return False


def device_id():
    """Persistent random installation ID (not a hardware identifier)."""
    data = load_data()
    value = data.get("device_id")
    if isinstance(value, str) and 8 <= len(value) <= 191:
        return value
    value = "RATTARA-" + secrets.token_hex(16).upper()
    data["device_id"] = value
    if not save_data(data):
        console.print(f"[{AMBER}]Warning:[/] device ID could not be saved.")
    return value


def saved_key():
    key = load_data().get("license_key")
    return key if isinstance(key, str) and key else None


def remember_key(key):
    data = load_data()
    data["license_key"] = key
    save_data(data)


def forget_key():
    data = load_data()
    data.pop("license_key", None)
    save_data(data)


def platform_name():
    return "Android/Termux" if "com.termux" in os.environ.get("PREFIX", "") else platform.system()


# --------------------------------------------------------------------------
# UI helpers
# --------------------------------------------------------------------------
def wait():
    console.input(f"\n[{MUTED}]Press Enter to continue…[/]")


def mask(key):
    return key[:6] + "•" * 12 + key[-6:] if key and len(key) > 12 else "•" * 8


def header(subtitle=None):
    console.clear()
    wide = console.width >= 64

    if wide:
        art = [
            "█▀█ ▄▀█ ▀█▀ ▀█▀ ▄▀█ █▀█ ▄▀█",
            "█▀▄ █▀█  █   █  █▀█ █▀▄ █▀█",
        ]
        logo = Text("\n".join(art), style=f"bold {VIOLET}", justify="center")
    else:
        logo = Text("RATTARA", style=f"bold {VIOLET}", justify="center")

    inner = Group(
        Align.center(logo),
        Align.center(Text("LICENSE CLIENT", style=f"bold {VIOLET_SOFT}")),
        Align.center(Text(f"v{APP_VERSION}  •  {platform_name()}", style=MUTED)),
    )
    console.print(Panel(inner, border_style=VIOLET, box=box.ROUNDED, padding=(1, 2)))
    if subtitle:
        console.print(Text(f" {subtitle}", style=f"bold {VIOLET_SOFT}"))
        console.print()


def kv_table(rows, border=LINE):
    table = Table(box=box.SIMPLE_HEAD, show_header=False, expand=True,
                  border_style=border, padding=(0, 1))
    table.add_column(style=MUTED, no_wrap=True)
    table.add_column(style=f"bold {TEXT}", overflow="fold")
    for label, value in rows:
        table.add_row(label, value)
    return table


def bar(used, total, width=20):
    total = max(total, 1)
    filled = min(width, round(width * used / total))
    return f"[{VIOLET}]{'█' * filled}[/][{LINE}]{'░' * (width - filled)}[/]"


def days_left(expires_at):
    try:
        end = datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
        return (end - datetime.now()).days
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# Server communication
# --------------------------------------------------------------------------
def verify_signature(data, key, nonce, dev_id):
    """Check the HMAC the server adds, so a fake server reply is rejected."""
    try:
        if data.get("nonce") != nonce:
            return False
        ts = int(data.get("ts"))
        if abs(time.time() - ts) > CLOCK_TOLERANCE:
            return False
        secret = hashlib.sha256(key.encode()).hexdigest().encode()
        message = "|".join([
            nonce,
            str(ts),
            dev_id,
            "1" if data.get("success") is True else "0",
            str(data.get("expires_at") or ""),
            str(data.get("license_status") or ""),
        ])
        expected = hmac.new(secret, message.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, str(data.get("sig", "")))
    except (TypeError, ValueError):
        return False


def call_server(key, action):
    """Returns (ok, http_status, data, error_text)."""
    dev = device_id()
    nonce = secrets.token_hex(16)
    payload = {
        "action": action,
        "license_key": key,
        "device_id": dev,
        "device_name": (platform.node() or "Termux device")[:120],
        "platform": platform_name(),
        "app_version": APP_VERSION,
        "nonce": nonce,
    }
    try:
        r = requests.post(
            API_URL, json=payload, timeout=TIMEOUT_SECONDS,
            headers={"Accept": "application/json",
                     "User-Agent": f"RatTara-License/{APP_VERSION}"},
        )
    except requests.exceptions.SSLError:
        return False, 0, {}, "TLS certificate check failed. Connection is not trusted."
    except requests.exceptions.Timeout:
        return False, 0, {}, "The server did not respond in time. Try again later."
    except requests.exceptions.ConnectionError:
        return False, 0, {}, "Could not connect. Check your internet connection."
    except requests.exceptions.RequestException as exc:
        return False, 0, {}, f"Request error: {type(exc).__name__}"

    try:
        data = r.json()
        if not isinstance(data, dict):
            raise ValueError
    except ValueError:
        return False, r.status_code, {}, "The server returned an invalid response."

    signed = verify_signature(data, key, nonce, dev)
    if data.get("success") is True and not signed:
        # A "success" that is not properly signed is never trusted.
        return False, r.status_code, {}, "Reply was not signed by the RatTara server. Rejected."

    ok = r.ok and data.get("success") is True and signed
    return ok, r.status_code, data, None


# --------------------------------------------------------------------------
# Screens
# --------------------------------------------------------------------------
def result_screen(ok, status, data, error, title):
    if error:
        console.print(Panel(f"[{RED}]{error}[/]", title="[bold]CONNECTION PROBLEM[/]",
                            border_style=RED, box=box.ROUNDED))
        return

    colour = GREEN if ok else RED
    headline = "✓  LICENSE VALID" if ok else "✕  LICENSE NOT ACCEPTED"
    message = data.get("message", "No message from server.")
    console.print(Panel(
        f"[bold {colour}]{headline}[/]\n[{TEXT}]{message}[/]",
        title=f"[bold]{title}[/]", border_style=colour, box=box.ROUNDED, padding=(1, 2)))

    rows = []
    if data.get("plan"):
        rows.append(("Plan", str(data["plan"])))
    if data.get("license_status"):
        rows.append(("Status", str(data["license_status"]).title()))
    if data.get("expires_at"):
        left = days_left(data["expires_at"])
        suffix = f"  [{MUTED}](~{left} days left)[/]" if left is not None and left >= 0 else ""
        rows.append(("Expires", f"{data['expires_at']}{suffix}"))
    if data.get("max_devices") is not None:
        used = int(data.get("active_devices") or 0)
        total = int(data["max_devices"])
        rows.append(("Devices", f"{used}/{total}  {bar(used, total, 12)}"))
    if data.get("device_status"):
        rows.append(("Device", str(data["device_status"]).replace("_", " ").title()))
    rows.append(("HTTP", str(status)))
    if ok:
        rows.append(("Signature", f"[{GREEN}]verified[/]"))

    console.print(Panel(kv_table(rows, colour), border_style=LINE, box=box.ROUNDED))


def run_check(key, action, title):
    with console.status(f"[{VIOLET}]Contacting RatTara server…[/]", spinner="dots"):
        ok, status, data, error = call_server(key, action)
    result_screen(ok, status, data, error, title)
    return ok


def get_key_input():
    console.print(Panel(
        f"[{TEXT}]Paste the 48-character license key from your administrator.[/]\n"
        f"[{MUTED}]Sent over HTTPS and checked on the server.[/]",
        title="[bold]ACTIVATE[/]", border_style=VIOLET, box=box.ROUNDED))
    key = Prompt.ask(f"[{AMBER}]License key[/]").strip().upper()
    if len(key) != 48 or any(c not in "0123456789ABCDEF" for c in key):
        console.print(f"[{RED}]That doesn't look like a valid key (48 characters, 0-9 and A-F).[/]")
        return None
    return key


def screen_activate():
    header("Activate license")
    key = get_key_input()
    if key:
        console.print()
        if run_check(key, "activate", "ACTIVATION"):
            remember_key(key)
            console.print(f"[{MUTED}]License saved on this device.[/]")
    wait()


def screen_validate():
    header("Check license")
    key = saved_key()
    if not key:
        console.print(f"[{AMBER}]No saved license yet. Use option 1 to activate first.[/]")
        wait()
        return
    console.print(f"[{MUTED}]License:[/] [{TEXT}]{mask(key)}[/]\n")
    run_check(key, "validate", "LICENSE CHECK")
    wait()


def screen_device():
    header("Device information")
    key = saved_key()
    rows = [
        ("Device ID", device_id()),
        ("Device name", platform.node() or "Unknown"),
        ("Platform", platform_name()),
        ("Python", platform.python_version()),
        ("Client", f"v{APP_VERSION}"),
        ("License", mask(key) if key else f"[{MUTED}]not activated[/]"),
    ]
    console.print(Panel(kv_table(rows, VIOLET), border_style=LINE, box=box.ROUNDED))
    wait()


def screen_server():
    header("Server connection")
    rows = [("Endpoint", API_URL), ("Protocol", "HTTPS"),
            ("Timeout", f"{TIMEOUT_SECONDS}s"), ("TLS verify", f"[{GREEN}]enabled[/]")]
    console.print(Panel(kv_table(rows, VIOLET), border_style=LINE, box=box.ROUNDED))

    with console.status(f"[{VIOLET}]Testing connection…[/]", spinner="dots"):
        start = time.time()
        try:
            # An empty POST is rejected by the API (400/415) — which proves it is reachable.
            r = requests.post(API_URL, json={}, timeout=TIMEOUT_SECONDS)
            ms = int((time.time() - start) * 1000)
            msg = f"[{GREEN}]● Server reachable[/]  [{MUTED}]{ms} ms  (HTTP {r.status_code})[/]"
        except requests.exceptions.RequestException as exc:
            msg = f"[{RED}]● Not reachable[/]  [{MUTED}]{type(exc).__name__}[/]"
    console.print(msg)
    wait()


def screen_forget():
    header("Remove saved license")
    if not saved_key():
        console.print(f"[{MUTED}]Nothing saved on this device.[/]")
    elif Prompt.ask(f"[{AMBER}]Remove the saved license from this device?[/]",
                    choices=["y", "n"], default="n") == "y":
        forget_key()
        console.print(f"[{GREEN}]Saved license removed.[/]")
    wait()


def menu():
    key = saved_key()
    state = (f"[{GREEN}]● License saved[/]  [{MUTED}]{mask(key)}[/]" if key
             else f"[{AMBER}]● Not activated[/]")
    table = Table(box=None, show_header=False, expand=True, padding=(0, 1))
    table.add_column(style=f"bold {VIOLET}", width=4, justify="center")
    table.add_column(style=TEXT)
    table.add_row("1", "Activate license")
    table.add_row("2", "Check license status")
    table.add_row("3", "Device information")
    table.add_row("4", "Server connection")
    table.add_row("5", "Remove saved license")
    table.add_row("0", "Exit")
    console.print(Panel(Group(Text.from_markup(state), Text(""), table),
                        title=f"[bold {VIOLET_SOFT}]MENU[/]",
                        border_style=LINE, box=box.ROUNDED))
    return Prompt.ask(f"[bold {VIOLET}]RatTara ›[/]",
                      choices=["1", "2", "3", "4", "5", "0"], show_choices=False)


def main():
    while True:
        header()
        choice = menu()
        if choice == "1":
            screen_activate()
        elif choice == "2":
            screen_validate()
        elif choice == "3":
            screen_device()
        elif choice == "4":
            screen_server()
        elif choice == "5":
            screen_forget()
        else:
            console.print(f"\n[bold {VIOLET}]Thank you for using RatTara.[/]\n")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print(f"\n[{AMBER}]Stopped.[/]")
        sys.exit(0)
