"""
知乎平台爬虫 - 无需登录获取真实帖子链接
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


class ZhihuPlatform(BasePlatform):
    """知乎平台 - 无需登录获取真实帖子"""
    
    @property
    def platform_name(self) -> str:
        return "知乎"
    
    @property
    def base_url(self) -> str:
        return "https://www.zhihu.com"
    
    def get_headers(self, with_cookie: bool = True) -> Dict[str, str]:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'x-api-version': '3.0.91',
            'Referer': 'https://www.zhihu.com/',
        }
        if with_cookie:
            cookie = cookie_manager.get_cookies('zhihu')
            if cookie:
                headers['Cookie'] = cookie
        return headers
    
    def is_logged_in(self) -> bool:
        return cookie_manager.is_logged_in('zhihu')
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索知乎热点 - 多种方式获取真实数据"""
        results = []
        
        self.log(f"搜索: {keyword}")
        
        # 方法1: 先尝试搜索API
        self.log("搜索相关问题...")
        search_results = self._search_questions(keyword)
        real_search = [r for r in search_results if not r.get('is_search_link') and not r.get('is_search_suggest')]
        results.extend(real_search)
        
        if real_search:
            self.log(f"搜索获取 {len(real_search)} 条真实问题", 'success')
        
        # 方法2: 获取热榜并筛选相关的
        if len(results) < 5:
            self.log("获取知乎热榜...")
            hot_results = self._fetch_hot_list()
            
            keyword_lower = keyword.lower()
            for item in hot_results:
                if item.get('is_search_suggest'):
                    continue
                title = (item.get('title', '') + item.get('excerpt', '')).lower()
                if keyword_lower in title:
                    exists = any(r.get('question_id') == item.get('question_id') for r in results if item.get('question_id'))
                    if not exists:
                        results.append(item)
            
            if len(results) > len(real_search):
                self.log(f"热榜筛选 {len(results) - len(real_search)} 条相关", 'success')
        
        # 方法3: 尝试网页搜索
        if len(results) < 3:
            self.log("尝试网页搜索...")
            web_results = self._search_web(keyword)
            for item in web_results:
                if not item.get('is_search_link'):
                    exists = any(r.get('question_id') == item.get('question_id') for r in results if item.get('question_id'))
                    if not exists:
                        results.append(item)
        
        # 如果没有真实数据，生成搜索链接
        real_results = [r for r in results if not r.get('is_search_link') and not r.get('is_search_suggest')]
        if not real_results:
            self.log("未找到相关内容，生成搜索链接...")
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            results.append({
                'title': f'知乎搜索"{keyword}"(综合)',
                'url': f"{self.base_url}/search?type=content&q={encoded}",
                'author': '知乎搜索',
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
            rid = r.get('question_id', r.get('title', ''))
            if rid and rid not in seen:
                seen.add(rid)
                r['heat_score'] = self._calculate_heat(r)
                unique.append(r)
        
        unique.sort(key=lambda x: x.get('heat_score', 0), reverse=True)
        
        if unique:
            self.log(f"获取 {len(unique)} 条相关热点", 'success')
        
        return unique[:self.max_posts]
    
    def _fetch_hot_list(self) -> List[Dict[str, Any]]:
        """获取知乎热榜 - 无需登录"""
        results = []
        
        # 方法1: 使用搜索建议API获取热门话题
        try:
            # 获取热门搜索建议
            hot_queries = ['AI', '2025', '科技', '新闻', '热点']
            for query in hot_queries[:2]:
                suggest_results = self._fetch_search_suggest(query)
                results.extend(suggest_results[:3])
            
            if results:
                self.log(f"搜索建议获取 {len(results)} 条", 'success')
                return results
        except Exception as e:
            self.log(f"搜索建议获取失败: {e}", 'warning')
        
        # 方法2: 尝试热榜API（需要登录）
        if self.is_logged_in():
            try:
                url = f"{self.base_url}/api/v3/feed/topstory/hot-lists/total"
                params = {'limit': 20, 'desktop': 'true'}
                headers = self.get_headers(with_cookie=True)
                
                response = requests.get(url, params=params, headers=headers, timeout=15)
                
                if response.status_code == 200:
                    data = response.json()
                    for i, item in enumerate(data.get('data', [])):
                        target = item.get('target', {})
                        result = self._parse_hot_item(target, item, i)
                        if result:
                            results.append(result)
                    
                    if results:
                        self.log(f"热榜API获取 {len(results)} 条", 'success')
            except:
                pass
        
        return results
    
    def _fetch_search_suggest(self, query: str) -> List[Dict[str, Any]]:
        """获取搜索建议 - 无需登录"""
        results = []
        
        try:
            url = f"{self.base_url}/api/v4/search/suggest"
            params = {'q': query}
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                'Accept': 'application/json',
                'Referer': 'https://www.zhihu.com/'
            }
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                for item in data.get('suggest', [])[:5]:
                    suggest_query = item.get('query', '')
                    if suggest_query:
                        import urllib.parse
                        encoded = urllib.parse.quote(suggest_query)
                        
                        result = {
                            'title': suggest_query,
                            'url': f"{self.base_url}/search?type=content&q={encoded}",
                            'author': '知乎搜索',
                            'likes': 0,
                            'comments_count': 0,
                            'is_search_suggest': True,
                            'is_real_link': True,
                            'comments': [],
                            'platform': self.platform_name
                        }
                        results.append(result)
        except:
            pass
        
        return results
    
    def _search_questions(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索相关问题 - 使用多种方式获取相关话题"""
        results = []
        
        # 方法1: 使用搜索建议API
        try:
            suggest_results = self._fetch_search_suggest(keyword)
            results.extend(suggest_results)
            
            if results:
                self.log(f"搜索建议获取 {len(results)} 条", 'success')
        except Exception as e:
            self.log(f"搜索建议失败: {e}", 'warning')
        
        # 方法2: 尝试通过网页获取搜索结果
        if len(results) < 5:
            web_results = self._search_web(keyword)
            for item in web_results:
                exists = any(r.get('question_id') == item.get('question_id') for r in results if item.get('question_id'))
                if not exists:
                    results.append(item)
        
        # 方法3: 生成搜索链接作为备选
        if not results:
            import urllib.parse
            encoded = urllib.parse.quote(keyword)
            
            # 生成不同类型的搜索入口
            search_types = [
                ('综合', 'content'),
                ('问题', 'question'),
                ('用户', 'people'),
            ]
            
            for name, stype in search_types:
                result = {
                    'title': f'知乎搜索"{keyword}"({name})',
                    'url': f"{self.base_url}/search?type={stype}&q={encoded}",
                    'author': '知乎搜索',
                    'likes': 0,
                    'comments_count': 0,
                    'is_search_link': True,
                    'is_real_link': True,
                    'comments': [],
                    'platform': self.platform_name
                }
                results.append(result)
            
            self.log(f"生成 {len(results)} 条搜索链接", 'info')
        
        return results
    
    def _search_web(self, keyword: str) -> List[Dict[str, Any]]:
        """通过网页获取搜索结果 - 多种方式"""
        results = []
        
        try:
            import urllib.parse
            from bs4 import BeautifulSoup
            
            encoded = urllib.parse.quote(keyword)
            
            # 方法1: 尝试搜索API
            api_url = f"{self.base_url}/api/v4/search_v3"
            params = {
                't': 'general',
                'q': keyword,
                'correction': 1,
                'offset': 0,
                'limit': 20,
            }
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'zh-CN,zh;q=0.9',
                'Referer': f'https://www.zhihu.com/search?type=content&q={encoded}',
                'x-api-version': '3.0.91',
                'x-requested-with': 'fetch',
            }
            
            saved_cookie = cookie_manager.get_cookies('zhihu')
            if saved_cookie:
                headers['Cookie'] = saved_cookie
            
            try:
                response = requests.get(api_url, params=params, headers=headers, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    items = data.get('data', [])
                    
                    for item in items[:15]:
                        obj = item.get('object', item)
                        obj_type = obj.get('type', item.get('type', ''))
                        
                        if obj_type == 'answer':
                            question = obj.get('question', {})
                            author = obj.get('author', {})
                            
                            result = {
                                'title': question.get('title', obj.get('title', ''))[:100],
                                'url': f"{self.base_url}/question/{question.get('id', '')}/answer/{obj.get('id', '')}",
                                'excerpt': re.sub(r'<[^>]+>', '', obj.get('excerpt', ''))[:200],
                                'author': author.get('name', '知乎用户'),
                                'question_id': str(question.get('id', '')),
                                'answer_id': str(obj.get('id', '')),
                                'likes': obj.get('voteup_count', 0),
                                'comments_count': obj.get('comment_count', 0),
                                'is_real_link': True,
                                'comments': [],
                                'platform': self.platform_name
                            }
                            if result['question_id']:
                                results.append(result)
                        
                        elif obj_type == 'question':
                            result = {
                                'title': obj.get('title', '')[:100],
                                'url': f"{self.base_url}/question/{obj.get('id', '')}",
                                'question_id': str(obj.get('id', '')),
                                'author': '知乎问题',
                                'answer_count': obj.get('answer_count', 0),
                                'follower_count': obj.get('follower_count', 0),
                                'likes': obj.get('follower_count', 0),
                                'comments_count': obj.get('comment_count', 0),
                                'is_real_link': True,
                                'comments': [],
                                'platform': self.platform_name
                            }
                            if result['question_id']:
                                results.append(result)
                        
                        elif obj_type == 'article':
                            author = obj.get('author', {})
                            result = {
                                'title': obj.get('title', '')[:100],
                                'url': f"{self.base_url}/p/{obj.get('id', '')}",
                                'excerpt': re.sub(r'<[^>]+>', '', obj.get('excerpt', ''))[:200],
                                'author': author.get('name', '知乎用户'),
                                'likes': obj.get('voteup_count', 0),
                                'comments_count': obj.get('comment_count', 0),
                                'is_real_link': True,
                                'comments': [],
                                'platform': self.platform_name
                            }
                            results.append(result)
                    
                    if results:
                        self.log(f"搜索API获取 {len(results)} 条", 'success')
            except:
                pass
            
            # 方法2: 从网页HTML提取
            if not results:
                url = f"{self.base_url}/search?type=content&q={encoded}"
                headers['Accept'] = 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
                
                response = requests.get(url, headers=headers, timeout=15)
                
                if response.status_code == 200:
                    # 尝试从初始状态提取
                    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*?});\s*</script>', response.text, re.DOTALL)
                    if match:
                        try:
                            raw_json = match.group(1)
                            raw_json = re.sub(r':undefined', ':null', raw_json)
                            data = json.loads(raw_json)
                            
                            # 尝试不同的数据路径
                            items = data.get('search', {}).get('items', [])
                            if not items:
                                items = data.get('entities', {}).get('questions', {}).values()
                            
                            for item in list(items)[:15]:
                                if isinstance(item, dict):
                                    qid = item.get('id', item.get('question_id', ''))
                                    title = item.get('title', item.get('name', ''))
                                    
                                    if qid and title:
                                        result = {
                                            'title': title[:100],
                                            'url': f"{self.base_url}/question/{qid}",
                                            'question_id': str(qid),
                                            'author': '知乎用户',
                                            'likes': item.get('voteup_count', item.get('follower_count', 0)),
                                            'comments_count': item.get('comment_count', item.get('answer_count', 0)),
                                            'is_real_link': True,
                                            'comments': [],
                                            'platform': self.platform_name
                                        }
                                        results.append(result)
                            
                            if results:
                                self.log(f"网页JSON获取 {len(results)} 条", 'success')
                        except:
                            pass
                    
                    # 从HTML提取
                    if not results:
                        soup = BeautifulSoup(response.text, 'html.parser')
                        
                        # 尝试多种选择器
                        selectors = [
                            'a[href*="/question/"]',
                            'h2.ContentItem-title a',
                            '[class*="SearchResult"] a',
                        ]
                        
                        seen_ids = set()
                        for selector in selectors:
                            links = soup.select(selector)
                            for link in links[:20]:
                                href = link.get('href', '')
                                match = re.search(r'/question/(\d+)', href)
                                if match:
                                    qid = match.group(1)
                                    if qid in seen_ids:
                                        continue
                                    seen_ids.add(qid)
                                    
                                    title = link.get_text(strip=True) or f"关于{keyword}的问题"
                                    title = title[:100]
                                    
                                    result = {
                                        'title': title,
                                        'url': f"{self.base_url}/question/{qid}",
                                        'question_id': qid,
                                        'author': '知乎用户',
                                        'likes': 0,
                                        'comments_count': 0,
                                        'is_real_link': True,
                                        'comments': [],
                                        'platform': self.platform_name
                                    }
                                    results.append(result)
                            
                            if results:
                                self.log(f"HTML提取获取 {len(results)} 条", 'success')
                                break
                    
        except Exception as e:
            self.log(f"网页搜索失败: {e}", 'warning')
        
        return results
    
    def _parse_hot_item(self, target: Dict, item: Dict, rank: int) -> Dict[str, Any]:
        """解析热榜条目 - 生成真实链接"""
        try:
            detail_text = item.get('detail_text', '')
            heat_value = 0
            heat_match = re.search(r'(\d+)\s*万', detail_text)
            if heat_match:
                heat_value = int(heat_match.group(1)) * 10000
            else:
                heat_match = re.search(r'(\d+)', detail_text.replace(' ', ''))
                if heat_match:
                    heat_value = int(heat_match.group(1))
            
            question_id = str(target.get('id', ''))
            title = target.get('title', item.get('title', ''))
            
            # 真实问题链接
            url = f"{self.base_url}/question/{question_id}" if question_id else ''
            
            result = {
                'title': title,
                'url': url,
                'excerpt': target.get('excerpt', '')[:200],
                'author': '知乎热榜',
                'question_id': question_id,
                'answer_count': target.get('answer_count', 0),
                'follower_count': target.get('follower_count', 0),
                'likes': heat_value,
                'comments_count': target.get('comment_count', 0),
                'is_hot': True,
                'heat_text': detail_text,
                'rank': rank + 1,
                'is_real_link': bool(question_id),
                'comments': [],
                'platform': self.platform_name
            }
            
            # 获取热门回答的评论
            if question_id:
                result['comments'] = self._fetch_top_answers(question_id)
            
            return result
        except:
            return None
    
    def _fetch_top_answers(self, question_id: str, limit: int = 3) -> List[Dict[str, Any]]:
        """获取热门回答作为评论"""
        comments = []
        
        try:
            url = f"{self.base_url}/api/v4/questions/{question_id}/answers"
            params = {'limit': limit, 'offset': 0, 'sort_by': 'default'}
            headers = self.get_headers(with_cookie=self.is_logged_in())
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                for item in data.get('data', [])[:limit]:
                    author = item.get('author', {})
                    excerpt = re.sub(r'<[^>]+>', '', item.get('excerpt', ''))[:150]
                    answer_id = item.get('id', '')
                    
                    comment = {
                        'text': excerpt + '...' if len(excerpt) >= 150 else excerpt,
                        'likes': item.get('voteup_count', 0),
                        'author': author.get('name', '知乎用户'),
                        'author_url': f"{self.base_url}/people/{author.get('url_token', '')}",
                        'url': f"{self.base_url}/question/{question_id}/answer/{answer_id}",
                        'reply_count': item.get('comment_count', 0),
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
        answers = item.get('answer_count', 0) or 0
        followers = item.get('follower_count', 0) or 0
        
        heat = likes + comments*20 + answers*50 + followers*5
        
        if item.get('is_hot'):
            rank = item.get('rank', 50)
            heat = max(heat, 1000000 - rank * 10000)
        
        return heat
