#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RatTara License Client — styled Termux interface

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

API_URL = "https://rattarasms.com/admin/api.php"
APP_VERSION = "1.0.0"
DEVICE_FILE = Path(__file__).resolve().with_name(".rattara_device.json")
TIMEOUT_SECONDS = 20

console = Console()


def clear():
    console.clear()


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

    value = "RATTARA-" + secrets.token_hex(16).upper()
    try:
        DEVICE_FILE.write_text(
            json.dumps({"device_id": value}, indent=2),
            encoding="utf-8",
        )
        try:
            os.chmod(DEVICE_FILE, 0o600)
        except OSError:
            pass
    except OSError:
        console.print("[yellow]Warning:[/] device ID could not be saved.")
    return value


def header():
    clear()
    logo = Text()
    logo.append("██████╗  █████╗ ████████╗████████╗ █████╗ ██████╗  █████╗\n", style="bold bright_magenta")
    logo.append("██╔══██╗██╔══██╗╚══██╔══╝╚══██╔══╝██╔══██╗██╔══██╗██╔══██╗\n", style="bold magenta")
    logo.append("██████╔╝███████║   ██║      ██║   ███████║██████╔╝███████║\n", style="bold bright_blue")
    logo.append("██╔══██╗██╔══██║   ██║      ██║   ██╔══██║██╔══██╗██╔══██║\n", style="bold blue")
    logo.append("██║  ██║██║  ██║   ██║      ██║   ██║  ██║██║  ██║██║  ██║", style="bold cyan")

    console.print(Panel(
        Align.center(logo),
        border_style="bright_magenta",
        box=box.DOUBLE,
        padding=(1, 1),
    ))
    console.print(Align.center(
        Text("LICENSE MANAGEMENT CLIENT", style="bold bright_cyan")
    ))
    console.print(Align.center(
        Text("Secure connection  •  Termux edition  •  v" + APP_VERSION, style="dim")
    ))
    console.print()


def menu():
    table = Table(box=box.ROUNDED, border_style="bright_magenta", expand=True)
    table.add_column("OPTION", style="bold bright_cyan", width=10, justify="center")
    table.add_column("ACTION", style="white")
    table.add_row("[1]", "Activate / validate license")
    table.add_row("[2]", "View device information")
    table.add_row("[3]", "Server connection information")
    table.add_row("[0]", "Exit")
    console.print(Panel(table, title="[bold white]MAIN MENU[/]", border_style="blue"))
    return Prompt.ask("[bold bright_magenta]RatTara[/] [white]›[/]", choices=["1", "2", "3", "0"])


def show_device():
    header()
    table = Table(box=box.ROUNDED, border_style="cyan", show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="bold white")
    table.add_row("Device ID", device_id())
    table.add_row("Platform", "Android / Termux" if "com.termux" in os.environ.get("PREFIX", "") else platform.system())
    table.add_row("Device name", platform.node() or "Unknown")
    table.add_row("Client version", APP_VERSION)
    console.print(Panel(table, title="[bold cyan]DEVICE INFORMATION[/]", border_style="cyan"))
    console.input("\n[dim]Press Enter to return...[/]")


def show_server():
    header()
    table = Table(box=box.ROUNDED, border_style="blue", show_header=False, expand=True)
    table.add_column("FIELD", style="dim")
    table.add_column("VALUE", style="white")
    table.add_row("API endpoint", API_URL)
    table.add_row("Protocol", "HTTPS")
    table.add_row("Timeout", f"{TIMEOUT_SECONDS} seconds")
    table.add_row("TLS verification", "[green]Enabled[/]")
    console.print(Panel(table, title="[bold bright_blue]SERVER SETTINGS[/]", border_style="blue"))
    console.print("[dim]This screen shows configured settings; it does not perform a connection test.[/]")
    console.input("\n[dim]Press Enter to return...[/]")


def activation():
    header()
    console.print(Panel(
        "[bold white]Enter the license key supplied by the administrator.[/]\n"
        "[dim]The key is sent to RatTara over HTTPS for server-side validation.[/]",
        title="[bold bright_cyan]LICENSE ACTIVATION[/]",
        border_style="bright_cyan",
    ))
    key = Prompt.ask("[bold yellow]License key[/]").strip().upper()
    if not key:
        console.print("[red]No license key entered.[/]")
        console.input("\n[dim]Press Enter to return...[/]")
        return

    current_device = device_id()
    payload = {
        "license_key": key,
        "device_id": current_device,
        "device_name": (platform.node() or "Termux device")[:120],
        "platform": "Android/Termux" if "com.termux" in os.environ.get("PREFIX", "") else platform.system(),
        "app_version": APP_VERSION,
    }

    console.print()
    with console.status("[bold cyan]Connecting to RatTara license server...[/]", spinner="dots"):
        try:
            response = requests.post(
                API_URL,
                json=payload,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "RatTara-License-Test/1.0",
                },
                timeout=TIMEOUT_SECONDS,
            )
            try:
                data = response.json()
            except ValueError:
                data = {"message": "The server returned a non-JSON response."}

        except requests.exceptions.SSLError:
            console.print(Panel(
                "[bold red]TLS certificate verification failed.[/]\n"
                "The client did not disable certificate verification.",
                title="[red]SECURE CONNECTION ERROR[/]",
                border_style="red",
            ))
            console.input("\n[dim]Press Enter to return...[/]")
            return
        except requests.exceptions.Timeout:
            console.print(Panel(
                "[yellow]The server did not respond in time. Please try again later.[/]",
                title="[yellow]REQUEST TIMEOUT[/]",
                border_style="yellow",
            ))
            console.input("\n[dim]Press Enter to return...[/]")
            return
        except requests.exceptions.ConnectionError:
            console.print(Panel(
                "[yellow]Could not connect to the server. Check your internet connection.[/]",
                title="[yellow]CONNECTION FAILED[/]",
                border_style="yellow",
            ))
            console.input("\n[dim]Press Enter to return...[/]")
            return
        except requests.exceptions.RequestException as exc:
            console.print(f"[red]Request error: {type(exc).__name__}[/]")
            console.input("\n[dim]Press Enter to return...[/]")
            return

    success = response.ok and isinstance(data, dict) and data.get("success") is True

    result_table = Table(box=box.ROUNDED, border_style="green" if success else "red", show_header=False, expand=True)
    result_table.add_column("FIELD", style="dim")
    result_table.add_column("SERVER RESPONSE", style="white")

    result_table.add_row("HTTP status", str(response.status_code))
    if isinstance(data, dict):
        for field in ("message", "status", "license_status", "expires_at", "active_devices", "max_devices"):
            if field in data and data[field] is not None:
                result_table.add_row(field.replace("_", " ").title(), str(data[field]))

    if success:
        console.print(Panel(
            "[bold green]✓ LICENSE ACCEPTED[/]\n[white]The RatTara server accepted this activation/validation request.[/]",
            title="[bold green]SUCCESS[/]",
            border_style="green",
        ))
    else:
        console.print(Panel(
            "[bold red]✕ LICENSE NOT ACCEPTED[/]\n[white]Review the server response below.[/]",
            title="[bold red]VALIDATION FAILED[/]",
            border_style="red",
        ))

    console.print(result_table)
    console.input("\n[dim]Press Enter to return to menu...[/]")


def main():
    while True:
        header()
        choice = menu()
        if choice == "1":
            activation()
        elif choice == "2":
            show_device()
        elif choice == "3":
            show_server()
        elif choice == "0":
            console.print("\n[bold bright_magenta]Thank you for using RatTara.[/]\n")
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[bold yellow]Application stopped.[/]")
        sys.exit(0)
