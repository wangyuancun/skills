#!/usr/bin/env python3
"""Check that a daily briefing has all required sections and no placeholders."""

from __future__ import annotations

import os
import re
import sys
from datetime import date
from pathlib import Path

BRIEFING_DIR = Path(os.environ.get("BRIEFING_DIR", "~/Documents/每日简报")).expanduser()
MIN_BYTES = 12 * 1024
SECTION_PREFIXES = ["第一条线", "第二条线", "第三条线", "第四条线", "第五条线"]
SUMMARY_HEADING = "今日总结"
PLACEHOLDERS = ["待补", "TODO", "TBD", "<!--", "{{"]
PRODUCT_FIELDS = ["可复用", "获客", "产品形态"]


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current = ""
    buf: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if current:
                sections[current] = "\n".join(buf).strip()
            current = line[3:].strip()
            buf = []
        else:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return sections


def find_section(sections: dict[str, str], prefix: str) -> tuple[str, str] | None:
    for heading, body in sections.items():
        if heading.startswith(prefix):
            return heading, body
    return None


def items_in(body: str) -> list[str]:
    parts = re.split(r"^###\s+\d+[.、)]\s*", body, flags=re.MULTILINE)
    return [p.strip() for p in parts[1:] if p.strip()]


def main() -> int:
    target = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    path = Path(target)
    if not path.is_absolute():
        path = BRIEFING_DIR / f"{target}.md"

    errors: list[str] = []
    if not path.exists():
        print(f"FAIL: 文件不存在 {path}")
        return 1

    raw = path.read_text(encoding="utf-8")
    size = path.stat().st_size
    if size < MIN_BYTES:
        errors.append(f"文件只有 {size / 1024:.1f} KB，低于 {MIN_BYTES / 1024:.0f} KB 下限")

    for marker in PLACEHOLDERS:
        if marker in raw:
            count = raw.count(marker)
            errors.append(f"发现 {count} 处占位符「{marker}」")

    sections = split_sections(raw)

    # 2026-12-07 起新增视频、游戏两条线；此前的归档仍按三条线校验。
    is_five_line_format = path.stem >= "2026-12-07"
    required_prefixes = SECTION_PREFIXES if is_five_line_format else SECTION_PREFIXES[:3]

    for prefix in required_prefixes:
        found = find_section(sections, prefix)
        if not found:
            errors.append(f"缺一级小节「{prefix}」")
            continue
        heading, body = found
        items = items_in(body)
        if len(items) != 3:
            errors.append(f"「{heading}」有 {len(items)} 条，应为 3 条")
        if prefix in ("第二条线", "第三条线", "第四条线", "第五条线"):
            for idx, item in enumerate(items, 1):
                if not any(field in item for field in PRODUCT_FIELDS):
                    errors.append(f"「{heading}」第 {idx} 条缺少产品字段（可复用/获客/产品形态）")
        for idx, item in enumerate(items, 1):
            if not re.search(r"https?://\S+", item):
                errors.append(f"「{heading}」第 {idx} 条缺少完整链接（只写域名不算）")

    summary = find_section(sections, SUMMARY_HEADING)
    if not summary:
        errors.append(f"缺一级小节「{SUMMARY_HEADING}」")
    else:
        heading, body = summary
        subs = re.findall(r"^###\s+(.+)$", body, flags=re.MULTILINE)
        if len(subs) != 2:
            errors.append(f"「{heading}」有 {len(subs)} 个总结小节，应为 2 个")
        for sub in re.split(r"^###\s+", body, flags=re.MULTILINE)[1:]:
            lines = [line.strip() for line in sub.splitlines() if line.strip()]
            if len(lines) < 2:
                errors.append(f"总结「{lines[0] if lines else '空'}」没有正文")

    vacancy_reasons = re.findall(r"今日空缺[\s\S]{0,80}?原因[：:]", raw)
    vacancies = raw.count("今日空缺")
    if vacancies > len(vacancy_reasons):
        errors.append(f"有 {vacancies - len(vacancy_reasons)} 处「今日空缺」没写原因")

    if errors:
        print("FAIL: " + "；".join(errors))
        return 1

    counts = []
    for prefix in required_prefixes:
        found = find_section(sections, prefix)
        counts.append(f"{prefix} {len(items_in(found[1]))}/3" if found else f"{prefix} 0/3")
    print(f"OK: {'，'.join(counts)}，总结 2/2，{size / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
