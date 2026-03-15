#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
converter.py — Markdown 转微信兼容 HTML

职责:
  - Markdown → HTML 转换 (使用 mistune)
  - 应用微信公众号排版 CSS 样式
  - 内联 CSS (使用 premailer)
  - 扫描并上传 Markdown 中的图片引用, 替换为微信 URL
"""

import re
from pathlib import Path
from typing import Optional

try:
    import mistune
except ImportError:
    print("[ERROR] 缺少 mistune 依赖，请运行: pip install mistune")
    import sys
    sys.exit(1)

try:
    import premailer
except ImportError:
    print("[ERROR] 缺少 premailer 依赖，请运行: pip install premailer")
    import sys
    sys.exit(1)

from .compress import ImageCompressor


class UploadError(Exception):
    """上传错误"""
    pass


# 微信排版 CSS 模板（参照 rules/formatting.md）
WECHAT_CSS = """\
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                 "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    line-height: 1.8;
    color: #3f3f3f;
    font-size: 15px;
}
h1 {
    font-size: 22px;
    font-weight: bold;
    color: #333;
    margin: 24px 0 16px;
    line-height: 1.4;
}
h2 {
    font-size: 18px;
    font-weight: bold;
    color: #333;
    margin: 20px 0 12px;
    line-height: 1.4;
}
h3 {
    font-size: 16px;
    font-weight: bold;
    color: #333;
    margin: 16px 0 8px;
    line-height: 1.4;
}
p {
    font-size: 15px;
    color: #3f3f3f;
    line-height: 1.8;
    margin: 0 0 16px;
}
blockquote {
    border-left: 3px solid #ddd;
    padding: 8px 16px;
    color: #666;
    margin: 16px 0;
    background: #f9f9f9;
}
strong {
    font-weight: bold;
    color: #333;
}
em {
    font-style: italic;
}
img {
    max-width: 100%;
    height: auto;
    margin: 16px auto;
    display: block;
}
ul, ol {
    padding-left: 24px;
    margin: 8px 0 16px;
}
li {
    font-size: 15px;
    color: #3f3f3f;
    line-height: 1.8;
    margin: 4px 0;
}
hr {
    border: none;
    border-top: 1px solid #eee;
    margin: 24px 0;
}
a {
    color: #576b95;
    text-decoration: none;
}
code {
    background: #f5f5f5;
    padding: 2px 6px;
    border-radius: 3px;
    font-size: 14px;
    color: #c7254e;
}
pre {
    background: #f5f5f5;
    padding: 16px;
    border-radius: 6px;
    overflow-x: auto;
}
pre code {
    background: none;
    padding: 0;
    color: #333;
}
"""


class MarkdownToWechatHTML:
    """Markdown → 微信兼容 HTML（内联 CSS）"""

    def __init__(self, uploader=None):
        """
        Args:
            uploader: WechatUploader 实例（可选，不传则不上传图片）
        """
        self.uploader = uploader
        self._image_map = {}  # 本地路径 → 微信 URL

    def convert(self, md_content: str, base_dir: str = "") -> str:
        """
        完整转换流程

        Args:
            md_content: Markdown 文本
            base_dir: Markdown 文件所在目录（用于解析相对图片路径）

        Returns:
            微信兼容的 HTML（内联 CSS）
        """
        # 1. 提取并上传图片
        md_content = self._upload_images(md_content, base_dir)

        # 2. Markdown → HTML
        html = mistune.html(md_content)

        # 3. 套入 CSS 模板
        full_html = f"""\
<html>
<head>
<style>
{WECHAT_CSS}
</style>
</head>
<body>
{html}
</body>
</html>
"""

        # 4. premailer 内联化
        inlined = premailer.transform(
            full_html,
            remove_classes=True,
            strip_important=True,
            keep_style_tags=False,
        )

        # 5. 提取 body 内容
        body_match = re.search(r"<body[^>]*>(.*?)</body>", inlined, re.DOTALL)
        if body_match:
            return body_match.group(1).strip()

        return inlined

    def _upload_images(self, md_content: str, base_dir: str) -> str:
        """扫描 Markdown 中的图片引用，上传到微信并替换 URL"""
        if not self.uploader:
            return md_content

        # 匹配 ![alt](path)
        img_pattern = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")

        def replace_image(match):
            alt = match.group(1)
            img_path = match.group(2)

            # 已经是 URL，不处理
            if img_path.startswith(("http://", "https://")):
                return match.group(0)

            # 解析本地路径
            if base_dir:
                full_path = Path(base_dir) / img_path
            else:
                full_path = Path(img_path)

            if not full_path.exists():
                print(f"  [WARN] 图片不存在，跳过：{full_path}")
                return match.group(0)

            # 检查缓存
            path_key = str(full_path.resolve())
            if path_key in self._image_map:
                return f"![{alt}]({self._image_map[path_key]})"

            # 压缩并上传
            try:
                filename = full_path.name
                image_data = ImageCompressor.compress_content_image(str(full_path))
                wechat_url = self.uploader.upload_content_image(
                    image_data, filename=filename
                )
                self._image_map[path_key] = wechat_url
                print(f"  [OK] 图片上传成功：{filename}")
                return f"![{alt}]({wechat_url})"
            except (UploadError, Exception) as e:
                print(f"  [FAIL] 图片上传失败：{full_path} - {e}")
                return f"![{alt}]({img_path})"

        return img_pattern.sub(replace_image, md_content)

    def get_uploaded_count(self) -> int:
        return len(self._image_map)
