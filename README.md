# KADO壁纸聚合系统

一个智能的壁纸收集、管理和展示系统，支持多源数据聚合、智能后台更新、用户友好的Web界面和一键壁纸设置功能。

## ✨ 功能特性

### 🎯 核心功能
- **多源壁纸聚合**: 支持Wallhaven、4kwallpapers、壁纸汇等多个壁纸网站
- **智能爬取策略**: 根据用户需求和系统状态智能调整爬取策略
- **后台无感更新**: 用户无操作时自动进行数据更新，不影响使用体验
- **高质量筛选**: 自动质量评分和过滤，确保壁纸质量

### 🖥️ 用户界面
- **响应式设计**: 适配不同屏幕尺寸的现代化Web界面
- **智能筛选**: 支持分辨率、方向、分类、来源等多维度筛选
- **大图预览**: 点击查看高清大图，支持详细信息展示
- **一键设置**: 直接将喜欢的壁纸设置为桌面背景

### 🔧 技术特性
- **模块化架构**: 清晰的代码结构，易于维护和扩展
- **数据库优化**: 高效的SQLite数据库存储和查询优化
- **缓存管理**: 智能缓存策略，提升访问速度
- **性能监控**: 实时系统性能监控和自动优化

## 🏗️ 系统架构

```
KADO壁纸聚合系统/
├── 🌐 Web应用层
│   ├── web_app.py                    # Flask主应用
│   ├── web/templates/index.html      # 用户界面模板
│   ├── web/static/css/style.css      # 界面样式
│   └── web/static/js/app.js          # 前端交互逻辑
│
├── 🧠 智能系统层
│   ├── intelligent_strategy.py      # 智能策略系统
│   ├── smart_crawler.py             # 智能爬虫系统
│   └── core/                        # 核心系统模块
│       ├── background_updater.py    # 后台更新器
│       ├── task_scheduler.py        # 任务调度器
│       └── performance_optimizer.py # 性能优化器
│
├── 🕷️ 爬虫系统层
│   ├── crawler_manager.py           # 爬虫管理器
│   ├── crawler_validator.py         # 爬虫验证器
│   └── crawler/                     # 爬虫模块
│       ├── base_crawler.py          # 基础爬虫类
│       ├── wallhaven_crawler.py     # Wallhaven爬虫
│       ├── fourk_crawler.py         # 4K壁纸爬虫
│       └── bizhihui_crawler.py      # 壁纸汇爬虫
│
├── 🗄️ 数据存储层
│   ├── database/                    # 数据库模块
│   │   ├── image_repository.py      # 图片数据仓库
│   │   ├── batch_updater.py         # 批量更新器
│   │   └── optimized_image_repository.py # 优化查询
│   └── data/image_repository.db      # SQLite数据库
│
├── 🛠️ 工具模块层
│   ├── utils/                       # 工具模块
│   │   ├── wallpaper_setter.py      # 壁纸设置工具
│   │   └── rate_limiter.py          # 请求限流器
│   └── viewer/                      # 图片查看器
│       └── image_viewer.py          # 图片查看器
│
└── 📊 数据目录
    ├── data/                        # 数据库文件
    ├── thumbnails/                  # 缩略图缓存
    ├── downloads/                   # 下载目录
    └── logs/                        # 日志目录
```

## 🚀 快速开始

### 环境要求

- Python 3.7+
- Windows 10/11 (壁纸设置功能)

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动系统

#### 方式一：使用启动脚本（推荐）

**Windows用户:**
```bash
# 双击运行
start.bat

# 或命令行运行
python start.py
```

**Linux/Mac用户:**
```bash
python start.py
```

#### 方式二：直接启动
```bash
cd work15
python web_app.py
```

启动后访问: http://127.0.0.1:5000

### 系统初始化

首次启动时，系统会自动：
1. 初始化数据库
2. 启动智能爬虫进行初始数据收集
3. 启动后台更新系统
4. 启动Web服务

## 📱 使用指南

### Web界面操作

1. **浏览壁纸**: 主界面展示壁纸网格，支持滚动加载
2. **筛选搜索**: 使用顶部工具栏进行分类、分辨率、方向筛选
3. **查看详情**: 点击壁纸卡片查看大图和详细信息
4. **设置壁纸**: 点击"设为桌面"按钮一键设置壁纸
5. **下载壁纸**: 点击下载按钮保存到本地

### 系统状态监控

- **左侧边栏**: 显示数据源状态和系统运行状态
- **后台任务**: 系统自动在用户无操作时更新数据
- **性能监控**: 实时监控系统资源使用情况

## ⚙️ 配置说明

### 智能策略配置

系统支持多种触发场景的智能策略：

- **用户浏览**: 用户主动浏览时的数据加载策略
- **搜索筛选**: 搜索结果不足时的补充策略  
- **定时刷新**: 定期数据更新策略
- **系统启动**: 系统启动时的初始化策略

### 后台更新配置

- **用户状态识别**: 活跃/空闲/非活跃/离开四种状态
- **任务优先级**: 根据用户状态调整任务执行优先级
- **资源控制**: 智能控制CPU和内存使用

## 🔧 开发指南

### 添加新的数据源

KADO系统提供了完整的爬虫开发工具链，让您轻松添加新的壁纸网站。

#### 🚀 快速开始（推荐）

使用爬虫生成器自动创建标准模板：

```bash
# 生成新爬虫
python crawler_generator.py --name "mysite" --url "https://mysite.com" --description "我的壁纸网站"

# 查看现有爬虫
python crawler_generator.py --list

# 查看爬虫信息
python crawler_generator.py --info "mysite_crawler.py"
```

#### 📚 手动创建爬虫

1. **继承基础爬虫类**:

```python
from crawler.base_crawler import BaseCrawler, create_wallpaper_data

class MySiteCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("mysite", "https://mysite.com")
    
    def crawl(self):
        # 实现爬取逻辑
        wallpaper = create_wallpaper_data(
            title="壁纸标题",
            image_url="图片URL",
            category="分类",
            tags=["标签1", "标签2"],
            resolution="1920x1080",
            quality_score=8.5
        )
        
        self.add_wallpaper(wallpaper)
        return self.create_result(1)
```

2. **测试和验证**:

```bash
# 测试爬虫功能
python crawler_tester.py --crawler mysite

# 验证数据格式
python crawler_tester.py --crawler mysite --validate

# 性能测试
python crawler_tester.py --crawler mysite --performance

# 调试模式
python crawler_tester.py --crawler mysite --debug
```

3. **接口规范验证**:

```bash
# 检查接口合规性
python crawler_validator.py compliance

# 验证数据格式
python crawler_validator.py validate
```

#### 🛠️ 开发工具

| 工具 | 功能 | 使用方法 |
|------|------|----------|
| `crawler_generator.py` | 自动生成爬虫模板 | `python crawler_generator.py --name mysite --url https://mysite.com` |
| `crawler_tester.py` | 测试爬虫功能和性能 | `python crawler_tester.py --crawler mysite` |
| `crawler_validator.py` | 验证接口规范和数据格式 | `python crawler_validator.py compliance` |

#### 📖 详细文档

完整的开发指南请参考：

- **[CRAWLER_DEVELOPMENT_GUIDE.md](CRAWLER_DEVELOPMENT_GUIDE.md)** - 完整开发指南
  - 详细的接口规范说明
  - 完整的示例代码
  - 最佳实践和常见问题
  - 测试和调试方法
  - 提交和贡献指南

- **[CRAWLER_EXAMPLES.md](CRAWLER_EXAMPLES.md)** - 实用开发示例
  - 基础静态网站爬虫
  - 分页网站处理
  - AJAX动态加载
  - 需要登录的网站
  - 反爬虫机制处理

### 扩展智能策略

在 `intelligent_strategy.py` 中添加新的策略逻辑：

```python
def custom_strategy(self, request: IntelligentRequest) -> Dict[str, Any]:
    # 实现自定义策略
    pass
```

### 自定义界面

- 修改 `web/templates/index.html` 调整页面布局
- 修改 `web/static/css/style.css` 调整样式
- 修改 `web/static/js/app.js` 添加交互功能

## 📊 系统状态

### 当前数据统计
- **壁纸总数**: 87张
- **数据来源**: Wallhaven (48张) + 壁纸汇 (39张)
- **分辨率分布**: 1920x1080, 3840x2160, 2560x1440等
- **分类覆盖**: 4K壁纸 (20张), 风景壁纸 (19张), 抽象艺术 (24张), 自然风光 (24张)
- **缩略图缓存**: 79个缩略图文件
- **可用爬虫**: 3个 (bizhihui, 4kwallpapers, wallhaven)

### 系统性能
- **响应时间**: < 100ms
- **并发支持**: 多用户同时访问
- **内存优化**: 智能缓存管理
- **后台更新**: 无感数据更新

## 🛡️ 注意事项

### 使用规范
1. **遵守网站条款**: 爬取行为符合目标网站的使用条款
2. **合理使用频率**: 系统内置限流机制，避免对网站造成压力
3. **版权意识**: 壁纸仅供个人使用，注意版权问题
4. **系统资源**: 建议在配置较好的机器上运行

### 技术限制
- 壁纸设置功能目前仅支持Windows系统
- 需要稳定的网络连接进行数据更新
- 大量壁纸缓存需要足够的磁盘空间

## 🔧 故障排除

### 常见问题

**Q: 启动时提示缺少依赖包**
```bash
# 安装所有依赖
pip install -r requirements.txt

# 或单独安装
pip install flask requests beautifulsoup4 pillow lxml psutil
```

**Q: 无法访问Web界面**
- 检查防火墙设置，确保5000端口未被阻止
- 尝试访问 http://localhost:5000 而不是 127.0.0.1:5000
- 检查是否有其他程序占用5000端口

**Q: 壁纸设置功能不工作**
- 确保在Windows系统上运行
- 检查是否有足够的系统权限
- 尝试以管理员身份运行

**Q: 爬虫无法获取数据**
- 检查网络连接
- 确认目标网站可正常访问
- 查看日志文件了解详细错误信息

**Q: 系统运行缓慢**
- 检查系统资源使用情况
- 清理缓存目录 `thumbnails/`
- 重启系统释放内存

### 日志查看

系统日志保存在 `logs/` 目录中，可以通过查看日志文件了解系统运行状态和错误信息。

### 数据备份

重要数据保存在以下位置：
- 数据库文件: `data/kado.db`
- 缩略图缓存: `thumbnails/`
- 系统配置: `config/`

建议定期备份这些文件。

## 🔄 更新日志

### v1.0 (2026-01-28)
- ✅ 完整的多源壁纸聚合系统
- ✅ 智能后台更新机制
- ✅ 现代化Web用户界面
- ✅ 一键壁纸设置功能
- ✅ 高性能数据库优化
- ✅ 完善的错误处理和日志系统

## 🤝 贡献指南

### 🕷️ 贡献新爬虫（推荐）

我们非常欢迎社区贡献新的壁纸网站爬虫！

#### 快速贡献流程

1. **使用生成器创建模板**
   ```bash
   python crawler_generator.py --name "网站名" --url "https://网站.com"
   ```

2. **实现爬取逻辑**
   - 编辑生成的爬虫文件
   - 根据网站结构实现图片提取
   - 添加适当的错误处理

3. **测试验证**
   ```bash
   # 功能测试
   python crawler_tester.py --crawler 网站名
   
   # 接口验证
   python crawler_validator.py compliance
   ```

4. **提交贡献**
   - 确保代码质量和规范
   - 添加必要的文档说明
   - 提交Pull Request

#### 贡献要求

- ✅ 使用标准的爬虫接口
- ✅ 包含适当的错误处理
- ✅ 遵守网站使用条款
- ✅ 通过接口规范验证
- ✅ 提供基本的测试用例

#### 获得认可

- 🏆 优秀爬虫将被收录到官方仓库
- 📝 贡献者将在项目中获得署名
- 🔧 持续贡献者可获得维护者权限
- 🎯 热门网站爬虫将获得优先展示

### 其他贡献方式

#### 报告问题
在使用过程中发现问题，请详细描述：
- 问题现象和重现步骤
- 系统环境信息
- 相关日志信息

#### 功能建议
欢迎提出新功能建议：
- 用户界面改进
- 新的智能策略
- 性能优化建议
- 新的工具功能

#### 代码贡献
欢迎提交代码改进：
- Bug修复
- 性能优化
- 新功能实现
- 文档完善

### 开发环境搭建

1. 克隆项目到本地
2. 安装开发依赖: `pip install -r requirements.txt`
3. 运行测试确保环境正常
4. 开始开发

### 代码规范

- 遵循PEP 8 Python代码规范
- 添加适当的注释和文档字符串
- 保持代码简洁和可读性
- 新功能需要添加相应的测试

### 🎯 特别需要的爬虫

我们特别欢迎以下类型网站的爬虫：

- 🌍 **国际知名壁纸网站**: Unsplash、Pexels、Pixabay等
- 🎨 **艺术设计网站**: Behance、Dribbble、DeviantArt等  
- 📱 **移动壁纸网站**: 手机壁纸、平板壁纸专门网站
- 🎮 **游戏壁纸网站**: 游戏官方壁纸、同人作品网站
- 🌸 **动漫壁纸网站**: 动漫、二次元壁纸网站
- 🏞️ **摄影网站**: 风景摄影、人像摄影网站

### 💡 开发提示

- 使用提供的开发工具可以大大简化开发过程
- 参考现有爬虫的实现方式
- 遵循网站的robots.txt和使用条款
- 添加适当的请求延迟避免被封禁
- 实现良好的错误处理和日志记录

## 📄 许可证

本项目仅供学习和个人使用，请遵守相关法律法规和网站使用条款。

---

**KADO壁纸聚合系统** - 让壁纸管理变得简单而智能