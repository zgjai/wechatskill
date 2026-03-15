"""Unit tests for scripts/article_output_formatter.py"""

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from article_output_formatter import (
    detect_title,
    detect_summary,
    detect_tags,
    extract_sections,
    check_article_completeness,
    to_wechat_plain,
)


class TestDetectTitle:
    """Test detect_title function."""
    
    def test_markdown_heading(self):
        lines = ["# 这是标题", "正文内容"]
        title = detect_title(lines)
        assert title == "这是标题"
    
    def test_double_hash_heading(self):
        lines = ["## 文章标题", "内容"]
        title = detect_title(lines)
        assert title == "文章标题"
    
    def test_title_colon_format(self):
        lines = ["标题：这是真正的标题", "内容"]
        title = detect_title(lines)
        assert title == "这是真正的标题"
    
    def test_chinese_title_prefix(self):
        lines = ["文章标题: 测试标题", "内容"]
        title = detect_title(lines)
        assert title == "测试标题"
    
    def test_fallback_first_line(self):
        lines = ["这是第一行", "这是第二行"]
        title = detect_title(lines)
        assert title == "这是第一行"
    
    def test_skip_empty_lines(self):
        lines = ["", "  ", "# 真正的标题"]
        title = detect_title(lines)
        assert title == "真正的标题"


class TestDetectSummary:
    """Test detect_summary function."""
    
    def test_explicit_summary(self):
        text = """# 标题
摘要：这是文章的摘要内容

正文开始
"""
        summary = detect_summary(text)
        assert "摘要" in summary or "摘要内容" in summary
    
    def test_summary_with_english_keyword(self):
        text = """# Title
Summary: This is the summary

Content
"""
        summary = detect_summary(text)
        assert "summary" in summary.lower()
    
    def test_first_paragraph_fallback(self):
        text = """# 标题

这是第一段内容，应该被识别为摘要。

这是第二段。
"""
        summary = detect_summary(text)
        assert "第一段" in summary
    
    def test_skip_meta_fields(self):
        text = """# 标题
标签：测试

这是真正的摘要段落。
"""
        summary = detect_summary(text)
        assert "真正的摘要" in summary
    
    def test_length_limit(self):
        long_text = "这是一个很长的摘要内容" * 20
        text = f"# 标题\n\n{long_text}"
        summary = detect_summary(text)
        assert len(summary) <= 120


class TestDetectTags:
    """Test detect_tags function."""
    
    def test_chinese_tags(self):
        text = "关键词标签：技术，编程，Python"
        tags = detect_tags(text)
        assert "技术" in tags
        assert "编程" in tags
        assert "Python" in tags
    
    def test_english_tags(self):
        text = "Tags: machine learning, AI, deep learning"
        tags = detect_tags(text)
        assert len(tags) > 0
    
    def test_hashtag_format(self):
        text = "标签: #机器学习 #深度学习 #AI"
        tags = detect_tags(text)
        assert "机器学习" in tags
        assert "深度学习" in tags
    
    def test_limit_to_8_tags(self):
        text = "标签: tag1, tag2, tag3, tag4, tag5, tag6, tag7, tag8, tag9, tag10"
        tags = detect_tags(text)
        assert len(tags) <= 8
    
    def test_no_tags(self):
        text = "没有标签的文本"
        tags = detect_tags(text)
        assert tags == []


class TestExtractSections:
    """Test extract_sections function."""
    
    def test_markdown_sections(self):
        lines = [
            "# 标题",
            "前言内容",
            "## 第一部分",
            "第一部分内容",
            "### 子部分",
            "子部分内容"
        ]
        sections = extract_sections(lines)
        assert len(sections) >= 2
        assert any(s["heading"] == "第一部分" for s in sections)
    
    def test_numbered_sections(self):
        lines = [
            "正文",
            "一、第一部分",
            "内容一",
            "二、第二部分",
            "内容二"
        ]
        sections = extract_sections(lines)
        assert len(sections) >= 2
        assert any("第一部分" in s["heading"] for s in sections)
    
    def test_numeric_numbered_sections(self):
        lines = [
            "1. 第一点",
            "内容",
            "2. 第二点",
            "内容"
        ]
        sections = extract_sections(lines)
        assert len(sections) >= 2
    
    def test_content_preservation(self):
        lines = [
            "## 部分一",
            "这是内容",
            "多行内容"
        ]
        sections = extract_sections(lines)
        assert any("这是内容" in s["content"] for s in sections)


class TestCheckArticleCompleteness:
    """Test check_article_completeness function."""
    
    def test_complete_article(self):
        content = "这是一篇完整的文章内容很长。\n\n" * 15  # Ensure enough length and paragraphs
        title = "标题"
        summary = "摘要"
        sections = [
            {"heading": "Part 1", "content": "content"},
            {"heading": "Part 2", "content": "content"}
        ]

        result = check_article_completeness(content, title, summary, sections)
        assert result["has_title"] is True
        assert result["has_summary"] is True
        assert result["has_sections"] is True
        assert result["min_length"] is True
        assert result["has_paragraphs"] is True
        assert result["is_complete"] is True
    
    def test_missing_title(self):
        content = "内容" * 50
        result = check_article_completeness(content, "", "摘要", [{"heading": "h", "content": "c"}])
        assert result["has_title"] is False
        assert result["is_complete"] is False
        assert "标题" in result["issues"]
    
    def test_missing_summary(self):
        content = "内容" * 50
        result = check_article_completeness(content, "标题", "", [{"heading": "h", "content": "c"}])
        assert result["has_summary"] is False
        assert "摘要" in result["issues"]
    
    def test_insufficient_sections(self):
        content = "内容" * 50
        sections = [{"heading": "Only one", "content": "content"}]
        result = check_article_completeness(content, "标题", "摘要", sections)
        assert result["has_sections"] is False
        assert "章节" in result["issues"]
    
    def test_short_content(self):
        content = "太短"
        result = check_article_completeness(content, "标题", "摘要", [])
        assert result["min_length"] is False
        assert "长度不足" in result["issues"]


class TestToWechatPlain:
    """Test to_wechat_plain function."""
    
    def test_remove_markdown_headings(self):
        text = "# 标题\n## 子标题\n内容"
        result = to_wechat_plain(text)
        assert "#" not in result
        assert "标题" in result
        assert "子标题" in result
    
    def test_convert_bullet_points(self):
        text = "- 项目一\n- 项目二\n* 项目三"
        result = to_wechat_plain(text)
        assert "•" in result
    
    def test_remove_bold_markers(self):
        text = "这是**粗体**文本和__另一个粗体__"
        result = to_wechat_plain(text)
        assert "**" not in result
        assert "__" not in result
        assert "粗体" in result
    
    def test_remove_inline_code(self):
        text = "这是`代码`示例"
        result = to_wechat_plain(text)
        assert "`" not in result
        assert "代码" in result
    
    def test_code_block_handling(self):
        text = """普通文本
```python
def test():
    pass
```
更多文本"""
        result = to_wechat_plain(text)
        assert "```" not in result
        assert "def test():" in result
    
    def test_preserve_empty_lines(self):
        text = "段落一\n\n段落二"
        result = to_wechat_plain(text)
        assert "\n\n" in result
    
    def test_remove_blockquote_markers(self):
        text = "> 引用文本\n普通文本"
        result = to_wechat_plain(text)
        assert ">" not in result
        assert "引用文本" in result
