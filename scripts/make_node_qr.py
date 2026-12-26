#!/usr/bin/env python3
"""
Generate a QR code PNG for a vless:// node link plus a per-field copy-paste text file
(helpful for manual entry on phones to avoid typing 43-char keys by hand).
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import urllib.parse


def ensure_segno():
    if importlib.util.find_spec("segno") is None:
        mirror = ["-i", "https://pypi.tuna.tsinghua.edu.cn/simple", "--disable-pip-version-check"]
        rc = subprocess.run([sys.executable, "-m", "pip", "install", "--user", "segno"] + mirror, capture_output=True, text=True).returncode
        if rc != 0:
            subprocess.run([sys.executable, "-m", "pip", "install", "--user", "segno"], check=True)
    import segno
    return segno


def parse_link(link):
    u = urllib.parse.urlsplit(link.strip())
    qs = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    name = urllib.parse.unquote(u.fragment) if u.fragment else "VPS-Reality"
    return {
        "name": name,
        "server": u.hostname or "",
        "port": str(u.port or 443),
        "uuid": u.username or "",
        "sni": qs.get("sni", ""),
        "publicKey": qs.get("pbk", ""),
        "shortId": qs.get("sid", ""),
        "flow": qs.get("flow", "xtls-rprx-vision"),
        "fp": qs.get("fp", "chrome"),
        "type": qs.get("type", "tcp"),
        "security": qs.get("security", "reality"),
    }


def main():
    ap = argparse.ArgumentParser(description="Generate node QR PNG and manual-copy fields TXT.")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--link", help="vless:// URL string")
    g.add_argument("--link-file", help="Path to text file containing vless:// URL")
    ap.add_argument("--out-dir", default=None, help="Output directory (default: current user's Desktop)")
    ap.add_argument("--basename", default="VPS-Reality节点二维码", help="Base filename without extension")
    args = ap.parse_args()

    link = args.link
    if args.link_file:
        with open(args.link_file, "r", encoding="utf-8") as f:
            link = f.read().strip()
    link = link.strip()
    if not link.startswith("vless://"):
        raise SystemExit("Link must start with vless://")

    out_dir = args.out_dir or os.path.join(os.path.expanduser("~"), "Desktop")
    os.makedirs(out_dir, exist_ok=True)
    png_path = os.path.join(out_dir, args.basename + ".png")
    txt_path = os.path.join(out_dir, args.basename + "-参数.txt")

    segno = ensure_segno()
    q = segno.make(link, error="m")
    q.save(png_path, scale=10, border=4, dark="#1a1a2e", light="#ffffff")

    f = parse_link(link)
    lines = [
        f"【{f['name']}】手机客户端手动核对 / 粘贴参数（逐行复制）",
        "",
        f"地址 / 服务器：{f['server']}",
        f"端口：{f['port']}",
        f"协议：VLESS    网络：{f['type']}    安全：{f['security']}",
        "",
        f"UUID：{f['uuid']}",
        "",
        f"PublicKey（公钥）：{f['publicKey']}",
        "",
        f"ShortId（短ID）：{f['shortId']}",
        "",
        f"SNI：{f['sni']}",
        f"Flow（流控）：{f['flow']}",
        f"指纹（Fingerprint）：{f['fp']}",
        "",
        "【完整分享链接（支持剪贴板导入）】",
        link,
        "",
    ]
    with open(txt_path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))

    print(f"QR PNG : {png_path}")
    print(f"Params : {txt_path}")


if __name__ == "__main__":
    main()
