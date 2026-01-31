"""
Web 界面 - 增强版
支持热点搜索和AI热点自动监控推送
"""

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from typing import Dict, Any, List
import sys
import os
import threading
import time
import json
from datetime import datetime
from pathlib import Path

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 配置文件路径
CONFIG_FILE = Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) / 'data' / 'web_config.json'

def load_saved_config():
    """加载保存的配置"""
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception as e:
        print(f"⚠️ 加载配置失败: {e}")
    return {}

def save_config(config_data):
    """保存配置到文件"""
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, ensure_ascii=False, indent=2)
        print(f"✅ 配置已保存到: {CONFIG_FILE}")
        return True
    except Exception as e:
        print(f"❌ 保存配置失败: {e}")
        return False

# 加载已保存的配置
saved_config = load_saved_config()

# 全局状态存储
ai_monitor_state = {
    'is_running': False,
    'interval_minutes': saved_config.get('interval_minutes', 60),
    'last_run': saved_config.get('last_run'),
    'next_run': None,
    'latest_results': {},
    'task_thread': None,
    'push_config': saved_config.get('push_config', {
        'enabled': False,
        'webhook_url': '',
        'email': ''
    })
}


def create_app(monitor):
    """创建 Flask 应用"""
    app = Flask(__name__)
    CORS(app)
    
    # 导入 AI 监控模块
    from ai_monitor import AIHotspotMonitor
    ai_monitor = AIHotspotMonitor(monitor.config.get('config_path', 'config.yaml') if hasattr(monitor, 'config') else 'config.yaml')
    
    @app.route('/')
    def index():
        """首页"""
        return render_template('index.html', 
                          platforms=list(PLATFORMS.keys()),
                          enabled_platforms=monitor.enabled_platforms)
    
    @app.route('/search', methods=['POST'])
    def search():
        """搜索 API - 带进度"""
        data = request.get_json()
        platform = data.get('platform')
        keyword = data.get('keyword')
        
        if not keyword:
            return jsonify({'error': '请提供搜索关键词'}), 400
        
        search_log = []
        
        def log_progress(msg):
            search_log.append({
                'time': datetime.now().strftime('%H:%M:%S'),
                'message': msg
            })
        
        if platform == 'all':
            log_progress(f"开始在所有平台搜索: {keyword}")
            results = {}
            for p in monitor.enabled_platforms:
                log_progress(f"正在搜索 {p}...")
                try:
                    r = monitor.search_hotspot(p, keyword)
                    results[p] = r
                    log_progress(f"{p} 找到 {len(r)} 条结果")
                except Exception as e:
                    log_progress(f"{p} 搜索失败: {str(e)}")
                    results[p] = []
        else:
            log_progress(f"开始搜索 {platform}: {keyword}")
            results = monitor.search_hotspot(platform, keyword)
            log_progress(f"找到 {len(results)} 条结果")
            results = {platform: results}
        
        # 计算总热度统计
        total_items = sum(len(v) for v in results.values())
        log_progress(f"搜索完成，共 {total_items} 条热点")
        
        return jsonify({
            'success': True, 
            'results': results,
            'search_log': search_log,
            'total': total_items
        })
    
    @app.route('/platforms')
    def platforms():
        """获取平台列表"""
        return jsonify({
            'all': list(PLATFORMS.keys()),
            'enabled': monitor.enabled_platforms
        })
    
    # ============ 登录管理 API ============
    
    from cookie_manager import cookie_manager
    from browser_login import open_login_browser, cancel_login, get_login_status as get_browser_login_status, start_vnc_server, stop_vnc_server, get_vnc_status, open_desktop_browser, close_desktop_browser, get_desktop_browser_status, sync_cookies_from_browser
    
    @app.route('/auth/status')
    def auth_status():
        """获取所有平台登录状态"""
        cookie_status = cookie_manager.get_all_status()
        browser_status = get_browser_login_status()
        
        # 合并状态
        combined_status = {}
        for platform in ['bilibili', 'weibo', 'xiaohongshu', 'zhihu']:
            combined_status[platform] = {
                'logged_in': cookie_status.get(platform, False),
                'browser_running': browser_status.get(platform, {}).get('running', False),
                'message': browser_status.get(platform, {}).get('message', '')
            }
        
        return jsonify({
            'success': True,
            'status': combined_status
        })
    
    @app.route('/auth/login', methods=['POST'])
    def auth_login():
        """保存平台Cookie（手动方式）"""
        data = request.get_json()
        platform = data.get('platform')
        cookies = data.get('cookies', '')
        username = data.get('username', '')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        if not cookies:
            return jsonify({'success': False, 'error': '请提供Cookie'}), 400
        
        # 保存Cookie
        cookie_manager.set_cookies(platform, cookies, {'username': username})
        
        return jsonify({
            'success': True,
            'message': f'{platform} 登录信息已保存'
        })
    
    @app.route('/auth/browser-login', methods=['POST'])
    def auth_browser_login():
        """打开浏览器进行真实登录"""
        data = request.get_json() or {}
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        # 检查是否已有登录窗口
        status = get_browser_login_status(platform)
        if status.get('running'):
            return jsonify({
                'success': False, 
                'error': '登录窗口已打开，请在浏览器中完成登录',
                'status': status
            })
        
        # 打开浏览器登录
        result = open_login_browser(platform)
        
        return jsonify(result)
    
    @app.route('/auth/browser-login/cancel', methods=['POST'])
    def auth_browser_login_cancel():
        """取消浏览器登录"""
        data = request.get_json() or {}
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        result = cancel_login(platform)
        return jsonify(result)
    
    @app.route('/auth/browser-login/status')
    def auth_browser_login_status():
        """获取浏览器登录状态"""
        platform = request.args.get('platform')
        status = get_browser_login_status(platform)
        return jsonify({'success': True, 'status': status})
    
    @app.route('/auth/logout', methods=['POST'])
    def auth_logout():
        """清除平台Cookie"""
        data = request.get_json()
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        cookie_manager.clear_cookies(platform)
        
        return jsonify({
            'success': True,
            'message': f'{platform} 已退出登录'
        })
    
    @app.route('/auth/verify', methods=['POST'])
    def auth_verify():
        """验证Cookie健康状态"""
        data = request.get_json() or {}
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        result = cookie_manager.verify_cookie_health(platform)
        
        return jsonify({
            'success': True,
            'platform': platform,
            'healthy': result.get('healthy', False),
            'message': result.get('message', '')
        })
    
    @app.route('/auth/info/<platform>')
    def auth_info(platform):
        """获取平台登录信息"""
        is_logged_in = cookie_manager.is_logged_in(platform)
        info = cookie_manager.get_cookie_info(platform)
        
        return jsonify({
            'success': True,
            'logged_in': is_logged_in,
            'info': info
        })
    
    # ============ VNC 远程登录 API ============
    
    @app.route('/vnc/status')
    def vnc_status():
        """获取VNC服务状态"""
        status = get_vnc_status()
        return jsonify({'success': True, **status})
    
    @app.route('/vnc/start', methods=['POST'])
    def vnc_start():
        """启动VNC服务"""
        result = start_vnc_server()
        return jsonify(result)
    
    @app.route('/vnc/stop', methods=['POST'])
    def vnc_stop():
        """停止VNC服务"""
        result = stop_vnc_server()
        return jsonify(result)
    
    # ============ 桌面浏览器登录 API (更轻量) ============
    
    @app.route('/desktop/open', methods=['POST'])
    def desktop_open():
        """在系统桌面打开浏览器 - 通过wayvnc查看"""
        data = request.get_json() or {}
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        result = open_desktop_browser(platform)
        return jsonify(result)
    
    @app.route('/desktop/close', methods=['POST'])
    def desktop_close():
        """关闭桌面浏览器"""
        result = close_desktop_browser()
        return jsonify(result)
    
    @app.route('/desktop/status')
    def desktop_status():
        """获取桌面浏览器状态"""
        status = get_desktop_browser_status()
        return jsonify({'success': True, **status})
    
    @app.route('/desktop/sync-cookies', methods=['POST'])
    def desktop_sync_cookies():
        """从桌面浏览器同步Cookie"""
        data = request.get_json() or {}
        platform = data.get('platform')
        
        if not platform:
            return jsonify({'success': False, 'error': '请指定平台'}), 400
        
        result = sync_cookies_from_browser(platform)
        return jsonify(result)
    
    # ============ AI 热点监控 API ============
    
    @app.route('/ai/search', methods=['POST'])
    def ai_search():
        """搜索 AI 热点"""
        data = request.get_json() or {}
        keywords = data.get('keywords', None)
        
        print(f"\n🤖 Web请求：搜索AI热点...")
        
        try:
            results = ai_monitor.search_ai_hotspots(keywords)
            
            # 保存最新结果
            ai_monitor_state['latest_results'] = results
            ai_monitor_state['last_run'] = datetime.now().isoformat()
            
            # 转换结果为可序列化格式
            serializable_results = {}
            for source, items in results.items():
                serializable_results[source] = items
            
            # 统计
            total_items = sum(len(items) for items in results.values())
            
            return jsonify({
                'success': True,
                'results': serializable_results,
                'total': total_items,
                'timestamp': ai_monitor_state['last_run']
            })
        except Exception as e:
            print(f"❌ AI搜索失败: {e}")
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/arxiv', methods=['GET'])
    def ai_arxiv():
        """获取 arXiv 论文"""
        try:
            papers = ai_monitor.fetch_arxiv_papers()
            return jsonify({'success': True, 'results': papers, 'count': len(papers)})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/huggingface', methods=['GET'])
    def ai_huggingface():
        """获取 Hugging Face 模型"""
        try:
            models = ai_monitor.fetch_huggingface_models()
            return jsonify({'success': True, 'results': models, 'count': len(models)})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/reddit', methods=['GET'])
    def ai_reddit():
        """获取 Reddit AI 帖子"""
        try:
            posts = ai_monitor.fetch_reddit_ai_posts()
            return jsonify({'success': True, 'results': posts, 'count': len(posts)})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/news', methods=['GET'])
    def ai_news():
        """获取科技新闻"""
        try:
            news = ai_monitor.fetch_tech_news()
            return jsonify({'success': True, 'results': news, 'count': len(news)})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/status', methods=['GET'])
    def ai_status():
        """获取 AI 监控状态"""
        return jsonify({
            'is_running': ai_monitor_state['is_running'],
            'interval_minutes': ai_monitor_state['interval_minutes'],
            'last_run': ai_monitor_state['last_run'],
            'next_run': ai_monitor_state['next_run'],
            'push_config': ai_monitor_state['push_config']
        })
    
    @app.route('/ai/start', methods=['POST'])
    def ai_start():
        """启动定时监控"""
        data = request.get_json() or {}
        interval = data.get('interval', 60)
        push_config = data.get('push_config', {})
        
        if ai_monitor_state['is_running']:
            return jsonify({'error': '监控任务已在运行中'}), 400
        
        ai_monitor_state['interval_minutes'] = interval
        ai_monitor_state['push_config'].update(push_config)
        ai_monitor_state['is_running'] = True
        
        def monitoring_task():
            while ai_monitor_state['is_running']:
                try:
                    print(f"\n⏰ [{datetime.now().strftime('%H:%M:%S')}] 执行AI热点监控任务...")
                    
                    # 执行搜索
                    results = ai_monitor.search_ai_hotspots()
                    ai_monitor_state['latest_results'] = results
                    ai_monitor_state['last_run'] = datetime.now().isoformat()
                    
                    # 保存报告
                    report_file = ai_monitor.save_ai_report(results)
                    print(f"✅ 报告已保存: {report_file}")
                    
                    # 推送通知
                    if ai_monitor_state['push_config'].get('enabled'):
                        send_push_notification(results, ai_monitor_state['push_config'])
                    
                    # 计算下次运行时间
                    next_run_time = datetime.now().timestamp() + ai_monitor_state['interval_minutes'] * 60
                    ai_monitor_state['next_run'] = datetime.fromtimestamp(next_run_time).isoformat()
                    
                except Exception as e:
                    print(f"❌ 监控任务出错: {e}")
                
                # 等待下次执行
                for _ in range(ai_monitor_state['interval_minutes'] * 60):
                    if not ai_monitor_state['is_running']:
                        break
                    time.sleep(1)
        
        ai_monitor_state['task_thread'] = threading.Thread(target=monitoring_task, daemon=True)
        ai_monitor_state['task_thread'].start()
        
        return jsonify({
            'success': True,
            'message': f'监控任务已启动，间隔 {interval} 分钟',
            'interval': interval
        })
    
    @app.route('/ai/stop', methods=['POST'])
    def ai_stop():
        """停止定时监控"""
        if not ai_monitor_state['is_running']:
            return jsonify({'error': '没有正在运行的监控任务'}), 400
        
        ai_monitor_state['is_running'] = False
        ai_monitor_state['next_run'] = None
        
        return jsonify({
            'success': True,
            'message': '监控任务已停止'
        })
    
    @app.route('/ai/push/config', methods=['POST'])
    def ai_push_config():
        """配置推送设置"""
        data = request.get_json() or {}
        
        ai_monitor_state['push_config'].update({
            'enabled': data.get('enabled', False),
            'webhook_url': data.get('webhook_url', ''),
            'email': data.get('email', '')
        })
        
        # 保存配置到文件
        save_config({
            'interval_minutes': ai_monitor_state['interval_minutes'],
            'push_config': ai_monitor_state['push_config'],
            'last_run': ai_monitor_state['last_run']
        })
        
        return jsonify({
            'success': True,
            'push_config': ai_monitor_state['push_config']
        })
    
    @app.route('/ai/config', methods=['GET'])
    def ai_get_config():
        """获取保存的配置"""
        return jsonify({
            'success': True,
            'interval_minutes': ai_monitor_state['interval_minutes'],
            'push_config': ai_monitor_state['push_config']
        })
    
    @app.route('/ai/push/test', methods=['POST'])
    def ai_push_test():
        """测试推送 - 支持企业微信、飞书、钉钉"""
        data = request.get_json() or {}
        webhook_url = data.get('webhook_url', ai_monitor_state['push_config'].get('webhook_url', '')).strip()
        
        if not webhook_url:
            return jsonify({'error': '请提供 Webhook URL'}), 400
        
        test_text = f"""🔔 AI热点监控 - 测试推送

✅ 推送配置成功！
⏰ 时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

如果您看到这条消息，说明 Webhook 配置正确。"""

        # 根据 Webhook 类型构建消息格式
        if 'qyapi.weixin.qq.com' in webhook_url or 'wecom' in webhook_url:
            # 企业微信
            message = {"msgtype": "text", "text": {"content": test_text}}
        elif 'open.feishu.cn' in webhook_url or 'feishu' in webhook_url:
            # 飞书
            message = {"msg_type": "text", "content": {"text": test_text}}
        elif 'oapi.dingtalk.com' in webhook_url or 'dingtalk' in webhook_url:
            # 钉钉
            message = {"msgtype": "text", "text": {"content": test_text}}
        elif 'discord.com/api/webhooks' in webhook_url:
            # Discord
            message = {"content": test_text}
        elif 'slack.com' in webhook_url:
            # Slack
            message = {"text": test_text}
        else:
            # 通用格式
            message = {"msgtype": "text", "text": {"content": test_text}}
        
        try:
            import requests as req
            headers = {'Content-Type': 'application/json'}
            response = req.post(webhook_url, json=message, headers=headers, timeout=15)
            
            if response.status_code == 200:
                return jsonify({'success': True, 'message': '测试推送成功！请检查您的消息接收端'})
            else:
                return jsonify({'error': f'推送失败，状态码: {response.status_code}，响应: {response.text[:100]}'}), 500
        except Exception as e:
            return jsonify({'error': f'推送失败: {str(e)}'}), 500
    
    @app.route('/ai/reports', methods=['GET'])
    def ai_reports():
        """获取历史报告列表"""
        try:
            reports_dir = Path('output/ai_hotspots')
            if not reports_dir.exists():
                return jsonify({'success': True, 'reports': []})
            
            reports = []
            for f in sorted(reports_dir.glob('*.md'), reverse=True)[:20]:
                reports.append({
                    'filename': f.name,
                    'created': datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                    'size': f.stat().st_size
                })
            
            return jsonify({'success': True, 'reports': reports})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/report/<filename>', methods=['GET'])
    def ai_report_content(filename):
        """获取报告内容"""
        try:
            report_path = Path('output/ai_hotspots') / filename
            if not report_path.exists():
                return jsonify({'error': '报告不存在'}), 404
            
            with open(report_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return jsonify({'success': True, 'content': content, 'filename': filename})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    @app.route('/ai/latest', methods=['GET'])
    def ai_latest():
        """获取最新的监控结果"""
        return jsonify({
            'success': True,
            'results': ai_monitor_state['latest_results'],
            'last_run': ai_monitor_state['last_run']
        })
    
    # ============ 回复建议 API（登录后可用）============
    
    @app.route('/reply/suggest', methods=['POST'])
    def reply_suggest():
        """生成回复建议 - 需要登录"""
        data = request.get_json() or {}
        platform = data.get('platform')
        post_title = data.get('post_title', '')
        post_content = data.get('post_content', '')
        comment_text = data.get('comment_text', '')
        reply_style = data.get('style', 'professional')  # professional, friendly, humorous
        
        if not platform:
            return jsonify({'error': '请指定平台'}), 400
        
        # 检查登录状态
        if not cookie_manager.is_logged_in(platform):
            return jsonify({
                'success': False,
                'error': '请先登录该平台',
                'require_login': True
            }), 401
        
        # 生成回复建议
        suggestions = generate_reply_suggestions(
            platform=platform,
            post_title=post_title,
            post_content=post_content,
            comment_text=comment_text,
            style=reply_style
        )
        
        return jsonify({
            'success': True,
            'suggestions': suggestions,
            'platform': platform,
            'require_confirm': True  # 需要人工确认
        })
    
    @app.route('/reply/templates', methods=['GET'])
    def reply_templates():
        """获取回复模板"""
        platform = request.args.get('platform', 'general')
        
        templates = get_reply_templates(platform)
        
        return jsonify({
            'success': True,
            'templates': templates
        })
    
    @app.route('/reply/history', methods=['GET'])
    def reply_history():
        """获取回复历史"""
        platform = request.args.get('platform')
        limit = int(request.args.get('limit', 20))
        
        history = get_reply_history(platform, limit)
        
        return jsonify({
            'success': True,
            'history': history
        })
    
    @app.route('/reply/save', methods=['POST'])
    def reply_save():
        """保存回复记录（人工确认后）"""
        data = request.get_json() or {}
        
        platform = data.get('platform')
        post_url = data.get('post_url', '')
        reply_text = data.get('reply_text', '')
        status = data.get('status', 'confirmed')  # confirmed, sent, cancelled
        
        if not platform or not reply_text:
            return jsonify({'error': '缺少必要参数'}), 400
        
        save_reply_record(platform, post_url, reply_text, status)
        
        return jsonify({
            'success': True,
            'message': '回复记录已保存'
        })
    
    return app


# ============ 回复建议辅助函数 ============

def generate_reply_suggestions(platform: str, post_title: str, post_content: str, 
                                comment_text: str, style: str = 'professional') -> List[Dict]:
    """
    生成智能回复建议
    
    Args:
        platform: 平台名称
        post_title: 帖子标题
        post_content: 帖子内容
        comment_text: 要回复的评论（可选）
        style: 回复风格
    
    Returns:
        回复建议列表
    """
    suggestions = []
    
    # 根据风格定义语气
    style_configs = {
        'professional': {
            'tone': '专业、理性',
            'emoji_level': 'low',
            'length': 'medium'
        },
        'friendly': {
            'tone': '亲切、友好',
            'emoji_level': 'medium',
            'length': 'medium'
        },
        'humorous': {
            'tone': '幽默、风趣',
            'emoji_level': 'high',
            'length': 'short'
        }
    }
    
    config = style_configs.get(style, style_configs['professional'])
    
    # 根据内容生成建议
    context = f"{post_title} {post_content} {comment_text}".lower()
    
    # 基于关键词的智能回复模板
    if any(word in context for word in ['好', '棒', '赞', '喜欢', '支持', '感谢']):
        # 正面回应
        if style == 'professional':
            suggestions.append({
                'text': '感谢您的认可和支持！如果您有任何建议或想法，欢迎随时交流。',
                'type': 'positive_response',
                'confidence': 0.9
            })
        elif style == 'friendly':
            suggestions.append({
                'text': '谢谢亲的支持！有你们的鼓励我会继续努力的~ 💪',
                'type': 'positive_response',
                'confidence': 0.9
            })
        else:
            suggestions.append({
                'text': '哈哈谢谢认可！被夸得都不好意思了 😆',
                'type': 'positive_response',
                'confidence': 0.85
            })
    
    if any(word in context for word in ['问', '请问', '怎么', '如何', '什么', '哪里', '吗']):
        # 问题回应
        if style == 'professional':
            suggestions.append({
                'text': '您好，关于您的问题，我认为[具体回答]。如需更多信息，欢迎继续交流。',
                'type': 'question_response',
                'confidence': 0.85,
                'needs_edit': True
            })
        elif style == 'friendly':
            suggestions.append({
                'text': '哈喽~关于这个问题呢，[具体回答]，希望对你有帮助！有问题随时问我哦~',
                'type': 'question_response',
                'confidence': 0.85,
                'needs_edit': True
            })
        else:
            suggestions.append({
                'text': '这个问题问得好！简单来说就是[具体回答]，懂了吗朋友们 😎',
                'type': 'question_response',
                'confidence': 0.8,
                'needs_edit': True
            })
    
    if any(word in context for word in ['不好', '差', '问题', 'bug', '建议', '改进']):
        # 反馈回应
        if style == 'professional':
            suggestions.append({
                'text': '感谢您的反馈，我们会认真考虑您的建议。如果方便的话，能否详细说明一下具体情况？',
                'type': 'feedback_response',
                'confidence': 0.9
            })
        elif style == 'friendly':
            suggestions.append({
                'text': '感谢提出的建议！我们会努力改进的，有任何想法都可以告诉我们哦~',
                'type': 'feedback_response',
                'confidence': 0.85
            })
        else:
            suggestions.append({
                'text': '收到！这个反馈很有价值，我们马上安排！💪',
                'type': 'feedback_response',
                'confidence': 0.8
            })
    
    # 通用回复
    if not suggestions:
        if style == 'professional':
            suggestions.append({
                'text': '感谢您的评论！如有任何问题或建议，欢迎继续交流。',
                'type': 'general',
                'confidence': 0.7
            })
        elif style == 'friendly':
            suggestions.append({
                'text': '谢谢评论！有什么想法都可以分享给我们哦~ ❤️',
                'type': 'general',
                'confidence': 0.7
            })
        else:
            suggestions.append({
                'text': '感谢老铁关注！有什么想说的尽管说 🤝',
                'type': 'general',
                'confidence': 0.65
            })
    
    # 根据平台添加特定建议
    platform_specific = get_platform_specific_suggestions(platform, context, style)
    suggestions.extend(platform_specific)
    
    return suggestions


def get_platform_specific_suggestions(platform: str, context: str, style: str) -> List[Dict]:
    """获取平台特定的回复建议"""
    suggestions = []
    
    if platform == 'weibo':
        if style == 'friendly':
            suggestions.append({
                'text': '转发支持一下！[给力]',
                'type': 'platform_specific',
                'confidence': 0.6
            })
    
    elif platform == 'xiaohongshu':
        if style == 'friendly':
            suggestions.append({
                'text': '姐妹说得对！收藏了 📌',
                'type': 'platform_specific',
                'confidence': 0.6
            })
    
    elif platform == 'bilibili':
        if style == 'humorous':
            suggestions.append({
                'text': '三连支持UP主！🎉',
                'type': 'platform_specific',
                'confidence': 0.6
            })
    
    elif platform == 'zhihu':
        if style == 'professional':
            suggestions.append({
                'text': '这个回答很有参考价值，已赞。如果能补充一下[具体方面]会更完善。',
                'type': 'platform_specific',
                'confidence': 0.65,
                'needs_edit': True
            })
    
    return suggestions


def get_reply_templates(platform: str) -> List[Dict]:
    """获取回复模板库"""
    common_templates = [
        {'category': '感谢', 'text': '感谢您的评论和支持！', 'style': 'professional'},
        {'category': '感谢', 'text': '谢谢亲的关注~ ❤️', 'style': 'friendly'},
        {'category': '回复问题', 'text': '您好，关于您的问题...', 'style': 'professional'},
        {'category': '回复问题', 'text': '哈喽~这个问题是这样的...', 'style': 'friendly'},
        {'category': '处理反馈', 'text': '感谢您的反馈，我们会认真考虑。', 'style': 'professional'},
        {'category': '互动', 'text': '同意你的观点！', 'style': 'general'},
    ]
    
    platform_templates = {
        'weibo': [
            {'category': '互动', 'text': '转发支持！[给力]', 'style': 'friendly'},
            {'category': '感谢', 'text': '谢谢粉丝的支持！爱你们~', 'style': 'friendly'},
        ],
        'xiaohongshu': [
            {'category': '互动', 'text': '姐妹说得太对了！已收藏 📌', 'style': 'friendly'},
            {'category': '分享', 'text': '这个真的很好用！推荐给大家~', 'style': 'friendly'},
        ],
        'bilibili': [
            {'category': '互动', 'text': '三连支持！', 'style': 'friendly'},
            {'category': '感谢', 'text': '感谢观众老爷的支持！', 'style': 'humorous'},
        ],
        'zhihu': [
            {'category': '讨论', 'text': '这个观点很有深度，补充一点...', 'style': 'professional'},
            {'category': '感谢', 'text': '受教了，感谢分享！', 'style': 'professional'},
        ]
    }
    
    return common_templates + platform_templates.get(platform, [])


def get_reply_history(platform: str = None, limit: int = 20) -> List[Dict]:
    """获取回复历史记录"""
    history_file = Path('data/reply_history.json')
    
    try:
        if history_file.exists():
            with open(history_file, 'r', encoding='utf-8') as f:
                all_history = json.load(f)
            
            if platform:
                history = [h for h in all_history if h.get('platform') == platform]
            else:
                history = all_history
            
            return history[-limit:]
    except:
        pass
    
    return []


def save_reply_record(platform: str, post_url: str, reply_text: str, status: str):
    """保存回复记录"""
    history_file = Path('data/reply_history.json')
    history_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        if history_file.exists():
            with open(history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
        else:
            history = []
        
        history.append({
            'platform': platform,
            'post_url': post_url,
            'reply_text': reply_text,
            'status': status,
            'timestamp': datetime.now().isoformat()
        })
        
        # 只保留最近500条
        history = history[-500:]
        
        with open(history_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存回复记录失败: {e}")


def send_push_notification(results: Dict, push_config: Dict):
    """发送推送通知 - 支持企业微信、飞书、钉钉"""
    import requests as req
    
    webhook_url = push_config.get('webhook_url', '').strip()
    if not webhook_url:
        print("⚠️ 未配置 Webhook URL，跳过推送")
        return
    
    # 统计数据
    total_items = sum(len(items) for items in results.values())
    
    # 构建消息文本
    time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # 构建热点列表
    highlights_text = []
    for source, items in results.items():
        source_name = {
            'arxiv': '📚 arXiv论文',
            'huggingface': '🤗 HuggingFace',
            'reddit_ai': '💬 Reddit',
            'tech_news': '📰 科技新闻',
            'xiaohongshu_social': '🔴 小红书',
            'weibo_social': '🟡 微博',
            'zhihu_social': '🔵 知乎',
            'bilibili_social': '🟣 B站'
        }.get(source, source)
        
        for item in items[:2]:  # 每个源取前2条
            title = item.get('title', item.get('model_name', 'N/A'))[:60]
            url = item.get('url', item.get('link', ''))
            if url:
                highlights_text.append(f"• [{source_name}] {title}\n  {url}")
            else:
                highlights_text.append(f"• [{source_name}] {title}")
    
    highlights_str = '\n'.join(highlights_text[:10])  # 最多10条
    
    # 完整消息文本
    full_message = f"""🤖 AI热点监控更新

⏰ 时间: {time_str}
📊 共发现 {total_items} 条热点

🔥 精选热点:
{highlights_str}

---
来自 AI热点监控系统"""

    # 检测 Webhook 类型并构建对应格式
    message = None
    
    if 'qyapi.weixin.qq.com' in webhook_url or 'wecom' in webhook_url:
        # 企业微信格式
        message = {
            "msgtype": "text",
            "text": {
                "content": full_message
            }
        }
        print("📤 检测到企业微信 Webhook")
    
    elif 'open.feishu.cn' in webhook_url or 'feishu' in webhook_url:
        # 飞书格式
        message = {
            "msg_type": "text",
            "content": {
                "text": full_message
            }
        }
        print("📤 检测到飞书 Webhook")
    
    elif 'oapi.dingtalk.com' in webhook_url or 'dingtalk' in webhook_url:
        # 钉钉格式
        message = {
            "msgtype": "text",
            "text": {
                "content": full_message
            }
        }
        print("📤 检测到钉钉 Webhook")
    
    elif 'discord.com/api/webhooks' in webhook_url:
        # Discord 格式
        message = {
            "content": full_message
        }
        print("📤 检测到 Discord Webhook")
    
    elif 'slack.com' in webhook_url:
        # Slack 格式
        message = {
            "text": full_message
        }
        print("📤 检测到 Slack Webhook")
    
    else:
        # 通用格式
        message = {
            "msgtype": "text",
            "text": {
                "content": full_message
            }
        }
        print("📤 使用通用 Webhook 格式")
    
    try:
        headers = {'Content-Type': 'application/json'}
        response = req.post(webhook_url, json=message, headers=headers, timeout=15)
        
        print(f"📨 Webhook 响应: {response.status_code}")
        
        if response.status_code == 200:
            print(f"✅ 推送通知发送成功")
        else:
            print(f"⚠️ 推送通知发送失败: {response.status_code}")
            print(f"   响应内容: {response.text[:200]}")
    except Exception as e:
        print(f"❌ 推送通知发送出错: {e}")


# 导入 PLATFORMS（需要在 app 创建后）
from main import PLATFORMS
