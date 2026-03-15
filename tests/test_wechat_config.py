#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_wechat_config.py — 测试 WechatConfig 模块

测试覆盖:
  - 配置文件加载
  - 配置模板生成
  - 默认值填充
  - legacy 配置兼容
  - 校验逻辑
"""

import pytest
from pathlib import Path
import sys

# 添加 scripts 到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from wechat.config import WechatConfig, ConfigError


class TestWechatConfig:
    """测试 WechatConfig 类"""

    def test_load_valid_config(self, temp_config_file):
        """测试加载有效配置文件"""
        config = WechatConfig(str(temp_config_file))
        data = config.load()

        assert data["appid"] == "test_appid_12345"
        assert data["appsecret"] == "test_secret_67890"
        assert data["default_author"] == "测试作者"

    def test_default_values(self, temp_dir):
        """测试默认值填充（配置文件中未提供的值使用默认值）"""
        # 创建只包含必填字段的配置
        minimal_config = temp_dir / "config" / "minimal.yaml"
        minimal_config.parent.mkdir(parents=True, exist_ok=True)
        minimal_config.write_text(
            "appid: test_appid\nappsecret: test_secret\n", encoding="utf-8"
        )

        config = WechatConfig(str(minimal_config))
        data = config.load()

        # 验证默认值
        assert data["cover_max_size_kb"] == 64
        assert data["cover_target_width"] == 900
        assert data["cover_target_height"] == 500
        assert data["cover_initial_quality"] == 85

    def test_create_template_when_missing(self, temp_dir):
        """测试配置文件不存在时自动创建模板"""
        config_path = temp_dir / "config" / "new_config.yaml"
        config = WechatConfig(str(config_path))

        with pytest.raises(ConfigError, match="配置文件已创建"):
            config.load()

        # 验证文件已创建
        assert config_path.exists()
        content = config_path.read_text(encoding="utf-8")
        assert "appid:" in content
        assert "appsecret:" in content

    def test_validate_success(self, temp_config_file):
        """测试校验通过（appid 和 appsecret 都已配置）"""
        config = WechatConfig(str(temp_config_file))
        config.load()
        config.validate()  # 不应抛出异常

    def test_validate_missing_appid(self, temp_dir):
        """测试校验失败 - 缺少 appid"""
        config_path = temp_dir / "config" / "no_appid.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text("appsecret: test_secret\n", encoding="utf-8")

        config = WechatConfig(str(config_path))
        config.load()

        with pytest.raises(ConfigError, match="appid 未配置"):
            config.validate()

    def test_validate_missing_appsecret(self, temp_dir):
        """测试校验失败 - 缺少 appsecret"""
        config_path = temp_dir / "config" / "no_secret.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text("appid: test_appid\n", encoding="utf-8")

        config = WechatConfig(str(config_path))
        config.load()

        with pytest.raises(ConfigError, match="appsecret 未配置"):
            config.validate()

    def test_legacy_config_fallback(self, temp_dir):
        """测试 legacy 配置兼容 - 当 local config 不存在但 legacy 存在时使用 legacy"""
        # 创建 legacy config
        legacy_path = temp_dir / "config" / "wechat.yaml"
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_text(
            "appid: legacy_appid\nappsecret: legacy_secret\n", encoding="utf-8"
        )

        # 尝试加载 local config (不存在)，但会回退到 legacy
        local_path = temp_dir / "config" / "wechat.local.yaml"

        # Mock project_root
        config = WechatConfig(str(local_path))
        config.project_root = temp_dir
        config.legacy_config_path = legacy_path
        config.local_config_path = local_path

        data = config.load()

        assert data["appid"] == "legacy_appid"
        assert data["appsecret"] == "legacy_secret"

    def test_get_method(self, temp_config_file):
        """测试 get 方法获取配置值"""
        config = WechatConfig(str(temp_config_file))
        config.load()

        assert config.get("appid") == "test_appid_12345"
        assert config.get("nonexistent", "default_value") == "default_value"
        assert config.get("nonexistent") is None
