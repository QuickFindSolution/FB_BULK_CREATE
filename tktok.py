import subprocess

def tool_tiktok_app():
    packages = [
        "com.zhiliaoapp.musically",      # TikTok Global
        "com.ss.android.ugc.trill",      # TikTok Asia
        "com.zhiliaoapp.musically.go",   # TikTok Lite
    ]
    print("\n[*] Launching TikTok app...")

    for pkg in packages:
        # Launch the app's main launcher activity directly without a URL
        res = subprocess.run(
            ["am", "start", "--user", "0", "-a", "android.intent.action.MAIN",
             "-c", "android.intent.category.LAUNCHER", "-p", pkg],
            capture_output=True,
            text=True,
        )
        # am start prints "Error:" to stderr/stdout if the package is not found
        output = (res.stdout + res.stderr).lower()
        if res.returncode == 0 and "error" not in output:
            print(f"[+] Opened TikTok app ({pkg})")
            return

    print("[-] TikTok app not found or blocked by Android permissions.")
    print("[*] Check: Android Settings -> Apps -> Termux -> Display over other apps -> Allow")
