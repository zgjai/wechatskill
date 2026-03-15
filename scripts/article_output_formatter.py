#!/usr/bin/env python3
"""Format article output as markdown/json/both/wechat."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    from .utils import read_text
except ImportError:
    # Support running as: python scripts/article_output_formatter.py
    from utils import read_text


def detect_title(lines: list[str]) -> str:
    """Detect title with improved robustness."""
    # Try markdown heading first (# or ##)
    for line in lines[:10]:
        s = line.strip()
        if not s:
            continue
        if re.match(r"^#{1,2}\s+", s):
            title = re.sub(r"^#+\s*", "", s).strip()
            # Remove common prefixes
            title = re.sub(r"^(标题|文章标题)[：:]\s*", "", title, flags=re.IGNORECASE)
            if title:
                return title

    # Try "标题:" format
    for line in lines[:10]:
        s = line.strip()
        m = re.match(r"^(标题|文章标题)[：:]\s*(.+)", s, flags=re.IGNORECASE)
        if m:
            return m.group(2).strip()

    # Fallback: first non-empty line
    for line in lines:
        s = line.strip()
        if s and not s.startswith("#"):
            return s[:80]

    return ""


def detect_summary(text: str) -> str:
    """Detect summary with improved robustness."""
    # Try explicit "摘要:" format (multiline support)
    m = re.search(r"(?:摘要|summary|简介|导语)[：:]\s*(.+?)(?:\n\n|\n#|$)", text, flags=re.IGNORECASE | re.DOTALL)
    if m:
        summary = m.group(1).strip()
        # Clean up markdown and get first sentence
        summary = re.sub(r"\*\*(.+?)\*\*", r"\1", summary)
        summary = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", summary)
        summary = summary.split("\n")[0].strip()
        if summary:
            return summary[:120]

    # Try first paragraph after title
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    skip_patterns = [
        r"^#+\s",  # Markdown heading
        r"^(标题|文章标题|备选标题|关键词|tags?)[：:]",  # Meta fields
        r"^---",  # Separator
    ]

    for p in paragraphs[:5]:
        if any(re.match(pat, p, flags=re.IGNORECASE) for pat in skip_patterns):
            continue

        clean = re.sub(r"^#+\s*", "", p).strip()
        clean = re.sub(r"\*\*(.+?)\*\*", r"\1", clean)
        clean = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", clean)

        # Prefer paragraphs with reasonable length
        if 20 <= len(clean) <= 150:
            return clean[:120]

    # Last resort: any non-empty paragraph
    for p in paragraphs[:5]:
        clean = re.sub(r"^#+\s*", "", p).strip()
        if clean and len(clean) >= 10:
            return clean[:120]

    return ""


def detect_tags(text: str) -> list[str]:
    m = re.search(r"(?:关键词标签|标签|tags?)[：:]\s*(.+)", text, flags=re.IGNORECASE)
    if not m:
        return []
    raw = m.group(1)
    tags = []
    for t in re.split(r"[，,\s#]+", raw):
        t = t.strip()
        if t:
            tags.append(t)
    return tags[:8]


def extract_sections(lines: list[str]) -> list[dict]:
    """Extract sections with better handling of irregular markdown."""
    sections: list[dict] = []
    current = {"heading": "", "content": []}

    for line in lines:
        s = line.rstrip()
        stripped = s.strip()

        # Match markdown heading (##, ###, etc.) or numbered heading (1. 2.)
        is_heading = False
        heading_text = ""

        if re.match(r"^#{2,}\s+", stripped):
            is_heading = True
            heading_text = re.sub(r"^#+\s*", "", stripped)
        elif re.match(r"^[一二三四五六七八九十0-9]+[、.．)]\s*\S", stripped):
            # Chinese or numeric numbered list as heading
            is_heading = True
            heading_text = stripped

        if is_heading:
            if current["heading"] or current["content"]:
                sections.append({
                    "heading": current["heading"],
                    "content": "\n".join(current["content"]).strip(),
                })
            current = {"heading": heading_text, "content": []}
        else:
            current["content"].append(s)

    if current["heading"] or current["content"]:
        sections.append({
            "heading": current["heading"],
            "content": "\n".join(current["content"]).strip(),
        })

    return [s for s in sections if s["heading"] or s["content"]]


def check_article_completeness(content: str, title: str, summary: str, sections: list[dict]) -> dict[str, bool | str]:
    """Check article structure completeness."""
    issues = []
    checks = {
        "has_title": bool(title),
        "has_summary": bool(summary),
        "has_sections": len(sections) >= 2,
        "min_length": len(content.strip()) >= 200,
        "has_paragraphs": len(re.split(r"\n\s*\n", content)) >= 3,
    }

    if not checks["has_title"]:
        issues.append("缺少标题")
    if not checks["has_summary"]:
        issues.append("缺少摘要或导语")
    if not checks["has_sections"]:
        issues.append("缺少章节结构（至少2个）")
    if not checks["min_length"]:
        issues.append("内容长度不足（少于200字符）")
    if not checks["has_paragraphs"]:
        issues.append("段落数量不足（少于3段）")

    return {
        **checks,
        "is_complete": all(checks.values()),
        "issues": ", ".join(issues) if issues else "结构完整",
    }


def to_wechat_plain(text: str) -> str:
    """Convert markdown-ish article to WeChat editor friendly plain text."""
    out: list[str] = []
    in_code = False
    for raw in text.splitlines():
        line = raw.rstrip("\n")
        stripped = line.strip()

        if stripped.startswith("```"):
            in_code = not in_code
            continue

        if in_code:
            out.append(line)
            continue

        if not stripped:
            out.append("")
            continue

        cleaned = re.sub(r"^#{1,6}\s*", "", line).strip()
        cleaned = re.sub(r"^>\s*", "", cleaned)
        cleaned = re.sub(r"^\s*[-*]\s+", "• ", cleaned)
        cleaned = cleaned.replace("**", "").replace("__", "")
        cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
        out.append(cleaned)

    return "\n".join(out).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Format article output into md/json/both/wechat.")
    parser.add_argument("-i", "--input", type=Path, required=True, help="Input article markdown")
    parser.add_argument("-o", "--output", type=Path, default=Path("outputs"), help="Output directory")
    parser.add_argument(
        "--mode",
        choices=["md", "json", "both", "wechat"],
        default="both",
        help="Output mode",
    )
    parser.add_argument("--style", type=str, default="", help="Style used")
    parser.add_argument("--article-type", type=str, default="", help="Article type")
    parser.add_argument("--originality", type=float, default=None, help="Originality score")
    parser.add_argument("--ai-tone", type=float, default=None, help="AI tone score")
    parser.add_argument("--humanity", type=float, default=None, help="Humanity score")
    args = parser.parse_args()

    content = read_text(args.input)
    lines = content.splitlines()
    title = detect_title(lines)
    summary = detect_summary(content)
    tags = detect_tags(content)
    sections = extract_sections(lines)
    completeness = check_article_completeness(content, title, summary, sections)

    base_name = args.input.stem
    args.output.mkdir(parents=True, exist_ok=True)
    written_paths: list[Path] = []

    if args.mode in ("md", "both"):
        md_path = args.output / f"{base_name}.md"
        md_path.write_text(content, encoding="utf-8")
        print(f"wrote: {md_path}")
        written_paths.append(md_path)

    if args.mode in ("json", "both"):
        payload = {
            "title": title,
            "summary": summary,
            "tags": tags,
            "article_type": args.article_type,
            "style_used": args.style,
            "quality_gate": {
                "originality_score": args.originality,
                "ai_tone_score": args.ai_tone,
                "humanity_score": args.humanity,
            },
            "completeness": completeness,
            "sections": sections,
            "raw_markdown": content,
        }
        json_path = args.output / f"{base_name}.json"
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote: {json_path}")
        written_paths.append(json_path)

    if args.mode == "wechat":
        txt_path = args.output / f"{base_name}.txt"
        txt_path.write_text(to_wechat_plain(content), encoding="utf-8")
        print(f"wrote: {txt_path}")
        written_paths.append(txt_path)

    print("=== receipt ===")
    print(f"mode: {args.mode}")
    print(f"completeness: {completeness['issues']}")
    print("saved_to:")
    for path in written_paths:
        print(f"- {path.resolve()}")
    print("copy_hint: 公众号编辑器直贴建议使用 --mode wechat")


if __name__ == "__main__":
    main()
