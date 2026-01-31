#!/bin/bash

# AI热点监控启动脚本

echo "🤖 AI热点监控工具启动脚本"
echo "========================="

# 检查虚拟环境是否存在
if [ ! -d "venv" ]; then
    echo "⚠️  警告: 虚拟环境不存在，正在创建..."
    python3 -m venv venv
    if [ $? -ne 0 ]; then
        echo "❌ 无法创建虚拟环境"
        exit 1
    fi
fi

# 激活虚拟环境
source venv/bin/activate

# 检查是否传入了参数
if [ $# -eq 0 ]; then
    echo "📖 使用方法:"
    echo "  ./run_ai_monitor.sh              # 显示帮助信息"
    echo "  ./run_ai_monitor.sh search       # 搜索AI热点"
    echo "  ./run_ai_monitor.sh continuous   # 连续监控模式"
    echo "  ./run_ai_monitor.sh test         # 测试功能"
    echo ""
    echo "🔧 高级用法:"
    echo "  ./run_ai_monitor.sh search \"大模型\"          # 搜索特定关键词"
    echo "  ./run_ai_monitor.sh continuous 30             # 每30分钟监控一次"
    echo ""
    exit 0
fi

case $1 in
    "test")
        echo "🔍 运行AI监控功能测试..."
        python test_ai_monitor.py
        ;;
    "search")
        if [ -n "$2" ]; then
            echo "🔍 搜索AI热点: $2"
            python ai_monitor.py --keyword "$2"
        else
            echo "🔍 搜索默认AI热点..."
            python ai_monitor.py
        fi
        ;;
    "continuous")
        interval=${2:-60}  # 默认60分钟
        echo "🔄 开始连续AI热点监控，间隔: ${interval}分钟"
        python ai_monitor.py --continuous --interval $interval
        ;;
    *)
        echo "❌ 未知命令: $1"
        echo "可用命令: test, search, continuous"
        exit 1
        ;;
esac

# 停用虚拟环境
deactivate