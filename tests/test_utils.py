"""Unit tests for scripts/utils.py"""

import json
import tempfile
from pathlib import Path

import pytest

# Add scripts directory to path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from utils import (
    read_text,
    safe_json_parse,
    find_project_root,
    truncate_text,
    parse_score_from_text,
    normalize_path,
    ensure_dir,
)


class TestReadText:
    """Test read_text function with multiple encodings."""
    
    def test_read_utf8(self):
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.txt', delete=False) as f:
            f.write("Hello 世界")
            path = Path(f.name)
        
        try:
            result = read_text(path)
            assert result == "Hello 世界"
        finally:
            path.unlink()
    
    def test_read_utf8_sig(self):
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8-sig', suffix='.txt', delete=False) as f:
            f.write("Hello 世界")
            path = Path(f.name)
        
        try:
            result = read_text(path)
            assert result == "Hello 世界"
        finally:
            path.unlink()
    
    def test_read_gb18030(self):
        # Write file in GB18030 encoding
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.txt', delete=False) as f:
            f.write("你好世界".encode('gb18030'))
            path = Path(f.name)
        
        try:
            result = read_text(path)
            assert "你好世界" in result
        finally:
            path.unlink()


class TestSafeJsonParse:
    """Test safe_json_parse with various formats."""
    
    def test_direct_json_object(self):
        text = '{"key": "value", "number": 42}'
        result = safe_json_parse(text)
        assert result == {"key": "value", "number": 42}
    
    def test_direct_json_array(self):
        text = '[1, 2, 3, "test"]'
        result = safe_json_parse(text)
        assert result == [1, 2, 3, "test"]
    
    def test_markdown_code_block_with_json_marker(self):
        text = '''Here is the data:
```json
{"status": "success", "count": 10}
```
That's it.'''
        result = safe_json_parse(text)
        assert result == {"status": "success", "count": 10}
    
    def test_markdown_code_block_without_marker(self):
        text = '''Some text here
```
{"result": true}
```
More text'''
        result = safe_json_parse(text)
        assert result == {"result": True}
    
    def test_json_object_in_text(self):
        text = 'The response is: {"error": false, "data": "test"} and that\'s all'
        result = safe_json_parse(text)
        assert result == {"error": False, "data": "test"}
    
    def test_json_array_in_text(self):
        text = 'Items: [1, 2, 3] are available'
        result = safe_json_parse(text)
        assert result == [1, 2, 3]
    
    def test_invalid_json_returns_none(self):
        text = 'This is just plain text with no JSON'
        result = safe_json_parse(text)
        assert result is None
    
    def test_malformed_json_returns_none(self):
        text = '{"key": invalid}'
        result = safe_json_parse(text)
        assert result is None


class TestFindProjectRoot:
    """Test find_project_root function."""
    
    def test_find_git_root(self):
        # Start from current file's directory
        start_path = Path(__file__).parent
        result = find_project_root(start_path)
        # Should find .git directory
        assert result is not None
        assert (result / ".git").exists()
    
    def test_custom_markers(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / ".project_root").touch()
            subdir = root / "sub" / "deep"
            subdir.mkdir(parents=True)
            
            result = find_project_root(subdir, markers=[".project_root"])
            assert result == root
    
    def test_no_marker_returns_none(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            subdir = Path(tmpdir) / "deep" / "nested"
            subdir.mkdir(parents=True)
            
            result = find_project_root(subdir, markers=["nonexistent_marker"])
            assert result is None


class TestTruncateText:
    """Test truncate_text function."""
    
    def test_no_truncation_needed(self):
        text = "Short text"
        result = truncate_text(text, 20)
        assert result == "Short text"
    
    def test_basic_truncation(self):
        text = "This is a very long text that needs to be truncated"
        result = truncate_text(text, 20)
        assert len(result) <= 20
        assert result.endswith("...")
    
    def test_multibyte_characters(self):
        text = "这是一个很长的中文文本需要被截断处理"
        result = truncate_text(text, 15)
        assert len(result) <= 15
        assert result.endswith("...")
        # Verify it's valid UTF-8
        result.encode('utf-8')
    
    def test_custom_suffix(self):
        text = "Long text here"
        result = truncate_text(text, 10, suffix=">>")
        assert result.endswith(">>")
        assert len(result) == 10
    
    def test_suffix_longer_than_maxlen(self):
        text = "This is a long text"
        result = truncate_text(text, 5, suffix="......")
        assert len(result) == 5
        assert result == "....."  # suffix[:max_len]


class TestParseScoreFromText:
    """Test parse_score_from_text with various formats."""
    
    def test_score_colon_format(self):
        text = "score: 85.5"
        result = parse_score_from_text(text)
        assert result == 85.5
    
    def test_chinese_score_format(self):
        text = "评分：92"
        result = parse_score_from_text(text)
        assert result == 92.0
    
    def test_chinese_descore_format(self):
        text = "得分: 78.3"
        result = parse_score_from_text(text)
        assert result == 78.3
    
    def test_fen_format(self):
        text = "85.6 分"
        result = parse_score_from_text(text)
        assert result == 85.6
    
    def test_fraction_format(self):
        text = "88/100"
        result = parse_score_from_text(text)
        assert result == 88.0
    
    def test_points_format(self):
        text = "Score: 95.5 points"
        result = parse_score_from_text(text)
        assert result == 95.5
    
    def test_fallback_to_any_float(self):
        text = "The result is 72.4 which is good"
        result = parse_score_from_text(text)
        assert result == 72.4
    
    def test_no_score_returns_none(self):
        text = "No numeric score here"
        result = parse_score_from_text(text)
        assert result is None
    
    def test_custom_patterns(self):
        text = "rating: 4.5"
        patterns = [r"rating:\s*(\d+(?:\.\d+)?)"]
        result = parse_score_from_text(text, patterns)
        assert result == 4.5


class TestNormalizePath:
    """Test normalize_path function."""
    
    def test_string_path(self):
        result = normalize_path("~/test/file.txt")
        assert isinstance(result, Path)
        assert result.is_absolute()
    
    def test_path_object(self):
        p = Path("test/file.txt")
        result = normalize_path(p)
        assert isinstance(result, Path)
        assert result.is_absolute()


class TestEnsureDir:
    """Test ensure_dir function."""
    
    def test_create_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = Path(tmpdir) / "new" / "nested" / "dir"
            result = ensure_dir(new_dir)
            assert result == new_dir
            assert new_dir.exists()
            assert new_dir.is_dir()
    
    def test_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            existing = Path(tmpdir)
            result = ensure_dir(existing)
            assert result == existing
            assert existing.exists()
