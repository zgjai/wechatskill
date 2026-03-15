#!/usr/bin/env python3
"""List available styles and recommend styles by content and article type."""

from __future__ import annotations

import argparse
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

try:
    from .utils import read_text
except ImportError:
    # Support running as: python scripts/style_recommender.py
    from utils import read_text

TOKEN_SPLIT_RE = re.compile(r"[，。！？、；：,\s\-\|/]+")
CHINESE_TOKEN_RE = re.compile(r"[\u4e00-\u9fff]{2,}")

TYPE_KEYWORDS = {
    "干货": {"方法", "步骤", "教程", "实操", "框架"},
    "观点": {"判断", "立场", "分析", "反驳", "论证"},
    "故事": {"人物", "冲突", "情节", "反转", "结局"},
    "清单": {"盘点", "推荐", "合集", "清单", "工具"},
    "热点": {"事件", "时事", "新闻", "舆论", "热搜"},
}


@dataclass
class StyleProfile:
    name: str
    path: Path
    summary: str = ""
    tone: str = ""
    structure: str = ""
    suitable_types: set[str] = field(default_factory=set)
    keywords: set[str] = field(default_factory=set)
    title_keywords: set[str] = field(default_factory=set)
    content_summary: str = ""


def normalize_tokens(text: str) -> set[str]:
    tokens = set()
    for token in TOKEN_SPLIT_RE.split(text):
        t = token.strip().lower()
        if len(t) >= 2:
            tokens.add(t)
    for token in CHINESE_TOKEN_RE.findall(text):
        if len(token) >= 2:
            tokens.add(token)
    return tokens


def parse_style(path: Path) -> StyleProfile:
    content = read_text(path)
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    name = path.stem
    summary = ""
    tone = ""
    structure = ""
    suitable_types: set[str] = set()
    keywords: set[str] = set()
    title_keywords: set[str] = set()

    if lines and lines[0].startswith("#"):
        title_text = re.sub(r"^#+\s*", "", lines[0]).strip()
        name = title_text or name
        title_keywords = normalize_tokens(title_text)

    for line in lines:
        if line.startswith("语气") or line.startswith("文风"):
            tone = line.split("：", 1)[-1].strip() if "：" in line else line
        if line.startswith("结构"):
            structure = line.split("：", 1)[-1].strip() if "：" in line else line
        if line.startswith("适用") and "：" in line:
            raw = line.split("：", 1)[1]
            for t in re.split(r"[、,/，\s]+", raw):
                t = t.strip()
                if t:
                    suitable_types.add(t)
        if line.startswith("关键词") and "：" in line:
            raw = line.split("：", 1)[1]
            for k in re.split(r"[#、,/，\s]+", raw):
                k = k.strip()
                if len(k) >= 2:
                    keywords.add(k)

    if not summary:
        for line in lines[1:6]:
            if not line.startswith("#"):
                summary = line[:70]
                break

    if not keywords:
        keywords = normalize_tokens(" ".join(lines[:30]))

    content_summary = " ".join(lines[:20])

    return StyleProfile(
        name=name,
        path=path,
        summary=summary,
        tone=tone,
        structure=structure,
        suitable_types=suitable_types,
        keywords=keywords,
        title_keywords=title_keywords,
        content_summary=content_summary,
    )


def list_profiles(styles_dir: Path) -> list[StyleProfile]:
    if not styles_dir.exists():
        return []
    profiles = []
    for path in sorted(styles_dir.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        profiles.append(parse_style(path))
    return profiles


def compute_tf_idf_similarity(text1: str, text2: str) -> float:
    """Compute cosine similarity using simple TF-IDF."""
    tokens1 = normalize_tokens(text1)
    tokens2 = normalize_tokens(text2)

    if not tokens1 or not tokens2:
        return 0.0

    all_tokens = tokens1 | tokens2
    counter1 = Counter(tokens1)
    counter2 = Counter(tokens2)

    # Simple TF-IDF: TF * log(N/DF), assuming N=2 documents
    vec1 = []
    vec2 = []
    for token in all_tokens:
        tf1 = counter1.get(token, 0)
        tf2 = counter2.get(token, 0)
        df = (1 if tf1 > 0 else 0) + (1 if tf2 > 0 else 0)
        idf = math.log(2 / df) if df > 0 else 0
        vec1.append(tf1 * idf)
        vec2.append(tf2 * idf)

    # Cosine similarity
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(a * a for a in vec1))
    norm2 = math.sqrt(sum(b * b for b in vec2))

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return dot_product / (norm1 * norm2)


def score_profile(profile: StyleProfile, content_tokens: set[str], content_text: str, article_type: str) -> tuple[float, dict[str, float], list[str]]:
    """Score profile with weighted dimensions and detailed breakdown."""
    score_breakdown: dict[str, float] = {}
    reasons: list[str] = []

    # 1. Keyword overlap (title weighted higher)
    title_overlap = profile.title_keywords & content_tokens
    keyword_overlap = profile.keywords & content_tokens

    title_score = 0.0
    if title_overlap:
        title_score = min(25.0, len(title_overlap) * 10.0)
        score_breakdown["title_match"] = title_score
        reasons.append(f"标题匹配: {', '.join(sorted(list(title_overlap))[:3])}")

    keyword_score = 0.0
    if keyword_overlap:
        keyword_score = min(30.0, len(keyword_overlap) * 6.0)
        score_breakdown["keyword_match"] = keyword_score
        reasons.append(f"关键词匹配: {', '.join(sorted(list(keyword_overlap))[:4])}")

    # 2. Article type matching
    type_score = 0.0
    if article_type:
        if article_type in profile.suitable_types:
            type_score = 25.0
            score_breakdown["type_match"] = type_score
            reasons.append(f"适配类型: {article_type}")
        elif article_type in TYPE_KEYWORDS:
            hint_overlap = TYPE_KEYWORDS[article_type] & profile.keywords
            if hint_overlap:
                type_score = min(15.0, len(hint_overlap) * 5.0)
                score_breakdown["type_hint"] = type_score
                reasons.append("风格特征与类型相近")

    # 3. Semantic similarity (TF-IDF)
    semantic_score = 0.0
    if content_text and profile.content_summary:
        similarity = compute_tf_idf_similarity(content_text, profile.content_summary)
        semantic_score = similarity * 20.0
        if semantic_score > 1.0:
            score_breakdown["semantic_similarity"] = semantic_score
            reasons.append(f"语义相似度: {similarity:.2f}")

    # 4. Completeness bonus
    completeness_score = 0.0
    has_match = bool(title_overlap or keyword_overlap) or (article_type and article_type in profile.suitable_types)
    if has_match:
        if profile.tone:
            completeness_score += 2.0
            reasons.append("语气定义完整")
        if profile.structure:
            completeness_score += 2.0
            reasons.append("结构定义完整")

    if completeness_score > 0:
        score_breakdown["completeness"] = completeness_score

    total_score = title_score + keyword_score + type_score + semantic_score + completeness_score
    return total_score, score_breakdown, reasons


def main() -> None:
    parser = argparse.ArgumentParser(description="List and recommend styles.")
    parser.add_argument("--styles-dir", type=Path, default=Path("styles"), help="Styles directory")
    parser.add_argument("--content", type=str, default="", help="User content for recommendation")
    parser.add_argument("--content-file", type=Path, help="Content file path")
    parser.add_argument("--article-type", type=str, default="", help="Article type: 干货/观点/故事/清单/热点")
    parser.add_argument("--top-k", type=int, default=3, help="Top K recommendations")
    parser.add_argument("--list-only", action="store_true", help="Only list available styles")
    args = parser.parse_args()

    content = args.content
    if args.content_file and args.content_file.exists():
        content = read_text(args.content_file)

    profiles = list_profiles(args.styles_dir)
    if not profiles:
        print("未发现可用风格文件（styles/*.md）。")
        return

    print("=== 可用风格 ===")
    for p in profiles:
        summary = p.summary or "（无摘要）"
        print(f"- {p.name}: {summary}")

    if args.list_only:
        return

    tokens = normalize_tokens(content)
    scored = []
    for p in profiles:
        s, breakdown, reasons = score_profile(p, tokens, content, args.article_type.strip())
        scored.append((s, p, breakdown, reasons))
    scored.sort(key=lambda x: x[0], reverse=True)

    print("\n=== 风格推荐 ===")
    for idx, (score, profile, breakdown, reasons) in enumerate(scored[: max(1, args.top_k)], start=1):
        reason_text = "；".join(reasons) if reasons else "基础匹配"
        print(f"{idx}. {profile.name} (总分={score:.1f})")

        # Show score breakdown
        if breakdown:
            breakdown_parts = []
            for key, value in breakdown.items():
                key_map = {
                    "title_match": "标题",
                    "keyword_match": "关键词",
                    "type_match": "类型",
                    "type_hint": "类型相关",
                    "semantic_similarity": "语义",
                    "completeness": "完整度"
                }
                label = key_map.get(key, key)
                breakdown_parts.append(f"{label}={value:.1f}")
            print(f"   得分明细: {' + '.join(breakdown_parts)}")

        print(f"   理由: {reason_text}")
        if profile.tone:
            print(f"   语气: {profile.tone}")
        if profile.structure:
            print(f"   结构: {profile.structure}")


if __name__ == "__main__":
    main()
