#!/usr/bin/env python3
"""
Pre-configuration gate: check whether a candidate VPS IP is directly reachable
from the user's local network (China ISP), and distinguish GFW IP blackhole from
an unbooted server or provider firewall.

Stdlib-only (Python 3.8+). Safe: read-only network probes only.
"""
import argparse
import json
import socket
import sys
import time
import urllib.parse
import urllib.request


def tcp_probe(host, port, timeout=5.0):
    """Return ('connected'|'timeout'|'refused'|'error', latency_ms_or_none, detail)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    t0 = time.monotonic()
    try:
        s.connect((host, port))
        dt = round((time.monotonic() - t0) * 1000)
        return "connected", dt, "TCP handshake completed"
    except socket.timeout:
        return "timeout", round((time.monotonic() - t0) * 1000), "timed out (packets dropped / blackholed)"
    except ConnectionRefusedError as e:
        return "refused", round((time.monotonic() - t0) * 1000), f"connection refused (host reachable, port closed): {e}"
    except OSError as e:
        return "error", round((time.monotonic() - t0) * 1000), str(e)
    finally:
        s.close()


def http_json(url, proxy=None, timeout=15, accept_json=True):
    handlers = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    opener = urllib.request.build_opener(*handlers)
    headers = {"User-Agent": "vps-reality-builder-ip-check/1.0"}
    if accept_json:
        headers["Accept"] = "application/json"
    req = urllib.request.Request(url, headers=headers)
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def external_tcp_check(host, port, proxy=None):
    """Query check-host.net public API from overseas nodes. Best-effort."""
    q = urllib.parse.urlencode({"host": f"{host}:{port}", "max_nodes": 4})
    data = http_json(f"https://check-host.net/check-tcp?{q}", proxy=proxy, timeout=15)
    req_id = data.get("request_id")
    if not req_id:
        return {"status": "unavailable", "detail": f"unexpected response: {data}"}
    nodes = list((data.get("nodes") or {}).keys())
    for _ in range(3):
        time.sleep(6)
        try:
            res = http_json(f"https://check-host.net/check-result/{req_id}", proxy=proxy, timeout=15)
        except Exception as e:  # network flake to check-host result endpoint
            res = {"_error": str(e)}
        ok_nodes = {}
        pending = False
        for node in nodes:
            item = res.get(node) if isinstance(res, dict) else None
            if item is None:
                pending = True
            elif isinstance(item, list) and item and "time" in item[0]:
                ok_nodes[node] = item[0].get("time")
        if ok_nodes or not pending:
            return {"status": "done", "ok_from": ok_nodes, "checked_nodes": nodes, "report_url": data.get("permanent_link")}
    return {"status": "timeout", "request_id": req_id}


def main():
    ap = argparse.ArgumentParser(description="Check candidate VPS IP direct reachability vs external reachability.")
    ap.add_argument("--host", required=True, help="Candidate VPS public IPv4")
    ap.add_argument("--ports", default="22,443,80", help="Comma-separated ports to test directly (default: 22,443,80)")
    ap.add_argument("--timeout", type=float, default=5.0, help="Per-port socket timeout seconds (default: 5)")
    ap.add_argument("--proxy", default=None, help="Optional local HTTP proxy URL for external check-host API (e.g. http://127.0.0.1:10809)")
    ap.add_argument("--skip-external", action="store_true", help="Skip check-host.net external check")
    args = ap.parse_args()

    ports = [int(p) for p in args.ports.split(",") if p.strip()]
    report = {"host": args.host, "controls": {}, "direct_ports": {}}

    print(f"[1/3] Control reachability (domestic AliDNS 223.5.5.5:443 and resolved api.github.com:443)...")
    st, ms, dt = tcp_probe("223.5.5.5", 443, args.timeout)
    report["controls"]["223.5.5.5:443"] = st
    print(f"  223.5.5.5:443 -> {st} ({dt})")
    try:
        gh_ip = socket.gethostbyname("api.github.com")
        st2, ms2, dt2 = tcp_probe(gh_ip, 443, args.timeout)
        report["controls"][f"{gh_ip}:443"] = st2
        print(f"  api.github.com ({gh_ip}):443 -> {st2} ({dt2})")
    except OSError as e:
        print(f"  api.github.com DNS/connect check error: {e}")
    gh_ok = any(v == "connected" for k, v in report["controls"].items() if k != "223.5.5.5:443")

    print(f"[2/3] Direct TCP probes to VPS {args.host} on ports {ports}...")
    for p in ports:
        st, ms, dt = tcp_probe(args.host, p, args.timeout)
        report["direct_ports"][str(p)] = {"status": st, "ms": ms, "detail": dt}
        print(f"  {args.host}:{p} -> {st} ({dt})")

    any_connected = any(v["status"] == "connected" for v in report["direct_ports"].values())
    all_timeout = all(v["status"] == "timeout" for v in report["direct_ports"].values())

    if any_connected:
        report["verdict"] = "reachable_direct"
        report["advice"] = "IP is directly reachable from the user's ISP. Proceed to server-side deployment."
        print("\nVERDICT: REACHABLE DIRECT -> proceed to install.")
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    ext = None
    if not args.skip_external:
        print("[3/3] Direct failed; querying check-host.net external nodes (overseas perspective)...")
        try:
            ext = external_tcp_check(args.host, ports[0], proxy=args.proxy)
            report["external_check"] = ext
            print(f"  External check on port {ports[0]}: {json.dumps(ext, ensure_ascii=False)}")
        except Exception as e:
            ext = {"status": "error", "error": str(e)}
            report["external_check"] = ext
            print(f"  External check unavailable: {e}")

    overseas_ok = bool(ext and ext.get("ok_from"))
    if all_timeout and overseas_ok and (report["controls"].get("223.5.5.5:443") == "connected" or gh_ok):
        report["verdict"] = "ip_blocked_in_china"
        report["advice"] = (
            "Overseas nodes connect instantly while direct TCP times out on all ports and control IPs work. "
            "This IP is blackholed by GFW/ISP for China Unicom/Telecom. Do NOT configure protocols yet. "
            "Destroy the EMPTY brand-new VPS (or replace IP via provider panel) and redeploy in a cleaner region/pool "
            "(e.g. Seattle or Silicon Valley instead of LA 45.32.x.x), then re-run this gate."
        )
        print("\nVERDICT: IP BLOCKED IN CHINA (GFW blackhole likely) -> replace VPS IP and re-test before installing.")
        rc = 2
    else:
        report["verdict"] = "not_ready_or_firewall"
        report["advice"] = (
            "Neither direct nor external TCP succeeded (or external check inconclusive). VPS may still be booting, "
            "or Vultr Firewall / OS firewall is dropping packets. Wait 1-2 min after Running state, verify port 22 open."
        )
        print("\nVERDICT: NOT READY / PROVIDER FIREWALL / INCONCLUSIVE -> check boot status & firewall first.")
        rc = 3

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return rc


if __name__ == "__main__":
    sys.exit(main())
