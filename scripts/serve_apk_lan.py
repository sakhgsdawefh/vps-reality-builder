#!/usr/bin/env python3
"""
Serve a local APK over LAN for a bounded time so a phone on the same Wi-Fi can
download it directly without USB cable or WeChat `.apk.1` renaming.

Prints the download URL and optional QR PNG path (via segno if available).
NOTE: On Windows, Public-profile network firewall may block inbound ports from
other devices when Python runs non-elevated. If phone times out, fall back to USB
cable or QQ file transfer. Server self-terminates after --minutes (default 20).
"""
import argparse
import http.server
import os
import shutil
import socket
import socketserver
import sys
import threading


def local_lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    ap = argparse.ArgumentParser(description="Time-bounded LAN HTTP server for APK download.")
    ap.add_argument("--apk", required=True, help="Path to APK file")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--minutes", type=int, default=20)
    ap.add_argument("--qr-png", default=None, help="Optional path to also save a QR code PNG of the URL")
    ap.add_argument("--background", action="store_true", help="Spawn detached child and return immediately with URL")
    args = ap.parse_args()

    if args.background:
        import subprocess
        cmd = [sys.executable, os.path.abspath(__file__), "--apk", os.path.abspath(args.apk),
               "--port", str(args.port), "--minutes", str(args.minutes)]
        if args.qr_png:
            cmd += ["--qr-png", args.qr_png]
        log = open(os.path.join(os.path.dirname(os.path.abspath(args.apk)), "lan_serve.log"), "w", encoding="utf-8")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        p = subprocess.Popen(cmd, stdout=log, stderr=log, creationflags=flags)
        url = f"http://{local_lan_ip()}:{args.port}/v2rayng.apk"
        print(f"Background LAN server started (PID {p.pid}), auto-stops in {args.minutes} min.")
        print(f"URL: {url}")
        if args.qr_png:
            print(f"QR : {args.qr_png}")
        return 0

    ip = local_lan_ip()
    url = f"http://{ip}:{args.port}/v2rayng.apk"
    handler = None
    # Serve under exact filename /v2rayng.apk via MappedHandler
    class MappedHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] != "/v2rayng.apk":
                self.send_response(404)
                self.end_headers()
                return
            size = os.path.getsize(args.apk)
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.android.package-archive")
            self.send_header("Content-Disposition", 'attachment; filename="v2rayng.apk"')
            self.send_header("Content-Length", str(size))
            self.end_headers()
            with open(args.apk, "rb") as f:
                shutil.copyfileobj(f, self.wfile)
        def log_message(self, fmt, *args_):
            sys.stdout.write("[http] " + (fmt % args_) + "\n"); sys.stdout.flush()

    srv = ReusableTCPServer(("0.0.0.0", args.port), MappedHandler)
    threading.Timer(args.minutes * 60, srv.shutdown).start()
    if args.qr_png:
        try:
            import importlib.util
            if importlib.util.find_spec("segno") is None:
                import subprocess
                subprocess.run([sys.executable, "-m", "pip", "install", "--user", "segno",
                                "-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "--disable-pip-version-check"], capture_output=True)
            import segno
            segno.make(url, error="m").save(args.qr_png, scale=8, border=4, dark="#1a1a2e", light="#ffffff")
        except Exception as e:
            print(f"QR generation skipped: {e}")
    print(f"Serving {args.apk} at {url} for {args.minutes} minutes.")
    sys.stdout.flush()
    try:
        srv.serve_forever()
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
