"""
平台模块
"""

from .base import BasePlatform
from .weibo import WeiboPlatform
from .zhihu import ZhihuPlatform
from .xiaohongshu import XiaohongshuPlatform
from .bilibili import BilibiliPlatform

__all__ = [
    'BasePlatform',
    'WeiboPlatform',
    'ZhihuPlatform',
    'XiaohongshuPlatform',
    'BilibiliPlatform',
]
