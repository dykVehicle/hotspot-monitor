#!/usr/bin/env python3
"""
AI热点监控测试脚本
用于验证AI热点监控功能的基本实现
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_ai_monitor():
    """测试AI热点监控功能"""
    print("🔍 开始测试AI热点监控功能...")
    
    try:
        # 尝试导入AI监控模块
        from ai_monitor import AIHotspotMonitor
        
        print("✅ 成功导入AIHotspotMonitor类")
        
        # 创建实例
        monitor = AIHotspotMonitor('ai_config.yaml')
        print("✅ 成功创建AIHotspotMonitor实例")
        
        # 测试获取AI关键词
        keywords = monitor.get_relevant_ai_keywords()
        print(f"✅ 获取到 {len(keywords)} 个AI相关关键词")
        print(f"   示例关键词: {keywords[:5]}")
        
        # 显示可用的数据源
        print(f"✅ 可用AI数据源: {list(monitor.ai_sources.keys())}")
        
        print("\n🤖 AI热点监控功能准备就绪!")
        print("\n💡 使用方法:")
        print("   # 搜索AI相关热点")
        print("   python ai_monitor.py --keyword \"大模型\"")
        print("")
        print("   # 连续监控AI热点（每60分钟检查一次）")
        print("   python ai_monitor.py --continuous --interval 60")
        print("")
        print("   # 使用自定义配置文件")
        print("   python ai_monitor.py --config ai_config.yaml --keyword \"AI进展\"")
        
        return True
        
    except ImportError as e:
        print(f"❌ 导入错误: {e}")
        print("\n💡 提示: 请先安装依赖包:")
        print("   source venv/bin/activate")
        print("   pip install -r requirements.txt")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    success = test_ai_monitor()
    
    if success:
        print("\n🎉 AI热点监控功能已成功集成到hotspot-monitor项目中!")
        print("\n📋 功能特点:")
        print("   • 自动搜索多个社交媒体平台的AI相关内容")
        print("   • 监控学术论文(arXiv)、模型库(Hugging Face)等专业平台")
        print("   • 跟踪Reddit AI社区和科技新闻源")
        print("   • 生成详细的AI热点进展报告")
        print("   • 支持连续监控和定时报告")
    else:
        print("\n⚠️  需要解决依赖问题后才能完整使用AI监控功能")