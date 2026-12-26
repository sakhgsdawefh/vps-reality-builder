#!/usr/bin/env python3
"""
Deploy a production VLESS + Reality + XTLS-Vision node on a fresh Ubuntu 22.04/24.04
VPS via SSH (paramiko), configure UFW, BBR, systemd, and save client link + info.

Key production defaults (learned from real incidents):
- log.loglevel = 'warning', realitySettings.show = False, strict shortIds=[sid] (no empty sid)
- SNI candidate selection checks FRESH journal lines after restart for Xray's GFW
  target warning ("increase the likelihood of your server's IP being blocked by the GFW").
- UFW on Vultr Ubuntu 22.04 is ACTIVE by default with only 22/tcp allowed -> explicitly allow listen port and SSH port.
- Validate config with `xray run -test` before restarting service.
- Never prints private key or SSH password to stdout.

Usage examples:
  python deploy_reality.py --host 1.2.3.4 --password-file ./pw.txt --out-dir ./out
  python deploy_reality.py --host 1.2.3.4            # interactive password prompt if stdin is tty
"""
import argparse
import getpass
import importlib.util
import json
import os
import re
import secrets
import socket
import subprocess
import sys


def ensure_paramiko():
    if importlib.util.find_spec("paramiko") is None:
        print("Installing Python paramiko ...")
        cmd = [sys.executable, "-m", "pip", "install", "--user", "paramiko"]
        mirror = ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "--disable-pip-version-check"]
        rc = subprocess.run(cmd + mirror, capture_output=True, text=True).returncode
        if rc != 0:
            subprocess.run(cmd, check=True)
    import paramiko  # noqa: F401


def ssh_exec(cli, cmd, timeout=180, check=False):
    print(f"$ {cmd[:110]}{'...' if len(cmd) > 110 else ''}", flush=True)
    stdin, stdout, stderr = cli.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode("utf-8", "replace")
    err = stderr.read().decode("utf-8", "replace")
    rc = stdout.channel.recv_exit_status()
    if rc != 0 and check:
        raise RuntimeError(f"Remote command failed (rc={rc}): {cmd}\nSTDOUT:{out[-800:]}\nSTDERR:{err[-800:]}")
    return rc, out, err


def parse_x25519(text):
    """Handle Xray outputs 'PrivateKey:', 'PublicKey:' or 'Password (PublicKey):' / 'Password:'."""
    priv = pub = None
    for line in text.splitlines():
        toks = re.findall(r"[A-Za-z0-9_-]{40,46}=?", line)
        if not toks:
            continue
        if "Private" in line:
            priv = toks[0]
        elif ("Public" in line) or ("Password" in line):
            pub = toks[0]
    if not (priv and pub):
        toks = re.findall(r"[A-Za-z0-9_-]{40,46}=?", text)
        if len(toks) >= 2:
            priv, pub = toks[0], toks[1]
    if not priv or not pub:
        raise RuntimeError(f"Could not parse xray x25519 output: {text}")
    return priv, pub


def build_config(uuid, priv, pub, short_id, sni, port):
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "listen": "0.0.0.0",
                "port": port,
                "protocol": "vless",
                "settings": {
                    "clients": [{"id": uuid, "flow": "xtls-rprx-vision"}],
                    "decryption": "none",
                },
                "streamSettings": {
                    "network": "tcp",
                    "security": "reality",
                    "realitySettings": {
                        "show": False,
                        "dest": f"{sni}:443",
                        "xver": 0,
                        "serverNames": [sni],
                        "privateKey": priv,
                        "shortIds": [short_id],
                    },
                },
                "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"]},
            }
        ],
        "outbounds": [{"protocol": "freedom", "tag": "direct"}],
    }


def build_vless_link(host, port, uuid, pub, short_id, sni, name="Vultr-Reality"):
    # Canonical minimal parameter order to avoid quirky client parsers (no headerType).
    import urllib.parse
    qs = urllib.parse.urlencode({
        "type": "tcp",
        "security": "reality",
        "encryption": "none",
        "flow": "xtls-rprx-vision",
        "sni": sni,
        "fp": "chrome",
        "pbk": pub,
        "sid": short_id,
    })
    return f"vless://{uuid}@{host}:{port}?{qs}#{urllib.parse.quote(name, safe='')}"


def tcp_check(host, port, timeout=6):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser(description="Deploy VLESS Reality node on Ubuntu VPS.")
    ap.add_argument("--host", required=True)
    ap.add_argument("--user", default="root")
    ap.add_argument("--ssh-port", type=int, default=22)
    ap.add_argument("--password", default=None, help="Prefer --password-file to avoid shell history exposure")
    ap.add_argument("--password-file", default=None)
    ap.add_argument("--listen-port", type=int, default=443)
    ap.add_argument("--sni", default="dl.google.com", help="Preferred Reality target SNI (default: dl.google.com)")
    ap.add_argument("--name", default="Vultr-Reality", help="Node display name in vless://#fragment")
    ap.add_argument("--out-dir", default="./reality-output", help="Directory to write node-info.json and node-link.txt")
    args = ap.parse_args()

    pw = args.password
    if not pw and args.password_file:
        with open(args.password_file, "r", encoding="utf-8") as f:
            pw = f.read().strip()
    if not pw and sys.stdin.isatty():
        pw = getpass.getpass(f"SSH password for {args.user}@{args.host}: ")
    if not pw:
        print("ERROR: Provide --password-file, --password, or run interactively.", file=sys.stderr)
        return 2

    ensure_paramiko()
    import paramiko

    cli = paramiko.SSHClient()
    cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    cli.connect(hostname=args.host, port=args.ssh_port, username=args.user, password=pw,
                timeout=20, banner_timeout=20, auth_timeout=20, allow_agent=False, look_for_keys=False)
    print(f"Connected to {args.host}:{args.ssh_port} via SSH.")

    ssh_exec(cli, "head -3 /etc/os-release; uname -m; ufw status 2>/dev/null || true")
    ssh_exec(cli, "export DEBIAN_FRONTEND=noninteractive; apt-get update -y -q", timeout=240, check=True)
    ssh_exec(cli, "export DEBIAN_FRONTEND=noninteractive; apt-get install -y -q curl unzip ca-certificates socat openssl", timeout=240, check=True)
    ssh_exec(cli, 'bash -c "$(curl -fsSL https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install', timeout=240, check=True)
    _, ver, _ = ssh_exec(cli, "/usr/local/bin/xray version | head -2")
    print(ver.strip())

    _, uuid_out, _ = ssh_exec(cli, "/usr/local/bin/xray uuid", check=True)
    uuid = uuid_out.strip().split()[0]
    _, kp_out, _ = ssh_exec(cli, "/usr/local/bin/xray x25519", check=True)
    priv, pub = parse_x25519(kp_out)
    short_id = secrets.token_hex(4)

    # Candidate SNI list: user preference first, then known clean non-warned target dl.google.com.
    candidates = []
    for c in [args.sni, "dl.google.com", "www.samsung.com", "www.icloud.com"]:
        if c and c not in candidates:
            candidates.append(c)

    sftp = cli.open_sftp()
    chosen_sni = None
    for cand in candidates:
        rc, _, _ = ssh_exec(cli, f"timeout 8 openssl s_client -connect {cand}:443 -servername {cand} -tls1_3 </dev/null >/dev/null 2>&1")
        if rc != 0:
            print(f"  SNI candidate {cand}: TLS 1.3 handshake failed, skipping.")
            continue
        cfg = build_config(uuid, priv, pub, short_id, cand, args.listen_port)
        with sftp.open("/usr/local/etc/xray/config.json", "w") as f:
            f.write(json.dumps(cfg, indent=2))
        ssh_exec(cli, "/usr/local/bin/xray run -test -config /usr/local/etc/xray/config.json", check=True)
        # Capture baseline journal cursor timestamp before restart to inspect ONLY fresh lines
        _, ts_before, _ = ssh_exec(cli, "date '+%Y-%m-%d %H:%M:%S'")
        ssh_exec(cli, "systemctl restart xray; sleep 2")
        _, jout, _ = ssh_exec(cli, f"journalctl -u xray --since '{ts_before.strip()}' --no-pager")
        if "increase the likelihood of your server's IP being blocked by the GFW" in jout:
            print(f"  SNI candidate {cand}: Xray emitted official GFW-risk warning, skipping.")
            continue
        chosen_sni = cand
        print(f"  SNI selected: {cand} (no GFW target warning).")
        break
    sftp.close()

    if not chosen_sni:
        cli.close()
        raise RuntimeError("No clean SNI candidate passed checks.")

    # BBR congestion control
    ssh_exec(cli, "printf 'net.core.default_qdisc=fq\\nnet.ipv4.tcp_congestion_control=bbr\\n' > /etc/sysctl.d/99-bbr.conf && sysctl -p /etc/sysctl.d/99-bbr.conf")

    # UFW: Vultr Ubuntu 22.04 images often ship with UFW ACTIVE allowing ONLY 22/tcp!
    ufw_cmd = (
        'if ufw status | grep -q "Status: active"; then '
        f"ufw allow {args.ssh_port}/tcp; ufw allow {args.listen_port}/tcp; ufw reload; "
        f'else echo "UFW inactive"; fi'
    )
    _, ufw_out, _ = ssh_exec(cli, ufw_cmd)
    print(ufw_out.strip())

    _, st_out, _ = ssh_exec(cli, f"systemctl enable xray >/dev/null 2>&1; systemctl restart xray; sleep 3; systemctl is-active xray; ss -lntp | grep ':{args.listen_port} ' || true", check=False)
    print(st_out)
    if "active" not in st_out.splitlines()[0:2]:
        raise RuntimeError("Xray service is not active after restart.")
    cli.close()

    reachable = tcp_check(args.host, args.listen_port)
    print(f"Direct TCP {args.host}:{args.listen_port} from this machine: {'REACHABLE' if reachable else 'NOT REACHABLE (check Vultr Firewall or routing)'}")

    link = build_vless_link(args.host, args.listen_port, uuid, pub, short_id, chosen_sni, args.name)
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    info = {
        "host": args.host,
        "port": args.listen_port,
        "protocol": "vless",
        "flow": "xtls-rprx-vision",
        "security": "reality",
        "network": "tcp",
        "uuid": uuid,
        "sni": chosen_sni,
        "publicKey": pub,
        "shortId": short_id,
        "name": args.name,
        "link": link,
    }
    info_path = os.path.join(out_dir, "node-info.json")
    link_path = os.path.join(out_dir, "node-link.txt")
    with open(info_path, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    with open(link_path, "w", encoding="utf-8") as f:
        f.write(link + "\n")

    print("\nDEPLOYMENT OK")
    print(f"  Host:Port  : {args.host}:{args.listen_port} (direct reachable: {reachable})")
    print(f"  SNI        : {chosen_sni}")
    print(f"  UUID       : {uuid}")
    print(f"  PublicKey  : {pub}")
    print(f"  ShortId    : {short_id}")
    print(f"  node-info  : {info_path}")
    print(f"  vless link : {link_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
