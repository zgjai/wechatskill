#!/usr/bin/env python3
"""Shared helpers for scripts."""

from __future__ import annotations

import json
import re
from pathlib import Path


def read_text(path: Path) -> str:
    """Read text file with automatic encoding detection."""
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("unknown", b"", 0, 1, f"Cannot decode file: {path}")


def safe_json_parse(text: str) -> dict | list | None:
    """
    Safely parse JSON from text with fallback strategies.

    Strategies:
    1. Direct JSON parse
    2. Extract JSON block from markdown code fence
    3. Extract JSON object/array using regex
    """
    # Strategy 1: Direct parse
    try:
        return json.loads(text.strip())
    except (json.JSONDecodeError, ValueError):
        pass

    # Strategy 2: Extract from markdown code fence
    code_fence_match = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.DOTALL | re.IGNORECASE)
    if code_fence_match:
        try:
            return json.loads(code_fence_match.group(1).strip())
        except (json.JSONDecodeError, ValueError):
            pass

    # Strategy 3: Extract JSON object or array
    json_object_match = re.search(r"\{.*\}", text, re.DOTALL)
    if json_object_match:
        try:
            return json.loads(json_object_match.group(0))
        except (json.JSONDecodeError, ValueError):
            pass

    json_array_match = re.search(r"\[.*\]", text, re.DOTALL)
    if json_array_match:
        try:
            return json.loads(json_array_match.group(0))
        except (json.JSONDecodeError, ValueError):
            pass

    return None


def find_project_root(start_path: Path | None = None, markers: list[str] | None = None) -> Path | None:
    """
    Find project root by searching for marker files/directories upward.

    Args:
        start_path: Starting directory (default: current working directory)
        markers: List of marker files/dirs (default: common project markers)

    Returns:
        Path to project root, or None if not found
    """
    if start_path is None:
        start_path = Path.cwd()
    if not start_path.is_dir():
        start_path = start_path.parent

    if markers is None:
        markers = [
            ".git",
            "pyproject.toml",
            "setup.py",
            "package.json",
            "Cargo.toml",
            "go.mod",
            ".project_root",
        ]

    current = start_path.resolve()
    while current != current.parent:
        for marker in markers:
            if (current / marker).exists():
                return current
        current = current.parent

    return None


def resolve_config_path(name: str, search_dirs: list[Path] | None = None) -> Path | None:
    """
    Resolve configuration file path by searching in multiple locations.

    Args:
        name: Config file name (e.g., "config.yaml", ".env")
        search_dirs: Directories to search (default: project root, current dir, home)

    Returns:
        Path to config file, or None if not found
    """
    if search_dirs is None:
        search_dirs = []
        # Try project root
        project_root = find_project_root()
        if project_root:
            search_dirs.append(project_root)
        # Try current directory
        search_dirs.append(Path.cwd())
        # Try home directory
        search_dirs.append(Path.home())

    for directory in search_dirs:
        candidate = directory / name
        if candidate.exists() and candidate.is_file():
            return candidate

    return None


def truncate_text(text: str, max_len: int, suffix: str = "...") -> str:
    """
    Safely truncate text without breaking multi-byte characters.

    Args:
        text: Text to truncate
        max_len: Maximum length (in characters)
        suffix: Suffix to append when truncated

    Returns:
        Truncated text
    """
    if len(text) <= max_len:
        return text

    # Reserve space for suffix
    effective_len = max_len - len(suffix)
    if effective_len <= 0:
        return suffix[:max_len]

    # Truncate and add suffix
    truncated = text[:effective_len]

    # For multi-byte safety: try to encode and decode
    # If the last character is broken, remove it
    try:
        truncated.encode("utf-8")
    except UnicodeEncodeError:
        truncated = truncated[:-1]

    return truncated + suffix


def normalize_path(path: str | Path) -> Path:
    """
    Normalize path: expand user, resolve relative paths, handle Path objects.

    Args:
        path: Path string or Path object

    Returns:
        Absolute resolved Path
    """
    if isinstance(path, str):
        path = Path(path)
    return path.expanduser().resolve()


def ensure_dir(path: Path, mode: int = 0o755) -> Path:
    """
    Ensure directory exists, create if needed.

    Args:
        path: Directory path
        mode: Permission mode (default: 0o755)

    Returns:
        The directory path
    """
    path.mkdir(parents=True, exist_ok=True, mode=mode)
    return path


def parse_score_from_text(text: str, patterns: list[str] | None = None) -> float | None:
    """
    Parse numeric score from text using multiple fallback patterns.

    Args:
        text: Text containing score
        patterns: List of regex patterns (default: common score patterns)

    Returns:
        Extracted score, or None if not found
    """
    if patterns is None:
        patterns = [
            r"score[:\s=]+(\d+(?:\.\d+)?)",
            r"评分[：:]\s*(\d+(?:\.\d+)?)",
            r"得分[：:]\s*(\d+(?:\.\d+)?)",
            r"(\d+(?:\.\d+)?)\s*分",
            r"(\d+(?:\.\d+)?)/100",
            r"(\d+(?:\.\d+)?)\s*points?",
        ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except (ValueError, IndexError):
                continue

    # Fallback: try to find any float number
    float_match = re.search(r"\b(\d+(?:\.\d+)?)\b", text)
    if float_match:
        try:
            return float(float_match.group(1))
        except ValueError:
            pass

    return None
