# 🕷️ KADO壁纸聚合系统 - 爬虫开发指南

## 📋 目录
- [快速开始](#快速开始)
- [接口规范](#接口规范)
- [开发工具](#开发工具)
- [示例代码](#示例代码)
- [测试验证](#测试验证)
- [提交指南](#提交指南)
- [常见问题](#常见问题)

## 🚀 快速开始

### 1. 使用爬虫生成器（推荐）

```bash
# 生成新爬虫模板
python crawler_generator.py --name "mysite" --url "https://mysite.com"

# 这将创建 crawler/mysite_crawler.py 文件
```

### 2. 手动创建爬虫

```python
from crawler.base_crawler import BaseCrawler, WallpaperData, create_wallpaper_data

class MySiteCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("mysite", "https://mysite.com")
    
    def crawl(self):
        # 实现爬取逻辑
        pass
```

## 📚 接口规范

### 必需实现的方法

#### 1. `__init__(self)`
```python
def __init__(self):
    super().__init__(
        name="爬虫名称",           # 唯一标识符，小写字母和下划线
        website="网站URL"         # 目标网站的主页URL
    )
```

#### 2. `crawl(self) -> CrawlerResult`
```python
def crawl(self) -> CrawlerResult:
    """
    主要爬取方法
    返回: CrawlerResult 对象
    """
    # 实现爬取逻辑
    # 使用 self.add_wallpaper(wallpaper_data) 添加壁纸
    # 使用 self.add_error(error_message) 记录错误
    
    return self.create_result(total_found)
```

### 数据结构

#### WallpaperData 字段说明
```python
wallpaper = create_wallpaper_data(
    title="壁纸标题",                    # 必需
    image_url="图片URL",                 # 必需
    thumbnail_url="缩略图URL",           # 可选，如果没有则使用image_url
    category="分类",                     # 推荐
    tags=["标签1", "标签2"],            # 推荐
    resolution="1920x1080",             # 推荐
    file_size=1024000,                  # 字节，推荐
    file_format="jpg",                  # 推荐
    source_url="来源页面URL",            # 推荐
    quality_score=8.5,                  # 1-10分，推荐
    description="描述信息"               # 可选
)
```

### 工具方法

#### 添加壁纸数据
```python
success = self.add_wallpaper(wallpaper_data)
if success:
    print("壁纸添加成功")
```

#### 记录错误
```python
self.add_error("错误描述信息")
```

#### HTTP请求
```python
# 使用内置session，已配置User-Agent和重试
response = self.session.get(url, timeout=15)
```

#### 创建结果
```python
result = self.create_result(total_found_count)
```

## 🛠️ 开发工具

### 1. 爬虫生成器
自动生成标准爬虫模板，包含基础结构和示例代码。

### 2. 爬虫验证器
```bash
# 验证爬虫接口规范
python crawler_validator.py compliance

# 测试爬虫数据格式
python crawler_validator.py validate
```

### 3. 调试工具
```python
# 在爬虫中启用调试模式
self.logger.setLevel(logging.DEBUG)

# 保存调试数据
self.save_debug_data(data, "debug_filename")
```

## 💡 示例代码

### 基础爬虫示例
```python
#!/usr/bin/env python3
"""
示例网站爬虫
"""
import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import urljoin, urlparse
from .base_crawler import BaseCrawler, create_wallpaper_data

class ExampleCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("example", "https://example.com")
        
        # 配置请求头
        self.session.headers.update({
            'Referer': 'https://example.com',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
        })
        
        # 配置分类
        self.categories = {
            '风景': 'https://example.com/category/landscape/',
            '抽象': 'https://example.com/category/abstract/',
        }
    
    def crawl(self):
        """执行爬取"""
        self.logger.info(f"开始爬取 {self.name}")
        
        total_found = 0
        
        for category_name, category_url in self.categories.items():
            try:
                found_count = self._crawl_category(category_name, category_url)
                total_found += found_count
                time.sleep(2)  # 分类间延迟
                
            except Exception as e:
                self.add_error(f"爬取分类 {category_name} 失败: {e}")
        
        return self.create_result(total_found)
    
    def _crawl_category(self, category_name, category_url):
        """爬取单个分类"""
        self.logger.info(f"爬取分类: {category_name}")
        
        try:
            response = self.session.get(category_url, timeout=15)
            if response.status_code != 200:
                self.add_error(f"访问失败 {category_url}: {response.status_code}")
                return 0
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取图片链接 - 根据网站结构调整
            image_elements = soup.find_all('img', class_='wallpaper-image')
            
            found_count = 0
            for img in image_elements:
                if self._process_image(img, category_name, category_url):
                    found_count += 1
                    
                # 添加延迟避免过快请求
                time.sleep(0.5)
            
            self.logger.info(f"分类 {category_name} 完成，发现 {found_count} 张图片")
            return found_count
            
        except Exception as e:
            self.add_error(f"爬取分类 {category_name} 出错: {e}")
            return 0
    
    def _process_image(self, img_element, category_name, source_url):
        """处理单张图片"""
        try:
            # 提取图片信息
            img_url = img_element.get('src') or img_element.get('data-src')
            if not img_url:
                return False
            
            # 转换为绝对URL
            img_url = urljoin(self.website, img_url)
            
            # 获取图片标题
            title = (img_element.get('alt') or 
                    img_element.get('title') or 
                    f"{category_name}壁纸")
            
            # 验证图片URL
            if not self._validate_image_url(img_url):
                return False
            
            # 获取图片信息
            img_info = self._get_image_info(img_url)
            if not img_info:
                return False
            
            # 创建壁纸数据
            wallpaper = create_wallpaper_data(
                title=title,
                image_url=img_url,
                category=category_name,
                tags=[category_name, '高清壁纸'],
                file_size=img_info.get('size', 0),
                file_format=img_info.get('format', 'jpg'),
                source_url=source_url,
                quality_score=self._calculate_quality_score(img_info, title)
            )
            
            return self.add_wallpaper(wallpaper)
            
        except Exception as e:
            self.logger.debug(f"处理图片失败: {e}")
            return False
    
    def _validate_image_url(self, url):
        """验证图片URL"""
        try:
            # 检查URL格式
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False
            
            # 检查文件扩展名
            valid_extensions = ['.jpg', '.jpeg', '.png', '.webp']
            if not any(url.lower().endswith(ext) for ext in valid_extensions):
                return False
            
            return True
            
        except Exception:
            return False
    
    def _get_image_info(self, url):
        """获取图片信息"""
        try:
            response = self.session.head(url, timeout=10)
            if response.status_code == 200:
                content_type = response.headers.get('content-type', '')
                if 'image' in content_type:
                    return {
                        'size': int(response.headers.get('content-length', 0)),
                        'format': self._get_format_from_url(url)
                    }
        except Exception:
            pass
        
        return None
    
    def _get_format_from_url(self, url):
        """从URL获取文件格式"""
        if '.png' in url.lower():
            return 'png'
        elif '.webp' in url.lower():
            return 'webp'
        elif '.jpeg' in url.lower():
            return 'jpeg'
        else:
            return 'jpg'
    
    def _calculate_quality_score(self, img_info, title):
        """计算质量评分"""
        score = 5.0  # 基础分
        
        # 根据文件大小评分
        size = img_info.get('size', 0)
        if size > 2000000:  # > 2MB
            score += 3.0
        elif size > 1000000:  # > 1MB
            score += 2.0
        elif size > 500000:  # > 500KB
            score += 1.0
        
        # 根据标题关键词评分
        quality_keywords = ['4K', '8K', '高清', '超清', 'HD', 'UHD']
        for keyword in quality_keywords:
            if keyword in title:
                score += 0.5
        
        return min(score, 10.0)  # 最高10分
```

### 高级功能示例

#### 1. 分页处理
```python
def _get_all_pages(self, base_url, max_pages=5):
    """获取所有分页URL"""
    pages = []
    for page in range(1, max_pages + 1):
        page_url = f"{base_url}?page={page}"
        pages.append(page_url)
    return pages
```

#### 2. 动态内容处理
```python
def _handle_dynamic_content(self, url):
    """处理JavaScript动态加载的内容"""
    # 如果网站使用AJAX加载，可以直接请求API
    api_url = f"{url}/api/images"
    response = self.session.get(api_url)
    return response.json()
```

#### 3. 图片质量检测
```python
def _check_image_quality(self, img_url):
    """检查图片质量"""
    try:
        from PIL import Image
        import io
        
        response = self.session.get(img_url, stream=True)
        img = Image.open(io.BytesIO(response.content))
        
        width, height = img.size
        
        # 质量评分逻辑
        if width >= 3840 and height >= 2160:  # 4K
            return 9.0
        elif width >= 1920 and height >= 1080:  # 1080p
            return 7.0
        elif width >= 1280 and height >= 720:   # 720p
            return 5.0
        else:
            return 3.0
            
    except Exception:
        return 5.0  # 默认分数
```

## 🧪 测试验证

### 1. 接口规范验证
```bash
python crawler_validator.py compliance
```

### 2. 数据格式验证
```bash
python crawler_validator.py validate
```

### 3. 单元测试
```python
# 在爬虫文件中添加测试方法
def test_crawl(self):
    """测试爬取功能"""
    result = self.crawl()
    assert result.total_valid > 0
    assert len(result.errors) == 0
```

### 4. 调试模式
```python
# 启用详细日志
import logging
logging.basicConfig(level=logging.DEBUG)

# 运行单个爬虫测试
crawler = MySiteCrawler()
result = crawler.crawl()
print(f"结果: {result}")
```

## 📤 提交指南

### 1. 文件命名规范
- 文件名: `{网站名}_crawler.py`
- 类名: `{网站名首字母大写}Crawler`
- 爬虫名: 小写字母和下划线

### 2. 代码质量要求
- 遵循PEP 8代码规范
- 添加适当的注释和文档字符串
- 处理异常情况
- 包含基本的测试用例

### 3. 提交检查清单
- [ ] 继承自BaseCrawler
- [ ] 实现必需的方法
- [ ] 通过接口规范验证
- [ ] 通过数据格式验证
- [ ] 包含错误处理
- [ ] 添加适当的延迟
- [ ] 遵守网站robots.txt

### 4. 文档要求
```python
"""
网站名爬虫 - 简要描述
支持的功能:
- 功能1
- 功能2

注意事项:
- 注意事项1
- 注意事项2
"""
```

## ❓ 常见问题

### Q: 如何处理需要登录的网站？
A: 在`__init__`方法中处理登录逻辑，或在爬取前调用登录方法。

### Q: 如何处理反爬虫机制？
A: 
- 使用合理的请求延迟
- 轮换User-Agent
- 使用代理（如果需要）
- 遵守robots.txt

### Q: 如何处理大量图片？
A: 
- 实现分批处理
- 使用生成器而不是列表
- 及时释放内存

### Q: 如何调试爬虫？
A:
```python
# 启用调试日志
self.logger.setLevel(logging.DEBUG)

# 保存中间数据
self.save_debug_data(data, "debug.json")

# 单步测试
result = self._process_image(img_element, "test", "test_url")
```

### Q: 如何优化爬取速度？
A:
- 使用并发请求（谨慎使用）
- 缓存重复请求
- 优化正则表达式和选择器
- 减少不必要的请求

## 🎯 最佳实践

1. **遵守网站条款**: 始终检查并遵守目标网站的使用条款
2. **合理延迟**: 在请求间添加适当延迟，避免给网站造成压力
3. **错误处理**: 妥善处理网络错误、解析错误等异常情况
4. **数据质量**: 确保提取的数据准确、完整
5. **代码质量**: 编写清晰、可维护的代码
6. **测试验证**: 充分测试爬虫的各种情况

## 🤝 社区贡献

欢迎提交新的爬虫！您的贡献将帮助更多用户发现优质壁纸。

### 贡献流程
1. 使用爬虫生成器创建模板
2. 实现爬取逻辑
3. 测试验证功能
4. 提交代码和文档

### 获得认可
- 优秀的爬虫将被收录到官方仓库
- 贡献者将在项目中获得署名
- 持续贡献者可获得维护者权限

---

**开始创建您的第一个爬虫吧！** 🚀