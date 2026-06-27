#!/usr/bin/env python3
"""Check if public IP changed. Used to remind updating WeChat IP whitelist."""
import json, os, re, requests
from pathlib import Path

IP_FILE = Path(__file__).parent / ".current_ip"

def get_ip() -> str:
    # Only use Chinese services → bypasses V2Ray GFW proxy
    services = [
        ("https://ip.sb", lambda t: t.strip() if "." in t and ":" not in t else None),
        ("https://api.ipify.org", lambda t: t.strip() if "." in t and ":" not in t else None),
        ("https://myip.ipip.net", lambda t: re.search(r"(\d+\.\d+\.\d+\.\d+)", t)),
    ]
    for url, parser in services:
        try:
            r = requests.get(url, timeout=10, proxies={"http": None, "https": None})
            result = parser(r.text)
            if isinstance(result, re.Match):
                return result.group(1)
            if isinstance(result, str) and result:
                return result
        except Exception:
            continue
    return None

def check():
    current = get_ip()
    if not current:
        return True  # Can't check, assume ok

    if IP_FILE.exists():
        stored = IP_FILE.read_text().strip()
        if current != stored:
            print(f"\n⚠️  IP changed: {stored} → {current}")
            print(f"   请在微信公众号后台更新 IP 白名单：")
            print(f"   https://mp.weixin.qq.com → 设置与开发 → 基本配置 → IP 白名单")
            print(f"   新 IP: {current}\n")
            IP_FILE.write_text(current)
            return False
    else:
        IP_FILE.write_text(current)
        print(f"📝 Initial IP recorded: {current}")
    return True

if __name__ == "__main__":
    ok = check()
    if ok:
        print(f"✅ IP unchanged: {get_ip()}")
