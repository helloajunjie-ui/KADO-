#!/usr/bin/env python3
"""
4K壁纸爬虫 - 使用统一API接口
https://4kwallpapers.com/
"""
import requests
from bs4 import BeautifulSoup
import time
import re
from urllib.parse import urljoin, urlparse
import sys
import os
from PIL import Image
from io import BytesIO

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.base_crawler import BaseCrawler, WallpaperData, CrawlerResult, create_wallpaper_data

class FourKCrawler(BaseCrawler):
    """4K壁纸爬虫"""
    
    def __init__(self):
        super().__init__("4kwallpapers", "https://4kwallpapers.com/")
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive'
        })
        
        # 分类配置
        self.categories = [
            'https://4kwallpapers.com/nature/',
            'https://4kwallpapers.com/abstract/',
            'https://4kwallpapers.com/cars/',
            'https://4kwallpapers.com/anime/'
        ]
    
    def crawl(self) -> CrawlerResult:
        """执行爬取"""
        self.logger.info("开始爬取4K壁纸")
        
        total_found = 0
        
        for category_url in self.categories:
            try:
                found_count = self._crawl_category(category_url)
                total_found += found_count
                time.sleep(3)  # 分类间延迟
                
            except Exception as e:
                self.add_error(f"Failed to crawl category {category_url}: {e}")
        
        result = self.create_result(total_found)
        self.save_result(result)
        
        return result
    
    def _crawl_category(self, category_url: str) -> int:
        """爬取单个分类"""
        category_name = self._extract_category_name(category_url)
        self.logger.info(f"爬取分类: {category_name}")
        
        try:
            response = self.session.get(category_url, timeout=15)
            if response.status_code != 200:
                self.add_error(f"Failed to access {category_url}: {response.status_code}")
                return 0
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找壁纸链接
            wallpaper_links = self._find_wallpaper_links(soup, category_url)
            
            found_count = 0
            for link_url in wallpaper_links[:10]:  # 限制每个分类10张
                if self._process_wallpaper_page(link_url, category_name):
                    found_count += 1
                time.sleep(1)  # 页面间延迟
            
            self.logger.info(f"分类 {category_name} 完成，发现 {found_count} 张壁纸")
            return found_count
            
        except Exception as e:
            self.add_error(f"Error crawling category {category_url}: {e}")
            return 0
    
    def _find_wallpaper_links(self, soup: BeautifulSoup, base_url: str) -> list:
        """查找壁纸详情页链接"""
        links = []
        
        # 多种选择器策略
        selectors = [
            'a[href*="/wallpapers/"]',
            'a[href*="/images/"]',
            '.wallpaper-link',
            '.image-link',
            'a img'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements:
                if element.name == 'img':
                    # 如果是img标签，找父级a标签
                    parent_a = element.find_parent('a')
                    if parent_a and parent_a.get('href'):
                        href = parent_a.get('href')
                    else:
                        continue
                else:
                    href = element.get('href')
                
                if href:
                    full_url = urljoin(base_url, href)
                    if full_url not in links:
                        links.append(full_url)
        
        return links
    
    def _process_wallpaper_page(self, page_url: str, category_name: str) -> bool:
        """处理壁纸详情页"""
        try:
            response = self.session.get(page_url, timeout=15)
            if response.status_code != 200:
                return False
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找高清图片URL
            image_urls = self._extract_image_urls(soup, page_url)
            
            for image_url in image_urls:
                if self._validate_and_add_wallpaper(image_url, page_url, category_name):
                    return True
            
            return False
            
        except Exception as e:
            self.add_error(f"Error processing wallpaper page {page_url}: {e}")
            return False
    
    def _extract_image_urls(self, soup: BeautifulSoup, base_url: str) -> list:
        """从页面提取图片URL"""
        urls = []
        
        # 查找高清图片的多种策略
        strategies = [
            # 直接查找大图链接
            lambda: [a.get('href') for a in soup.find_all('a', href=True) 
                    if any(ext in a.get('href', '').lower() for ext in ['.jpg', '.jpeg', '.png', '.webp'])],
            
            # 查找img标签的src
            lambda: [img.get('src') for img in soup.find_all('img') 
                    if img.get('src') and any(ext in img.get('src', '').lower() for ext in ['.jpg', '.jpeg', '.png', '.webp'])],
            
            # 查找data-src属性
            lambda: [img.get('data-src') for img in soup.find_all('img') 
                    if img.get('data-src') and any(ext in img.get('data-src', '').lower() for ext in ['.jpg', '.jpeg', '.png', '.webp'])],
        ]
        
        for strategy in strategies:
            try:
                found_urls = strategy()
                for url in found_urls:
                    if url:
                        full_url = urljoin(base_url, url)
                        if self._is_valid_wallpaper_url(full_url):
                            urls.append(full_url)
            except:
                continue
        
        return list(set(urls))  # 去重
    
    def _is_valid_wallpaper_url(self, url: str) -> bool:
        """验证是否是有效的壁纸URL"""
        # 过滤掉明显的非壁纸URL
        invalid_patterns = ['thumb', 'preview', 'small', 'icon', 'logo', 'avatar']
        for pattern in invalid_patterns:
            if pattern in url.lower():
                return False
        
        # 检查文件扩展名
        valid_extensions = ['.jpg', '.jpeg', '.png', '.webp']
        if not any(ext in url.lower() for ext in valid_extensions):
            return False
        
        return True
    
    def _validate_and_add_wallpaper(self, image_url: str, source_url: str, category_name: str) -> bool:
        """验证并添加壁纸"""
        try:
            # 测试图片URL
            test_response = self.session.head(image_url, timeout=10)
            if test_response.status_code != 200:
                return False
            
            content_type = test_response.headers.get('content-type', '')
            if 'image' not in content_type:
                return False
            
            file_size = int(test_response.headers.get('content-length', 0))
            if file_size < 100000:  # 小于100KB的图片跳过
                return False
            
            # 获取实际图片尺寸
            width, height = self._get_image_dimensions(image_url)
            resolution = f"{width}x{height}" if width and height else self._extract_resolution_from_url(image_url)
            
            # 生成更好的标题
            title = self._generate_title(image_url, category_name, width, height)
            
            # 生成标签
            tags = self._generate_tags(category_name, width, height, image_url)
            
            # 创建壁纸数据
            wallpaper = create_wallpaper_data(
                title=title,
                image_url=image_url,
                category=category_name,
                tags=tags,
                resolution=resolution,
                file_size=file_size,
                file_format=self._get_file_format(image_url),
                source_url=source_url,
                quality_score=self._calculate_quality_score(file_size, width, height)
            )
            
            return self.add_wallpaper(wallpaper)
            
        except Exception as e:
            self.add_error(f"Error validating wallpaper {image_url}: {e}")
            return False
    
    def _get_image_dimensions(self, image_url: str) -> tuple:
        """获取图片尺寸"""
        try:
            # 只获取图片的前几KB来读取尺寸信息
            headers = {'Range': 'bytes=0-2048'}
            response = self.session.get(image_url, headers=headers, timeout=10, stream=True)
            
            if response.status_code in [200, 206]:
                try:
                    img = Image.open(BytesIO(response.content))
                    return img.size
                except:
                    # 如果部分数据不够，下载更多
                    response = self.session.get(image_url, timeout=15, stream=True)
                    response.raise_for_status()
                    
                    img_data = BytesIO()
                    for chunk in response.iter_content(chunk_size=8192):
                        img_data.write(chunk)
                        try:
                            img_data.seek(0)
                            img = Image.open(img_data)
                            return img.size
                        except:
                            if img_data.tell() > 100000:
                                break
                            continue
        except Exception as e:
            self.logger.debug(f"获取图片尺寸失败 {image_url}: {e}")
        
        return None, None
    
    def _generate_tags(self, category: str, width: int = None, height: int = None, url: str = "") -> list:
        """生成标签"""
        tags = [category, '4K壁纸']
        
        # 根据分辨率添加标签
        if width and height:
            if width >= 3840 and height >= 2160:
                tags.extend(['4K', 'UHD', '超高清'])
            elif width >= 2560 and height >= 1440:
                tags.extend(['2K', 'QHD', '高清'])
            elif width >= 1920 and height >= 1080:
                tags.extend(['1080P', 'Full HD'])
            
            # 宽高比标签
            if width and height:
                ratio = width / height
                if 1.7 < ratio < 1.8:
                    tags.append('16:9')
                elif 1.5 < ratio < 1.7:
                    tags.append('16:10')
        
        # 从URL中提取关键词
        url_lower = url.lower()
        keywords = ['nature', 'abstract', 'car', 'game', 'anime', 'space', 'city']
        for keyword in keywords:
            if keyword in url_lower:
                tags.append(keyword)
        
        return list(set(tags))
    
    def _extract_category_name(self, url: str) -> str:
        """从URL提取分类名称"""
        path = urlparse(url).path.strip('/')
        return path.split('/')[-1] or 'unknown'
    
    def _extract_resolution_from_url(self, url: str) -> str:
        """从URL提取分辨率信息"""
        # 查找常见的分辨率模式
        resolution_patterns = [
            r'(\d{3,4}x\d{3,4})',
            r'(\d{3,4}_\d{3,4})',
            r'4k',
            r'2k',
            r'1080p',
            r'720p'
        ]
        
        for pattern in resolution_patterns:
            match = re.search(pattern, url, re.IGNORECASE)
            if match:
                return match.group(1) if 'x' in match.group(1) or '_' in match.group(1) else match.group(1).upper()
        
        return "4K"  # 默认4K
    
    def _generate_title(self, url: str, category: str, width: int = None, height: int = None) -> str:
        """生成壁纸标题"""
        # 从URL提取文件名
        filename = urlparse(url).path.split('/')[-1]
        name = filename.split('.')[0] if '.' in filename else filename
        
        # 清理文件名
        name = re.sub(r'[_-]', ' ', name)
        name = re.sub(r'\d+x\d+', '', name)  # 移除分辨率
        name = name.strip()
        
        # 添加分辨率信息
        resolution_text = ""
        if width and height:
            if width >= 3840:
                resolution_text = "4K "
            elif width >= 2560:
                resolution_text = "2K "
            else:
                resolution_text = f"{width}x{height} "
        
        if len(name) > 3:
            return f"{resolution_text}{name} - {category}壁纸"
        else:
            return f"{resolution_text}{category}壁纸"
    
    def _get_file_format(self, url: str) -> str:
        """获取文件格式"""
        if '.png' in url.lower():
            return 'png'
        elif '.webp' in url.lower():
            return 'webp'
        elif '.jpeg' in url.lower():
            return 'jpeg'
        else:
            return 'jpg'
    
    def _calculate_quality_score(self, file_size: int, width: int = None, height: int = None) -> float:
        """计算质量评分"""
        score = 6.0  # 4K网站基础分较高
        
        # 根据分辨率评分（最重要）
        if width and height:
            total_pixels = width * height
            if total_pixels >= 8294400:  # 4K
                score += 3.0
            elif total_pixels >= 3686400:  # 2K
                score += 2.0
            elif total_pixels >= 2073600:  # 1080P
                score += 1.0
            else:
                score -= 0.5
        
        # 根据文件大小评分
        if file_size:
            if file_size > 5000000:  # > 5MB
                score += 1.5
            elif file_size > 2000000:  # > 2MB
                score += 1.0
            elif file_size > 1000000:  # > 1MB
                score += 0.5
        
        return min(max(score, 0.0), 10.0)