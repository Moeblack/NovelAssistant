#!/usr/bin/env python3
"""
Compare outputs from two MongoDB databases for a given novel volume.

For each database, this script exports:
 - World state at a target chapter (default: volume '1', chapter 10)
 - The first N chapters' summaries and key info (default: first 10 chapters)

It writes two text files, one per database, so you can diff or feed them
to another AI for comparison.

Usage example:
  python scripts/compare_two_dbs.py \
    --mongo-uri "$MONGO_URI" \
    --db1 novel_compressor_spoilers \
    --db2 novel_compressor \
    --volume 1 --chapter 10 \
    --out1 output/db1_compare.txt --out2 output/db2_compare.txt

Notes:
 - Volume IDs are strings in the DB; chapters are ints.
 - If a record is missing, the script notes it instead of failing.
"""

from __future__ import annotations

import argparse
import os
from typing import Any, Dict, List

from pymongo import MongoClient


def format_world_state(doc: Dict[str, Any]) -> str:
    if not doc:
        return "未找到对应世界状态记录。\n"

    lines: List[str] = []
    lines.append(f"卷: {doc.get('volume_id')}  章节: {doc.get('chapter_number')}")
    lines.append("")
    kb = doc.get("knowledge_base") or {}
    lines.append("【秘密/知识库】")
    if kb:
        for sid, s in kb.items():
            fact = s.get("fact", "")
            known_by = ", ".join(s.get("known_by", []))
            unknown_to = ", ".join(s.get("unknown_to", []))
            lines.append(f"- [{sid}] {fact}")
            if known_by:
                lines.append(f"  知道：{known_by}")
            if unknown_to:
                lines.append(f"  不知道：{unknown_to}")
    else:
        lines.append("(空)")

    lines.append("")
    threads = doc.get("active_plot_threads") or []
    lines.append("【活跃情节线】")
    if threads:
        for t in threads:
            name = t.get("name", "")
            status = t.get("status", "")
            start = t.get("start_chapter")
            end = t.get("end_chapter")
            lines.append(f"- {name} | 状态:{status} | 起始:{start} | 结束:{end}")
    else:
        lines.append("(空)")

    lines.append("")
    return "\n".join(lines) + "\n"


def format_chapters(docs: List[Dict[str, Any]]) -> str:
    if not docs:
        return "未找到对应章节记录。\n"

    lines: List[str] = []
    for d in docs:
        chap = d.get("chapter_number")
        title = d.get("title", "")
        core = d.get("core") or {}
        pacing = d.get("pacing") or {}
        lines.append(f"第 {chap} 章：{title}")
        if core:
            summary = core.get("summary", "")
            tone = core.get("emotional_tone", "")
            lines.append(f"  摘要：{summary}")
            if tone:
                lines.append(f"  情感基调：{tone}")
            chars = core.get("characters") or []
            if chars:
                lines.append("  角色动机：")
                for c in chars:
                    name = c.get("name", "")
                    psy = c.get("psychological_reason", "")
                    obj = c.get("objective_reason", "")
                    lines.append(f"    - {name} | 心理：{psy} | 客观：{obj}")
        if pacing:
            r = pacing.get("red_bar_score")
            r_ev = pacing.get("red_bar_evidence", "")
            b = pacing.get("blue_bar_score")
            b_ev = pacing.get("blue_bar_evidence", "")
            lines.append(f"  节奏：Red={r} Blue={b}")
            if r_ev:
                lines.append(f"    - Red证据：{r_ev}")
            if b_ev:
                lines.append(f"    - Blue证据：{b_ev}")
        lines.append("")

    return "\n".join(lines) + "\n"


def export_one_db(client: MongoClient, db_name: str, volume: str, chapter: int, first_n: int) -> str:
    db = client[db_name]
    chapters = db["chapters"]
    states = db["world_states"]

    # World state at chapter
    ws = states.find_one({"volume_id": volume, "chapter_number": chapter})

    # First N chapters (1..N) for the volume
    chaps = list(
        chapters.find({
            "volume_id": volume,
            "chapter_number": {"$gte": 1, "$lte": first_n}
        }).sort("chapter_number", 1)
    )

    parts: List[str] = []
    parts.append(f"=== 数据库: {db_name} | 卷 {volume} ===\n")
    parts.append("【世界状态 @ 指定章节】\n")
    parts.append(format_world_state(ws))
    parts.append("【前 N 章摘要与要点】\n")
    parts.append(format_chapters(chaps))
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="对比两个数据库的世界状态与章节摘要。")
    parser.add_argument("--mongo-uri", default=os.getenv("MONGO_URI", "mongodb://localhost:27017/"), help="MongoDB 连接 URI")
    parser.add_argument("--db1", required=True, help="第一个数据库名")
    parser.add_argument("--db2", required=True, help="第二个数据库名")
    parser.add_argument("--volume", default="1", help="卷 ID，默认为 '1'")
    parser.add_argument("--chapter", type=int, default=10, help="目标章节号（用于世界状态），默认 10")
    parser.add_argument("--first-n", type=int, default=10, help="导出前 N 章的章节摘要，默认 10")
    parser.add_argument("--out1", default="output/db1_compare.txt", help="第一个数据库的输出文件")
    parser.add_argument("--out2", default="output/db2_compare.txt", help="第二个数据库的输出文件")
    parser.add_argument("--mongo-timeout", type=int, default=5000, help="Mongo 服务器选择超时（毫秒），默认 5000")

    args = parser.parse_args()

    def ensure_parent(path: str) -> None:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)

    ensure_parent(args.out1)
    ensure_parent(args.out2)

    mongo_uri = args.mongo_uri.strip()
    if not mongo_uri:
        raise ValueError("Mongo URI 不能为空，请通过 --mongo-uri 或环境变量提供。")

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=args.mongo_timeout)

    try:
        client.admin.command("ping")
    except Exception as exc:
        raise SystemExit(
            f"无法连接到 MongoDB（URI={mongo_uri!r}）：{exc}. "
            "请确认 --mongo-uri 参数或确保数据库可访问。"
        ) from exc

    text1 = export_one_db(client, args.db1, args.volume, args.chapter, args.first_n)
    text2 = export_one_db(client, args.db2, args.volume, args.chapter, args.first_n)

    with open(args.out1, "w", encoding="utf-8") as f:
        f.write(text1)
    with open(args.out2, "w", encoding="utf-8") as f:
        f.write(text2)

    print(f"导出完成：\n  {args.out1}\n  {args.out2}")


if __name__ == "__main__":
    main()
