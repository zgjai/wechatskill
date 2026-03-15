#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wechat 包 — 微信公众号草稿箱上传工具的模块化实现

导出所有核心类和函数供外部使用
"""

from .config import WechatConfig
from .auth import WechatAuth
from .compress import ImageCompressor
from .uploader import WechatUploader
from .converter import MarkdownToWechatHTML
from .publisher import DraftPublisher, preview_article, publish_to_wechat
from .cli import main

# 异常定义
class WechatPublishError(Exception):
    """微信发布相关异常基类"""
    pass

class ConfigError(WechatPublishError):
    """配置错误"""
    pass

class AuthError(WechatPublishError):
    """认证错误"""
    pass

class UploadError(WechatPublishError):
    """上传错误"""
    pass


__all__ = [
    "WechatConfig",
    "WechatAuth",
    "ImageCompressor",
    "WechatUploader",
    "MarkdownToWechatHTML",
    "DraftPublisher",
    "preview_article",
    "publish_to_wechat",
    "main",
    "WechatPublishError",
    "ConfigError",
    "AuthError",
    "UploadError",
]
