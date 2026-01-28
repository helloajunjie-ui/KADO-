# 🕷️ 爬虫开发示例

本文档提供了不同类型网站的爬虫开发示例，帮助开发者快速上手。

## 📋 目录
- [基础静态网站](#基础静态网站)
- [分页网站](#分页网站)
- [AJAX动态加载](#ajax动态加载)
- [需要登录的网站](#需要登录的网站)
- [反爬虫处理](#反爬虫处理)

## 基础静态网站

适用于图片直接在HTML中的简单网站。

```python
#!/usr/bin/env python3
"""
基础静态网站爬虫示例
适用于图片链接直接在HTML中的网站
"""
from crawler.base_crawler import BaseCrawler, create_wallpaper_data
from bs4 import BeautifulSoup
import time

class BasicSiteCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("basicsite", "https://example.com")
        
        self.categories = {
            '风景': 'https://example.com/landscape/',
            '抽象': 'https://example.com/abstract/',
        }
    
    def crawl(self):
        total_found = 0
        
        for category_name, category_url in self.categories.items():
            found_count = self._crawl_category(category_name, category_url)
            total_found += found_count
            time.sleep(2)
        
        return self.create_result(total_found)
    
    def _crawl_category(self, category_name, category_url):
        response = self.session.get(category_url, timeout=15)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找图片元素
        images = soup.find_all('img', class_='wallpaper')
        found_count = 0
        
        for img in images:
            img_url = img.get('src')
            title = img.get('alt', f'{category_name}壁纸')
            
            wallpaper = create_wallpaper_data(
                title=title,
                image_url=img_url,
                category=category_name,
                tags=[category_name]
            )
            
            if self.add_wallpaper(wallpaper):
                found_count += 1
        
        return found_count
```

## 分页网站

处理有分页的网站。

```python
class PaginatedSiteCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("paginated", "https://paginated-site.com")
        self.max_pages = 5
    
    def _crawl_category(self, category_name, base_url):
        total_found = 0
        
        for page in range(1, self.max_pages + 1):
            page_url = f"{base_url}?page={page}"
            
            try:
                response = self.session.get(page_url, timeout=15)
                soup = BeautifulSoup(response.text, 'html.parser')
                
                images = soup.find_all('img', class_='wallpaper')
                if not images:  # 没有更多图片
                    break
                
                page_found = 0
                for img in images:
                    if self._process_image(img, category_name):
                        page_found += 1
                
                total_found += page_found
                self.logger.info(f"页面 {page}: 发现 {page_found} 张图片")
                
                time.sleep(1)  # 页面间延迟
                
            except Exception as e:
                self.logger.error(f"页面 {page} 处理失败: {e}")
                break
        
        return total_found
```

## AJAX动态加载

处理使用JavaScript动态加载内容的网站。

```python
import json

class AjaxSiteCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("ajaxsite", "https://ajax-site.com")
        
        # API端点
        self.api_endpoints = {
            '风景': 'https://ajax-site.com/api/images?category=landscape',
            '抽象': 'https://ajax-site.com/api/images?category=abstract',
        }
    
    def _crawl_category(self, category_name, api_url):
        try:
            # 直接请求API
            response = self.session.get(api_url, timeout=15)
            data = response.json()
            
            found_count = 0
            for item in data.get('images', []):
                wallpaper = create_wallpaper_data(
                    title=item.get('title', f'{category_name}壁纸'),
                    image_url=item.get('url'),
                    thumbnail_url=item.get('thumbnail'),
                    category=category_name,
                    resolution=item.get('resolution'),
                    file_size=item.get('size'),
                    tags=item.get('tags', [])
                )
                
                if self.add_wallpaper(wallpaper):
                    found_count += 1
            
            return found_count
            
        except json.JSONDecodeError:
            self.add_error(f"API响应不是有效的JSON: {api_url}")
            return 0
```

## 需要登录的网站

处理需要登录才能访问的网站。

```python
class LoginRequiredCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("loginsite", "https://login-site.com")
        self.login_url = "https://login-site.com/login"
        self.username = "your_username"  # 从配置文件读取
        self.password = "your_password"  # 从配置文件读取
    
    def crawl(self):
        # 先登录
        if not self._login():
            self.add_error("登录失败")
            return self.create_result(0)
        
        # 然后执行正常爬取
        return super().crawl()
    
    def _login(self):
        try:
            # 获取登录页面
            response = self.session.get(self.login_url)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 提取CSRF token（如果需要）
            csrf_token = soup.find('input', {'name': 'csrf_token'})
            if csrf_token:
                csrf_value = csrf_token.get('value')
            
            # 提交登录表单
            login_data = {
                'username': self.username,
                'password': self.password,
            }
            
            if csrf_token:
                login_data['csrf_token'] = csrf_value
            
            response = self.session.post(self.login_url, data=login_data)
            
            # 检查登录是否成功
            if 'dashboard' in response.url or '登录成功' in response.text:
                self.logger.info("登录成功")
                return True
            else:
                self.logger.error("登录失败")
                return False
                
        except Exception as e:
            self.logger.error(f"登录过程出错: {e}")
            return False
```

## 反爬虫处理

处理有反爬虫机制的网站。

```python
import random
import time

class AntiSpiderCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("antispider", "https://anti-spider-site.com")
        
        # 多个User-Agent轮换
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36',
        ]
        
        # 代理列表（如果需要）
        self.proxies = [
            {'http': 'http://proxy1:port', 'https': 'https://proxy1:port'},
            {'http': 'http://proxy2:port', 'https': 'https://proxy2:port'},
        ]
    
    def _make_request(self, url, **kwargs):
        """发送请求，包含反爬虫处理"""
        # 随机User-Agent
        self.session.headers['User-Agent'] = random.choice(self.user_agents)
        
        # 随机延迟
        delay = random.uniform(2, 5)
        time.sleep(delay)
        
        # 随机代理（如果需要）
        if self.proxies:
            kwargs['proxies'] = random.choice(self.proxies)
        
        try:
            response = self.session.get(url, **kwargs)
            
            # 检查是否被封禁
            if response.status_code == 403 or '验证码' in response.text:
                self.logger.warning("可能被反爬虫检测，增加延迟")
                time.sleep(random.uniform(10, 20))
                return None
            
            return response
            
        except Exception as e:
            self.logger.error(f"请求失败: {e}")
            return None
    
    def _crawl_category(self, category_name, category_url):
        response = self._make_request(category_url, timeout=15)
        if not response:
            return 0
        
        # 继续处理...
        return super()._crawl_category(category_name, category_url)
```

## 高级技巧

### 1. 图片质量检测

```python
from PIL import Image
import io

def _check_image_quality(self, img_url):
    """检查图片质量"""
    try:
        response = self.session.get(img_url, stream=True)
        img = Image.open(io.BytesIO(response.content))
        
        width, height = img.size
        file_size = len(response.content)
        
        # 质量评分
        score = 5.0
        if width >= 3840:  # 4K
            score += 3.0
        elif width >= 1920:  # 1080p
            score += 2.0
        
        if file_size > 2000000:  # > 2MB
            score += 1.0
        
        return min(score, 10.0)
        
    except Exception:
        return 5.0
```

### 2. 缓存机制

```python
import hashlib
import os

def _get_cached_response(self, url):
    """获取缓存的响应"""
    cache_dir = 'cache'
    os.makedirs(cache_dir, exist_ok=True)
    
    # 生成缓存文件名
    url_hash = hashlib.md5(url.encode()).hexdigest()
    cache_file = os.path.join(cache_dir, f"{url_hash}.html")
    
    # 检查缓存
    if os.path.exists(cache_file):
        with open(cache_file, 'r', encoding='utf-8') as f:
            return f.read()
    
    # 获取新内容并缓存
    response = self.session.get(url)
    with open(cache_file, 'w', encoding='utf-8') as f:
        f.write(response.text)
    
    return response.text
```

### 3. 并发处理

```python
from concurrent.futures import ThreadPoolExecutor
import threading

class ConcurrentCrawler(BaseCrawler):
    def __init__(self):
        super().__init__("concurrent", "https://concurrent-site.com")
        self.max_workers = 3
        self.lock = threading.Lock()
    
    def _crawl_categories_concurrent(self):
        """并发爬取多个分类"""
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = []
            
            for category_name, category_url in self.categories.items():
                future = executor.submit(self._crawl_category, category_name, category_url)
                futures.append(future)
            
            total_found = 0
            for future in futures:
                try:
                    found_count = future.result()
                    total_found += found_count
                except Exception as e:
                    self.add_error(f"并发爬取失败: {e}")
            
            return total_found
```

## 测试示例

```python
# 测试爬虫
if __name__ == '__main__':
    crawler = BasicSiteCrawler()
    
    # 设置调试模式
    import logging
    logging.basicConfig(level=logging.DEBUG)
    
    # 执行爬取
    result = crawler.crawl()
    
    print(f"爬取结果:")
    print(f"  发现: {result.total_found}")
    print(f"  有效: {result.total_valid}")
    print(f"  错误: {len(result.errors)}")
```

## 最佳实践

1. **遵守robots.txt**: 检查网站的robots.txt文件
2. **合理延迟**: 添加适当的请求间隔
3. **错误处理**: 妥善处理各种异常情况
4. **日志记录**: 记录详细的调试信息
5. **数据验证**: 验证提取的数据完整性
6. **性能优化**: 避免重复请求和内存泄漏

---

这些示例涵盖了大多数常见的网站类型。根据具体网站的特点，您可以组合使用这些技术来实现高效的爬虫。