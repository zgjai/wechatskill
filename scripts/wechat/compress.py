#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compress.py — 图片压缩工具

职责:
  - 封面图压缩 (≤64KB, 9:5 比例裁剪, 目标尺寸 900x500)
  - 正文图片压缩 (≤1MB, 保持原格式优先, 超标则转 JPEG)
"""

import io
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("[ERROR] 缺少 Pillow 依赖，请运行: pip install Pillow")
    import sys
    sys.exit(1)


class UploadError(Exception):
    """上传错误"""
    pass


class ImageCompressor:
    """封面图和正文图压缩"""

    @staticmethod
    def compress_cover(
        input_path: str,
        max_kb: int = 64,
        target_width: int = 900,
        target_height: int = 500,
        initial_quality: int = 85,
    ) -> bytes:
        """
        压缩封面图至微信限制以内（≤ 64KB）

        Returns:
            压缩后的图片字节数据（JPEG 格式）
        """
        img = Image.open(input_path)

        # 转换为 RGB（去除 alpha 通道）
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")

        # 1. 裁剪到目标比例（居中裁剪）
        target_ratio = target_width / target_height
        img_ratio = img.width / img.height

        if img_ratio > target_ratio:
            # 图片更宽，裁剪两侧
            new_width = int(img.height * target_ratio)
            offset = (img.width - new_width) // 2
            img = img.crop((offset, 0, offset + new_width, img.height))
        elif img_ratio < target_ratio:
            # 图片更高，裁剪上下
            new_height = int(img.width / target_ratio)
            offset = (img.height - new_height) // 2
            img = img.crop((0, offset, img.width, offset + new_height))

        # 2. 缩放到目标尺寸
        img = img.resize((target_width, target_height), Image.LANCZOS)

        # 3. quality 递减直到文件 ≤ max_kb
        max_bytes = max_kb * 1024
        quality = initial_quality

        while quality >= 10:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue()
            quality -= 5

        # 4. quality=10 仍超标 → 进一步缩小尺寸
        for scale in (0.8, 0.6, 0.5, 0.4):
            w = int(target_width * scale)
            h = int(target_height * scale)
            small = img.resize((w, h), Image.LANCZOS)
            buf = io.BytesIO()
            small.save(buf, format="JPEG", quality=10, optimize=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue()

        raise UploadError(f"封面图压缩失败：无法将图片压缩到 {max_kb}KB 以内")

    @staticmethod
    def compress_content_image(input_path: str, max_kb: int = 1024) -> bytes:
        """
        压缩正文配图至 ≤ 1MB

        Returns:
            压缩后的图片字节数据
        """
        img = Image.open(input_path)
        img_format = "JPEG"
        suffix = Path(input_path).suffix.lower()

        # PNG 保持 PNG 格式
        if suffix == ".png":
            img_format = "PNG"

        # 转换模式
        if img_format == "JPEG" and img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")

        max_bytes = max_kb * 1024

        # 先试原图
        buf = io.BytesIO()
        if img_format == "JPEG":
            img.save(buf, format="JPEG", quality=90, optimize=True)
        else:
            img.save(buf, format="PNG", optimize=True)

        if buf.tell() <= max_bytes:
            return buf.getvalue()

        # 需要压缩 → 统一转 JPEG
        if img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")

        quality = 85
        while quality >= 20:
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality, optimize=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue()
            quality -= 10

        # 缩小尺寸
        for scale in (0.75, 0.5, 0.4):
            w = int(img.width * scale)
            h = int(img.height * scale)
            small = img.resize((w, h), Image.LANCZOS)
            buf = io.BytesIO()
            small.save(buf, format="JPEG", quality=30, optimize=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue()

        raise UploadError(f"正文图片压缩失败：无法将 {input_path} 压缩到 {max_kb}KB 以内")
