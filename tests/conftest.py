#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
conftest.py — pytest 共享的 fixtures

提供:
  - 临时配置文件
  - 临时目录
  - 模拟配置对象
"""

import json
import tempfile
from pathlib import Path
import pytest


@pytest.fixture
def temp_dir():
    """创建临时目录（测试结束后自动清理）"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def temp_config_file(temp_dir):
    """创建临时配置文件"""
    config_path = temp_dir / "config" / "wechat.local.yaml"
    config_path.parent.mkdir(parents=True, exist_ok=True)

    config_content = """\
appid: "test_appid_12345"
appsecret: "test_secret_67890"
default_author: "测试作者"
token_cache_file: "config/.wechat_token_cache.json"
cover_max_size_kb: 64
cover_target_width: 900
cover_target_height: 500
cover_initial_quality: 85
"""
    config_path.write_text(config_content, encoding="utf-8")
    return config_path


@pytest.fixture
def temp_token_cache(temp_dir):
    """创建临时 token 缓存文件"""
    cache_path = temp_dir / "config" / ".wechat_token_cache.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    return cache_path


@pytest.fixture
def mock_config():
    """返回模拟的配置字典"""
    return {
        "appid": "test_appid",
        "appsecret": "test_secret",
        "default_author": "测试作者",
        "token_cache_file": "config/.wechat_token_cache.json",
        "cover_max_size_kb": 64,
        "cover_target_width": 900,
        "cover_target_height": 500,
        "cover_initial_quality": 85,
    }
