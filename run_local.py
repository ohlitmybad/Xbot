"""Local dry run of the Plot bot: no Buffer, no ImgBB.

    python run_local.py --runs 5
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

os.environ["XBOT_LOCAL"] = "1"
os.environ.setdefault("DATAMB_EMAIL", "tombolivier@gmail.com")
os.environ.setdefault("DATAMB_PASSWORD", "mbpassword1")

_HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(_HERE)
sys.path.insert(0, _HERE)

import test_twi as bot  # noqa: E402

bot.schedule_twitter_post_via_buffer = lambda *a, **k: None


def next_prefix(out_dir: str) -> tuple[int, str]:
    n = 1
    while True:
        prefix = f"{n:04d}"
        if not any(Path(out_dir).glob(f"{prefix}_*")):
            return n, prefix
        n += 1


def clear_bot_downloads() -> None:
    for p in Path(_HERE).glob("DataMB Screenshot*.png"):
        try:
            p.unlink()
        except OSError:
            pass
    for p in Path(_HERE).glob("*.crdownload"):
        try:
            p.unlink()
        except OSError:
            pass


def latest_bot_download() -> Path:
    matches = sorted(
        Path(_HERE).glob("DataMB Screenshot*.png"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not matches:
        raise FileNotFoundError("No DataMB Screenshot download in PLOT/")
    return matches[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    if args.seed is not None:
        random.seed(args.seed)

    out_dir = args.out or os.path.join(_HERE, "local_output", f"batch_{datetime.now():%Y%m%d_%H%M%S}")
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(_HERE, out_dir)
    os.makedirs(out_dir, exist_ok=True)
    all_tweets_path = os.path.join(out_dir, "all_tweets.txt")

    saved = 0
    failures = 0
    max_fail = max(50, args.runs // 2)
    target = args.runs

    clear_bot_downloads()
    t = bot.TestUntitled()
    t.setup_method(None)
    try:
        while saved < target and failures < max_fail:
            try:
                clear_bot_downloads()
                ok = False
                for _ in range(8):
                    if t.run_test_iteration():
                        ok = True
                        break
                    bot._quit_driver(t.driver)
                    t.setup_method(None)
                if not ok:
                    raise RuntimeError("dot-count / 100%-metric gate failed")
                _, prefix = next_prefix(out_dir)
                png = os.path.join(out_dir, f"{prefix}_plot.png")
                shutil.move(str(latest_bot_download()), png)
                clear_bot_downloads()
                tweet = t._buffer_post_text
                alt = t._buffer_alt_text
                reply = t._buffer_reply_text
                sel = getattr(t, "_selection", {})
                with open(os.path.join(out_dir, f"{prefix}_tweet.txt"), "w", encoding="utf-8") as fh:
                    fh.write(f"{tweet}\n\n--- ALT ---\n{alt}\n\n--- REPLY ---\n{reply}\n")
                with open(os.path.join(out_dir, f"{prefix}_selection.json"), "w", encoding="utf-8") as fh:
                    json.dump(sel, fh, indent=2, ensure_ascii=False)
                with open(all_tweets_path, "a", encoding="utf-8") as fh:
                    fh.write(f"===== {prefix} =====\n{tweet}\n\n")
                saved += 1
                print(f"\n[{saved}/{target}] saved {prefix}\n{'-' * 40}\n{tweet}\n{'-' * 40}", flush=True)
            except Exception as exc:
                failures += 1
                print(f"  run failed ({failures}): {exc}", flush=True)
                try:
                    bot._quit_driver(t.driver)
                except Exception:
                    pass
                t.setup_method(None)
            time.sleep(0.2)
    finally:
        try:
            t.teardown_method(None)
        except Exception:
            pass
        clear_bot_downloads()

    print(f"\nDone: {saved} saved, {failures} failed -> {out_dir}", flush=True)


if __name__ == "__main__":
    main()
