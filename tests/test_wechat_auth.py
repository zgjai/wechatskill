#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_wechat_auth.py — 测试 WechatAuth 模块

测试覆盖:
  - token 缓存读写
  - token 过期判断
  - token 刷新逻辑
  - HTTP 请求错误处理
  - 微信 API 错误码处理
"""

import json
import time
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
import sys

# 添加 scripts 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from wechat.auth import WechatAuth, AuthError


class TestWechatAuth:
    """测试 WechatAuth 类"""

    def test_read_cache_valid_token(self, temp_token_cache, mock_config):
        """测试读取有效的缓存 token（未过期）"""
        # 写入有效 token（过期时间为 1 小时后）
        token_data = {
            "access_token": "cached_token_12345",
            "expires_at": time.time() + 3600,
        }
        temp_token_cache.write_text(json.dumps(token_data), encoding="utf-8")

        # Mock config
        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        cached_token = auth._read_cache()
        assert cached_token == "cached_token_12345"

    def test_read_cache_expired_token(self, temp_token_cache, mock_config):
        """测试读取过期的 token（返回 None）"""
        # 写入过期 token（过期时间为 1 小时前）
        token_data = {
            "access_token": "expired_token",
            "expires_at": time.time() - 3600,
        }
        temp_token_cache.write_text(json.dumps(token_data), encoding="utf-8")

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        cached_token = auth._read_cache()
        assert cached_token is None

    def test_read_cache_near_expiry(self, temp_token_cache, mock_config):
        """测试读取即将过期的 token（提前 5 分钟刷新）"""
        # 写入 4 分钟后过期的 token（提前 5 分钟刷新策略会返回 None）
        token_data = {
            "access_token": "near_expiry_token",
            "expires_at": time.time() + 240,  # 4 分钟后过期
        }
        temp_token_cache.write_text(json.dumps(token_data), encoding="utf-8")

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        cached_token = auth._read_cache()
        assert cached_token is None

    def test_read_cache_file_not_exists(self, temp_dir, mock_config):
        """测试缓存文件不存在（返回 None）"""
        nonexistent_cache = temp_dir / "nonexistent_cache.json"

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = nonexistent_cache

        cached_token = auth._read_cache()
        assert cached_token is None

    def test_read_cache_invalid_json(self, temp_token_cache, mock_config):
        """测试缓存文件内容无效（JSON 解析失败返回 None）"""
        temp_token_cache.write_text("invalid json {", encoding="utf-8")

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        cached_token = auth._read_cache()
        assert cached_token is None

    def test_write_cache(self, temp_token_cache, mock_config):
        """测试写入 token 到缓存"""
        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        auth._write_cache("new_token_12345")

        # 验证缓存文件
        assert temp_token_cache.exists()
        data = json.loads(temp_token_cache.read_text(encoding="utf-8"))
        assert data["access_token"] == "new_token_12345"
        assert "expires_at" in data

    @patch("wechat.auth.requests.get")
    def test_request_token_success(self, mock_get, mock_config):
        """测试成功获取 token"""
        # Mock HTTP 响应
        mock_response = Mock()
        mock_response.json.return_value = {"access_token": "fresh_token_abc"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        token = auth._request_token()

        assert token == "fresh_token_abc"
        mock_get.assert_called_once()

    @patch("wechat.auth.requests.get")
    def test_request_token_network_error(self, mock_get, mock_config):
        """测试网络错误"""
        import requests

        mock_get.side_effect = requests.RequestException("Network error")

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)

        with pytest.raises(AuthError, match="请求 access_token 失败"):
            auth._request_token()

    @patch("wechat.auth.requests.get")
    def test_request_token_api_error_40001(self, mock_get, mock_config):
        """测试微信 API 错误 40001（appid/secret 无效）"""
        mock_response = Mock()
        mock_response.json.return_value = {"errcode": 40001, "errmsg": "invalid credential"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)

        with pytest.raises(AuthError, match="access_token 无效"):
            auth._request_token()

    @patch("wechat.auth.requests.get")
    def test_request_token_api_error_40164(self, mock_get, mock_config):
        """测试微信 API 错误 40164（IP 不在白名单）"""
        mock_response = Mock()
        mock_response.json.return_value = {"errcode": 40164, "errmsg": "IP not in whitelist"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)

        with pytest.raises(AuthError, match="IP 地址不在白名单中"):
            auth._request_token()

    @patch("wechat.auth.requests.get")
    def test_get_token_with_cache(self, mock_get, temp_token_cache, mock_config):
        """测试 get_token 优先使用缓存"""
        # 写入有效缓存
        token_data = {
            "access_token": "cached_token",
            "expires_at": time.time() + 3600,
        }
        temp_token_cache.write_text(json.dumps(token_data), encoding="utf-8")

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        token = auth.get_token()

        # 应返回缓存 token，不调用 API
        assert token == "cached_token"
        mock_get.assert_not_called()

    @patch("wechat.auth.requests.get")
    def test_get_token_no_cache(self, mock_get, temp_token_cache, mock_config):
        """测试 get_token 无缓存时调用 API"""
        # 无缓存文件
        mock_response = Mock()
        mock_response.json.return_value = {"access_token": "new_token_xyz"}
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        token = auth.get_token()

        assert token == "new_token_xyz"
        mock_get.assert_called_once()

        # 验证缓存已写入
        assert temp_token_cache.exists()

    def test_clear_cache(self, temp_token_cache, mock_config):
        """测试清除缓存"""
        # 创建缓存文件
        temp_token_cache.write_text('{"access_token": "test"}', encoding="utf-8")
        assert temp_token_cache.exists()

        mock_cfg = Mock()
        mock_cfg.get = lambda key, default=None: mock_config.get(key, default)

        auth = WechatAuth(mock_cfg)
        auth.cache_path = temp_token_cache

        auth.clear_cache()

        # 验证缓存已删除
        assert not temp_token_cache.exists()
