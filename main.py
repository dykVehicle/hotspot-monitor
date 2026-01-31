#!/usr/bin/env python3
"""
多平台热点监控和评论分析工具
主程序入口
"""

import sys
import argparse
from typing import List, Dict, Any
from pathlib import Path
import yaml

# 导入平台模块
from platforms.xiaohongshu import XiaohongshuPlatform
from platforms.weibo import WeiboPlatform
from platforms.zhihu import ZhihuPlatform
from platforms.bilibili import BilibiliPlatform

# 配置
PLATFORMS = {
    'xiaohongshu': XiaohongshuPlatform,
    'weibo': WeiboPlatform,
    'zhihu': ZhihuPlatform,
    'bilibili': BilibiliPlatform,
}

class HotspotMonitor:
    """热点监控主类"""
    
    def __init__(self, config_path: str = 'config.yaml'):
        self.config = self.load_config(config_path)
        self.enabled_platforms = self.get_enabled_platforms()
    
    def load_config(self, path: str) -> Dict[str, Any]:
        """加载配置文件"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            print(f"⚠️  配置文件 {path} 不存在，使用默认配置")
            return self.get_default_config()
        except Exception as e:
            print(f"❌ 加载配置失败: {e}")
            return self.get_default_config()
    
    def get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'platforms': {
                'xiaohongshu': {'enabled': True, 'max_posts': 10},
                'weibo': {'enabled': True, 'max_posts': 20},
                'zhihu': {'enabled': True, 'max_posts': 10},
                'bilibili': {'enabled': True, 'max_posts': 10},
            },
            'keywords': ['AI', '人工智能', '科技'],
            'output': 'output'
        }
    
    def get_enabled_platforms(self) -> List[str]:
        """获取启用的平台列表"""
        enabled = []
        for name, config in self.config.get('platforms', {}).items():
            if config.get('enabled', False):
                enabled.append(name)
        return enabled
    
    def search_hotspot(self, platform: str, keyword: str) -> List[Dict[str, Any]]:
        """搜索热点内容"""
        if platform not in PLATFORMS:
            print(f"❌ 不支持的平台: {platform}")
            print(f"   支持的平台: {', '.join(PLATFORMS.keys())}")
            return []
        
        print(f"\n🔍 正在搜索 {platform} 平台的热点: {keyword}")
        
        try:
            platform_instance = PLATFORMS[platform](self.config.get('platforms', {}).get(platform, {}))
            results = platform_instance.search(keyword)
            
            print(f"✅ 找到 {len(results)} 条结果")
            return results
        except Exception as e:
            print(f"❌ 搜索失败: {e}")
            return []
    
    def search_all_platforms(self, keyword: str) -> Dict[str, List[Dict[str, Any]]]:
        """搜索所有平台"""
        print(f"\n🔍 在所有平台搜索: {keyword}")
        print(f"   启用的平台: {', '.join(self.enabled_platforms)}")
        
        all_results = {}
        for platform in self.enabled_platforms:
            results = self.search_hotspot(platform, keyword)
            all_results[platform] = results
        
        return all_results
    
    def display_results(self, results: Dict[str, List[Dict[str, Any]]], max_comments: int = 5):
        """展示结果"""
        print("\n" + "="*60)
        print("📊 搜索结果")
        print("="*60)
        
        total = 0
        for platform, posts in results.items():
            if not posts:
                continue
            
            print(f"\n🎯 {platform.upper()}")
            print("-" * 60)
            
            for i, post in enumerate(posts[:10], 1):  # 最多显示10条
                print(f"\n【{i}】{post.get('title', 'N/A')}")
                print(f"    作者: {post.get('author', 'N/A')}")
                print(f"    热度: {post.get('likes', 0)}")
                print(f"    链接: {post.get('url', 'N/A')}")
                
                # 显示评论
                comments = post.get('comments', [])
                if comments:
                    print(f"    💬 热门评论 ({len(comments)} 条):")
                    for j, comment in enumerate(comments[:max_comments], 1):
                        print(f"        {j}. {comment.get('text', 'N/A')}")
                        print(f"           👍 {comment.get('likes', 0)} 点赞")
                
                total += 1
        
        print(f"\n" + "="*60)
        print(f"📈 总计: {total} 条热点")
        print("="*60)

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='多平台热点监控工具')
    parser.add_argument('--platform', '-p', type=str, 
                       help='指定平台 (xiaohongshu, weibo, zhihu, bilibili)')
    parser.add_argument('--keyword', '-k', type=str,
                       help='搜索关键词')
    parser.add_argument('--all', '-a', action='store_true',
                       help='搜索所有平台')
    parser.add_argument('--web', '-w', action='store_true',
                       help='启动 Web 界面')
    parser.add_argument('--config', '-c', type=str, default='config.yaml',
                       help='配置文件路径')
    
    args = parser.parse_args()
    
    monitor = HotspotMonitor(args.config)
    
    # Web 界面模式
    if args.web:
        from web.app import create_app
        app = create_app(monitor)
        print("\n🌐 Web 界面启动中...")
        print("   访问 http://localhost:5000")
        # debug=False 避免热重载杀死子进程(如桌面浏览器)
        app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
        return
    
    # CLI 搜索模式
    if not args.keyword:
        print("❌ 请提供搜索关键词 (--keyword 或 -k)")
        print("   示例: python main.py --platform weibo --keyword AI")
        sys.exit(1)
    
    if args.all:
        # 搜索所有平台
        results = monitor.search_all_platforms(args.keyword)
        monitor.display_results(results)
    else:
        if not args.platform:
            print("❌ 请指定平台 (--platform 或 -p)")
            print(f"   支持的平台: {', '.join(PLATFORMS.keys())}")
            print("   或使用 --all 搜索所有平台")
            sys.exit(1)
        
        # 搜索指定平台
        results = monitor.search_hotspot(args.platform, args.keyword)
        monitor.display_results({args.platform: results})

if __name__ == '__main__':
    main()
