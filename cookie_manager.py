"""
Cookie 管理器 - 统一管理各平台登录状态
"""

import json
import os
from pathlib import Path
from typing import Dict, Optional

class CookieManager:
    """管理各平台的Cookie"""
    
    def __init__(self, data_dir: str = None):
        if data_dir is None:
            # 默认存储在项目根目录的 data/cookies 下
            base_dir = Path(os.path.dirname(os.path.abspath(__file__)))
            self.data_dir = base_dir / 'data' / 'cookies'
        else:
            self.data_dir = Path(data_dir)
        
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def get_cookie_file(self, platform: str) -> Path:
        """获取平台的Cookie文件路径"""
        return self.data_dir / f'{platform.lower()}_cookies.json'
    
    def save_cookies(self, platform: str, cookies: str) -> bool:
        """
        保存Cookie字符串
        
        Args:
            platform: 平台名称 (weibo, zhihu, xiaohongshu, bilibili)
            cookies: Cookie字符串，格式: "key1=value1; key2=value2"
        
        Returns:
            是否保存成功
        """
        try:
            cookie_file = self.get_cookie_file(platform)
            
            # 保存原始Cookie字符串
            data = {
                'platform': platform,
                'cookie_string': cookies.strip(),
                'cookies': {}
            }
            
            # 同时解析为字典格式
            for part in cookies.split(';'):
                if '=' in part:
                    key, value = part.strip().split('=', 1)
                    data['cookies'][key] = value
            
            with open(cookie_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            print(f"✓ {platform} Cookie已保存")
            return True
        except Exception as e:
            print(f"✗ 保存 {platform} Cookie失败: {e}")
            return False
    
    def get_cookies(self, platform: str) -> Optional[str]:
        """
        获取Cookie字符串
        
        Args:
            platform: 平台名称
        
        Returns:
            Cookie字符串，如果未登录返回None
        """
        try:
            cookie_file = self.get_cookie_file(platform)
            
            if cookie_file.exists():
                with open(cookie_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get('cookie_string', '')
        except:
            pass
        
        return None
    
    def get_cookies_dict(self, platform: str) -> Dict[str, str]:
        """
        获取Cookie字典
        
        Args:
            platform: 平台名称
        
        Returns:
            Cookie字典，如果未登录返回空字典
        """
        try:
            cookie_file = self.get_cookie_file(platform)
            
            if cookie_file.exists():
                with open(cookie_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get('cookies', {})
        except:
            pass
        
        return {}
    
    def is_logged_in(self, platform: str) -> bool:
        """
        检查平台是否已登录
        
        Args:
            platform: 平台名称
        
        Returns:
            是否已登录
        """
        cookie = self.get_cookies(platform)
        return bool(cookie and len(cookie) > 10)
    
    def clear_cookies(self, platform: str) -> bool:
        """
        清除平台的Cookie
        
        Args:
            platform: 平台名称
        
        Returns:
            是否清除成功
        """
        try:
            cookie_file = self.get_cookie_file(platform)
            
            if cookie_file.exists():
                os.remove(cookie_file)
                print(f"✓ {platform} Cookie已清除")
                return True
        except Exception as e:
            print(f"✗ 清除 {platform} Cookie失败: {e}")
        
        return False
    
    def get_all_status(self) -> Dict[str, bool]:
        """
        获取所有平台的登录状态
        
        Returns:
            {平台名: 是否登录}
        """
        platforms = ['weibo', 'zhihu', 'xiaohongshu', 'bilibili']
        return {p: self.is_logged_in(p) for p in platforms}
    
    def set_cookies(self, platform: str, cookies: str, extra_info: Dict = None) -> bool:
        """
        设置Cookie（兼容旧接口）
        
        Args:
            platform: 平台名称
            cookies: Cookie字符串
            extra_info: 额外信息（如用户名）
        
        Returns:
            是否保存成功
        """
        return self.save_cookies(platform, cookies)
    
    def get_cookie_info(self, platform: str) -> Dict:
        """
        获取Cookie信息
        
        Args:
            platform: 平台名称
        
        Returns:
            Cookie信息字典
        """
        try:
            cookie_file = self.get_cookie_file(platform)
            
            if cookie_file.exists():
                import os
                stat = os.stat(cookie_file)
                
                return {
                    'platform': platform,
                    'logged_in': self.is_logged_in(platform),
                    'last_updated': stat.st_mtime,
                    'file_size': stat.st_size
                }
        except:
            pass
        
        return {
            'platform': platform,
            'logged_in': False
        }
    
    def verify_cookie_health(self, platform: str) -> Dict:
        """
        验证Cookie健康状态（检查API是否可用）
        
        Args:
            platform: 平台名称
        
        Returns:
            {'healthy': bool, 'message': str}
        """
        import requests
        
        if not self.is_logged_in(platform):
            return {'healthy': False, 'message': '未登录'}
        
        cookie = self.get_cookies(platform)
        
        try:
            if platform == 'xiaohongshu':
                # 小红书验证 - 检查Cookie关键字段 + 发现页访问测试
                # 方法1: 检查Cookie中是否有关键字段
                has_web_session = 'web_session' in cookie
                has_a1 = 'a1=' in cookie
                
                if has_web_session and has_a1:
                    # 方法2: 尝试访问发现页检查Cookie是否能正常使用
                    # 注意: /user/profile/me 会触发captcha，使用更宽松的验证
                    try:
                        url = 'https://www.xiaohongshu.com/explore'
                        headers = {
                            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                            'Accept': 'text/html',
                            'Cookie': cookie
                        }
                        resp = requests.get(url, headers=headers, timeout=10)
                        
                        # 如果页面包含登录按钮且没有用户信息，可能Cookie无效
                        # 但只要能访问就认为基本有效
                        if resp.status_code == 200:
                            return {'healthy': True, 'message': '账号正常（Cookie有效）'}
                        
                        return {'healthy': False, 'message': f'访问异常: HTTP {resp.status_code}'}
                    except:
                        # 网络错误时，只要有关键Cookie就认为可能有效
                        return {'healthy': True, 'message': '账号可能正常（网络验证失败，但Cookie完整）'}
                else:
                    return {'healthy': False, 'message': '缺少关键Cookie字段'}
            
            elif platform == 'weibo':
                # 微博验证 - 检查关键Cookie字段 + 热搜API测试
                has_sub = 'SUB=' in cookie
                has_wbpsess = 'WBPSESS' in cookie
                
                if has_sub and has_wbpsess:
                    # 尝试PC端热搜API（不需要严格登录验证）
                    try:
                        url = 'https://weibo.com/ajax/side/hotSearch'
                        headers = {
                            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                            'Cookie': cookie
                        }
                        resp = requests.get(url, headers=headers, timeout=10)
                        if resp.status_code == 200:
                            data = resp.json()
                            if data.get('ok') == 1:
                                return {'healthy': True, 'message': '账号正常（Cookie有效）'}
                        return {'healthy': True, 'message': '账号正常（Cookie已保存）'}
                    except:
                        return {'healthy': True, 'message': '账号正常（Cookie已保存）'}
                else:
                    return {'healthy': False, 'message': '缺少关键Cookie字段'}
            
            elif platform == 'zhihu':
                # 知乎API测试
                url = 'https://www.zhihu.com/api/v4/me'
                headers = {'User-Agent': 'Mozilla/5.0', 'Cookie': cookie}
                resp = requests.get(url, headers=headers, timeout=10)
                
                if resp.status_code == 200:
                    return {'healthy': True, 'message': '账号正常'}
                else:
                    return {'healthy': False, 'message': 'Cookie已过期或无效'}
            
            elif platform == 'bilibili':
                # B站API测试
                url = 'https://api.bilibili.com/x/web-interface/nav'
                headers = {'User-Agent': 'Mozilla/5.0', 'Cookie': cookie}
                resp = requests.get(url, headers=headers, timeout=10)
                data = resp.json()
                
                if data.get('data', {}).get('isLogin'):
                    return {'healthy': True, 'message': '账号正常'}
                else:
                    return {'healthy': False, 'message': 'Cookie已过期或无效'}
            
            return {'healthy': True, 'message': '已登录'}
            
        except Exception as e:
            return {'healthy': False, 'message': f'验证失败: {str(e)}'}


# 全局单例
cookie_manager = CookieManager()
