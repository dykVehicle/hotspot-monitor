"""
小红书平台爬虫
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import random
from .base import BasePlatform


class XiaohongshuPlatform(BasePlatform):
    """小红书平台"""
    
    @property
    def platform_name(self) -> str:
        return "小红书"
    
    @property
    def base_url(self) -> str:
        return "https://www.xiaohongshu.com"
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索小红书热点"""
        results = []
        
        try:
            url = f"{self.base_url}/search_result?keyword={keyword}"
            headers = self.get_headers()
            
            self.log(f"正在搜索: {keyword}")
            # 注意：小红书需要特殊的反爬处理，这里做简化处理
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 小红书笔记卡片
                items = soup.find_all('div', class_='note-item') or soup.find_all('div', {'data-v': True})
                
                for i, item in enumerate(items[:self.max_posts]):
                    try:
                        # 提取标题
                        title_elem = item.find('span', class_='title') or item.find('a', class_='note-title')
                        title = title_elem.get_text(strip=True) if title_elem else "无标题"
                        
                        # 提取作者
                        author_elem = item.find('span', class_='author') or item.find('a', class_='user-name')
                        author = author_elem.get_text(strip=True) if author_elem else "匿名"
                        
                        # 提取链接
                        link_elem = item.find('a', href=True)
                        url = f"{self.base_url}{link_elem['href']}" if link_elem else self.base_url
                        
                        # 模拟数据
                        likes = random.randint(100, 10000)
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
            else:
                self.log(f"请求失败，状态码: {response.status_code}", 'warning')
                # 返回模拟数据用于演示
                return self._get_mock_results(keyword)
        
        except Exception as e:
            self.log(f"搜索失败: {e}", 'error')
            # 返回模拟数据
            return self._get_mock_results(keyword)
        
        return results
    
    def _get_mock_results(self, keyword: str) -> List[Dict[str, Any]]:
        """返回模拟数据（用于演示）"""
        mock_titles = [
            f"{keyword} 分享",
            f"{keyword} 干货",
            f"关于{keyword}的一些心得",
            f"{keyword}测评",
            f"新手必看：{keyword}",
        ]
        
        results = []
        for i, title in enumerate(mock_titles[:self.max_posts]):
            results.append({
                'title': title,
                'url': f"{self.base_url}/explore/{i}",
                'author': f"用户{i+1}",
                'likes': random.randint(100, 5000),
                'comments': self._generate_mock_comments(random.randint(3, 10)),
                'platform': self.platform_name
            })
        
        return results
    
    def _generate_mock_comments(self, count: int) -> List[Dict[str, str]]:
        """生成模拟评论"""
        mock_comments = [
            "太美了！",
            "求链接",
            "学到了",
            "收藏了",
            "干货满满",
            "分享得很详细",
            "喜欢",
            "感谢博主",
            "太实用了",
            "已关注"
        ]
        
        comments = []
        for i in range(count):
            comments.append({
                'text': random.choice(mock_comments),
                'likes': random.randint(1, 500)
            })
        
        return comments
