#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
uploader.py — 微信图片上传

职责:
  - 上传封面图为永久素材 (thumb)
  - 上传正文图片 (uploadimg, 不占素材配额)
  - token 失效时自动刷新重试
  - 上传失败时指数退避重试
"""

import time

try:
    import requests
except ImportError:
    print("[ERROR] 缺少 requests 依赖，请运行: pip install requests")
    import sys
    sys.exit(1)


class UploadError(Exception):
    """上传错误"""
    pass


class WechatUploader:
    """微信图片上传"""

    MATERIAL_URL = "https://api.weixin.qq.com/cgi-bin/material/add_material"
    UPLOADIMG_URL = "https://api.weixin.qq.com/cgi-bin/media/uploadimg"
    TOKEN_REFRESH_ERRCODES = {40001, 42001}

    def __init__(self, auth):
        """
        Args:
            auth: WechatAuth 实例
        """
        self.auth = auth

    def upload_thumb(self, image_data: bytes, filename: str = "cover.jpg") -> str:
        """
        上传封面图为永久素材

        Args:
            image_data: JPEG 格式的图片字节
            filename: 文件名

        Returns:
            thumb_media_id
        """
        files = {"media": (filename, image_data, "image/jpeg")}
        data = self._post_json_with_token_refresh(
            lambda token: f"{self.MATERIAL_URL}?access_token={token}&type=thumb",
            files,
            op_name="封面图上传",
        )

        if "errcode" in data and data["errcode"] != 0:
            raise UploadError(
                f"封面图上传失败 [{data['errcode']}]: {data.get('errmsg', '')}"
            )

        media_id = data.get("media_id")
        if not media_id:
            raise UploadError(f"封面图上传返回异常：{data}")

        return media_id

    def upload_content_image(self, image_data: bytes, filename: str = "image.jpg") -> str:
        """
        上传正文配图（不占素材配额）

        Args:
            image_data: 图片字节数据
            filename: 文件名

        Returns:
            微信图片 URL
        """
        content_type = "image/jpeg"
        if filename.lower().endswith(".png"):
            content_type = "image/png"

        files = {"media": (filename, image_data, content_type)}
        data = self._post_json_with_token_refresh(
            lambda token: f"{self.UPLOADIMG_URL}?access_token={token}",
            files,
            op_name="正文图片上传",
        )

        if "errcode" in data and data["errcode"] != 0:
            raise UploadError(
                f"正文图片上传失败 [{data['errcode']}]: {data.get('errmsg', '')}"
            )

        img_url = data.get("url")
        if not img_url:
            raise UploadError(f"正文图片上传返回异常：{data}")

        return img_url

    def _post_json_with_token_refresh(self, url_builder, files: dict, op_name: str) -> dict:
        """POST 并在 token 失效时自动清缓存重试一次。"""
        data = {}
        for attempt in range(2):
            token = self.auth.get_token()
            url = url_builder(token)
            resp = self._post_with_retry(url, files=files)
            data = resp.json()
            errcode = data.get("errcode")
            if errcode in self.TOKEN_REFRESH_ERRCODES and attempt == 0:
                self.auth.clear_cache()
                continue
            return data
        raise UploadError(f"{op_name}失败：token 刷新后仍失败：{data}")

    def _post_with_retry(self, url: str, files: dict, max_retries: int = 3) -> requests.Response:
        """带重试的 POST 请求"""
        last_error = None
        for attempt in range(max_retries):
            try:
                resp = requests.post(url, files=files, timeout=30)
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                last_error = e
                if attempt < max_retries - 1:
                    wait = 2 ** (attempt + 1)
                    time.sleep(wait)

        raise UploadError(f"上传请求失败（重试 {max_retries} 次）：{last_error}")
