#!/usr/bin/env python3
"""Check if public IP changed. Used to remind updating WeChat IP whitelist."""
import json, os, requests
from pathlib import Path

IP_FILE = Path(__file__).parent / ".current_ip"

def get_ip() -> str:
    # Use Chinese IP-check services - they bypass V2Ray proxy (which only routes foreign traffic)
    services = [
        "https://myip.ipip.net",
        "https://ip.useragentinfo.com/json",
    ]
    for s in services:
        try:
            r = requests.get(s, timeout=10,
                           proxies={"http": None, "https": None})
            # Extract IPv4 from response
            import re
            match = re.search(r"(\d+\.\d+\.\d+\.\d+)", r.text)
            if match:
                return match.group(1)
        except:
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
