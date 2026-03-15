#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publisher.py — 微信草稿箱发布和本地预览

职责:
  - 创建草稿 (DraftPublisher 类)
  - 发布到微信草稿箱入口函数 (publish_to_wechat)
  - 本地预览功能 (preview_article)
"""

import re
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("[ERROR] 缺少 requests 依赖，请运行: pip install requests")
    sys.exit(1)

try:
    import mistune
except ImportError:
    print("[ERROR] 缺少 mistune 依赖，请运行: pip install mistune")
    sys.exit(1)

from .config import WechatConfig, ConfigError
from .auth import WechatAuth, AuthError
from .compress import ImageCompressor, UploadError
from .uploader import WechatUploader
from .converter import MarkdownToWechatHTML, WECHAT_CSS


class WechatPublishError(Exception):
    """微信发布相关异常基类"""
    pass


class DraftPublisher:
    """微信草稿箱推送"""

    DRAFT_URL = "https://api.weixin.qq.com/cgi-bin/draft/add"
    TOKEN_REFRESH_ERRCODES = {40001, 42001}

    def __init__(self, auth):
        """
        Args:
            auth: WechatAuth 实例
        """
        self.auth = auth

    def create_draft(
        self,
        title: str,
        content: str,
        thumb_media_id: str,
        author: str = "",
        digest: str = "",
    ) -> str:
        """
        创建草稿

        Args:
            title: 文章标题
            content: HTML 正文（内联 CSS）
            thumb_media_id: 封面图的 media_id
            author: 作者
            digest: 摘要（≤120字）

        Returns:
            草稿的 media_id
        """
        # 摘要截断到 120 字
        if digest and len(digest) > 120:
            digest = digest[:117] + "..."

        article = {
            "title": title,
            "content": content,
            "thumb_media_id": thumb_media_id,
        }
        if author:
            article["author"] = author
        if digest:
            article["digest"] = digest

        payload = {"articles": [article]}

        data = {}
        for attempt in range(2):
            token = self.auth.get_token()
            url = f"{self.DRAFT_URL}?access_token={token}"
            try:
                resp = requests.post(url, json=payload, timeout=30)
                resp.raise_for_status()
                data = resp.json()
            except requests.RequestException as e:
                raise WechatPublishError(f"创建草稿请求失败：{e}")
            errcode = data.get("errcode")
            if errcode in self.TOKEN_REFRESH_ERRCODES and attempt == 0:
                self.auth.clear_cache()
                continue
            break

        if "errcode" in data and data["errcode"] != 0:
            raise WechatPublishError(
                f"创建草稿失败 [{data['errcode']}]: {data.get('errmsg', '')}"
            )

        media_id = data.get("media_id")
        if not media_id:
            raise WechatPublishError(f"创建草稿返回异常：{data}")

        return media_id


# ============================================================
# 入口函数
# ============================================================

def publish_to_wechat(
    article_md_path: str,
    title: str,
    digest: str = "",
    cover_image_path: str = "",
    author: str = "",
    config_path: str = None,
) -> dict:
    """
    一键发布到微信草稿箱

    Args:
        article_md_path: Markdown 文件路径
        title: 文章标题
        digest: 摘要（≤120字，不填自动截取）
        cover_image_path: 封面图路径（不填则用第一张配图）
        author: 作者（不填则读 config）
        config_path: 配置文件路径

    Returns:
        {
            "status": "success" / "failed",
            "media_id": "草稿media_id",
            "title": "文章标题",
            "images_uploaded": N,
            "cover_uploaded": True/False,
            "errors": []
        }
    """
    result = {
        "status": "failed",
        "media_id": "",
        "title": title,
        "images_uploaded": 0,
        "cover_uploaded": False,
        "errors": [],
    }

    try:
        # ---- Step 1: 加载配置 ----
        print("📋 加载配置...")
        config = WechatConfig(config_path)
        config.load()
        config.validate()

        if not author:
            author = config.get("default_author", "")

        # ---- Step 2: 获取 access_token ----
        print("🔑 获取 access_token...")
        auth = WechatAuth(config)
        token = auth.get_token()
        print(f"  [OK] access_token 获取成功")

        # ---- Step 3: 读取文章 ----
        print("📖 读取文章...")
        md_path = Path(article_md_path)
        if not md_path.exists():
            raise WechatPublishError(f"文章文件不存在：{article_md_path}")

        # 使用 utils.read_text 的编码逻辑
        for encoding in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                md_content = md_path.read_text(encoding=encoding)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise WechatPublishError(f"无法解码文章文件：{article_md_path}")

        base_dir = str(md_path.parent)

        # ---- Step 4: 自动推断封面图 ----
        if not cover_image_path:
            images_dir = md_path.parent / "images"
            if images_dir.exists():
                for name in ("图片_1.png", "图片_1.jpg", "cover.png", "cover.jpg"):
                    candidate = images_dir / name
                    if candidate.exists():
                        cover_image_path = str(candidate)
                        break

        if not cover_image_path:
            raise WechatPublishError(
                "未找到封面图。请通过 --cover 参数指定，或确保 images/ 目录下有配图。"
            )

        # ---- Step 5: 压缩并上传封面图 ----
        print("🖼️  压缩封面图...")
        cover_data = ImageCompressor.compress_cover(
            cover_image_path,
            max_kb=config.get("cover_max_size_kb", 64),
            target_width=config.get("cover_target_width", 900),
            target_height=config.get("cover_target_height", 500),
            initial_quality=config.get("cover_initial_quality", 85),
        )
        print(f"  [OK] 封面图压缩完成：{len(cover_data) / 1024:.1f}KB")

        print("📤 上传封面图...")
        uploader = WechatUploader(auth)
        thumb_media_id = uploader.upload_thumb(cover_data)
        result["cover_uploaded"] = True
        print(f"  [OK] 封面图上传成功：{thumb_media_id[:20]}...")

        # ---- Step 6: Markdown → HTML（含正文图片上传） ----
        print("📝 转换文章格式...")
        converter = MarkdownToWechatHTML(uploader=uploader)
        html_content = converter.convert(md_content, base_dir)
        result["images_uploaded"] = converter.get_uploaded_count()
        print(f"  [OK] 格式转换完成，{result['images_uploaded']} 张正文图片已上传")

        # ---- Step 7: 自动截取摘要 ----
        if not digest:
            # 从正文提取前 120 字
            text_only = re.sub(r"[#*\[\]()!`>-]", "", md_content)
            text_only = re.sub(r"\s+", " ", text_only).strip()
            digest = text_only[:120]

        # ---- Step 8: 创建草稿 ----
        print("📮 创建草稿...")
        publisher = DraftPublisher(auth)
        media_id = publisher.create_draft(
            title=title,
            content=html_content,
            thumb_media_id=thumb_media_id,
            author=author,
            digest=digest,
        )

        result["status"] = "success"
        result["media_id"] = media_id
        print(f"\n✅ 上传成功！草稿ID：{media_id}")

    except ConfigError as e:
        result["errors"].append(str(e))
        print(f"\n❌ 配置错误：{e}")
    except AuthError as e:
        result["errors"].append(str(e))
        print(f"\n❌ 认证错误：{e}")
    except UploadError as e:
        result["errors"].append(str(e))
        print(f"\n❌ 上传错误：{e}")
    except WechatPublishError as e:
        result["errors"].append(str(e))
        print(f"\n❌ 发布错误：{e}")
    except Exception as e:
        result["errors"].append(str(e))
        print(f"\n❌ 未知错误：{e}")

    return result


# ============================================================
# 本地预览
# ============================================================

def preview_article(article_md_path: str, title: str = "") -> str:
    """
    将 Markdown 文章转为微信兼容 HTML 并保存到本地供预览。
    不需要微信凭证，图片使用本地路径。

    Args:
        article_md_path: Markdown 文件路径
        title: 文章标题（可选，用于 HTML <title>）

    Returns:
        生成的 HTML 文件路径
    """
    md_path = Path(article_md_path)
    if not md_path.exists():
        print(f"❌ 文章文件不存在：{article_md_path}")
        sys.exit(1)

    # 读取文章
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            md_content = md_path.read_text(encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        print(f"❌ 无法解码文章文件：{article_md_path}")
        sys.exit(1)

    base_dir = md_path.parent

    # 自动提取标题
    if not title:
        first_line = md_content.strip().split("\n")[0]
        title = re.sub(r"^#+\s*", "", first_line).strip() or "预览"

    # 将图片相对路径转为绝对路径（file:// 协议，浏览器可直接显示）
    def fix_image_path(match):
        alt = match.group(1)
        img_path = match.group(2)
        if img_path.startswith(("http://", "https://")):
            return match.group(0)
        full_path = (base_dir / img_path).resolve()
        if full_path.exists():
            # file:// URI 在 Windows 上需要三斜线
            file_uri = full_path.as_uri()
            return f"![{alt}]({file_uri})"
        return match.group(0)

    md_content = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", fix_image_path, md_content)

    # Markdown → HTML
    html_body = mistune.html(md_content)

    # 构建完整 HTML（带微信 CSS + 手机宽度模拟）
    full_html = f"""\
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} - 微信预览</title>
<style>
/* ---- 模拟微信公众号阅读环境 ---- */
body {{
    max-width: 680px;
    margin: 0 auto;
    padding: 20px 16px;
    background: #f5f5f5;
}}
.article-container {{
    background: #fff;
    padding: 24px 20px;
    border-radius: 8px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.1);
}}
.preview-banner {{
    background: #07c160;
    color: #fff;
    text-align: center;
    padding: 8px;
    font-size: 13px;
    border-radius: 8px 8px 0 0;
    margin: -24px -20px 20px;
}}

/* ---- 微信排版 CSS ---- */
{WECHAT_CSS}
</style>
</head>
<body>
<div class="article-container">
<div class="preview-banner">微信公众号排版预览（模拟 680px 宽度）</div>
{html_body}
</div>
</body>
</html>
"""

    # 保存到 article 同目录
    html_path = md_path.with_suffix(".preview.html")
    html_path.write_text(full_html, encoding="utf-8")

    return str(html_path)
