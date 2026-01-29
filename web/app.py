"""
Web 界面
"""

from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from typing import Dict, Any
import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def create_app(monitor):
    """创建 Flask 应用"""
    app = Flask(__name__)
    CORS(app)
    
    @app.route('/')
    def index():
        """首页"""
        return render_template('index.html', 
                          platforms=list(PLATFORMS.keys()),
                          enabled_platforms=monitor.enabled_platforms)
    
    @app.route('/search', methods=['POST'])
    def search():
        """搜索 API"""
        data = request.get_json()
        platform = data.get('platform')
        keyword = data.get('keyword')
        
        if not keyword:
            return jsonify({'error': '请提供搜索关键词'}), 400
        
        if platform == 'all':
            results = monitor.search_all_platforms(keyword)
        else:
            results = monitor.search_hotspot(platform, keyword)
            results = {platform: results}
        
        return jsonify({'success': True, 'results': results})
    
    @app.route('/platforms')
    def platforms():
        """获取平台列表"""
        return jsonify({
            'all': list(PLATFORMS.keys()),
            'enabled': monitor.enabled_platforms
        })
    
    return app


# 导入 PLATFORMS（需要在 app 创建后）
from main import PLATFORMS
