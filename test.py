#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
RatTara License Test Client
A standalone client for testing the RatTara licensing API.
It does not contain or launch any other application functionality.

Install dependency in Termux:
    pip install requests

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

API_URL = "https://rattarasms.com/admin/api.php"
APP_VERSION = "1.0.0"
DEVICE_FILE = Path(__file__).resolve().with_name(".rattara_device.json")
TIMEOUT_SECONDS = 20


def get_device_id():
    """Create and persist a random installation ID (not a guaranteed hardware ID)."""
    try:
        if DEVICE_FILE.exists():
            data = json.loads(DEVICE_FILE.read_text(encoding="utf-8"))
            device_id = data.get("device_id")
            if isinstance(device_id, str) and 8 <= len(device_id) <= 191:
                return device_id
    except (OSError, json.JSONDecodeError):
        pass

    device_id = "RATTARA-" + secrets.token_hex(16).upper()
    try:
        DEVICE_FILE.write_text(
            json.dumps({"device_id": device_id}, indent=2),
            encoding="utf-8",
        )
        try:
            os.chmod(DEVICE_FILE, 0o600)
        except OSError:
            pass
    except OSError:
        print("Warning: could not save the device ID; it may change next time.")

    return device_id


def print_response(response):
    print("\n--- Server response ---")
    print("HTTP status:", response.status_code)

    try:
        data = response.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return data
    except ValueError:
        print(response.text[:3000])
        return None


def activate_or_validate():
    print("\n========== RatTara License Test ==========")
    print("API:", API_URL)
    print("This client only tests license activation/validation.")
    print("")

    license_key = input("Enter your license key: ").strip().upper()
    if not license_key:
        print("No license key entered.")
        return

    device_id = get_device_id()
    payload = {
        "license_key": license_key,
        "device_id": device_id,
        "device_name": platform.node()[:120] or "Termux device",
        "platform": "Android/Termux" if "com.termux" in os.environ.get("PREFIX", "") else platform.system(),
        "app_version": APP_VERSION,
    }

    print("\nDevice ID:", device_id)
    print("Connecting securely to RatTara...")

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
        data = print_response(response)

        if response.ok and isinstance(data, dict) and data.get("success") is True:
            print("\nRESULT: License accepted by the server.")
        else:
            print("\nRESULT: License was not accepted. Follow the server message above.")

    except requests.exceptions.SSLError:
        print("\nERROR: TLS certificate verification failed.")
        print("The client has not disabled certificate verification.")
    except requests.exceptions.Timeout:
        print("\nERROR: The server took too long to respond. Try again later.")
    except requests.exceptions.ConnectionError:
        print("\nERROR: Could not connect. Check your internet connection.")
    except requests.exceptions.RequestException as exc:
        print("\nERROR:", type(exc).__name__)


def main():
    while True:
        print("\n1. Activate / validate license")
        print("2. Show saved device ID")
        print("0. Exit")
        choice = input("Choose: ").strip()

        if choice == "1":
            activate_or_validate()
        elif choice == "2":
            print("\nDevice ID:", get_device_id())
        elif choice == "0":
            print("Goodbye.")
            return
        else:
            print("Please choose 1, 2, or 0.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
        sys.exit(0)
