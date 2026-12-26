#!/usr/bin/env python3
"""
Download the official Xray-core Android client (2dust/v2rayNG) from GitHub Releases
to a local directory (default Desktop). Avoids phone-store NekoBox/sing-box clones
that caused the `unknown field "public_key"` failure.

Auto-detects a working local HTTP proxy when direct GitHub API access times out:
  --proxy overrides -> tries direct -> tries known local proxy ports (10809, 7890, 7892).
"""
import argparse
import json
import os
import subprocess
import sys


def curl_json(url, proxy=None):
    cmd = ["curl.exe", "-sSL", "--fail", "--connect-timeout", "10", "-m", "30", "-H", "User-Agent: vps-reality-builder"]
    if proxy:
        cmd += ["--proxy", proxy]
    cmd.append(url)
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "replace") or f"curl rc={p.returncode}")
    return json.loads(p.stdout.decode("utf-8", "replace"))


def curl_download(url, dest, proxy=None):
    cmd = ["curl.exe", "-sSL", "--fail", "--retry", "3", "--connect-timeout", "15", "-m", "180", "-H", "User-Agent: vps-reality-builder"]
    if proxy:
        cmd += ["--proxy", proxy]
    cmd += ["-o", dest, url]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode("utf-8", "replace") or f"curl rc={p.returncode}")


def main():
    ap = argparse.ArgumentParser(description="Fetch official Xray-core v2rayNG APK from GitHub.")
    ap.add_argument("--proxy", default=None, help="Explicit HTTP proxy URL (e.g. http://127.0.0.1:10809)")
    ap.add_argument("--arch", default="arm64-v8a", choices=["arm64-v8a", "universal", "armeabi-v7a"], help="ABI package (default: arm64-v8a)")
    ap.add_argument("--out-dir", default=None, help="Output directory (default: Desktop)")
    args = ap.parse_args()

    out_dir = args.out_dir or os.path.join(os.path.expanduser("~"), "Desktop")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "官方v2rayNG.apk")

    proxies_to_try = []
    if args.proxy:
        proxies_to_try.append(args.proxy)
    proxies_to_try.append(None)  # direct first when no explicit proxy given
    if not args.proxy:
        proxies_to_try = [None, "http://127.0.0.1:10809", "http://127.0.0.1:7890", "http://127.0.0.1:7892", "http://127.0.0.1:10811"]

    rel = None
    used_proxy = None
    for px in proxies_to_try:
        try:
            rel = curl_json("https://api.github.com/repos/2dust/v2rayNG/releases/latest", proxy=px)
            used_proxy = px
            break
        except Exception:
            continue
    if rel is None:
        print("ERROR: Cannot reach GitHub API directly or via common local proxies. Start local proxy or pass --proxy.", file=sys.stderr)
        return 2

    suffix = f"{args.arch}.apk"
    candidates = [a for a in rel.get("assets", []) if a["name"].endswith(suffix) and "-fdroid" not in a["name"]]
    if not candidates:
        print(f"ERROR: No asset matching *{suffix} in release {rel.get('tag_name')}", file=sys.stderr)
        return 3
    asset = candidates[0]
    print(f"Downloading official v2rayNG {rel['tag_name']} -> {asset['name']} ({asset['size']/1048576:.1f} MB), via proxy={used_proxy}")

    last_err = None
    for px in ([used_proxy] if used_proxy else [None, "http://127.0.0.1:10809", "http://127.0.0.1:7892"]):
        try:
            curl_download(asset["browser_download_url"], dest, proxy=px)
            last_err = None
            break
        except Exception as e:
            last_err = e
    if last_err:
        print(f"ERROR downloading APK: {last_err}", file=sys.stderr)
        return 4

    with open(dest, "rb") as f:
        magic = f.read(2)
    if magic != b"PK" or os.path.getsize(dest) < 5 * 1024 * 1024:
        print("ERROR: Downloaded file is not a valid APK zip (bad magic or size).", file=sys.stderr)
        return 5
    print(f"OK: {dest} ({os.path.getsize(dest)} bytes, valid APK).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
