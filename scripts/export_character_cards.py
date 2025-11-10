#!/usr/bin/env python3
"""
Export per-character dossiers to help an AI build detailed character cards.

The script aggregates every chapter's character motivation analysis and
combines it with the latest world-state secrets so downstream tools can
generate consistent profiles.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple

from dotenv import load_dotenv
from pymongo import MongoClient

# Ensure .env (if present) is loaded before we read defaults.
load_dotenv()

DEFAULT_MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DEFAULT_DB_NAME = os.getenv("MONGO_DB_NAME", "novel_compressor")


def get_mongo_client(uri: str, timeout_ms: int) -> MongoClient:
    client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
    client.admin.command("ping")
    return client


def fetch_chapters(db, volume_id: str) -> List[Dict[str, Any]]:
    cursor = (
        db["chapters"]
        .find({"volume_id": volume_id})
        .sort("chapter_number", 1)
    )
    return list(cursor)


def fetch_latest_secrets(db, volume_id: str) -> Tuple[Dict[str, Dict[str, Any]], int | None]:
    """Return the last known snapshot of secrets for the volume."""
    cursor = (
        db["world_states"]
        .find({"volume_id": volume_id})
        .sort("chapter_number", 1)
    )
    secrets: Dict[str, Dict[str, Any]] = {}
    last_chapter: int | None = None
    for doc in cursor:
        last_chapter = doc.get("chapter_number")
        knowledge_base = doc.get("knowledge_base") or {}
        for sid, payload in knowledge_base.items():
            secrets[sid] = {
                "fact": payload.get("fact", ""),
                "known_by": payload.get("known_by", []),
                "unknown_to": payload.get("unknown_to", []),
            }
    return secrets, last_chapter


def ensure_character(store: Dict[str, Dict[str, Any]], name: str) -> Dict[str, Any]:
    if name not in store:
        store[name] = {
            "name": name,
            "first_chapter": None,
            "last_chapter": None,
            "appearance_count": 0,
            "emotional_tones": set(),
            "psychological_themes": set(),
            "objective_themes": set(),
            "appearances": [],
            "known_secrets": [],
            "knowledge_gaps": [],
        }
    return store[name]


def aggregate_characters(chapters: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    characters: Dict[str, Dict[str, Any]] = {}
    for doc in chapters:
        chapter_number = doc.get("chapter_number")
        title = doc.get("title", "")
        core = doc.get("core") or {}
        pacing = doc.get("pacing") or {}
        summary = core.get("summary", "")
        emotional_tone = core.get("emotional_tone")
        char_list = core.get("characters") or []

        for char in char_list:
            name = (char or {}).get("name", "").strip()
            if not name:
                continue

            entry = ensure_character(characters, name)
            entry["appearance_count"] += 1
            entry["first_chapter"] = (
                chapter_number if entry["first_chapter"] is None else min(entry["first_chapter"], chapter_number)
            )
            entry["last_chapter"] = (
                chapter_number if entry["last_chapter"] is None else max(entry["last_chapter"], chapter_number)
            )
            if emotional_tone:
                entry["emotional_tones"].add(emotional_tone)

            psy = (char.get("psychological_reason") or "").strip()
            obj = (char.get("objective_reason") or "").strip()
            if psy:
                entry["psychological_themes"].add(psy)
            if obj:
                entry["objective_themes"].add(obj)

            entry["appearances"].append(
                {
                    "chapter": chapter_number,
                    "title": title,
                    "summary": summary,
                    "emotional_tone": emotional_tone,
                    "psychological_reason": psy,
                    "objective_reason": obj,
                    "red_bar_score": pacing.get("red_bar_score"),
                    "blue_bar_score": pacing.get("blue_bar_score"),
                }
            )

    return characters


def attach_secret_knowledge(
    characters: Dict[str, Dict[str, Any]],
    secrets: Dict[str, Dict[str, Any]],
) -> None:
    for sid, payload in secrets.items():
        fact = payload.get("fact", "")
        for name in payload.get("known_by", []):
            if not name:
                continue
            entry = ensure_character(characters, name)
            entry["known_secrets"].append({"secret_id": sid, "fact": fact})
        for name in payload.get("unknown_to", []):
            if not name:
                continue
            entry = ensure_character(characters, name)
            entry["knowledge_gaps"].append({"secret_id": sid, "fact": fact})


def finalize(characters: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    finalized: List[Dict[str, Any]] = []
    for entry in characters.values():
        entry["emotional_tones"] = sorted(entry["emotional_tones"])
        entry["psychological_themes"] = sorted(entry["psychological_themes"])
        entry["objective_themes"] = sorted(entry["objective_themes"])
        entry["appearances"] = sorted(entry["appearances"], key=lambda a: a["chapter"])
        entry["known_secrets"] = sorted(entry["known_secrets"], key=lambda s: s["secret_id"])
        entry["knowledge_gaps"] = sorted(entry["knowledge_gaps"], key=lambda s: s["secret_id"])
        finalized.append(entry)
    finalized.sort(key=lambda x: (x.get("first_chapter") or 10**9, x["name"]))
    return finalized


def export_json(characters: List[Dict[str, Any]], output_path: Path) -> None:
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(characters, fh, ensure_ascii=False, indent=2)


def export_markdown(characters: List[Dict[str, Any]], output_path: Path, volume_id: str) -> None:
    lines: List[str] = [f"# 角色卡素材（卷 {volume_id}）", ""]
    for entry in characters:
        lines.append(f"## {entry['name']}")
        lines.append(
            f"- 章节范围：第 {entry['first_chapter']} - 第 {entry['last_chapter']} 章 | 共 {entry['appearance_count']} 次出场"
        )
        if entry["emotional_tones"]:
            tones = "，".join(entry["emotional_tones"])
            lines.append(f"- 情感基调覆盖：{tones}")
        if entry["psychological_themes"]:
            lines.append(f"- 内在动机样本：{'；'.join(entry['psychological_themes'])}")
        if entry["objective_themes"]:
            lines.append(f"- 外在条件样本：{'；'.join(entry['objective_themes'])}")
        if entry["known_secrets"]:
            lines.append("- 已知秘密：")
            for sec in entry["known_secrets"]:
                lines.append(f"  - [{sec['secret_id']}] {sec['fact']}")
        if entry["knowledge_gaps"]:
            lines.append("- 未知/盲区：")
            for sec in entry["knowledge_gaps"]:
                lines.append(f"  - [{sec['secret_id']}] {sec['fact']}")
        lines.append("")
        lines.append("### 出场记录")
        for app in entry["appearances"]:
            lines.append(
                f"- 第 {app['chapter']} 章《{app['title']}》 | Tone: {app.get('emotional_tone') or '未知'} | "
                f"Red={app.get('red_bar_score')} / Blue={app.get('blue_bar_score')}"
            )
            lines.append(f"  - 摘要：{app['summary']}")
            if app["psychological_reason"]:
                lines.append(f"  - 心理动机：{app['psychological_reason']}")
            if app["objective_reason"]:
                lines.append(f"  - 客观条件：{app['objective_reason']}")
        lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="导出用于构建角色卡的聚合数据。")
    parser.add_argument("--mongo-uri", default=DEFAULT_MONGO_URI, help="MongoDB 连接 URI")
    parser.add_argument("--db-name", default=DEFAULT_DB_NAME, help="数据库名称")
    parser.add_argument("--volume", default="1", help="目标卷 ID（字符串）")
    parser.add_argument(
        "--format",
        choices=["json", "markdown"],
        default="json",
        help="输出格式（默认 JSON）",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=Path,
        help="输出路径（默认写入 output/character_cards_vol<卷>.<ext>）",
    )
    parser.add_argument(
        "--mongo-timeout",
        type=int,
        default=5000,
        help="Mongo 连接超时（毫秒），默认 5000",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    ext = "md" if args.format == "markdown" else "json"
    output_path = args.output or output_dir / f"character_cards_vol{args.volume}.{ext}"

    client = get_mongo_client(args.mongo_uri.strip(), args.mongo_timeout)
    db = client[args.db_name]

    chapters = fetch_chapters(db, args.volume)
    if not chapters:
        raise SystemExit(f"未找到卷 {args.volume!r} 的章节记录，无法导出角色数据。")

    characters = aggregate_characters(chapters)
    secrets, last_state_chapter = fetch_latest_secrets(db, args.volume)
    if secrets:
        attach_secret_knowledge(characters, secrets)

    result = finalize(characters)

    if args.format == "markdown":
        export_markdown(result, output_path, args.volume)
    else:
        export_json(result, output_path)

    print(
        f"已导出 {len(result)} 名角色的数据到 {output_path}。"
        + (f" 最新世界状态章节：{last_state_chapter}。" if last_state_chapter else "")
    )


if __name__ == "__main__":
    main()
