#!/usr/bin/env python3
"""
AI热点监控增强模块
用于自动搜索和跟踪AI相关的最新热点事件和进展
"""

import time
import schedule
import threading
from datetime import datetime
from typing import List, Dict, Any, Optional
import requests
from pathlib import Path
import json
import feedparser  # 用于RSS订阅
import re
from collections import defaultdict

from main import HotspotMonitor


class AIHotspotMonitor(HotspotMonitor):
    """AI热点监控增强类"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        super().__init__(config_path)
        
        # AI相关的额外关键词
        self.ai_keywords = [
            'AI', '人工智能', '机器学习', '深度学习', '大模型', 'GPT', 'ChatGPT',
            'OpenAI', 'Google AI', 'Gemini', 'Claude', 'Anthropic', 'Stable Diffusion',
            'Midjourney', 'AI绘画', '自然语言处理', '计算机视觉', '强化学习',
            'transformer', '神经网络', 'AI芯片', '英伟达', 'AI创业', 'AI伦理',
            'AGI', '通用人工智能', '多模态AI', 'AI助手', 'AI应用', 'AI新闻',
            'AI研究', 'AI突破', 'AI创新', 'AI趋势', 'AI进展', 'AI热点'
        ]
        
        # AI相关的平台和数据源
        self.ai_sources = {
            'arxiv': self.fetch_arxiv_papers,  # 学术论文
            'huggingface': self.fetch_huggingface_models,  # 模型库
            'reddit_ai': self.fetch_reddit_ai_posts,  # Reddit AI板块
            'tech_news': self.fetch_tech_news,  # 科技新闻
        }
        
        # 初始化存储目录
        self.output_dir = Path(self.config.get('output', {}).get('dir', 'output'))
        self.ai_output_dir = self.output_dir / 'ai_hotspots'
        self.ai_output_dir.mkdir(exist_ok=True)
    
    def add_ai_keywords(self, keywords: List[str]):
        """添加自定义AI关键词"""
        for keyword in keywords:
            if keyword not in self.ai_keywords:
                self.ai_keywords.append(keyword)
    
    def get_relevant_ai_keywords(self, time_window_hours: int = 24) -> List[str]:
        """根据最近讨论热度获取最相关的AI关键词"""
        # 这里可以实现更复杂的算法，比如基于历史数据统计
        # 当前简单返回预设的AI关键词列表
        return self.ai_keywords
    
    def fetch_arxiv_papers(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        """获取arXiv上最新的AI相关论文"""
        if keywords is None:
            keywords = ['artificial intelligence', 'machine learning', 'deep learning']
        
        papers = []
        try:
            # arXiv API 查询
            base_url = "http://export.arxiv.org/api/query?"
            search_query = " OR ".join([f"all:{kw}" for kw in keywords])
            query = f"{base_url}search_query={search_query}&sortBy=submittedDate&sortOrder=descending&max_results=10"
            
            response = requests.get(query)
            if response.status_code == 200:
                import xml.etree.ElementTree as ET
                root = ET.fromstring(response.content)
                
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                
                for entry in root.findall('atom:entry', ns):
                    paper = {
                        'title': entry.find('atom:title', ns).text.strip(),
                        'summary': entry.find('atom:summary', ns).text.strip(),
                        'authors': [author.find('atom:name', ns).text for author in entry.findall('atom:author', ns)],
                        'published': entry.find('atom:published', ns).text,
                        'updated': entry.find('atom:updated', ns).text,
                        'url': entry.find('atom:id', ns).text,
                        'source': 'arXiv',
                        'platform': 'academic'
                    }
                    papers.append(paper)
                    
        except Exception as e:
            print(f"❌ 获取arXiv论文失败: {e}")
        
        return papers
    
    def fetch_huggingface_models(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        """获取Hugging Face上最新的AI模型"""
        if keywords is None:
            keywords = ['llm', 'large language model', 'ai', 'transformer']
        
        models = []
        try:
            # Hugging Face API 查询
            for keyword in keywords[:3]:  # 只查询前几个关键词避免太多请求
                url = f"https://huggingface.co/api/models?search={keyword}&sort=downloads&direction=-1&limit=5"
                
                response = requests.get(url)
                if response.status_code == 200:
                    data = response.json()
                    
                    for model in data:
                        model_info = {
                            'id': model.get('id', ''),
                            'model_name': model.get('modelId', ''),
                            'author': model.get('author', ''),
                            'downloads': model.get('downloads', 0),
                            'tags': model.get('tags', []),
                            'pipeline_tag': model.get('pipeline_tag', ''),
                            'url': f"https://huggingface.co/{model.get('modelId', '')}",
                            'created': model.get('createdAt', ''),
                            'source': 'Hugging Face',
                            'platform': 'model_hub'
                        }
                        models.append(model_info)
                        
        except Exception as e:
            print(f"❌ 获取Hugging Face模型失败: {e}")
        
        return models
    
    def fetch_reddit_ai_posts(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        """获取Reddit上AI相关子版块的热门帖子"""
        if keywords is None:
            keywords = ['MachineLearning', 'ArtificialInteligence', 'LocalLLaMA']
        
        posts = []
        try:
            headers = {'User-Agent': 'AI-Hotspot-Monitor/1.0'}
            
            for subreddit in keywords[:3]:  # 只查询前几个子版块
                url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=10"
                
                response = requests.get(url, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    
                    for post in data['data']['children']:
                        post_data = post['data']
                        post_info = {
                            'title': post_data.get('title', ''),
                            'url': f"https://www.reddit.com{post_data.get('permalink', '')}",
                            'author': post_data.get('author', ''),
                            'score': post_data.get('score', 0),
                            'num_comments': post_data.get('num_comments', 0),
                            'created_utc': post_data.get('created_utc', 0),
                            'subreddit': post_data.get('subreddit', ''),
                            'source': 'Reddit',
                            'platform': 'social'
                        }
                        posts.append(post_info)
                        
        except Exception as e:
            print(f"❌ 获取Reddit帖子失败: {e}")
        
        return posts
    
    def fetch_tech_news(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        """获取科技新闻源的AI相关新闻"""
        if keywords is None:
            keywords = ['AI', 'artificial intelligence', 'machine learning']
        
        news_items = []
        try:
            # 使用News API (需要API密钥) 或者RSS源
            rss_feeds = [
                'https://www.technologyreview.com/topic/artificial-intelligence/feed/',
                'https://feeds.axios.com/axios-future-proof/rss',
                'https://www.wired.com/feed/category/ai/latest/rss'
            ]
            
            for feed_url in rss_feeds:
                try:
                    feed = feedparser.parse(feed_url)
                    for entry in feed.entries[:5]:  # 只取前5篇
                        news_item = {
                            'title': entry.title,
                            'summary': entry.summary,
                            'link': entry.link,
                            'published': entry.published if hasattr(entry, 'published') else '',
                            'source': feed.feed.title if hasattr(feed, 'feed') else 'Tech News',
                            'platform': 'news'
                        }
                        news_items.append(news_item)
                except Exception as e:
                    print(f"❌ 解析RSS源失败 {feed_url}: {e}")
                    continue
                    
        except Exception as e:
            print(f"❌ 获取科技新闻失败: {e}")
        
        return news_items
    
    def search_ai_hotspots(self, custom_keywords: List[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """搜索AI相关热点"""
        print("\n🤖 开始搜索AI相关热点...")
        
        all_results = {}
        
        # 获取AI相关关键词
        ai_keywords = custom_keywords if custom_keywords else self.get_relevant_ai_keywords()
        
        # 搜索传统社交平台
        for platform in self.enabled_platforms:
            print(f"\n🔍 搜索 {platform} 平台的AI相关内容...")
            # 对每个AI关键词进行搜索
            platform_results = []
            for keyword in ai_keywords[:3]:  # 只搜索前3个关键词避免过多请求
                results = self.search_hotspot(platform, keyword)
                platform_results.extend(results)
            
            all_results[f"{platform}_social"] = platform_results
        
        # 搜索AI专用平台和数据源
        for source_name, source_func in self.ai_sources.items():
            print(f"\n🔍 搜索 {source_name} 的AI相关内容...")
            try:
                source_results = source_func(ai_keywords[:5])  # 使用前5个关键词
                all_results[source_name] = source_results
            except Exception as e:
                print(f"❌ 搜索 {source_name} 失败: {e}")
                all_results[source_name] = []
        
        return all_results
    
    def generate_ai_report(self, results: Dict[str, List[Dict[str, Any]]], 
                          report_title: str = "AI热点报告") -> str:
        """生成AI热点报告"""
        report = []
        report.append(f"# {report_title}")
        report.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        total_items = 0
        
        for source, items in results.items():
            if not items:
                continue
                
            source_name = source.replace('_', ' ').upper()
            report.append(f"## {source_name} ({len(items)} 项)")
            report.append("")
            
            for i, item in enumerate(items[:10], 1):  # 只显示前10项
                title = item.get('title', item.get('model_name', item.get('id', 'N/A')))
                url = item.get('url', item.get('link', '#'))
                
                report.append(f"### {i}. {title}")
                
                # 根据不同来源类型显示不同信息
                if 'summary' in item:
                    summary = item['summary'][:200] + "..." if len(item['summary']) > 200 else item['summary']
                    report.append(f"> {summary}")
                
                if 'author' in item:
                    report.append(f"- 作者: {item['author']}")
                
                if 'downloads' in item:
                    report.append(f"- 下载量: {item['downloads']:,}")
                
                if 'score' in item:
                    report.append(f"- 评分: {item['score']}")
                
                if 'num_comments' in item:
                    report.append(f"- 评论数: {item['num_comments']}")
                
                if 'published' in item:
                    report.append(f"- 发布时间: {item['published']}")
                
                report.append(f"- 链接: {url}")
                report.append("")
                
            total_items += len(items)
        
        report.append(f"---")
        report.append(f"总计: {total_items} 项内容")
        
        return "\n".join(report)
    
    def save_ai_report(self, results: Dict[str, List[Dict[str, Any]]], 
                      filename: str = None) -> str:
        """保存AI热点报告到文件"""
        if filename is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"ai_hotspot_report_{timestamp}.md"
        
        filepath = self.ai_output_dir / filename
        report_content = self.generate_ai_report(results)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        print(f"✅ AI热点报告已保存至: {filepath}")
        return str(filepath)
    
    def run_continuous_monitoring(self, interval_minutes: int = 60):
        """运行连续监控"""
        print(f"🔄 开始连续AI热点监控，间隔: {interval_minutes}分钟")
        
        def job():
            print(f"\n⏰ [{datetime.now().strftime('%H:%M:%S')}] 开始执行AI热点监控任务...")
            results = self.search_ai_hotspots()
            report_file = self.save_ai_report(results)
            print(f"✅ 监控任务完成，报告已保存: {report_file}")
        
        # 立即执行一次
        job()
        
        # 设置定时任务
        schedule.every(interval_minutes).minutes.do(job)
        
        # 启动调度器
        while True:
            schedule.run_pending()
            time.sleep(1)


def main():
    """主函数 - AI热点监控增强版"""
    import argparse
    
    parser = argparse.ArgumentParser(description='AI热点监控工具增强版')
    parser.add_argument('--keyword', '-k', type=str,
                       help='搜索关键词')
    parser.add_argument('--continuous', '-c', action='store_true',
                       help='连续监控模式')
    parser.add_argument('--interval', '-i', type=int, default=60,
                       help='监控间隔（分钟）')
    parser.add_argument('--config', '--conf', type=str, default='config.yaml',
                       help='配置文件路径')
    
    args = parser.parse_args()
    
    monitor = AIHotspotMonitor(args.config)
    
    if args.continuous:
        # 连续监控模式
        monitor.run_continuous_monitoring(args.interval)
    else:
        # 单次搜索模式
        results = monitor.search_ai_hotspots([args.keyword] if args.keyword else None)
        
        # 生成并保存报告
        report_file = monitor.save_ai_report(results)
        
        # 显示简要摘要
        total_items = sum(len(items) for items in results.values())
        print(f"\n📊 搜索完成，共找到 {total_items} 项AI相关热点")
        print(f"📄 报告已保存至: {report_file}")


if __name__ == '__main__':
    main()