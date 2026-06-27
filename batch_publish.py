#!/usr/bin/env python3
"""
Batch article publisher — reads titles.txt and processes sequentially.

Usage:
  python3 batch_publish.py                    # Start from beginning (skips already done)
  python3 batch_publish.py --start 10         # Start from line 10
  python3 batch_publish.py --retry-failed     # Only retry previously failed titles
  python3 batch_publish.py --dry-run          # Show what would be processed
"""

import sys, os, json, time, subprocess
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent
TITLES_FILE = BASE_DIR / "titles.txt"
PROGRESS_FILE = BASE_DIR / "batch_progress.json"
PYTHON_BIN = "/home/linuxbrew/.linuxbrew/bin/python3"


def load_titles():
    """Load titles from file, one per line, skip empty lines."""
    titles = []
    with open(TITLES_FILE) as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                titles.append(stripped)
    return titles


def load_progress():
    if PROGRESS_FILE.exists():
        return json.loads(PROGRESS_FILE.read_text())
    return {"done": [], "failed": {}, "total": 0}


def save_progress(progress):
    PROGRESS_FILE.write_text(json.dumps(progress, ensure_ascii=False, indent=2))


def run_one(topic: str) -> bool:
    """Run auto_publish.py for one topic. Returns True on success."""
    print(f"\n{'#'*60}")
    print(f"# [{datetime.now().strftime('%H:%M:%S')}] {topic}")
    print(f"{'#'*60}")

    result = subprocess.run(
        [PYTHON_BIN, str(BASE_DIR / "auto_publish.py"), "--topic", topic, "--push"],
        capture_output=False,
        timeout=600,
        cwd=str(BASE_DIR)
    )
    return result.returncode == 0


def main():
    args = sys.argv[1:]
    dry_run = "--dry-run" in args
    retry_failed = "--retry-failed" in args

    start_idx = 0
    for i, a in enumerate(args):
        if a == "--start" and i + 1 < len(args):
            start_idx = int(args[i + 1]) - 1  # Convert to 0-based

    titles = load_titles()
    progress = load_progress()
    progress["total"] = len(titles)

    print(f"📋 {len(titles)} titles loaded")
    print(f"✅ {len(progress['done'])} already done")
    print(f"❌ {len(progress['failed'])} previous failures")

    if retry_failed:
        targets = {int(idx) for idx in progress["failed"]}
        if not targets:
            print("No failed titles to retry.")
            return
        print(f"🔁 Retrying {len(targets)} failed titles...")
    else:
        targets = set(range(start_idx, len(titles))) - set(progress["done"])
        print(f"📝 {len(targets)} titles remaining")

    if dry_run:
        print("\n--- DRY RUN ---")
        for idx in sorted(targets):
            print(f"  [{idx+1:02d}] {titles[idx]}")
        return

    for idx in sorted(targets):
        topic = titles[idx]
        try:
            ok = run_one(topic)
            if ok:
                progress["done"].append(idx)
                progress["failed"].pop(str(idx), None)
            else:
                progress["failed"][str(idx)] = topic
                print(f"   ❌ FAILED: {topic}")
        except Exception as e:
            progress["failed"][str(idx)] = topic
            print(f"   ❌ ERROR: {e}")

        save_progress(progress)
        print(f"   Progress: {len(progress['done'])}/{len(titles)} done, {len(progress['failed'])} failed")

        # Brief pause between articles
        time.sleep(2)

    print(f"\n{'='*60}")
    print(f"🏁 Batch complete! {len(progress['done'])}/{len(titles)} succeeded")
    if progress["failed"]:
        print(f"❌ Failed ({len(progress['failed'])}):")
        for idx_str, topic in progress["failed"].items():
            print(f"   [{int(idx_str)+1:02d}] {topic}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
