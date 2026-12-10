#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RatTara Client - device subscription with Binance purchase.

Install:
    pip install requests rich

Run:
    python rattara_license_test.py
"""

import json
import os
import platform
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
APP_VERSION = "2.0.0"
BASE_DIR = Path.home() / ".rattara"
BASE_DIR.mkdir(parents=True, exist_ok=True)
DEVICE_FILE = BASE_DIR / ".rattara_device.json"
TIMEOUT_SECONDS = 20

TOOL_SUBTITLE = "subscription client"
INBOX = "@RatTaraXOTP"          # support contact shown on the payment screen
# Taka prices are only for display; the server decides the real USDT price.
TAKA_PRICES = {"15D": "450 TAKA", "30D": "750 TAKA"}
# -------------------------------------------------------------------------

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


def load_device():
    """Returns (device_id, device_secret). Both are created once and then reused."""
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
    if changed and not write_private_json(DEVICE_FILE, {"device_id": ident, "device_secret": secret}):
        console.print("[red]Cannot save the device file. Check phone storage and permissions.[/]")
        sys.exit(1)
    return ident, secret


def device_id():
    return load_device()[0]


# ---------------------------------------------------------------- server calls
def post_json(url, payload):
    """Returns (data, http_status, error_text)."""
    try:
        response = requests.post(
            url,
            json=payload,
            headers={"Accept": "application/json", "User-Agent": "RatTara-Client/2.0"},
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


def check_subscription():
    """Returns (data, error_text). data has: subscribed, status, seconds_left."""
    ident, secret = load_device()
    data, status, error = post_json(API_URL, {
        "device_id": ident,
        "device_secret": secret,
        "device_name": cut_bytes(platform.node() or "Termux device", 120),
        "platform": cut_bytes(platform_name(), 50),
        "app_version": APP_VERSION,
    })
    if error:
        return {}, error
    if status != 200 or data.get("success") is not True:
        return {}, data.get("message") or f"server error {status}"
    return data, None


def pay_call(action, **extra):
    ident, secret = load_device()
    payload = {"action": action, "device_id": ident, "device_secret": secret}
    payload.update(extra)
    return post_json(PAY_URL, payload)


def remaining_text(seconds):
    days, rest = divmod(max(0, int(seconds)), 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    return f"{days} days {hours} hours {minutes} minutes"


def status_table(data):
    active = data.get("subscribed") is True
    labels = {"active": "SUBSCRIBED", "expired": "EXPIRED", "blocked": "BLOCKED", "new": "NOT SUBSCRIBED"}
    table = Table(box=box.ASCII, border_style="green" if active else "red",
                  show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="bold white")
    table.add_row("DEVICE ID", device_id())
    table.add_row("STATUS", Text(labels.get(data.get("status"), "NOT SUBSCRIBED"),
                                 style="bold green" if active else "bold red"))
    if active:
        left = int(data.get("seconds_left", 0))
        table.add_row("REMAINING", remaining_text(left))
        table.add_row("EXPIRES", time.strftime("%d %b %Y, %I:%M %p", time.localtime(time.time() + left)))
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
def plans_screen(plans, status_line=None, pay_id="", renewing=False):
    header()
    console.print(dashed_panel(
        Align.center(Text("ADD MORE DAYS" if renewing else "SUBSCRIPTION REQUIRED TO USE THIS TOOL",
                          style="bold white"))))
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
    dev.append("DEVICE ID : ", style="bright_green")
    dev.append(device_id(), style="bold bright_green")
    console.print(dashed_panel(dev))

    console.print()
    console.print("[dim]type a plan number, pay with Binance, then send the transaction ID.[/]")
    console.print("[dim]it unlocks as soon as the payment is confirmed.[/]")
    back = "q = back" if renewing else "q = quit"
    console.print(f"[dim]r = I already paid the owner, check again    {back}[/]\n")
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


def pay_flow(renewing=False):
    """Whole purchase flow. Returns True once days were added, False if the user leaves."""
    status_line = None
    while True:
        with console.status("[bold cyan]Loading plans...[/]", spinner="dots"):
            data, http, error = pay_call("plans")
        if error or not data.get("success"):
            plans_screen([], "connection problem: " + (error or data.get("message", "plans unavailable")),
                         renewing=renewing)
            again = Prompt.ask("[red]r = retry, q = quit[/]", choices=["r", "q"], default="r")
            if again == "q":
                return False
            continue

        plans = data["plans"]
        plans_screen(plans, status_line, data.get("pay_id", ""), renewing)
        status_line = None
        choice = Prompt.ask("[red]Plan number[/]", default="", show_default=False).strip().lower()

        if choice == "q":
            return False
        if choice == "r":
            current, error = check_subscription()
            if current.get("subscribed"):
                return True
            status_line = error or "no active subscription yet"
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
            # "already_paid" means an earlier try worked but the reply was lost.
            if res.get("success") or res.get("code") == "already_paid":
                console.print("\n[bold green]Payment confirmed. Subscription active![/]")
                time.sleep(1.5)
                return True

            note = res.get("message") or "payment could not be verified"
            if res.get("code") in ("expired", "no_order"):
                console.print(f"[red]{note}[/]")
                console.input("[dim]Press Enter to choose a plan again...[/]")
                break


def gate():
    """Startup gate. True = tool may open."""
    with console.status("[bold cyan]Checking subscription...[/]", spinner="dots"):
        data, error = check_subscription()
    if error:
        console.print(f"\n[yellow]Could not verify subscription: {error}[/]")
        console.print(f"[dim]Device ID: {device_id()}    Support: {INBOX}[/]")
        return False
    if data.get("subscribed"):
        return True
    if data.get("status") == "blocked":
        console.print(f"\n[red]This device is blocked. Contact {INBOX}[/]")
        console.print(f"[dim]Device ID: {device_id()}[/]")
        return False
    return pay_flow()


# ---------------------------------------------------------------- menu screens
def menu(data):
    console.print(status_table(data))
    table = Table(box=box.ASCII, border_style="green", expand=True)
    table.add_column("OPTION", style="bold bright_green", width=10, justify="center")
    table.add_column("ACTION", style="white")
    table.add_row("[1]", "Refresh status")
    table.add_row("[2]", "Add more days")
    table.add_row("[0]", "Exit")
    console.print(dashed_panel(table, border="green"))
    console.print(f"[dim]Support: {INBOX}[/]")
    return Prompt.ask("[bold bright_green]RatTara[/] [white]>[/]", choices=["1", "2", "0"])


def main():
    if not gate():
        console.print("\n[bold yellow]Exited.[/]\n")
        return
    while True:
        # Checked again every time, so an ended or blocked subscription closes the tool.
        data, error = check_subscription()
        if error:
            console.print(f"\n[yellow]Could not verify subscription: {error}[/]\n")
            return
        if not data.get("subscribed"):
            if data.get("status") == "blocked" or not pay_flow():
                console.print("\n[bold yellow]Subscription not active.[/]\n")
                return
            continue
        header()
        choice = menu(data)
        if choice == "2":
            pay_flow(renewing=True)
        elif choice == "0":
            console.print("\n[bold bright_green]Thank you for using RatTara.[/]\n")
            return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Application stopped.[/]")
        sys.exit(0)
