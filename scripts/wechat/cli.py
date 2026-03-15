#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cli.py — 命令行接口入口

职责:
  - 解析命令行参数 (argparse)
  - 调用核心功能函数 (publish_to_wechat, preview_article, 配置校验)
  - 输出结果摘要和错误提示
"""

import sys
import json
import argparse
import webbrowser
from pathlib import Path

# Windows 终端 UTF-8 兼容
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from .config import WechatConfig, ConfigError
from .publisher import publish_to_wechat, preview_article, WechatPublishError


def main():
    parser = argparse.ArgumentParser(description="微信公众号草稿箱上传工具")
    parser.add_argument("--article", help="Markdown 文件路径")
    parser.add_argument("--title", help="文章标题")
    parser.add_argument("--cover", default="", help="封面图路径（可选，默认自动查找）")
    parser.add_argument("--digest", default="", help="文章摘要（可选，≤120字）")
    parser.add_argument("--author", default="", help="作者（可选）")
    parser.add_argument("--config", default=None, help="配置文件路径（可选）")
    parser.add_argument("--validate", action="store_true", help="仅校验配置")
    parser.add_argument("--preview", action="store_true", help="本地预览（生成 HTML 并在浏览器中打开，无需微信凭证）")

    args = parser.parse_args()

    if args.validate:
        print("🔍 校验配置...")
        try:
            config = WechatConfig(args.config)
            config.load()
            config.validate()
            print("✅ 配置校验通过")
            print(f"  appid: {config.get('appid')[:8]}...")
            print(f"  author: {config.get('default_author') or '(未设置)'}")
        except (ConfigError, WechatPublishError) as e:
            print(f"❌ 配置校验失败：{e}")
            sys.exit(1)
        return

    if args.preview:
        if not args.article:
            parser.error("预览模式需要提供 --article 参数")
        html_path = preview_article(args.article, title=args.title or "")
        print(f"✅ 预览文件已生成：{html_path}")
        # 在浏览器中打开
        webbrowser.open(Path(html_path).resolve().as_uri())
        print("🌐 已在浏览器中打开预览")
        return

    if not args.article or not args.title:
        parser.error("请提供 --article 和 --title 参数")

    result = publish_to_wechat(
        article_md_path=args.article,
        title=args.title,
        digest=args.digest,
        cover_image_path=args.cover,
        author=args.author,
        config_path=args.config,
    )

    # 输出结果摘要
    print("\n" + "=" * 50)
    if result["status"] == "success":
        print("📤 上传成功！")
        print(f"  标题：{result['title']}")
        print(f"  封面图：{'✅' if result['cover_uploaded'] else '❌'}")
        print(f"  正文配图：{result['images_uploaded']} 张上传成功")
        print(f"  草稿ID：{result['media_id']}")
        print(f"\n👉 请前往「微信公众平台 → 草稿箱」查看并发布")
    else:
        print("📤 上传失败")
        for err in result["errors"]:
            print(f"  ❌ {err}")
        print("\n常见问题排查：")
        print("  1. appid/appsecret 错误 → 检查 config/wechat.yaml")
        print("  2. IP 不在白名单 → 微信公众平台 → 开发 → 基本配置 → IP白名单")
        print("  3. 封面图过大 → 自动压缩失败时，手动调整图片大小")
        print("  4. access_token 过期 → 系统会自动刷新，如仍失败请稍后重试")
        sys.exit(1)

    # 输出 JSON 结果供程序调用
    print(f"\n[JSON] {json.dumps(result, ensure_ascii=False)}")


if __name__ == "__main__":
    main()
