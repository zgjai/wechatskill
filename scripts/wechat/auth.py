#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auth.py — 微信 access_token 管理

职责:
  - 获取和缓存 access_token
  - 自动刷新过期 token (有效期 2 小时, 提前 5 分钟刷新)
  - 处理微信 API 认证相关错误
"""

import json
import time
from pathlib import Path
from typing import Optional

try:
    import requests
except ImportError:
    print("[ERROR] 缺少 requests 依赖，请运行: pip install requests")
    import sys
    sys.exit(1)


class AuthError(Exception):
    """认证错误"""
    pass


class WechatAuth:
    """微信 access_token 获取与缓存"""

    TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"

    def __init__(self, config):
        """
        Args:
            config: WechatConfig 实例
        """
        self.config = config
        self._resolve_cache_path()

    def _resolve_cache_path(self):
        """解析缓存文件的绝对路径"""
        cache_file = self.config.get("token_cache_file", "config/.wechat_token_cache.json")
        cache_path = Path(cache_file)
        if not cache_path.is_absolute():
            project_root = Path(__file__).resolve().parent.parent.parent
            cache_path = project_root / cache_path
        self.cache_path = cache_path

    def get_token(self) -> str:
        """获取 access_token（优先读缓存，过期则刷新）"""
        cached = self._read_cache()
        if cached:
            return cached

        token = self._request_token()
        self._write_cache(token)
        return token

    def _read_cache(self) -> Optional[str]:
        """读取缓存的 token，过期返回 None"""
        if not self.cache_path.exists():
            return None
        try:
            with open(self.cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            expires_at = data.get("expires_at", 0)
            # 提前 5 分钟刷新
            if time.time() < expires_at - 300:
                return data.get("access_token")
        except (json.JSONDecodeError, KeyError):
            pass
        return None

    def _request_token(self) -> str:
        """调用微信 API 获取新 token"""
        params = {
            "grant_type": "client_credential",
            "appid": self.config.get("appid"),
            "secret": self.config.get("appsecret"),
        }
        try:
            resp = requests.get(self.TOKEN_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as e:
            raise AuthError(f"请求 access_token 失败：{e}")

        if "errcode" in data and data["errcode"] != 0:
            errcode = data["errcode"]
            errmsg = data.get("errmsg", "")
            hint = ""
            if errcode == 40001:
                hint = "access_token 无效，请检查 appid/appsecret。"
            elif errcode == 40125:
                hint = "appsecret 无效，请检查 config/wechat.yaml。"
            elif errcode == 40164:
                hint = ("IP 地址不在白名单中。\n"
                        "请前往：微信公众平台 → 开发 → 基本配置 → IP白名单，添加当前服务器 IP。")
            elif errcode == 42001:
                hint = "access_token 已过期，正在自动刷新..."
            raise AuthError(f"获取 access_token 失败 [{errcode}]: {errmsg}\n{hint}")

        return data["access_token"]

    def _write_cache(self, token: str):
        """缓存 token（有效期 2 小时）"""
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "access_token": token,
            "expires_at": time.time() + 7200,
        }
        with open(self.cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def clear_cache(self):
        """清除 token 缓存"""
        if self.cache_path.exists():
            self.cache_path.unlink()
