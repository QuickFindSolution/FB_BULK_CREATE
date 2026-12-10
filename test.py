#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RatTara License Client - with Binance subscription purchase.

Install:
    pip install requests rich

Run:
    python rattara_license_test.py
"""

import json
import os
import platform
import re
import secrets
import sys
import time
from pathlib import Path

import requests

try:
    from rich import box
    from rich.align import Align
    from rich.console import Console
    from rich.panel import Panel
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.text import Text
except ImportError:
    print("Missing interface package. Install it with:")
    print("pip install rich requests")
    sys.exit(1)

# ---------------------------------------------------------------- settings
API_URL = "https://rattarasms.com/admin/api.php"
PAY_URL = "https://rattarasms.com/admin/pay.php"
APP_VERSION = "1.1.0"
BASE_DIR = Path.home() / ".rattara"
BASE_DIR.mkdir(parents=True, exist_ok=True)
DEVICE_FILE = BASE_DIR / ".rattara_device.json"
LICENSE_FILE = BASE_DIR / ".rattara_license.json"
TIMEOUT_SECONDS = 20

TOOL_SUBTITLE = "license client"
INBOX = "@YOUR_USERNAME"          # support contact shown on the payment screen
# Taka prices are only for display; the server decides the real USDT price.
TAKA_PRICES = {"15D": "450 TAKA", "30D": "750 TAKA"}
# -------------------------------------------------------------------------

KEY_PATTERN = re.compile(r"^[A-F0-9]{48}$")
console = Console()


def clear():
    console.clear()


def is_termux():
    return "com.termux" in os.environ.get("PREFIX", "")


def platform_name():
    return "Android/Termux" if is_termux() else platform.system()


def cut_bytes(text, limit):
    """Trim to at most `limit` UTF-8 bytes without splitting a character."""
    return text.encode("utf-8")[:limit].decode("utf-8", "ignore")


def write_private_json(path, data):
    try:
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return True
    except OSError:
        return False


def device_id():
    """Persistent random installation ID; not a guaranteed hardware identifier."""
    try:
        if DEVICE_FILE.exists():
            saved = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
            value = saved.get("device_id")
            if isinstance(value, str) and 8 <= len(value) <= 191:
                return value
    except (OSError, json.JSONDecodeError):
        pass

    value = "RATTARA-" + secrets.token_hex(8).upper()
    if not write_private_json(DEVICE_FILE, {"device_id": value}):
        console.print("[yellow]Warning:[/] device ID could not be saved.")
    return value


def load_saved_key():
    try:
        saved = json.loads(LICENSE_FILE.read_text(encoding="utf-8"))
        key = saved.get("license_key")
        if isinstance(key, str) and KEY_PATTERN.match(key):
            return key
    except (OSError, json.JSONDecodeError):
        pass
    return None


def save_key(key):
    return write_private_json(LICENSE_FILE, {"license_key": key})


def forget_key():
    try:
        LICENSE_FILE.unlink()
    except OSError:
        pass


# ---------------------------------------------------------------- server calls
def post_json(url, payload):
    """Returns (data, http_status, error_text)."""
    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Accept": "application/json", "User-Agent": "RatTara-License-Client/1.1"},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.exceptions.SSLError:
        return {}, None, "TLS certificate verification failed"
    except requests.exceptions.Timeout:
        return {}, None, "server did not respond in time"
    except requests.exceptions.ConnectionError:
        return {}, None, "could not connect, check your internet"
    except requests.exceptions.RequestException as exc:
        return {}, None, f"request error: {type(exc).__name__}"

    try:
        data = response.json()
    except ValueError:
        data = {"message": "The server returned a non-JSON response."}
    if not isinstance(data, dict):
        data = {}
    return data, response.status_code, None


def check_license(key):
    """Returns (success, data, http_status, error_text)."""
    payload = {
        "license_key": key,
        "device_id": device_id(),
        "device_name": cut_bytes(platform.node() or "Termux device", 120),
        "platform": cut_bytes(platform_name(), 50),
        "app_version": APP_VERSION,
    }
    data, status, error = post_json(API_URL, payload)
    if error:
        return False, {}, None, error
    return (status == 200 and data.get("success") is True), data, status, None


def pay_call(action, **extra):
    payload = {"action": action, "device_id": device_id()}
    payload.update(extra)
    return post_json(PAY_URL, payload)


def result_table(success, data, status):
    lic = data.get("license") if isinstance(data.get("license"), dict) else {}
    dev = data.get("device") if isinstance(data.get("device"), dict) else {}
    rows = [
        ("HTTP status", status),
        ("Message", data.get("message")),
        ("Device status", data.get("device_status")),
        ("Plan", lic.get("plan")),
        ("Expires at", lic.get("expires_at")),
        ("Active devices", dev.get("active_devices", data.get("active_devices"))),
        ("Max devices", lic.get("max_devices", data.get("max_devices"))),
    ]
    table = Table(box=box.ASCII, border_style="green" if success else "red",
                  show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="white")
    for name, value in rows:
        if value is not None and value != "":
            table.add_row(name, str(value))
    return table


# ---------------------------------------------------------------- UI pieces
def logo():
    art = Text()
    art.append("██████╗  █████╗ ████████╗████████╗ █████╗ ██████╗  █████╗\n", style="bold red")
    art.append("██╔══██╗██╔══██╗╚══██╔══╝╚══██╔══╝██╔══██╗██╔══██╗██╔══██╗\n", style="bold orange1")
    art.append("██████╔╝███████║   ██║      ██║   ███████║██████╔╝███████║\n", style="bold yellow")
    art.append("██╔══██╗██╔══██║   ██║      ██║   ██╔══██║██╔══██╗██╔══██║\n", style="bold green")
    art.append("██║  ██║██║  ██║   ██║      ██║   ██║  ██║██║  ██║██║  ██║", style="bold bright_green")
    return art


def header():
    clear()
    console.print(logo())
    console.print()
    sub = Text()
    sub.append("C R E A T E", style="bold green")
    sub.append("   |   ", style="dim")
    sub.append(TOOL_SUBTITLE, style="green")
    console.print(sub)
    console.print("[dim red]" + "-" * min(console.width, 60) + "[/]")
    console.print()


def dashed_panel(renderable, border="red"):
    return Panel(renderable, box=box.ASCII, border_style=border, padding=(0, 1))


def try_copy(text):
    """Copy to clipboard when possible (Termux:API or desktop). Silent if not."""
    import shutil
    import subprocess
    for cmd in (["termux-clipboard-set"], ["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=text.encode(), timeout=3, check=True)
                return True
            except (OSError, subprocess.SubprocessError):
                pass
    return False


# ---------------------------------------------------------------- buying flow
def plans_screen(plans, status_line=None, pay_id=""):
    header()
    console.print(dashed_panel(
        Align.center(Text("SUBSCRIPTION REQUIRED TO USE THIS TOOL", style="bold white"))))
    console.print(dashed_panel(
        Align.center(Text("PRICE LIST", style="bold white")), border="green"))

    prices = Text()
    for i, p in enumerate(plans, 1):
        taka = TAKA_PRICES.get(p["code"], "")
        prices.append(f"[{i}] ", style="bold bright_green")
        prices.append(f'{p["label"]:<9}', style="orange1")
        prices.append(f"{taka:<11}", style="bright_green")
        prices.append(f'{p["price"]} {p["currency"]}', style="white")
        if i < len(plans):
            prices.append("\n")
    console.print(dashed_panel(prices))

    pay = Text()
    pay.append("BINANCE : ", style="bright_green")
    pay.append(f"{pay_id}  ", style="yellow")
    pay.append("(BINANCE PAY, USDT)", style="yellow")
    console.print(dashed_panel(pay))

    inbox = Text()
    inbox.append("INBOX : ", style="bright_green")
    inbox.append(INBOX, style="bold bright_green")
    console.print(dashed_panel(inbox))

    dev = Text()
    dev.append("YOUR KEY: ", style="bright_green")
    dev.append(device_id(), style="bold bright_green")
    console.print(dashed_panel(dev))

    console.print()
    console.print("[dim]type a plan number, pay with Binance, then send the transaction ID.[/]")
    console.print("[dim]it unlocks as soon as the payment is confirmed.[/]")
    console.print("[dim]k = I already have a license key    q = quit[/]\n")
    if status_line:
        console.print(f"[red]{status_line}[/]\n")


def payment_screen(order):
    header()
    console.print(dashed_panel(Align.center(Text("PAY WITH BINANCE PAY", style="bold white")), border="green"))

    t = Table(box=box.ASCII, border_style="red", show_header=False, expand=True)
    t.add_column("F", style="dim")
    t.add_column("V", style="bold white")
    t.add_row("Plan", order["plan"])
    t.add_row("Binance Pay ID", Text(str(order["pay_id"]), style="yellow"))
    t.add_row("Send EXACTLY", Text(f'{order["amount"]} {order["currency"]}', style="bold bright_green"))
    t.add_row("Valid for", f'{order["expires_in"] // 60} minutes')
    console.print(t)

    copied = try_copy(str(order["pay_id"]))
    if copied:
        console.print("[dim]Pay ID copied to clipboard.[/]")
    console.print("[yellow]Send the exact amount shown, including the decimals.[/]")
    console.print("[dim]After paying, open the payment in Binance and copy the Transaction ID / Order ID.[/]\n")


def pay_flow():
    """
    Whole purchase flow. Returns True once a license was issued and accepted,
    False if the user quits.
    """
    status_line = None
    while True:
        with console.status("[bold cyan]Loading plans...[/]", spinner="dots"):
            data, http, error = pay_call("plans")
        if error or not data.get("success"):
            status_line = "connection problem: " + (error or data.get("message", "plans unavailable"))
            plans_screen([], status_line)
            again = Prompt.ask("[red]r = retry, k = enter key, q = quit[/]", choices=["r", "k", "q"], default="r")
            if again == "q":
                return False
            if again == "k" and key_entry():
                return True
            continue

        plans = data["plans"]
        plans_screen(plans, status_line, data.get("pay_id", ""))
        status_line = None
        choice = Prompt.ask("[red]Plan number[/]", default="", show_default=False).strip().lower()

        if choice == "q":
            return False
        if choice == "k":
            if key_entry():
                return True
            continue
        if not choice.isdigit() or not (1 <= int(choice) <= len(plans)):
            status_line = "choose one of the plan numbers"
            continue

        plan = plans[int(choice) - 1]
        with console.status("[bold cyan]Creating your order...[/]", spinner="dots"):
            order, http, error = pay_call("order", plan=plan["code"])
        if error or not order.get("success"):
            status_line = (("connection problem: " + error) if error else order.get("message", "could not create order"))
            continue

        # Payment + transaction ID loop
        note = None
        while True:
            payment_screen(order)
            if note:
                console.print(f"[red]{note}[/]\n")
                note = None
            txn = Prompt.ask("[red]Transaction ID (b = back, q = quit)[/]",
                             default="", show_default=False).strip()
            if txn.lower() == "q":
                return False
            if txn.lower() == "b":
                break
            if not txn:
                note = "no transaction ID entered"
                continue

            with console.status("[bold cyan]Checking your payment with Binance...[/]", spinner="dots"):
                res, http, error = pay_call("claim", order_ref=order["order_ref"], txn_id=txn)
            if error:
                note = "connection problem: " + error
                continue
            if res.get("success") and KEY_PATTERN.match(str(res.get("license_key", ""))):
                key = res["license_key"]
                ok, d, s, e = check_license(key)
                if not save_key(key):
                    console.print("[yellow]Warning:[/] key could not be saved. Your key is:")
                    console.print(f"[bold]{key}[/]")
                    console.input("[dim]Write it down, then press Enter...[/]")
                if ok:
                    console.print("\n[bold green]Payment confirmed. Subscription active![/]")
                    time.sleep(1.5)
                    return True
                note = d.get("message") or e or "key was issued but activation failed, restart the tool"
                continue

            code = res.get("code")
            note = res.get("message") or "payment could not be verified"
            if code in ("expired", "no_order", "already_paid"):
                console.print(f"[red]{note}[/]")
                console.input("[dim]Press Enter to choose a plan again...[/]")
                break


def key_entry():
    """Manual key entry (for keys the owner gave you). Returns True on success."""
    status_line = None
    while True:
        header()
        if status_line:
            console.print(f"[red]{status_line}[/]\n")
        raw = Prompt.ask("[red]License key (b = back)[/]", default="", show_default=False)
        entered = raw.strip().upper().replace(" ", "")
        if entered.lower() == "b":
            return False
        if not KEY_PATTERN.match(entered):
            status_line = "invalid key format (expected 48 characters, 0-9 and A-F)"
            continue
        with console.status("[bold cyan]Checking key...[/]", spinner="dots"):
            ok, data, status, error = check_license(entered)
        if ok:
            if not save_key(entered):
                console.print("[yellow]Warning:[/] key could not be saved for next time.")
            return True
        status_line = ("connection problem: " + error) if error else (data.get("message") or "key not accepted")


def gate():
    """Startup gate. True = tool may open, False = user quit."""
    saved = load_saved_key()
    if saved:
        with console.status("[bold cyan]Checking subscription...[/]", spinner="dots"):
            ok, data, status, error = check_license(saved)
        if ok:
            return True
        if error or status not in (403, 404):
            # Server hiccup (429/500/network): keep the key, do not force a re-purchase.
            reason = error or data.get("message") or f"server error {status}"
            console.print(f"\n[yellow]Could not verify subscription: {reason}[/]")
            console.print("[dim]Your saved license was kept. Try again in a moment.[/]\n")
            return False
        console.print(f"\n[yellow]{data.get('message') or 'Subscription not active.'}[/]")
        forget_key()
        time.sleep(1.5)

    return pay_flow()


# ---------------------------------------------------------------- menu screens
def menu():
    table = Table(box=box.ASCII, border_style="green", expand=True)
    table.add_column("OPTION", style="bold bright_green", width=10, justify="center")
    table.add_column("ACTION", style="white")
    table.add_row("[1]", "License status")
    table.add_row("[2]", "View device information")
    table.add_row("[3]", "Server connection information")
    table.add_row("[4]", "Remove saved license")
    table.add_row("[0]", "Exit")
    console.print(dashed_panel(table, border="green"))
    console.print(f"[dim]Support: {INBOX}[/]")
    return Prompt.ask("[bold bright_green]RatTara[/] [white]>[/]",
                      choices=["1", "2", "3", "4", "0"])


def license_status():
    header()
    key = load_saved_key()
    if not key:
        console.print(dashed_panel(Text("No saved license.", style="yellow"), border="yellow"))
        console.input("\n[dim]Press Enter to return...[/]")
        return
    with console.status("[bold cyan]Contacting license server...[/]", spinner="dots"):
        ok, data, status, error = check_license(key)
    if error:
        console.print(dashed_panel(Text(error, style="yellow"), border="yellow"))
    else:
        label = Text("LICENSE VALID", style="bold green") if ok else Text("LICENSE NOT ACCEPTED", style="bold red")
        console.print(dashed_panel(label, border="green" if ok else "red"))
        console.print(result_table(ok, data, status))
    console.input("\n[dim]Press Enter to return...[/]")


def show_device():
    header()
    table = Table(box=box.ASCII, border_style="green", show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="bold white")
    table.add_row("Device ID", device_id())
    table.add_row("Platform", "Android / Termux" if is_termux() else platform.system())
    table.add_row("Device name", platform.node() or "Unknown")
    table.add_row("Client version", APP_VERSION)
    console.print(dashed_panel(table, border="green"))
    console.input("\n[dim]Press Enter to return...[/]")


def show_server():
    header()
    table = Table(box=box.ASCII, border_style="green", show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="white")
    table.add_row("License endpoint", API_URL)
    table.add_row("Payment endpoint", PAY_URL)
    table.add_row("Timeout", f"{TIMEOUT_SECONDS} seconds")
    table.add_row("TLS verification", "[green]Enabled[/]")
    console.print(dashed_panel(table, border="green"))
    console.print("[dim]This screen shows configured settings; it does not perform a connection test.[/]")
    console.input("\n[dim]Press Enter to return...[/]")


def main():
    if not gate():
        console.print("\n[bold yellow]Exited.[/]\n")
        return
    while True:
        header()
        choice = menu()
        if choice == "1":
            license_status()
        elif choice == "2":
            show_device()
        elif choice == "3":
            show_server()
        elif choice == "4":
            forget_key()
            console.print("\n[yellow]Saved license removed. Restart the tool to enter a new key.[/]\n")
            break
        elif choice == "0":
            console.print("\n[bold bright_green]Thank you for using RatTara.[/]\n")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Application stopped.[/]")
        sys.exit(0)
