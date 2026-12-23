#!/usr/bin/env python3
"""計画の表（CSV）から、カルーセル・ストーリーズ・リールを予約表にまとめて足す。

  python scripts/add_posts.py <計画.csv> [--base <素材のフォルダ>] [--write]

--write を付けないときは、何を足すかを見せるだけ（ファイルは変えない）。
計画.csv の列：
  type        reel / carousel / story
  publish_at  2026-12-31T20:15
  name        英数字の短い名前（例 INFJ）。IDは 20261231-2015-carousel-INFJ になる
  files       素材。--base からの場所。カルーセルは | でつなぐ（2〜20枚）
              もう docs/media にあるものを使うときは media:<ファイル名>
  caption     投稿文のテキスト（story は空にする）
  title       予約表に出す名前
  cover       リールの表紙のJPEG（なくてもよい）
同じIDがもう予約表にあるときは止まる（投稿ずみの行を書きかえないため）。
"""
import argparse
import csv
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "docs" / "media"
CAPTIONS = ROOT / "queue" / "captions"
QUEUE = ROOT / "queue" / "queue.csv"
FIELDS = ["id", "publish_at", "video", "cover", "caption", "title", "ai", "type"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--base", default=".")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    base = Path(a.base)
    with QUEUE.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ids, times = {r["id"] for r in rows}, {r["publish_at"] for r in rows}
    copies, new = [], []
    with open(a.plan, encoding="utf-8-sig") as f:
        plan = list(csv.DictReader(f))
    for p in plan:
        t = p["type"].strip()
        if t not in ("reel", "carousel", "story"):
            sys.exit(f"type が正しくありません: {t}")
        at = datetime.fromisoformat(p["publish_at"])
        pid = f"{at:%Y%m%d-%H%M}-{t}-{p['name']}"
        when = f"{at:%Y-%m-%dT%H:%M}:00+09:00"
        if pid in ids or when in times:
            sys.exit(f"もう予約表にあります（ID か日時が同じ）: {pid}")
        files = [x.strip() for x in p["files"].split("|") if x.strip()]
        if t == "carousel" and not 2 <= len(files) <= 20 or t != "carousel" and len(files) != 1:
            sys.exit(f"{pid}: ファイルの数が合いません（{len(files)}）")
        names = []
        for n, x in enumerate(files, 1):
            if x.startswith("media:"):
                name = x[6:]
                src = MEDIA / name
            else:
                src = base / x
                name = f"{pid}_{n:02d}{src.suffix.lower()}" if t == "carousel" else f"{pid}{src.suffix.lower()}"
                copies.append((src, MEDIA / name))
            if not src.is_file():
                sys.exit(f"{pid}: ファイルがありません: {src}")
            names.append(name)
        cover = ""
        if (p.get("cover") or "").strip():
            src = base / p["cover"]
            if t != "reel" or src.suffix.lower() != ".jpg" or not src.is_file():
                sys.exit(f"{pid}: 表紙はリールだけ・.jpg だけです: {src}")
            cover = f"{pid}.jpg"
            copies.append((src, MEDIA / cover))
        cap = ""
        if t != "story":
            cap = f"{pid}.txt"
            src = base / p["caption"]
            if not src.is_file():
                sys.exit(f"{pid}: 投稿文がありません: {src}")
            copies.append((src, CAPTIONS / cap))
        elif p["caption"].strip():
            sys.exit(f"{pid}: ストーリーズに投稿文は付けられません")
        ids.add(pid)
        times.add(when)
        new.append({"id": pid, "publish_at": when, "video": "|".join(names), "cover": cover,
                    "caption": cap, "title": p["title"], "ai": "", "type": "" if t == "reel" else t})
        print(f"{when[5:16]}  {t:8}  {p['title']}")
    if not a.write:
        print(f"{len(new)} 本を足せます（まだ書いていません。--write で書きます）")
        return
    for s, d in copies:
        shutil.copyfile(s, d)
    # いまある行の順番は変えず、後ろに足す（投稿の処理は日時の順に読む）
    with QUEUE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(rows + new)
    print(f"{len(new)} 本を足しました（予約表の合計 {len(rows) + len(new)} 本）")


if __name__ == "__main__":
    main()
