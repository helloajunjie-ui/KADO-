#!/usr/bin/env python3
"""
KADO壁纸聚合系统 - 爬虫生成器
自动生成标准化的爬虫模板，方便开发者快速创建新爬虫
"""
import os
import sys
import argparse
from datetime import datetime
import re

class CrawlerGenerator:
    """爬虫生成器"""
    
    def __init__(self):
        self.template_dir = "crawler"
        self.ensure_crawler_dir()
    
    def ensure_crawler_dir(self):
        """确保爬虫目录存在"""
        if not os.path.exists(self.template_dir):
            os.makedirs(self.template_dir)
    
    def generate_crawler(self, name, website, description="", features=None):
        """生成爬虫文件"""
        # 验证输入
        if not self._validate_name(name):
            raise ValueError("爬虫名称只能包含小写字母、数字和下划线")
        
        if not self._validate_url(website):
            raise ValueError("请提供有效的网站URL")
        
        # 生成文件名和类名
        filename = f"{name}_crawler.py"
        class_name = self._generate_class_name(name)
        filepath = os.path.join(self.template_dir, filename)
        
        # 检查文件是否已存在
        if os.path.exists(filepath):
            raise FileExistsError(f"爬虫文件已存在: {filepath}")
        
        # 生成模板内容
        template_content = self._generate_template(
            name=name,
            website=website,
            class_name=class_name,
            description=description,
            features=features or []
        )
        
        # 写入文件
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(template_content)
        
        print(f"✅ 爬虫生成成功: {filepath}")
        print(f"📝 类名: {class_name}")
        print(f"🔧 下一步: 编辑文件实现 crawl() 方法")
        
        return filepath
    
    def _validate_name(self, name):
        """验证爬虫名称"""
        return re.match(r'^[a-z][a-z0-9_]*$', name) is not None
    
    def _validate_url(self, url):
        """验证URL格式"""
        return url.startswith(('http://', 'https://'))
    
    def _generate_class_name(self, name):
        """生成类名"""
        # 将下划线分隔的名称转换为驼峰命名
        parts = name.split('_')
        return ''.join(word.capitalize() for word in parts) + 'Crawler'
    
    def _generate_template(self, name, website, class_name, description, features):
        """生成爬虫模板"""
        current_date = datetime.now().strftime('%Y-%m-%d')
        
        # 生成功能列表
        features_text = ""
        if features:
            features_text = "支持的功能:\n"
            for feature in features:
                features_text += f"- {feature}\n"
        
        template = f'''#!/usr/bin/env python3
"""
{website} 爬虫 - 使用统一API接口
{description}

{features_text}
创建时间: {current_date}
"""
import requests
from bs4 import BeautifulSoup
import time
import json
from urllib.parse import urljoin, urlparse
from .base_crawler import BaseCrawler, WallpaperData, CrawlerResult, create_wallpaper_data

class {class_name}(BaseCrawler):
    """{website} 爬虫"""
    
    def __init__(self):
        super().__init__("{name}", "{website}")
        
        # 配置请求会话
        self.session = requests.Session()
        self.session.headers.update({{
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }})
        
        # 配置分类或搜索参数 - 根据网站结构修改
        self.categories = {{
            '示例分类1': '{website}/category/example1/',
            '示例分类2': '{website}/category/example2/',
            # 添加更多分类...
        }}
        
        # 配置爬取参数
        self.config = {{
            'max_pages_per_category': 3,    # 每个分类最大页数
            'images_per_page': 20,          # 每页预期图片数
            'request_delay': 1.0,           # 请求间延迟(秒)
            'category_delay': 2.0,          # 分类间延迟(秒)
        }}
    
    def crawl(self) -> CrawlerResult:
        """执行爬取"""
        self.logger.info(f"开始爬取 {{self.name}}")
        
        total_found = 0
        
        for category_name, category_url in self.categories.items():
            try:
                self.logger.info(f"爬取分类: {{category_name}}")
                found_count = self._crawl_category(category_name, category_url)
                total_found += found_count
                
                # 分类间延迟
                time.sleep(self.config['category_delay'])
                
            except Exception as e:
                self.add_error(f"Failed to crawl category {{category_name}}: {{e}}")
                self.logger.error(f"分类 {{category_name}} 爬取失败: {{e}}")
        
        result = self.create_result(total_found)
        self.save_result(result)
        
        return result
    
    def _crawl_category(self, category_name: str, category_url: str) -> int:
        """爬取单个分类"""
        found_count = 0
        
        try:
            # 获取分类页面
            response = self.session.get(category_url, timeout=15)
            if response.status_code != 200:
                self.add_error(f"Failed to access {{category_url}}: {{response.status_code}}")
                return 0
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # TODO: 根据网站结构实现图片提取逻辑
            # 示例代码 - 需要根据实际网站结构修改
            image_elements = soup.find_all('img', class_='wallpaper-image')  # 修改选择器
            
            for img_element in image_elements:
                try:
                    if self._process_image(img_element, category_name, category_url):
                        found_count += 1
                    
                    # 添加请求延迟
                    time.sleep(self.config['request_delay'])
                    
                except Exception as e:
                    self.logger.debug(f"处理图片失败: {{e}}")
                    continue
            
            # TODO: 实现分页处理
            # found_count += self._crawl_pages(category_url, category_name)
            
            self.logger.info(f"分类 {{category_name}} 完成，发现 {{found_count}} 张图片")
            return found_count
            
        except Exception as e:
            self.add_error(f"Error crawling category {{category_name}}: {{e}}")
            return 0
    
    def _process_image(self, img_element, category_name: str, source_url: str) -> bool:
        """处理单张图片"""
        try:
            # TODO: 根据网站结构提取图片信息
            # 提取图片URL
            img_url = img_element.get('src') or img_element.get('data-src')
            if not img_url:
                return False
            
            # 转换为绝对URL
            img_url = urljoin(self.website, img_url)
            
            # 提取标题
            title = (img_element.get('alt') or 
                    img_element.get('title') or 
                    f"{{category_name}}壁纸")
            
            # 验证图片URL
            if not self._validate_image_url(img_url):
                return False
            
            # 获取图片详细信息
            img_info = self._get_image_info(img_url)
            if not img_info:
                return False
            
            # 创建壁纸数据
            wallpaper = create_wallpaper_data(
                title=title,
                image_url=img_url,
                thumbnail_url=img_url,  # 如果有专门的缩略图URL，在这里设置
                category=category_name,
                tags=[category_name, '高清壁纸'],
                resolution=img_info.get('resolution'),
                file_size=img_info.get('size', 0),
                file_format=img_info.get('format', 'jpg'),
                source_url=source_url,
                quality_score=self._calculate_quality_score(img_info, title),
                description=f"来自{{self.website}}的{{category_name}}壁纸"
            )
            
            return self.add_wallpaper(wallpaper)
            
        except Exception as e:
            self.logger.debug(f"处理图片失败: {{e}}")
            return False
    
    def _validate_image_url(self, url: str) -> bool:
        """验证图片URL"""
        try:
            parsed = urlparse(url)
            if not parsed.scheme or not parsed.netloc:
                return False
            
            # 检查文件扩展名
            valid_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
            return any(url.lower().endswith(ext) for ext in valid_extensions)
            
        except Exception:
            return False
    
    def _get_image_info(self, url: str) -> dict:
        """获取图片信息"""
        try:
            # 发送HEAD请求获取文件信息
            response = self.session.head(url, timeout=10)
            if response.status_code == 200:
                content_type = response.headers.get('content-type', '')
                if 'image' in content_type:
                    file_size = int(response.headers.get('content-length', 0))
                    
                    return {{
                        'size': file_size,
                        'format': self._get_file_format(url),
                        'resolution': self._extract_resolution_from_url(url)
                    }}
        except Exception as e:
            self.logger.debug(f"获取图片信息失败: {{e}}")
        
        return None
    
    def _get_file_format(self, url: str) -> str:
        """从URL获取文件格式"""
        url_lower = url.lower()
        if '.png' in url_lower:
            return 'png'
        elif '.webp' in url_lower:
            return 'webp'
        elif '.jpeg' in url_lower:
            return 'jpeg'
        elif '.gif' in url_lower:
            return 'gif'
        else:
            return 'jpg'
    
    def _extract_resolution_from_url(self, url: str) -> str:
        """从URL中提取分辨率信息"""
        # 尝试从URL中提取分辨率信息
        import re
        resolution_pattern = r'(\\d{{3,4}})x(\\d{{3,4}})'
        match = re.search(resolution_pattern, url)
        if match:
            return f"{{match.group(1)}}x{{match.group(2)}}"
        return None
    
    def _calculate_quality_score(self, img_info: dict, title: str) -> float:
        """计算质量评分"""
        score = 5.0  # 基础分
        
        # 根据文件大小评分
        file_size = img_info.get('size', 0)
        if file_size > 5000000:  # > 5MB
            score += 4.0
        elif file_size > 2000000:  # > 2MB
            score += 3.0
        elif file_size > 1000000:  # > 1MB
            score += 2.0
        elif file_size > 500000:  # > 500KB
            score += 1.0
        
        # 根据标题关键词评分
        quality_keywords = ['4K', '8K', '高清', '超清', 'HD', 'UHD', 'Ultra']
        for keyword in quality_keywords:
            if keyword.lower() in title.lower():
                score += 0.5
        
        # 根据分辨率评分
        resolution = img_info.get('resolution', '')
        if '3840x2160' in resolution or '4K' in resolution:
            score += 2.0
        elif '1920x1080' in resolution:
            score += 1.0
        
        return min(score, 10.0)  # 最高10分
    
    def _crawl_pages(self, base_url: str, category_name: str) -> int:
        """爬取分页内容 - 可选实现"""
        # TODO: 如果网站有分页，在这里实现分页爬取逻辑
        found_count = 0
        
        for page in range(2, self.config['max_pages_per_category'] + 1):
            try:
                # 构造分页URL - 根据网站结构修改
                page_url = f"{{base_url}}?page={{page}}"
                
                response = self.session.get(page_url, timeout=15)
                if response.status_code != 200:
                    break
                
                soup = BeautifulSoup(response.text, 'html.parser')
                image_elements = soup.find_all('img', class_='wallpaper-image')
                
                if not image_elements:  # 没有更多图片
                    break
                
                for img_element in image_elements:
                    if self._process_image(img_element, category_name, page_url):
                        found_count += 1
                    time.sleep(self.config['request_delay'])
                
                time.sleep(self.config['category_delay'])
                
            except Exception as e:
                self.logger.debug(f"分页 {{page}} 处理失败: {{e}}")
                break
        
        return found_count

# 测试代码
if __name__ == '__main__':
    # 创建爬虫实例进行测试
    crawler = {class_name}()
    
    # 设置调试模式
    import logging
    logging.basicConfig(level=logging.DEBUG)
    
    # 执行测试爬取
    print(f"🧪 测试爬虫: {{crawler.name}}")
    result = crawler.crawl()
    
    print(f"📊 爬取结果:")
    print(f"  总发现: {{result.total_found}}")
    print(f"  有效数据: {{result.total_valid}}")
    print(f"  错误数: {{len(result.errors)}}")
    
    if result.errors:
        print(f"❌ 错误信息:")
        for error in result.errors[:5]:  # 只显示前5个错误
            print(f"  - {{error}}")
'''
        
        return template
    
    def list_existing_crawlers(self):
        """列出现有爬虫"""
        crawler_files = []
        if os.path.exists(self.template_dir):
            for filename in os.listdir(self.template_dir):
                if filename.endswith('_crawler.py') and filename != 'base_crawler.py':
                    crawler_files.append(filename)
        
        return sorted(crawler_files)
    
    def show_crawler_info(self, crawler_file):
        """显示爬虫信息"""
        filepath = os.path.join(self.template_dir, crawler_file)
        if not os.path.exists(filepath):
            print(f"❌ 爬虫文件不存在: {filepath}")
            return
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 提取基本信息
            lines = content.split('\n')
            description = ""
            website = ""
            
            for line in lines[:20]:  # 只检查前20行
                if '"""' in line and not description:
                    continue
                elif line.strip().startswith('super().__init__'):
                    # 提取网站URL
                    import re
                    match = re.search(r'"([^"]*)",\s*"([^"]*)"', line)
                    if match:
                        website = match.group(2)
                elif line.strip() and not line.strip().startswith('#') and not description:
                    description = line.strip()
            
            print(f"📄 爬虫信息: {crawler_file}")
            print(f"🌐 网站: {website}")
            print(f"📝 描述: {description}")
            
        except Exception as e:
            print(f"❌ 读取爬虫信息失败: {e}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='KADO壁纸聚合系统 - 爬虫生成器')
    parser.add_argument('--name', '-n', required=True, help='爬虫名称 (小写字母和下划线)')
    parser.add_argument('--url', '-u', required=True, help='目标网站URL')
    parser.add_argument('--description', '-d', default='', help='爬虫描述')
    parser.add_argument('--features', '-f', nargs='*', help='支持的功能列表')
    parser.add_argument('--list', '-l', action='store_true', help='列出现有爬虫')
    parser.add_argument('--info', '-i', help='显示指定爬虫的信息')
    
    args = parser.parse_args()
    
    generator = CrawlerGenerator()
    
    # 列出现有爬虫
    if args.list:
        crawlers = generator.list_existing_crawlers()
        if crawlers:
            print("📋 现有爬虫:")
            for crawler in crawlers:
                print(f"  - {crawler}")
        else:
            print("📋 暂无爬虫文件")
        return
    
    # 显示爬虫信息
    if args.info:
        generator.show_crawler_info(args.info)
        return
    
    # 生成新爬虫
    try:
        print(f"🚀 生成爬虫: {args.name}")
        print(f"🌐 目标网站: {args.url}")
        
        filepath = generator.generate_crawler(
            name=args.name,
            website=args.url,
            description=args.description,
            features=args.features
        )
        
        print(f"\n📚 下一步:")
        print(f"1. 编辑文件: {filepath}")
        print(f"2. 实现 _process_image() 方法中的TODO部分")
        print(f"3. 根据网站结构修改选择器和URL提取逻辑")
        print(f"4. 运行测试: python {filepath}")
        print(f"5. 验证接口: python crawler_validator.py compliance")
        
        print(f"\n📖 参考文档:")
        print(f"- 开发指南: CRAWLER_DEVELOPMENT_GUIDE.md")
        print(f"- 基础爬虫: crawler/base_crawler.py")
        print(f"- 示例爬虫: crawler/wallhaven_crawler.py")
        
    except Exception as e:
        print(f"❌ 生成失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()