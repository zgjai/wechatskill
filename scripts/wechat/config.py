#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
config.py — 微信公众号 API 配置管理

职责:
  - 加载和校验 YAML 配置文件 (wechat.local.yaml 优先, 兼容 legacy wechat.yaml)
  - 配置文件不存在时自动生成模板
  - 提供默认配置值
"""

from pathlib import Path
from typing import Optional

try:
    import yaml
except ImportError:
    print("[ERROR] 缺少 pyyaml 依赖，请运行: pip install pyyaml")
    import sys
    sys.exit(1)


# 默认配置文件路径 (相对于项目根目录)
DEFAULT_TOKEN_CACHE = "config/.wechat_token_cache.json"


class ConfigError(Exception):
    """配置错误"""
    pass


class WechatConfig:
    """微信公众号 API 配置管理"""

    DEFAULT_CONFIG = {
        "appid": "",
        "appsecret": "",
        "default_author": "",
        "token_cache_file": DEFAULT_TOKEN_CACHE,
        "cover_max_size_kb": 64,
        "cover_target_width": 900,
        "cover_target_height": 500,
        "cover_initial_quality": 85,
    }

    TEMPLATE = """\
# ============================================================
# 微信公众号 API 配置
# ============================================================
#
# 【如何获取 AppID 和 AppSecret】
#
# 1. 登录微信公众平台：https://mp.weixin.qq.com
# 2. 左侧菜单 →「开发」→「基本配置」
# 3. 页面上方即可看到「开发者ID (AppID)」
# 4. 「开发者密码 (AppSecret)」→ 点击「重置」→ 管理员扫码确认
#    ⚠️ AppSecret 只显示一次，获取后务必立即保存！丢失只能重置。
#
# 【如何设置 IP 白名单】（必须，否则报错 40164）
#
# 1. 同一页面下方「IP白名单」→ 点击「查看」→「修改」
# 2. 填入你当前电脑的公网 IP
#    查看方式：终端运行 curl ifconfig.me 或访问 https://ifconfig.me
# 3. 管理员扫码确认
#
# ============================================================

# ---- 必填：公众号凭证 ----
appid: ""              # 开发者ID（AppID）
appsecret: ""          # 开发者密码（AppSecret）

# ---- 可选设置 ----
# 草稿中的作者字段（不填则留空）
default_author: ""

# access_token 缓存文件路径（自动管理，无需手动修改）
token_cache_file: "config/.wechat_token_cache.json"

# ---- 封面图压缩参数 ----
cover_max_size_kb: 64       # 微信限制：封面图 ≤ 64KB
cover_target_width: 900     # 推荐宽度
cover_target_height: 500    # 推荐高度（9:5 比例）
cover_initial_quality: 85   # 压缩起始质量
"""

    def __init__(self, config_path: Optional[str] = None):
        script_dir = Path(__file__).resolve().parent
        self.project_root = script_dir.parent.parent
        self.local_config_path = self.project_root / "config" / "wechat.local.yaml"
        self.legacy_config_path = self.project_root / "config" / "wechat.yaml"
        if config_path is None:
            # Prefer local config to avoid accidental secret commit.
            config_path = self.local_config_path
        self.config_path = Path(config_path)
        self.loaded_from_path = self.config_path
        self.config = {}

    def load(self) -> dict:
        """加载配置，文件不存在时创建模板"""
        load_path = self.config_path
        if (
            not load_path.exists()
            and self.config_path == self.local_config_path
            and self.legacy_config_path.exists()
        ):
            # Backward compatibility: only fallback when legacy file has real credentials.
            with open(self.legacy_config_path, "r", encoding="utf-8") as f:
                legacy_config = yaml.safe_load(f) or {}
            if legacy_config.get("appid") or legacy_config.get("appsecret"):
                load_path = self.legacy_config_path
        if not load_path.exists():
            self._create_template()
            raise ConfigError(
                f"配置文件已创建：{self.config_path}\n"
                f"请填写 appid 和 appsecret 后重试。"
            )

        with open(load_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f) or {}
        self.loaded_from_path = load_path

        for key, default in self.DEFAULT_CONFIG.items():
            if key not in self.config:
                self.config[key] = default

        return self.config

    def validate(self) -> None:
        """校验必填配置"""
        if not self.config.get("appid"):
            raise ConfigError(
                f"appid 未配置。\n"
                f"请编辑 {self.loaded_from_path}，填写 appid 字段。\n"
                f"获取方式：微信公众平台 → 开发 → 基本配置"
            )
        if not self.config.get("appsecret"):
            raise ConfigError(
                f"appsecret 未配置。\n"
                f"请编辑 {self.loaded_from_path}，填写 appsecret 字段。"
            )

    def _create_template(self):
        """创建配置模板文件"""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write(self.TEMPLATE)

    def get(self, key: str, default=None):
        return self.config.get(key, default)
