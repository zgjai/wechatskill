#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publish_wechat.py — 微信公众号草稿箱上传工具 (轻量级入口)

功能：
  1. 读取 Markdown 文章 + 配图
  2. Markdown → 微信兼容 HTML（内联 CSS）
  3. 上传封面图（永久素材）+ 正文图片（uploadimg）
  4. 推送草稿箱

用法：
  # 完整参数
  python scripts/publish_wechat.py \
    --article outputs/犀利派/2026-03-03-干货-时间管理/article.md \
    --title "时间管理的5个底层逻辑" \
    --cover outputs/犀利派/2026-03-03-干货-时间管理/images/图片_1.png \
    --digest "你以为的时间管理，可能从第一步就错了"

  # 最小参数
  python scripts/publish_wechat.py \
    --article outputs/默认风格/2026-03-03-干货-时间管理/article.md \
    --title "时间管理的5个底层逻辑"

  # 仅校验配置
  python scripts/publish_wechat.py --validate

  # 本地预览
  python scripts/publish_wechat.py --article article.md --preview
"""

from wechat.cli import main

if __name__ == "__main__":
    main()
