# 多平台热点监控和评论分析工具

## 🎯 功能

自动搜索多个社交媒体平台的热点内容，抓取相关评论供分析参考。

### 支持的平台

- ✅ 小红书 (Red)
- ✅ 抖音 (Douyin)
- ✅ 知乎 (Zhihu)
- ✅ 哔哩哔哩 (Bilibili)
- ✅ 微博 (Weibo)
- ✅ 微信公众号 (WeChat)
- ✅ 微信视频号 (WeChat Channels)
- ✅ X (Twitter)
- ✅ Instagram
- 🚧 更多平台持续添加中

### 核心功能

1. 🔍 **热点搜索** - 自动搜索各平台热点话题
2. 📊 **数据抓取** - 获取热点内容和评论
3. 💬 **评论建议与人工确认** - 展示热门评论，并提供评论建议（需人工确认后发送）
4. 🎨 **可视化界面** - Web 界面查看热点和评论

## 🛠 技术栈

- **后端**: Python 3.10+
- **爬虫框架**: requests, BeautifulSoup4, selenium, playwright
- **数据处理**: pandas, numpy
- **前端**: Python Flask + HTML/CSS/JS
- **部署**: Docker (可选)

## 📦 安装

```bash
# 克隆仓库
git clone https://github.com/dykVehicle/hotspot-monitor.git
cd hotspot-monitor

# 安装依赖
pip install -r requirements.txt

# 配置（编辑 config.yaml）
cp config.example.yaml config.yaml

# 启动后端
python main.py

# 访问 Web 界面
# 浏览器打开 http://localhost:5000
```

## ⚙️ 配置说明

编辑 `config.yaml` 文件：

```yaml
platforms:
  xiaohongshu:
    enabled: true
    max_posts: 10
  
  douyin:
    enabled: false  # 需要 cookie
  
  weibo:
    enabled: true
    max_posts: 20

# 搜索关键词
keywords:
  - AI
  - 人工智能
  - 科技
```

## 📄 使用说明

### 命令行使用

```bash
# 搜索特定平台
python main.py --platform weibo --keyword AI

# 搜索所有平台
python main.py --all --keyword 科技

# 启动 Web 界面
python main.py --web
```

### Web 界面

启动后访问 `http://localhost:5000`：
1. 选择平台
2. 输入关键词
3. 查看热点和评论

## ⚠️ 注意事项

1. **合规使用**
   - 仅用于学习和研究
   - 遵守各平台 ToS
   - 不要大规模爬取
   - 尊重频率限制

2. **反爬机制**
   - 部分平台需要登录
   - 建议使用代理
   - 控制请求频率

3. **数据隐私**
   - 不存储用户数据
   - 仅分析公开内容

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License

## 📞 联系

- GitHub: https://github.com/dykVehicle/hotspot-monitor
- 问题反馈: [Issues](https://github.com/dykVehicle/hotspot-monitor/issues)
