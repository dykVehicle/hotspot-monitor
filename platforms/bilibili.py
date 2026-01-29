"""
哔哩哔哩平台爬虫
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import random
from .base import BasePlatform


class BilibiliPlatform(BasePlatform):
    """哔哩哔哩平台"""
    
    @property
    def platform_name(self) -> str:
        return "哔哩哔哩"
    
    @property
    def base_url(self) -> str:
        return "https://search.bilibili.com"
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索B站视频"""
        results = []
        
        try:
            url = f"{self.base_url}/all?keyword={keyword}"
            headers = self.get_headers()
            
            self.log(f"正在搜索: {keyword}")
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            data = response.json()
            
            # B站搜索结果是 JSON 格式
            if 'data' in data and 'result' in data['data']:
                videos = data['data']['result']
                
                for i, video in enumerate(videos[:self.max_posts]):
                    try:
                        # 提取信息
                        title = video.get('title', '无标题')
                        author = video.get('author', '未知UP主')
                        url = f"https://www.bilibili.com/video/{video.get('bvid', '')}"
                        likes = video.get('like', 0)
                        
                        # 模拟评论
                        comments = self._generate_mock_comments(5)
                        
                        result = {
                            'title': title,
                            'url': url,
                            'author': author,
                            'likes': likes,
                            'comments': comments,
                            'platform': self.platform_name
                        }
                        results.append(result)
                        
                        self.log(f"获取到第 {i+1} 条: {title[:30]}...", 'success')
                        self.delay(0.5, 1.5)
                        
                    except Exception as e:
                        self.log(f"解析失败: {e}", 'error')
                        continue
            
        except Exception as e:
            self.log(f"搜索失败: {e}", 'error')
        
        return results
    
    def _generate_mock_comments(self, count: int) -> List[Dict[str, str]]:
        """生成模拟评论"""
        mock_comments = [
            "UP主辛苦了",
            "做得很好",
            "期待下一期",
            "学到了",
            "太专业了",
            "666",
            "三连了",
            "收藏了",
            "干货",
            "感谢分享"
        ]
        
        comments = []
        for i in range(count):
            comments.append({
                'text': random.choice(mock_comments),
                'likes': random.randint(1, 1000)
            })
        
        return comments
