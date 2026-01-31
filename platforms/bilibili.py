"""
B站平台爬虫 - 无需登录获取真实视频链接
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import random
import time
import re
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from cookie_manager import cookie_manager
from .base import BasePlatform


class BilibiliPlatform(BasePlatform):
    """B站平台 - 无需登录获取真实视频链接"""
    
    @property
    def platform_name(self) -> str:
        return "bilibili"
    
    @property
    def base_url(self) -> str:
        return "https://www.bilibili.com"
    
    def get_headers(self, with_cookie: bool = True) -> Dict[str, str]:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': 'https://www.bilibili.com/',
        }
        if with_cookie:
            cookie = cookie_manager.get_cookies('bilibili')
            if cookie:
                headers['Cookie'] = cookie
        return headers
    
    def is_logged_in(self) -> bool:
        return cookie_manager.is_logged_in('bilibili')
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索B站视频 - 返回搜索API的结果"""
        results = []
        
        self.log(f"搜索: {keyword}")
        
        # 方法1: 搜索API - 搜索API返回的结果本身就是相关的
        self.log("调用搜索API...")
        search_results = self._search_api(keyword)
        results.extend(search_results)
        
        # 方法2: 如果搜索结果少，获取热门视频中与关键词相关的
        if len(results) < 5:
            self.log("获取热门视频中相关内容...")
            hot_results = self._fetch_hot_videos()
            
            # 只添加与关键词相关的热门视频
            for item in hot_results:
                title = (item.get('title', '') + item.get('full_text', '')).lower()
                if keyword.lower() in title:
                    exists = any(r.get('bvid') == item.get('bvid') for r in results if r.get('bvid'))
                    if not exists:
                        results.append(item)
        
        # 如果没有结果，生成搜索链接
        if not results:
            self.log("未找到相关内容，生成搜索链接...")
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            results.append({
                'title': f'B站搜索"{keyword}"',
                'full_text': f'点击前往B站搜索"{keyword}"相关视频',
                'url': f"{self.base_url}/search?keyword={encoded}",
                'author': 'B站搜索',
                'likes': 0,
                'play_count': 0,
                'comments_count': 0,
                'is_search_link': True,
                'is_real_link': True,
                'comments': [],
                'platform': self.platform_name
            })
        
        # 去重并计算热度
        seen = set()
        unique = []
        for r in results:
            rid = r.get('bvid', r.get('aid', r.get('title', '')))
            if rid and rid not in seen:
                seen.add(rid)
                r['heat_score'] = self._calculate_heat(r)
                unique.append(r)
        
        unique.sort(key=lambda x: x.get('heat_score', 0), reverse=True)
        
        if unique:
            self.log(f"获取 {len(unique)} 条相关热点", 'success')
        
        return unique[:self.max_posts]
    
    def _search_api(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索API - 需要特定Cookie绕过限制"""
        results = []
        
        try:
            import urllib.parse
            import uuid
            encoded = urllib.parse.quote(keyword)
            
            url = "https://api.bilibili.com/x/web-interface/search/type"
            params = {
                'keyword': keyword,
                'search_type': 'video',
                'page': 1,
                'page_size': 20
            }
            
            # B站搜索需要特定的 Cookie 才能访问
            buvid3 = str(uuid.uuid4()) + "infoc"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Referer': f'https://search.bilibili.com/all?keyword={encoded}',
                'Origin': 'https://search.bilibili.com',
                'Cookie': f'buvid3={buvid3}; b_nut=100; _uuid={str(uuid.uuid4()).upper()}infoc',
            }
            
            # 如果有保存的 Cookie，优先使用
            saved_cookie = cookie_manager.get_cookies('bilibili')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            response = requests.get(url, params=params, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    items = data.get('data', {}).get('result', [])
                    
                    for item in items:
                        result = self._parse_video(item)
                        if result:
                            results.append(result)
                    
                    if results:
                        self.log(f"搜索获取 {len(results)} 条", 'success')
                elif data.get('code') == -412:
                    self.log("搜索被限制，尝试网页方式...", 'warning')
                    results = self._search_web(keyword)
        except Exception as e:
            self.log(f"搜索API失败: {e}", 'warning')
        
        return results
    
    def _search_web(self, keyword: str) -> List[Dict[str, Any]]:
        """通过网页方式搜索 - 备用方案"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            url = f"https://search.bilibili.com/all?keyword={encoded}"
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9',
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                # 从页面提取初始数据
                import re
                match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*?});\s*\(function', response.text, re.DOTALL)
                if match:
                    try:
                        import json
                        data = json.loads(match.group(1))
                        items = data.get('searchResult', {}).get('result', [])
                        
                        for item in items[:20]:
                            if item.get('type') == 'video':
                                result = self._parse_video(item)
                                if result:
                                    results.append(result)
                        
                        if results:
                            self.log(f"网页搜索获取 {len(results)} 条", 'success')
                    except:
                        pass
        except Exception as e:
            self.log(f"网页搜索失败: {e}", 'warning')
        
        return results
    
    def _fetch_hot_videos(self) -> List[Dict[str, Any]]:
        """获取热门视频 - 无需登录"""
        results = []
        
        try:
            url = "https://api.bilibili.com/x/web-interface/popular"
            params = {'ps': 20, 'pn': 1}
            headers = self.get_headers(with_cookie=False)
            
            response = requests.get(url, params=params, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    items = data.get('data', {}).get('list', [])
                    
                    for item in items:
                        result = self._parse_video(item)
                        if result:
                            results.append(result)
                    
                    if results:
                        self.log(f"热门视频获取 {len(results)} 条", 'success')
        except Exception as e:
            self.log(f"热门视频获取失败: {e}", 'warning')
        
        return results
    
    def _parse_video(self, item: Dict) -> Dict[str, Any]:
        """解析视频数据 - 生成真实链接"""
        try:
            bvid = item.get('bvid', '')
            aid = item.get('aid', item.get('id', ''))
            owner = item.get('owner', item.get('author', {}))
            stat = item.get('stat', {})
            
            if not bvid and not aid:
                return None
            
            # 真实视频链接
            url = f"{self.base_url}/video/{bvid}" if bvid else f"{self.base_url}/video/av{aid}"
            
            # 处理标题中的高亮标记
            title = item.get('title', '')
            title = re.sub(r'<[^>]+>', '', title)
            
            # 提取封面
            pic = item.get('pic', '')
            if pic and not pic.startswith('http'):
                pic = 'https:' + pic
            
            result = {
                'title': title[:100],
                'full_text': item.get('description', item.get('desc', ''))[:200],
                'url': url,
                'bvid': bvid,
                'aid': aid,
                'author': owner.get('name', '') if isinstance(owner, dict) else str(owner),
                'author_url': f"https://space.bilibili.com/{owner.get('mid', '')}" if isinstance(owner, dict) and owner.get('mid') else '',
                'cover': pic,
                'duration': item.get('duration', ''),
                'play_count': stat.get('view', item.get('play', 0)),
                'likes': stat.get('like', item.get('like', 0)),
                'coins': stat.get('coin', item.get('video_review', 0)),
                'favorites': stat.get('favorite', item.get('favorites', 0)),
                'comments_count': stat.get('reply', item.get('comment', 0)),
                'danmaku': stat.get('danmaku', item.get('danmaku', 0)),
                'share': stat.get('share', 0),
                'pubdate': item.get('pubdate', item.get('created', '')),
                'is_real_link': True,
                'comments': [],
                'platform': self.platform_name
            }
            
            # 获取热门评论
            if (bvid or aid):
                result['comments'] = self._fetch_comments(aid, bvid)
            
            return result
        except:
            return None
    
    def _fetch_comments(self, aid: str, bvid: str = '', limit: int = 5) -> List[Dict[str, Any]]:
        """获取热门评论 - 无需登录"""
        comments = []
        
        try:
            # 尝试获取评论
            url = "https://api.bilibili.com/x/v2/reply"
            params = {'type': 1, 'oid': aid, 'sort': 2, 'ps': limit}
            headers = self.get_headers(with_cookie=self.is_logged_in())
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    replies = data.get('data', {}).get('replies', [])
                    
                    for item in (replies or [])[:limit]:
                        member = item.get('member', {})
                        rpid = item.get('rpid', '')
                        
                        comment = {
                            'text': item.get('content', {}).get('message', ''),
                            'likes': item.get('like', 0),
                            'author': member.get('uname', 'B站用户'),
                            'author_url': f"https://space.bilibili.com/{member.get('mid', '')}",
                            'comment_id': str(rpid),
                            'url': f"{self.base_url}/video/{bvid}" if bvid else f"{self.base_url}/video/av{aid}",
                            'reply_count': item.get('rcount', 0),
                            'is_real_link': True
                        }
                        comments.append(comment)
            
            time.sleep(0.2)
        except:
            pass
        
        return comments
    
    def _calculate_heat(self, item: Dict) -> float:
        play = item.get('play_count', 0) or 0
        likes = item.get('likes', 0) or 0
        coins = item.get('coins', 0) or 0
        favorites = item.get('favorites', 0) or 0
        comments = item.get('comments_count', 0) or 0
        danmaku = item.get('danmaku', 0) or 0
        share = item.get('share', 0) or 0
        
        heat = play*0.1 + likes*2 + coins*10 + favorites*5 + comments*20 + danmaku*0.5 + share*10
        
        return heat
