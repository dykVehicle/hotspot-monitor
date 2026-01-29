"""
平台基类
所有平台爬虫模块继承此类
"""

import abc
from typing import List, Dict, Any, Optional
import time
import random
from fake_useragent import UserAgent


class BasePlatform(abc.ABC):
    """平台基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ua = UserAgent()
        self.max_posts = config.get('max_posts', 10)
        self.max_comments = config.get('max_comments', 10)
    
    @property
    @abc.abstractmethod
    def platform_name(self) -> str:
        """平台名称"""
        pass
    
    @property
    @abc.abstractmethod
    def base_url(self) -> str:
        """平台基础 URL"""
        pass
    
    @abc.abstractmethod
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """
        搜索热点内容
        返回格式: [
            {
                'title': '标题',
                'url': '链接',
                'author': '作者',
                'likes': 点赞数,
                'comments': [
                    {'text': '评论内容', 'likes': 点赞数},
                    ...
                ]
            },
            ...
        ]
        """
        pass
    
    def get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
    
    def delay(self, min_sec: float = 1.0, max_sec: float = 3.0):
        """随机延迟，避免被封"""
        delay = random.uniform(min_sec, max_sec)
        time.sleep(delay)
        return delay
    
    def log(self, message: str, level: str = 'info'):
        """日志"""
        prefix = {
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'success': '✅'
        }
        print(f"{prefix.get(level, '📌')} [{self.platform_name}] {message}")
