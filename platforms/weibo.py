"""
微博平台爬虫 - 无需登录获取真实帖子链接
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


class WeiboPlatform(BasePlatform):
    """微博平台 - 无需登录获取真实帖子"""
    
    @property
    def platform_name(self) -> str:
        return "微博"
    
    @property
    def base_url(self) -> str:
        return "https://m.weibo.cn"
    
    def get_headers(self, with_cookie: bool = True) -> Dict[str, str]:
        headers = {
            'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'X-Requested-With': 'XMLHttpRequest',
            'Referer': 'https://m.weibo.cn/',
        }
        if with_cookie:
            cookie = cookie_manager.get_cookies('weibo')
            if cookie:
                headers['Cookie'] = cookie
        return headers
    
    def is_logged_in(self) -> bool:
        return cookie_manager.is_logged_in('weibo')
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索微博热点 - 多种方式获取真实数据"""
        results = []
        
        self.log(f"搜索: {keyword}")
        
        # 方法1: 先尝试获取热搜榜（这个API最稳定）
        self.log("获取热搜榜...")
        hot_search = self._fetch_hot_search()
        
        # 筛选与关键词相关的热搜
        keyword_lower = keyword.lower()
        for item in hot_search:
            title = item.get('title', '').lower()
            full_text = item.get('full_text', '').lower()
            if keyword_lower in title or keyword_lower in full_text:
                results.append(item)
        
        if results:
            self.log(f"热搜榜筛选 {len(results)} 条相关", 'success')
        
        # 方法2: PC端搜索API（优先使用，更稳定）
        if len(results) < 5:
            self.log("调用PC端搜索API...")
            pc_results = self._search_pc_api(keyword)
            for item in pc_results:
                exists = any(r.get('title') == item.get('title') for r in results if item.get('title'))
                if not exists:
                    results.append(item)
        
        # 方法2.5: 移动端搜索API（备用）
        if len(results) < 5:
            self.log("调用移动端搜索API...")
            search_results = self._search_mobile_api(keyword)
            for item in search_results:
                exists = any(r.get('weibo_id') == item.get('weibo_id') for r in results if item.get('weibo_id'))
                if not exists:
                    results.append(item)
        
        # 方法3: 获取热门视频/微博（如果与关键词相关）
        if len(results) < 5:
            self.log("获取热门内容...")
            mobile_hot = self._fetch_mobile_hot(keyword)
            for item in mobile_hot:
                exists = any(r.get('weibo_id') == item.get('weibo_id') for r in results if item.get('weibo_id'))
                if not exists:
                    results.append(item)
        
        # 方法4: 尝试话题详情
        if len(results) < 5:
            self.log("获取话题详情...")
            detail_posts = self._fetch_hot_detail(keyword)
            for post in detail_posts:
                exists = any(r.get('weibo_id') == post.get('weibo_id') for r in results if post.get('weibo_id'))
                if not exists:
                    results.append(post)
        
        # 如果没有真实数据，生成搜索链接
        real_results = [r for r in results if not r.get('is_search_link')]
        if not real_results:
            self.log("未找到相关内容，生成搜索链接...")
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            results.append({
                'title': f'微博搜索"{keyword}"',
                'full_text': f'点击前往微博搜索"{keyword}"相关内容',
                'url': f"https://s.weibo.com/weibo?q={encoded}",
                'author': '微博搜索',
                'likes': 0,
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
            rid = r.get('weibo_id', r.get('title', ''))
            if rid and rid not in seen:
                seen.add(rid)
                r['heat_score'] = self._calculate_heat(r)
                unique.append(r)
        
        unique.sort(key=lambda x: x.get('heat_score', 0), reverse=True)
        
        if unique:
            self.log(f"获取 {len(unique)} 条相关热点", 'success')
        
        return unique[:self.max_posts]
    
    def _search_pc_api(self, keyword: str) -> List[Dict[str, Any]]:
        """PC端搜索 - 使用s.weibo.com获取真实微博"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            # s.weibo.com搜索页面
            url = f"https://s.weibo.com/weibo?q={encoded}"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'text/html',
            }
            
            saved_cookie = cookie_manager.get_cookies('weibo')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 解析微博卡片
                cards = soup.find_all('div', class_='card-wrap')
                
                for card in cards[:15]:
                    try:
                        # 获取微博内容
                        content = card.find('p', class_='txt')
                        if not content:
                            continue
                        
                        text = content.get_text(strip=True)[:200]
                        if not text:
                            continue
                        
                        # 获取用户名
                        nick = card.find('a', class_='name')
                        author = nick.get_text(strip=True) if nick else '微博用户'
                        
                        # 获取链接
                        from_link = card.find('a', class_='from')
                        weibo_url = ''
                        if from_link:
                            href = from_link.get('href', '')
                            if href:
                                weibo_url = href if href.startswith('http') else f"https:{href}"
                        
                        # 获取互动数据
                        acts = card.find('div', class_='card-act')
                        likes = 0
                        comments = 0
                        reposts = 0
                        if acts:
                            act_items = acts.find_all('li')
                            for item in act_items:
                                text_item = item.get_text(strip=True)
                                if '转发' in text_item:
                                    try:
                                        reposts = int(''.join(filter(str.isdigit, text_item)) or 0)
                                    except:
                                        pass
                                elif '评论' in text_item:
                                    try:
                                        comments = int(''.join(filter(str.isdigit, text_item)) or 0)
                                    except:
                                        pass
                                elif '赞' in text_item:
                                    try:
                                        likes = int(''.join(filter(str.isdigit, text_item)) or 0)
                                    except:
                                        pass
                        
                        result = {
                            'title': text[:50],
                            'full_text': text,
                            'author': author,
                            'url': weibo_url or f"https://s.weibo.com/weibo?q={encoded}",
                            'likes_count': likes,
                            'comments_count': comments,
                            'reposts_count': reposts,
                            'is_real_link': True,
                            'platform': self.platform_name
                        }
                        results.append(result)
                    except:
                        continue
                
        except Exception as e:
            self.log(f"PC端搜索失败: {e}", 'warning')
        
        # 也尝试热搜榜筛选
        if len(results) < 5:
            hot_results = self._search_hot_list(keyword)
            results.extend(hot_results)
        
        return results[:10]
    
    def _search_hot_list(self, keyword: str) -> List[Dict[str, Any]]:
        """从热搜榜筛选关键词相关内容"""
        results = []
        
        try:
            url = "https://weibo.com/ajax/side/hotSearch"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json',
                'Referer': 'https://weibo.com/'
            }
            
            saved_cookie = cookie_manager.get_cookies('weibo')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok') == 1:
                    realtime = data.get('data', {}).get('realtime', [])
                    keyword_lower = keyword.lower()
                    
                    for item in realtime:
                        word = item.get('word', '')
                        note = item.get('note', '')
                        
                        # 筛选相关热搜
                        if keyword_lower in word.lower() or keyword_lower in note.lower():
                            import urllib.parse
                            encoded = urllib.parse.quote(word)
                            result = {
                                'title': word,
                                'full_text': note or f'热搜：{word}',
                                'author': '微博热搜',
                                'url': f"https://s.weibo.com/weibo?q={encoded}",
                                'likes_count': item.get('raw_hot', 0),
                                'comments_count': 0,
                                'reposts_count': 0,
                                'is_real_link': True,
                                'is_hot_search': True,
                                'platform': self.platform_name
                            }
                            results.append(result)
                            
        except Exception as e:
            self.log(f"热搜筛选失败: {e}", 'warning')
        
        return results
    
    def _search_mobile_api(self, keyword: str) -> List[Dict[str, Any]]:
        """移动端搜索API - 备用方案"""
        results = []
        
        try:
            import urllib.parse
            import uuid
            import hashlib
            encoded = urllib.parse.quote(keyword)
            
            # 生成更真实的设备标识
            device_id = hashlib.md5(f"weibo_{keyword}_{time.time()}".encode()).hexdigest()[:16]
            
            # 方法1: 移动端综合搜索API（type=1综合）
            search_types = [
                ('100103type=1', '综合'),  # 综合
                ('100103type=61', '实时'),  # 实时
                ('100103type=60', '热门'),  # 热门用户
            ]
            
            for containerid_prefix, search_name in search_types:
                if len(results) >= 5:
                    break
                    
                url = f"{self.base_url}/api/container/getIndex"
                params = {
                    'containerid': f'{containerid_prefix}&q={encoded}',
                    'page_type': 'searchall',
                    'page': 1
                }
                
                headers = {
                    'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1',
                    'Accept': 'application/json, text/plain, */*',
                    'Accept-Language': 'zh-CN,zh;q=0.9',
                    'X-Requested-With': 'XMLHttpRequest',
                    'Referer': f'https://m.weibo.cn/search?containerid=100103type%3D1%26q%3D{encoded}',
                    'MWeibo-Pwa': '1',
                }
                
                # 使用保存的Cookie或生成临时Cookie
                saved_cookie = cookie_manager.get_cookies('weibo')
                if saved_cookie:
                    headers['Cookie'] = saved_cookie
                else:
                    headers['Cookie'] = f'_T_WM={device_id}; WEIBOCN_FROM=1110006030; MLOGIN=0; M_WEIBOCN_PARAMS=lfid%3D102803%26luicode%3D20000174'
                
                try:
                    response = requests.get(url, params=params, headers=headers, timeout=10)
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data.get('ok') == 1:
                            cards = data.get('data', {}).get('cards', [])
                            
                            for card in cards:
                                # 处理card_type=11的卡片组
                                if card.get('card_type') == 11:
                                    for item in card.get('card_group', []):
                                        if item.get('card_type') == 9:
                                            result = self._parse_weibo(item.get('mblog', {}))
                                            if result and result.get('weibo_id'):
                                                results.append(result)
                                # 处理card_type=9的单条微博
                                elif card.get('card_type') == 9:
                                    result = self._parse_weibo(card.get('mblog', {}))
                                    if result and result.get('weibo_id'):
                                        results.append(result)
                            
                            if results:
                                self.log(f"{search_name}搜索获取 {len(results)} 条", 'success')
                                break
                except Exception as e:
                    self.log(f"{search_name}搜索失败: {e}", 'warning')
                    continue
                
                time.sleep(0.3)  # 避免请求过快
            
            # 方法2: 如果移动端失败，尝试PC端AJAX接口
            if not results:
                results = self._search_pc_ajax(keyword)
            
            # 方法3: 尝试获取热门话题下的微博
            if not results:
                self.log("尝试话题搜索...")
                results = self._search_topic(keyword)
                
        except Exception as e:
            self.log(f"搜索失败: {e}", 'warning')
        
        return results
    
    def _search_topic(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索话题相关微博"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            # 尝试获取话题下的微博
            url = f"{self.base_url}/api/container/getIndex"
            params = {
                'containerid': f'231522type=1&t=10&q=#{keyword}#',
                'page_type': 'searchall'
            }
            
            headers = self.get_headers(with_cookie=False)
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get('ok') == 1:
                        cards = data.get('data', {}).get('cards', [])
                        for card in cards:
                            if card.get('card_type') == 9:
                                result = self._parse_weibo(card.get('mblog', {}))
                                if result:
                                    results.append(result)
                        
                        if results:
                            self.log(f"话题搜索获取 {len(results)} 条", 'success')
                except:
                    pass
        except:
            pass
        
        return results
    
    def _search_pc_ajax(self, keyword: str) -> List[Dict[str, Any]]:
        """PC端AJAX搜索 - 备用方案"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            url = "https://weibo.com/ajax/side/search"
            params = {'q': keyword}
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Referer': f'https://s.weibo.com/weibo?q={encoded}',
                'X-Requested-With': 'XMLHttpRequest',
            }
            
            saved_cookie = cookie_manager.get_cookies('weibo')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            response = requests.get(url, params=params, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok') == 1:
                    cards = data.get('data', {}).get('cards', [])
                    for card in cards:
                        if card.get('card_type') == 9:
                            mblog = card.get('mblog', {})
                            result = self._parse_weibo(mblog)
                            if result:
                                results.append(result)
                    
                    if results:
                        self.log(f"PC搜索获取 {len(results)} 条", 'success')
        except Exception as e:
            self.log(f"PC搜索失败: {e}", 'warning')
        
        return results
    
    def _fetch_mobile_hot(self, keyword: str) -> List[Dict[str, Any]]:
        """获取移动端热门内容 - 通过话题接口"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            # 方法1: 话题热门接口
            url = f"{self.base_url}/api/container/getIndex"
            params = {
                'containerid': f'231522type=1&t=10&q=#{keyword}#',
                'page_type': 'searchall'
            }
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148',
                'Accept': 'application/json, text/plain, */*',
                'Referer': f'https://m.weibo.cn/search?containerid=100103type%3D1%26q%3D{encoded}',
                'X-Requested-With': 'XMLHttpRequest',
            }
            
            saved_cookie = cookie_manager.get_cookies('weibo')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get('ok') == 1:
                        cards = data.get('data', {}).get('cards', [])
                        for card in cards:
                            if card.get('card_type') == 9:
                                result = self._parse_weibo(card.get('mblog', {}))
                                if result:
                                    results.append(result)
                            elif card.get('card_type') == 11:
                                for item in card.get('card_group', []):
                                    if item.get('card_type') == 9:
                                        result = self._parse_weibo(item.get('mblog', {}))
                                        if result:
                                            results.append(result)
                        
                        if results:
                            self.log(f"移动端热门获取 {len(results)} 条", 'success')
                except:
                    pass
            
            # 方法2: 尝试实时热门接口
            if not results:
                url = f"{self.base_url}/api/container/getIndex"
                params = {
                    'containerid': f'100103type=38&q={encoded}',
                    'page_type': 'searchall'
                }
                
                response = requests.get(url, params=params, headers=headers, timeout=10)
                
                if response.status_code == 200:
                    try:
                        data = response.json()
                        if data.get('ok') == 1:
                            cards = data.get('data', {}).get('cards', [])
                            for card in cards:
                                if card.get('card_type') == 9:
                                    result = self._parse_weibo(card.get('mblog', {}))
                                    if result:
                                        results.append(result)
                            
                            if results:
                                self.log(f"实时热门获取 {len(results)} 条", 'success')
                    except:
                        pass
                        
        except Exception as e:
            self.log(f"移动端热门获取失败: {e}", 'warning')
        
        return results
    
    def _fetch_hot_search(self) -> List[Dict[str, Any]]:
        """获取热搜榜"""
        results = []
        
        try:
            url = "https://weibo.com/ajax/side/hotSearch"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json',
                'Referer': 'https://weibo.com/',
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok') == 1:
                    realtime = data.get('data', {}).get('realtime', [])
                    
                    for i, item in enumerate(realtime[:20]):
                        word = item.get('word', item.get('note', ''))
                        raw_hot = item.get('raw_hot', item.get('num', 0))
                        
                        result = {
                            'title': f"#{word}#",
                            'full_text': word,
                            'url': f"https://s.weibo.com/weibo?q=%23{requests.utils.quote(word)}%23",
                            'author': '微博热搜',
                            'likes': raw_hot,
                            'comments_count': 0,
                            'reposts_count': 0,
                            'is_hot_search': True,
                            'is_real_link': True,
                            'rank': i + 1,
                            'comments': [],
                            'platform': self.platform_name
                        }
                        results.append(result)
                    
                    self.log(f"热搜获取 {len(results)} 条", 'success')
        except Exception as e:
            self.log(f"热搜获取失败: {e}", 'warning')
        
        return results
    
    def _fetch_hot_detail(self, keyword: str) -> List[Dict[str, Any]]:
        """获取热搜话题下的真实微博"""
        results = []
        
        try:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            # 使用移动端话题API
            url = f"{self.base_url}/api/container/getIndex"
            params = {
                'containerid': f'100103type=60&q={encoded}',
                'page_type': 'searchall'
            }
            
            headers = self.get_headers(with_cookie=False)
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get('ok') == 1:
                        cards = data.get('data', {}).get('cards', [])
                        
                        for card in cards:
                            if card.get('card_type') == 9:
                                result = self._parse_weibo(card.get('mblog', {}))
                                if result:
                                    results.append(result)
                except:
                    pass
        except:
            pass
        
        return results
    
    def _parse_weibo(self, mblog: Dict) -> Dict[str, Any]:
        """解析微博 - 生成真实链接"""
        if not mblog:
            return None
        
        try:
            weibo_id = mblog.get('id', '')
            mid = mblog.get('mid', weibo_id)
            user = mblog.get('user', {})
            user_id = user.get('id', '')
            
            text = re.sub(r'<[^>]+>', '', mblog.get('text', ''))
            
            # 真实帖子链接
            url = f"https://m.weibo.cn/detail/{weibo_id}" if weibo_id else ''
            pc_url = f"https://weibo.com/{user_id}/{mid}" if user_id and mid else ''
            
            result = {
                'title': text[:100] + ('...' if len(text) > 100 else ''),
                'full_text': text,
                'url': url,
                'pc_url': pc_url,
                'author': user.get('screen_name', '微博用户'),
                'author_url': f"https://m.weibo.cn/u/{user_id}" if user_id else '',
                'likes': mblog.get('attitudes_count', 0),
                'comments_count': mblog.get('comments_count', 0),
                'reposts_count': mblog.get('reposts_count', 0),
                'created_at': mblog.get('created_at', ''),
                'weibo_id': weibo_id,
                'mid': mid,
                'is_real_link': bool(weibo_id),
                'comments': [],
                'platform': self.platform_name
            }
            
            # 获取热门评论
            if weibo_id:
                result['comments'] = self._fetch_comments(weibo_id)
            
            return result
        except:
            return None
    
    def _fetch_comments(self, weibo_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        """获取热门评论 - 无需登录"""
        comments = []
        
        try:
            url = f"{self.base_url}/comments/hotflow"
            params = {'id': weibo_id, 'mid': weibo_id, 'max_id_type': 0}
            headers = self.get_headers(with_cookie=self.is_logged_in())
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok') == 1:
                    for item in data.get('data', {}).get('data', [])[:limit]:
                        text = re.sub(r'<[^>]+>', '', item.get('text', ''))
                        user = item.get('user', {})
                        comment_id = item.get('id', '')
                        
                        comment = {
                            'text': text,
                            'likes': item.get('like_count', 0),
                            'author': user.get('screen_name', '微博用户'),
                            'author_url': f"https://m.weibo.cn/u/{user.get('id', '')}",
                            'comment_id': comment_id,
                            'url': f"https://m.weibo.cn/detail/{weibo_id}",
                            'reply_count': item.get('total_number', 0),
                            'is_real_link': True
                        }
                        comments.append(comment)
            
            time.sleep(0.2)
        except:
            pass
        
        return comments
    
    def _calculate_heat(self, item: Dict) -> float:
        likes = item.get('likes', 0) or 0
        comments = item.get('comments_count', 0) or 0
        reposts = item.get('reposts_count', 0) or 0
        
        heat = likes + comments*20 + reposts*30
        
        if item.get('is_hot_search'):
            rank = item.get('rank', 50)
            heat = max(heat, 1000000 - rank * 10000)
        
        return heat
