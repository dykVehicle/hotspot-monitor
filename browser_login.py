"""
浏览器登录模块 - 弹出真实登录页面获取 Cookie
支持虚拟显示器(Xvfb) + noVNC 远程访问
"""

import time
import threading
import subprocess
import os
import signal
from typing import Dict, Optional, Callable
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.common.exceptions import TimeoutException, WebDriverException

from cookie_manager import cookie_manager

# VNC服务状态
vnc_server = {
    'xvfb_process': None,
    'x11vnc_process': None,
    'novnc_process': None,
    'display': ':99',
    'vnc_port': 5901,  # 使用5901避免与系统wayvnc冲突
    'novnc_port': 6080,
    'running': False
}

# 系统桌面浏览器状态
desktop_browser = {
    'process': None,
    'platform': None,
    'running': False
}


# 各平台登录配置
PLATFORM_LOGIN_CONFIG = {
    'bilibili': {
        'name': 'B站',
        'login_url': 'https://passport.bilibili.com/login',
        'success_url_contains': ['bilibili.com/'],
        'success_cookie_key': 'SESSDATA',
        'wait_element': None,
    },
    'weibo': {
        'name': '微博',
        'login_url': 'https://passport.weibo.com/sso/signin?entry=miniblog&source=miniblog',
        'success_url_contains': ['weibo.com/', 'weibo.cn/'],
        'success_cookie_key': 'SUB',
        'wait_element': None,
    },
    'xiaohongshu': {
        'name': '小红书',
        'login_url': 'https://www.xiaohongshu.com/explore',
        'success_url_contains': ['xiaohongshu.com/'],
        'success_cookie_key': 'web_session',
        'wait_element': None,
    },
    'zhihu': {
        'name': '知乎',
        'login_url': 'https://www.zhihu.com/signin',
        'success_url_contains': ['zhihu.com/'],
        'success_cookie_key': 'z_c0',
        'wait_element': None,
    },
}


# 存储登录状态
login_status = {
    'bilibili': {'running': False, 'success': False, 'message': ''},
    'weibo': {'running': False, 'success': False, 'message': ''},
    'xiaohongshu': {'running': False, 'success': False, 'message': ''},
    'zhihu': {'running': False, 'success': False, 'message': ''},
}


def get_chrome_driver(headless: bool = False) -> webdriver.Chrome:
    """获取 Chrome/Chromium WebDriver"""
    options = Options()
    
    # 基本设置
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-gpu')
    options.add_argument('--window-size=1200,800')
    options.add_argument('--disable-blink-features=AutomationControlled')
    
    # 设置用户代理
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    if headless:
        options.add_argument('--headless=new')
    
    # 检测可用的浏览器
    import shutil
    import os
    
    # 可能的浏览器路径
    browser_paths = [
        '/usr/bin/chromium-browser',
        '/usr/bin/chromium',
        '/usr/bin/google-chrome',
        '/usr/bin/google-chrome-stable',
    ]
    
    # 可能的chromedriver路径
    driver_paths = [
        '/usr/bin/chromedriver',
        '/usr/local/bin/chromedriver',
        shutil.which('chromedriver'),
    ]
    
    # 找到可用的浏览器
    browser_path = None
    for path in browser_paths:
        if path and os.path.exists(path):
            browser_path = path
            break
    
    # 找到可用的driver
    driver_path = None
    for path in driver_paths:
        if path and os.path.exists(path):
            driver_path = path
            break
    
    if browser_path:
        options.binary_location = browser_path
        print(f"📌 使用浏览器: {browser_path}")
    
    try:
        if driver_path:
            service = Service(executable_path=driver_path)
            print(f"📌 使用驱动: {driver_path}")
            driver = webdriver.Chrome(service=service, options=options)
        else:
            driver = webdriver.Chrome(options=options)
    except Exception as e:
        error_msg = str(e)
        if 'Chrome instance exited' in error_msg or 'cannot open display' in error_msg.lower():
            raise WebDriverException(
                "无法打开浏览器窗口。可能原因：\n"
                "1. 当前环境没有显示器（如SSH远程连接）\n"
                "2. 没有安装图形界面\n\n"
                "解决方案：请使用「手动输入Cookie」方式登录"
            )
        raise WebDriverException(f"无法启动浏览器: {e}")
    
    # 隐藏自动化标志
    try:
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': '''
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
            '''
        })
    except:
        pass  # Chromium可能不支持此命令
    
    return driver


def open_desktop_browser(platform: str) -> Dict:
    """
    在系统桌面上打开浏览器 - 用户通过系统VNC(wayvnc)查看和操作
    这是最轻量的方式，利用已有的桌面环境
    """
    global desktop_browser
    
    if platform not in PLATFORM_LOGIN_CONFIG:
        return {'success': False, 'error': f'不支持的平台: {platform}'}
    
    config = PLATFORM_LOGIN_CONFIG[platform]
    
    # 检查是否有wayland显示器
    wayland_display = None
    try:
        # 查找wayfire/wayland会话 (排除.lock文件)
        import glob
        wayland_sockets = [s for s in glob.glob('/run/user/1000/wayland-*') if not s.endswith('.lock')]
        if wayland_sockets:
            wayland_display = os.path.basename(wayland_sockets[0])
    except:
        pass
    
    if not wayland_display:
        return {
            'success': False, 
            'error': '未找到桌面环境，请确保树莓派已启动图形界面'
        }
    
    # 关闭之前的浏览器
    if desktop_browser['process']:
        try:
            desktop_browser['process'].terminate()
            desktop_browser['process'].wait(timeout=3)
        except:
            try:
                desktop_browser['process'].kill()
            except:
                pass
    
    try:
        # 在系统桌面打开Chromium
        env = os.environ.copy()
        env['WAYLAND_DISPLAY'] = wayland_display
        env['XDG_RUNTIME_DIR'] = '/run/user/1000'
        # 移除X11显示器变量，避免干扰Wayland
        if 'DISPLAY' in env:
            del env['DISPLAY']
        
        # 使用固定的用户数据目录，保存登录状态
        user_data_dir = os.path.join(os.path.dirname(__file__), 'data', 'chromium_profile')
        os.makedirs(user_data_dir, exist_ok=True)
        
        print(f"🌐 在系统桌面打开 {config['name']} 登录页面...")
        print(f"📺 请通过VNC客户端连接 192.168.1.57:5900 查看浏览器")
        print(f"📌 环境: WAYLAND_DISPLAY={wayland_display}")
        print(f"📁 用户数据: {user_data_dir}")
        
        desktop_browser['process'] = subprocess.Popen(
            [
                '/usr/bin/chromium-browser', 
                '--ozone-platform=wayland', 
                f'--user-data-dir={user_data_dir}',  # 保存登录状态
                '--new-window', 
                config['login_url']
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True
        )
        desktop_browser['platform'] = platform
        desktop_browser['running'] = True
        
        # 启动Cookie监控线程
        def monitor_login():
            time.sleep(5)  # 等待浏览器启动
            timeout = 300  # 5分钟超时
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                if not desktop_browser['running']:
                    break
                time.sleep(5)
            
            desktop_browser['running'] = False
        
        thread = threading.Thread(target=monitor_login, daemon=True)
        thread.start()
        
        return {
            'success': True,
            'message': f'{config["name"]} 登录页面已在桌面打开',
            'platform': platform,
            'vnc_host': '192.168.1.57:5900',
            'use_system_vnc': True,
            'tip': '请使用VNC客户端连接 192.168.1.57:5900 完成登录，然后手动复制Cookie'
        }
        
    except Exception as e:
        return {'success': False, 'error': f'打开浏览器失败: {str(e)}'}


def close_desktop_browser() -> Dict:
    """关闭桌面浏览器"""
    global desktop_browser
    
    if desktop_browser['process']:
        try:
            desktop_browser['process'].terminate()
            desktop_browser['process'].wait(timeout=3)
        except:
            try:
                desktop_browser['process'].kill()
            except:
                pass
    
    desktop_browser['process'] = None
    desktop_browser['platform'] = None
    desktop_browser['running'] = False
    
    return {'success': True, 'message': '浏览器已关闭'}


def get_desktop_browser_status() -> Dict:
    """获取桌面浏览器状态"""
    return {
        'running': desktop_browser['running'],
        'platform': desktop_browser['platform'],
        'vnc_host': '192.168.1.57:5900'
    }


def sync_cookies_from_browser(platform: str) -> Dict:
    """
    从Chromium浏览器中提取指定平台的Cookie（支持加密Cookie解密）
    用户在桌面浏览器登录后，调用此函数同步Cookie
    """
    if platform not in PLATFORM_LOGIN_CONFIG:
        return {'success': False, 'error': f'不支持的平台: {platform}'}
    
    config = PLATFORM_LOGIN_CONFIG[platform]
    
    # 平台域名映射
    domain_map = {
        'bilibili': ['bilibili.com'],
        'weibo': ['weibo.com', 'weibo.cn'],
        'xiaohongshu': ['xiaohongshu.com'],
        'zhihu': ['zhihu.com'],
    }
    
    domains = domain_map.get(platform, [])
    if not domains:
        return {'success': False, 'error': f'未配置平台域名: {platform}'}
    
    try:
        # 优先从自定义数据目录读取Cookie（桌面浏览器使用的目录）
        custom_profile_dir = os.path.join(os.path.dirname(__file__), 'data', 'chromium_profile')
        custom_cookie_path = os.path.join(custom_profile_dir, 'Default', 'Cookies')
        
        # 使用的Cookie数据库路径
        if os.path.exists(custom_cookie_path):
            cookie_db_path = custom_cookie_path
            print(f"📁 使用自定义数据目录: {cookie_db_path}")
        else:
            cookie_db_path = os.path.expanduser('~/.config/chromium/Default/Cookies')
            print(f"📁 使用系统默认目录: {cookie_db_path}")
        
        cookies = []
        
        # 方法1: 使用browser_cookie3（可以解密加密的Cookie）
        try:
            import browser_cookie3
            
            # 指定Cookie文件路径
            cj = browser_cookie3.chromium(cookie_file=cookie_db_path, domain_name=domains[0])
            
            for domain in domains:
                for cookie in cj:
                    if domain in cookie.domain:
                        cookies.append({
                            'name': cookie.name,
                            'value': cookie.value,
                            'domain': cookie.domain,
                        })
            
            if cookies:
                print(f"📦 browser_cookie3 获取到 {len(cookies)} 个Cookie")
        except Exception as e:
            print(f"⚠️ browser_cookie3 失败: {e}")
            cookies = []
        
        # 方法2: 如果browser_cookie3失败，尝试直接读取（旧方法）
        if not cookies:
            import sqlite3
            import shutil
            import tempfile
            
            if os.path.exists(cookie_db_path):
                with tempfile.NamedTemporaryFile(delete=False, suffix='.db') as tmp:
                    tmp_path = tmp.name
                shutil.copy2(cookie_db_path, tmp_path)
                
                conn = sqlite3.connect(tmp_path)
                cursor = conn.cursor()
                
                for domain in domains:
                    cursor.execute('''
                        SELECT name, value, host_key
                        FROM cookies 
                        WHERE host_key LIKE ? AND value != ''
                    ''', (f'%{domain}%',))
                    
                    for row in cursor.fetchall():
                        name, value, host = row
                        if value:
                            cookies.append({
                                'name': name,
                                'value': value,
                                'domain': host,
                            })
                
                conn.close()
                os.unlink(tmp_path)
        
        if not cookies:
            return {
                'success': False, 
                'error': f'未找到{config["name"]}的Cookie。\n\n可能原因：\n1. 浏览器未登录\n2. Cookie已加密（请关闭浏览器后重试）\n3. 使用「手动输入Cookie」方式'
            }
        
        # 去重
        seen = set()
        unique_cookies = []
        for c in cookies:
            key = f"{c['name']}@{c['domain']}"
            if key not in seen:
                seen.add(key)
                unique_cookies.append(c)
        cookies = unique_cookies
        
        # 检查是否有关键Cookie
        key_cookie = config.get('success_cookie_key')
        has_key_cookie = any(c['name'] == key_cookie for c in cookies)
        
        if not has_key_cookie:
            cookie_names = [c['name'] for c in cookies[:10]]
            return {
                'success': False,
                'error': f'未找到关键登录Cookie ({key_cookie})。\n已找到的Cookie: {", ".join(cookie_names)}...\n\n请确保已完成登录。'
            }
        
        # 格式化为Cookie字符串
        cookie_str = '; '.join([f"{c['name']}={c['value']}" for c in cookies])
        
        # 保存Cookie
        cookie_manager.save_cookies(platform, cookie_str)
        
        print(f"✅ 成功从浏览器同步 {config['name']} Cookie ({len(cookies)} 个)")
        
        return {
            'success': True,
            'message': f'成功同步 {config["name"]} Cookie ({len(cookies)} 个)',
            'platform': platform,
            'cookie_count': len(cookies)
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {'success': False, 'error': f'读取Cookie失败: {str(e)}'}


def check_display_available() -> bool:
    """检查是否有可用的真实显示环境（排除我们自己的虚拟显示器）"""
    import os
    
    display = os.environ.get('DISPLAY')
    
    # 如果是我们的虚拟显示器(:99)，需要检查Xvfb是否在运行
    if display == vnc_server['display']:
        # 检查Xvfb进程是否存在
        if vnc_server['xvfb_process'] and vnc_server['xvfb_process'].poll() is None:
            return True  # 虚拟显示器正在运行
        else:
            # 虚拟显示器不在运行，清除环境变量
            if 'DISPLAY' in os.environ:
                del os.environ['DISPLAY']
            return False
    
    # 其他显示器（真实的物理显示器或远程X）
    if display:
        return True
    
    # 检查 WAYLAND_DISPLAY
    wayland = os.environ.get('WAYLAND_DISPLAY')
    if wayland:
        return True
    
    return False


def start_vnc_server() -> Dict:
    """启动虚拟显示器和VNC服务"""
    global vnc_server
    
    if vnc_server['running']:
        return {
            'success': True,
            'message': 'VNC服务已在运行',
            'novnc_url': f'http://localhost:{vnc_server["novnc_port"]}/vnc.html?autoconnect=true'
        }
    
    try:
        # 检查依赖
        import shutil
        xvfb_path = shutil.which('Xvfb')
        x11vnc_path = shutil.which('x11vnc')
        
        if not xvfb_path:
            return {'success': False, 'error': '未安装Xvfb，请运行: sudo apt-get install xvfb'}
        if not x11vnc_path:
            return {'success': False, 'error': '未安装x11vnc，请运行: sudo apt-get install x11vnc'}
        
        display = vnc_server['display']
        vnc_port = vnc_server['vnc_port']
        novnc_port = vnc_server['novnc_port']
        
        # 先清理可能存在的旧进程
        print("🧹 清理旧进程...")
        subprocess.run(['pkill', '-f', f'Xvfb {display}'], capture_output=True)
        subprocess.run(['pkill', '-f', f'x11vnc.*{display}'], capture_output=True)
        subprocess.run(['pkill', '-f', f'websockify.*{novnc_port}'], capture_output=True)
        time.sleep(1)
        
        # 1. 启动 Xvfb 虚拟显示器
        print(f"🖥️ 启动虚拟显示器 {display}...")
        vnc_server['xvfb_process'] = subprocess.Popen(
            ['Xvfb', display, '-screen', '0', '1280x800x24'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(2)  # 等待Xvfb完全启动
        
        # 检查Xvfb是否启动成功
        if vnc_server['xvfb_process'].poll() is not None:
            return {'success': False, 'error': 'Xvfb启动失败'}
        
        # 2. 启动 x11vnc (不使用-bg参数，让它在前台运行由Popen管理)
        print(f"📺 启动VNC服务 (端口 {vnc_port})...")
        vnc_server['x11vnc_process'] = subprocess.Popen(
            ['x11vnc', '-display', display, '-forever', '-shared', '-nopw', 
             '-rfbport', str(vnc_port), '-noxdamage', '-xkb'],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(3)
        
        # 检查x11vnc是否启动成功
        if vnc_server['x11vnc_process'].poll() is not None:
            return {'success': False, 'error': 'x11vnc启动失败，请检查端口5900是否被占用'}
        
        # 3. 启动 noVNC (websockify)
        novnc_path = '/usr/share/novnc'
        if os.path.exists(novnc_path):
            print(f"🌐 启动noVNC网页访问 (端口 {novnc_port})...")
            vnc_server['novnc_process'] = subprocess.Popen(
                ['websockify', '--web', novnc_path, str(novnc_port), f'localhost:{vnc_port}'],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            time.sleep(1)
        
        vnc_server['running'] = True
        
        # 设置环境变量
        os.environ['DISPLAY'] = display
        
        novnc_url = f'http://localhost:{novnc_port}/vnc.html?autoconnect=true'
        print(f"✅ VNC服务启动成功！")
        print(f"📱 请在浏览器访问: {novnc_url}")
        
        return {
            'success': True,
            'message': 'VNC服务启动成功',
            'novnc_url': novnc_url,
            'display': display
        }
        
    except Exception as e:
        stop_vnc_server()
        return {'success': False, 'error': f'启动VNC失败: {str(e)}'}


def stop_vnc_server() -> Dict:
    """停止VNC服务"""
    global vnc_server
    
    try:
        for key in ['novnc_process', 'x11vnc_process', 'xvfb_process']:
            proc = vnc_server.get(key)
            if proc:
                try:
                    proc.terminate()
                    proc.wait(timeout=3)
                except:
                    try:
                        proc.kill()
                    except:
                        pass
                vnc_server[key] = None
        
        vnc_server['running'] = False
        print("🛑 VNC服务已停止")
        return {'success': True, 'message': 'VNC服务已停止'}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def get_vnc_status() -> Dict:
    """获取VNC服务状态"""
    return {
        'running': vnc_server['running'],
        'novnc_port': vnc_server['novnc_port'],
        'novnc_url': f'http://localhost:{vnc_server["novnc_port"]}/vnc.html?autoconnect=true' if vnc_server['running'] else None,
        'display': vnc_server['display'] if vnc_server['running'] else None
    }


def open_login_browser(platform: str, callback: Optional[Callable] = None, timeout: int = 300, use_vnc: bool = True) -> Dict:
    """
    打开浏览器进行登录
    
    Args:
        platform: 平台名称
        callback: 登录成功后的回调函数
        timeout: 超时时间（秒）
        use_vnc: 无显示器时是否使用VNC
    
    Returns:
        登录结果
    """
    if platform not in PLATFORM_LOGIN_CONFIG:
        return {'success': False, 'error': f'不支持的平台: {platform}'}
    
    if login_status[platform]['running']:
        return {'success': False, 'error': '登录窗口已打开，请在浏览器中完成登录'}
    
    # 检查是否有显示环境
    novnc_url = None
    
    # 如果VNC已在运行，直接使用
    if vnc_server['running']:
        novnc_url = f'http://localhost:{vnc_server["novnc_port"]}/vnc.html?autoconnect=true'
        print(f"📺 使用已运行的VNC服务: {novnc_url}")
    elif not check_display_available():
        if use_vnc:
            # 尝试启动虚拟显示器和VNC
            print("🔧 检测到无图形界面，启动虚拟显示器...")
            vnc_result = start_vnc_server()
            if not vnc_result['success']:
                return {
                    'success': False,
                    'error': f'无法启动VNC服务: {vnc_result.get("error", "未知错误")}\n\n请使用「手动输入Cookie」方式登录',
                    'no_display': True
                }
            novnc_url = vnc_result.get('novnc_url')
        else:
            return {
                'success': False, 
                'error': '⚠️ 当前环境没有图形界面，请使用「手动输入Cookie」方式登录',
                'no_display': True
            }
    
    config = PLATFORM_LOGIN_CONFIG[platform]
    login_status[platform] = {'running': True, 'success': False, 'message': '登录窗口已打开，请在VNC中完成登录...' if novnc_url else '登录窗口已打开，请在浏览器中完成登录...'}
    
    def login_task():
        driver = None
        try:
            print(f"🔐 正在打开 {config['name']} 登录页面...")
            driver = get_chrome_driver(headless=False)
            driver.get(config['login_url'])
            
            print(f"📱 请在浏览器窗口中完成 {config['name']} 登录...")
            print(f"⏱️  等待登录完成（最长 {timeout} 秒）...")
            
            start_time = time.time()
            logged_in = False
            
            while time.time() - start_time < timeout:
                if not login_status[platform]['running']:
                    # 用户取消了登录
                    print(f"❌ {config['name']} 登录已取消")
                    break
                
                try:
                    # 检查是否登录成功
                    current_url = driver.current_url
                    cookies = driver.get_cookies()
                    
                    # 检查 URL 是否跳转到成功页面
                    url_success = any(pattern in current_url for pattern in config['success_url_contains'])
                    
                    # 检查是否有关键 Cookie
                    cookie_names = [c['name'] for c in cookies]
                    cookie_success = config['success_cookie_key'] in cookie_names
                    
                    if url_success and cookie_success:
                        # 登录成功，保存 Cookie
                        cookie_string = '; '.join([f"{c['name']}={c['value']}" for c in cookies])
                        cookie_manager.save_cookies(platform, cookie_string)
                        
                        print(f"✅ {config['name']} 登录成功！Cookie 已保存")
                        login_status[platform]['success'] = True
                        login_status[platform]['message'] = '登录成功！'
                        logged_in = True
                        
                        if callback:
                            callback(platform, True)
                        break
                    
                except Exception as e:
                    pass
                
                time.sleep(1)
            
            if not logged_in and login_status[platform]['running']:
                print(f"⏰ {config['name']} 登录超时")
                login_status[platform]['message'] = '登录超时，请重试'
                
        except Exception as e:
            print(f"❌ {config['name']} 登录出错: {e}")
            login_status[platform]['message'] = f'登录出错: {str(e)}'
            
        finally:
            if driver:
                try:
                    driver.quit()
                except:
                    pass
            login_status[platform]['running'] = False
    
    # 在新线程中运行登录任务
    thread = threading.Thread(target=login_task, daemon=True)
    thread.start()
    
    result = {
        'success': True,
        'message': f'{config["name"]} 登录窗口已打开',
        'platform': platform
    }
    
    if novnc_url:
        result['novnc_url'] = novnc_url
        result['message'] = f'{config["name"]} 登录窗口已打开，请通过VNC完成登录'
        result['use_vnc'] = True
    
    return result


def cancel_login(platform: str) -> Dict:
    """取消登录"""
    if platform in login_status:
        login_status[platform]['running'] = False
        login_status[platform]['message'] = '登录已取消'
        return {'success': True, 'message': '登录已取消'}
    return {'success': False, 'error': '未找到登录任务'}


def get_login_status(platform: str = None) -> Dict:
    """获取登录状态"""
    if platform:
        status = login_status.get(platform, {'running': False, 'success': False, 'message': ''})
        is_logged_in = cookie_manager.is_logged_in(platform)
        return {
            'running': status['running'],
            'success': status['success'],
            'message': status['message'],
            'logged_in': is_logged_in
        }
    else:
        result = {}
        for p in login_status:
            is_logged_in = cookie_manager.is_logged_in(p)
            result[p] = {
                'running': login_status[p]['running'],
                'success': login_status[p]['success'],
                'message': login_status[p]['message'],
                'logged_in': is_logged_in
            }
        return result


def refresh_cookies(platform: str, headless: bool = True) -> Dict:
    """
    静默刷新 Cookie（用于登录状态维护）
    
    Args:
        platform: 平台名称
        headless: 是否无头模式
    
    Returns:
        刷新结果
    """
    if platform not in PLATFORM_LOGIN_CONFIG:
        return {'success': False, 'error': f'不支持的平台: {platform}'}
    
    config = PLATFORM_LOGIN_CONFIG[platform]
    
    # 检查是否已有 Cookie
    existing_cookies = cookie_manager.get_cookies_dict(platform)
    if not existing_cookies:
        return {'success': False, 'error': '没有保存的 Cookie，请先登录'}
    
    driver = None
    try:
        driver = get_chrome_driver(headless=headless)
        
        # 先访问网站，然后添加 Cookie
        domain_map = {
            'bilibili': 'https://www.bilibili.com',
            'weibo': 'https://weibo.com',
            'xiaohongshu': 'https://www.xiaohongshu.com',
            'zhihu': 'https://www.zhihu.com'
        }
        
        driver.get(domain_map[platform])
        time.sleep(1)
        
        # 清除现有 Cookie 并添加保存的 Cookie
        driver.delete_all_cookies()
        
        for name, value in existing_cookies.items():
            try:
                driver.add_cookie({'name': name, 'value': value})
            except:
                pass
        
        # 刷新页面
        driver.refresh()
        time.sleep(2)
        
        # 获取新的 Cookie
        new_cookies = driver.get_cookies()
        if new_cookies:
            cookie_string = '; '.join([f"{c['name']}={c['value']}" for c in new_cookies])
            cookie_manager.save_cookies(platform, cookie_string)
            return {'success': True, 'message': 'Cookie 已刷新'}
        else:
            return {'success': False, 'error': 'Cookie 刷新失败'}
            
    except Exception as e:
        return {'success': False, 'error': str(e)}
        
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass
