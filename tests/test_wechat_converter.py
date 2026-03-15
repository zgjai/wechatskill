#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_wechat_converter.py — 测试 MarkdownToWechatHTML 模块

测试覆盖:
  - Markdown → HTML 转换
  - CSS 内联
  - 图片引用提取
  - 图片上传（mock）
  - 异常处理
"""

import re
import pytest
from pathlib import Path
from unittest.mock import Mock, patch
import sys

# 添加 scripts 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from wechat.converter import MarkdownToWechatHTML, WECHAT_CSS


class TestMarkdownToWechatHTML:
    """测试 MarkdownToWechatHTML 类"""

    def test_convert_basic_markdown(self):
        """测试基本 Markdown 转换（标题、段落、加粗等）"""
        converter = MarkdownToWechatHTML()
        md_content = """\
# 一级标题

这是一段**加粗**的文字，还有*斜体*。

## 二级标题

这是另一段文字。
"""

        html = converter.convert(md_content)

        # 验证基本元素
        assert "<h1" in html
        assert "一级标题" in html
        assert "<h2" in html
        assert "二级标题" in html
        assert ("<strong>" in html or "font-weight: bold" in html or "font-weight:bold" in html)
        assert ("<em>" in html or "font-style: italic" in html or "font-style:italic" in html)

    def test_convert_with_inline_css(self):
        """测试 CSS 内联化"""
        converter = MarkdownToWechatHTML()
        md_content = "# 标题\n\n这是段落。"

        html = converter.convert(md_content)

        # 验证 CSS 已内联（应包含 style 属性）
        assert 'style="' in html
        # 验证没有 <style> 标签（已被内联）
        assert "<style>" not in html

    def test_convert_code_block(self):
        """测试代码块转换"""
        converter = MarkdownToWechatHTML()
        md_content = """\
这是代码：

```python
def hello():
    print("Hello World")
```
"""

        html = converter.convert(md_content)

        assert ("<pre" in html or "<code" in html)
        assert "hello" in html

    def test_convert_list(self):
        """测试列表转换"""
        converter = MarkdownToWechatHTML()
        md_content = """\
- 项目 1
- 项目 2
- 项目 3
"""

        html = converter.convert(md_content)

        assert ("<ul" in html or "<li" in html)
        assert "项目 1" in html

    def test_convert_blockquote(self):
        """测试引用块转换"""
        converter = MarkdownToWechatHTML()
        md_content = "> 这是一条引用"

        html = converter.convert(md_content)

        assert "<blockquote>" in html or "border-left" in html
        assert "这是一条引用" in html

    def test_upload_images_no_uploader(self, temp_dir):
        """测试无 uploader 时图片不上传"""
        converter = MarkdownToWechatHTML(uploader=None)
        md_content = "![图片](images/test.png)"

        # 创建图片文件
        img_dir = temp_dir / "images"
        img_dir.mkdir()
        (img_dir / "test.png").write_text("fake image", encoding="utf-8")

        result = converter._upload_images(md_content, str(temp_dir))

        # 图片路径应保持不变
        assert "![图片](images/test.png)" in result

    def test_upload_images_with_uploader(self, temp_dir):
        """测试有 uploader 时图片上传"""
        # Mock uploader
        mock_uploader = Mock()
        mock_uploader.upload_content_image.return_value = "https://wechat.com/uploaded_image.jpg"

        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        # 创建图片文件
        img_dir = temp_dir / "images"
        img_dir.mkdir()
        img_path = img_dir / "test.jpg"

        # 创建真实图片（使用 PIL）
        from PIL import Image

        img = Image.new("RGB", (100, 100), color="red")
        img.save(img_path, format="JPEG")

        md_content = "![测试图片](images/test.jpg)"

        with patch("wechat.converter.ImageCompressor.compress_content_image") as mock_compress:
            mock_compress.return_value = b"compressed_image_data"

            result = converter._upload_images(md_content, str(temp_dir))

            # 验证图片路径已替换为微信 URL
            assert "https://wechat.com/uploaded_image.jpg" in result
            assert "images/test.jpg" not in result

            # 验证调用了压缩和上传
            mock_compress.assert_called_once()
            mock_uploader.upload_content_image.assert_called_once()

    def test_upload_images_skip_http_urls(self):
        """测试跳过 HTTP/HTTPS URL（不上传）"""
        mock_uploader = Mock()
        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        md_content = "![图片](https://example.com/image.jpg)"

        result = converter._upload_images(md_content, "")

        # HTTP URL 应保持不变
        assert "https://example.com/image.jpg" in result
        mock_uploader.upload_content_image.assert_not_called()

    def test_upload_images_file_not_exists(self, temp_dir, capsys):
        """测试图片文件不存在时的处理"""
        mock_uploader = Mock()
        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        md_content = "![图片](images/nonexistent.jpg)"

        result = converter._upload_images(md_content, str(temp_dir))

        # 图片路径应保持不变
        assert "images/nonexistent.jpg" in result

        # 验证输出警告信息
        captured = capsys.readouterr()
        assert "WARN" in captured.out or "跳过" in captured.out

    def test_upload_images_caching(self, temp_dir):
        """测试图片上传缓存（同一图片不重复上传）"""
        mock_uploader = Mock()
        mock_uploader.upload_content_image.return_value = "https://wechat.com/cached_image.jpg"

        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        # 创建图片
        img_dir = temp_dir / "images"
        img_dir.mkdir()
        img_path = img_dir / "test.jpg"

        from PIL import Image

        img = Image.new("RGB", (100, 100), color="blue")
        img.save(img_path, format="JPEG")

        # Markdown 中引用同一图片两次
        md_content = """\
![图片1](images/test.jpg)

![图片2](images/test.jpg)
"""

        with patch("wechat.converter.ImageCompressor.compress_content_image") as mock_compress:
            mock_compress.return_value = b"compressed_data"

            result = converter._upload_images(md_content, str(temp_dir))

            # 验证图片只上传一次
            assert mock_uploader.upload_content_image.call_count == 1

            # 验证两处引用都已替换
            assert result.count("https://wechat.com/cached_image.jpg") == 2

    def test_get_uploaded_count(self, temp_dir):
        """测试获取已上传图片数量"""
        mock_uploader = Mock()
        mock_uploader.upload_content_image.return_value = "https://wechat.com/img.jpg"

        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        assert converter.get_uploaded_count() == 0

        # 创建图片
        img_dir = temp_dir / "images"
        img_dir.mkdir()

        from PIL import Image

        for i in range(3):
            img_path = img_dir / f"test{i}.jpg"
            img = Image.new("RGB", (100, 100), color="red")
            img.save(img_path, format="JPEG")

        md_content = """\
![图1](images/test0.jpg)
![图2](images/test1.jpg)
![图3](images/test2.jpg)
"""

        with patch("wechat.converter.ImageCompressor.compress_content_image") as mock_compress:
            mock_compress.return_value = b"data"
            converter._upload_images(md_content, str(temp_dir))

        assert converter.get_uploaded_count() == 3

    def test_convert_full_pipeline(self, temp_dir):
        """测试完整转换流程（Markdown → HTML + 图片上传）"""
        mock_uploader = Mock()
        mock_uploader.upload_content_image.return_value = "https://wechat.com/uploaded.jpg"

        converter = MarkdownToWechatHTML(uploader=mock_uploader)

        # 创建测试图片
        img_dir = temp_dir / "images"
        img_dir.mkdir()
        img_path = img_dir / "test.jpg"

        from PIL import Image

        img = Image.new("RGB", (200, 150), color="green")
        img.save(img_path, format="JPEG")

        md_content = """\
# 测试文章

这是一段文字。

![测试图片](images/test.jpg)

- 列表项 1
- 列表项 2
"""

        with patch("wechat.converter.ImageCompressor.compress_content_image") as mock_compress:
            mock_compress.return_value = b"compressed"

            html = converter.convert(md_content, str(temp_dir))

            # 验证 HTML 结构
            assert "<h1" in html
            assert "测试文章" in html
            assert "<img" in html
            assert "https://wechat.com/uploaded.jpg" in html
            assert ("<ul" in html or "<li" in html)

            # 验证 CSS 已内联
            assert 'style="' in html

            # 验证没有 <html> 和 <body> 标签（只返回 body 内容）
            assert not html.strip().startswith("<html>")
