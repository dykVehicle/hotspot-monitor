"""
知乎平台爬虫
"""

import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import random
from .base import BasePlatform


class ZhihuPlatform(BasePlatform):
    """知乎平台"""
    
    @property
    def platform_name(self) -> str:
        return "知乎"
    
    @property
    def base_url(self) -> str:
        return "https://www.zhihu.com"
    
    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """搜索知乎热点"""
        results = []
        
        try:
            url = f"{self.base_url}/search?type=content&q={keyword}"
            headers = self.get_headers()
            
            self.log(f"正在搜索: {keyword}")
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 知乎搜索结果
            items = soup.find_all('div', class_='List-item') or soup.find_all('div', {'data-za-extra-value': True})
            
            for i, item in enumerate(items[:self.max_posts]):
                try:
                    # 提取标题
                    title_elem = item.find('span', class_='Highlight') or item.find('a', class_='QuestionMainTitle')
                    title = title_elem.get_text(strip=True) if title_elem else "无标题"
                    
                    # 提取作者
                    author_elem = item.find('a', class_='AuthorInfo-name')
                    author = author_elem.get_text(strip=True) if author_elem else "匿名用户"
                    
                    # 提取链接
                    link_elem = item.find('a', class_='ContentItem-title') or item.find('a', href=True)
                    url = link_elem['href'] if link_elem else self.base_url
                    
                    # 模拟数据
                    likes = random.randint(50, 5000)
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
            "这个问题很有深度",
            "赞同楼主观点",
            "补充一点看法",
            "我也遇到了这个问题",
            "专业回答",
            "学到了",
            "感谢分享",
            "有启发",
            "讨论很热烈",
            "期待更多分析"
        ]
        
        comments = []
        for i in range(count):
            comments.append({
                'text': random.choice(mock_comments),
                'likes': random.randint(1, 200)
            })
        
        return comments
