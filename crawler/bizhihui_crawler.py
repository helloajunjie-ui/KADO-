#!/usr/bin/env python3
"""
壁纸汇爬虫 - 使用统一API接口
https://www.bizhihui.com/
"""
import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import urljoin
import sys
import os
from PIL import Image
from io import BytesIO

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.base_crawler import BaseCrawler, WallpaperData, CrawlerResult, create_wallpaper_data

class BizhihuiCrawler(BaseCrawler):
    """壁纸汇爬虫"""
    
    def __init__(self):
        super().__init__("bizhihui", "https://www.bizhihui.com/")
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        
        # 分类配置
        self.categories = {
            '4K壁纸': 'https://www.bizhihui.com/tags/4Kbizhi/',
            '风景壁纸': 'https://www.bizhihui.com/fengjing/',
            '动漫壁纸': 'https://www.bizhihui.com/dongman/',
            '8K壁纸': 'https://www.bizhihui.com/tags/8Kbizhi/'
        }
    
    def crawl(self) -> CrawlerResult:
        """执行爬取"""
        self.logger.info("开始爬取壁纸汇")
        
        total_found = 0
        
        for category_name, category_url in self.categories.items():
            try:
                found_count = self._crawl_category(category_name, category_url)
                total_found += found_count
                time.sleep(2)  # 分类间延迟
                
            except Exception as e:
                self.add_error(f"Failed to crawl category {category_name}: {e}")
        
        result = self.create_result(total_found)
        self.save_result(result)
        
        return result
    
    def _crawl_category(self, category_name: str, category_url: str) -> int:
        """爬取单个分类"""
        self.logger.info(f"爬取分类: {category_name}")
        
        try:
            response = self.session.get(category_url, timeout=15)
            if response.status_code != 200:
                self.add_error(f"Failed to access {category_url}: {response.status_code}")
                return 0
            
            soup = BeautifulSoup(response.text, 'html.parser')
            images = soup.find_all('img')
            
            found_count = 0
            for img in images:
                if self._process_image(img, category_name, category_url):
                    found_count += 1
            
            self.logger.info(f"分类 {category_name} 完成，发现 {found_count} 张图片")
            return found_count
            
        except Exception as e:
            self.add_error(f"Error crawling category {category_name}: {e}")
            return 0
    
    def _process_image(self, img, category_name: str, source_url: str) -> bool:
        """处理单张图片"""
        src = img.get('src', '')
        alt = img.get('alt', '')
        
        # 跳过logo等非壁纸图片
        if 'logo' in src.lower() or not src:
            return False
        
        # 检查是否是壁纸图片
        if 'upload' not in src or not any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
            return False
        
        # 获取原图URL（去掉-pcthumbs后缀）
        original_url = src.replace('-pcthumbs', '')
        
        # 测试图片URL并获取完整信息
        try:
            test_response = self.session.head(original_url, timeout=5)
            if test_response.status_code == 200:
                content_type = test_response.headers.get('content-type', '')
                if 'image' in content_type:
                    file_size = int(test_response.headers.get('content-length', 0))
                    
                    # 获取图片尺寸
                    width, height = self._get_image_dimensions(original_url)
                    
                    # 构建分辨率字符串
                    resolution = f"{width}x{height}" if width and height else ""
                    
                    # 从文件名或URL中提取更多信息
                    title = self._extract_title(alt, original_url, category_name)
                    tags = self._extract_tags(alt, original_url, category_name, width, height)
                    
                    # 创建壁纸数据
                    wallpaper = create_wallpaper_data(
                        title=title,
                        image_url=original_url,
                        thumbnail_url=src,
                        category=category_name,
                        tags=tags,
                        resolution=resolution,
                        file_size=file_size,
                        file_format=self._get_file_format(original_url),
                        source_url=source_url,
                        quality_score=self._calculate_quality_score(file_size, title, width, height)
                    )
                    
                    return self.add_wallpaper(wallpaper)
        except:
            # 如果原图不存在，尝试缩略图
            try:
                test_response = self.session.head(src, timeout=5)
                if test_response.status_code == 200:
                    content_type = test_response.headers.get('content-type', '')
                    if 'image' in content_type:
                        file_size = int(test_response.headers.get('content-length', 0))
                        
                        # 获取缩略图尺寸
                        width, height = self._get_image_dimensions(src)
                        resolution = f"{width}x{height}" if width and height else ""
                        
                        title = self._extract_title(alt, src, category_name)
                        tags = self._extract_tags(alt, src, category_name, width, height)
                        tags.append('缩略图')  # 标记为缩略图
                        
                        wallpaper = create_wallpaper_data(
                            title=title,
                            image_url=src,
                            thumbnail_url=src,
                            category=category_name,
                            tags=tags,
                            resolution=resolution,
                            file_size=file_size,
                            file_format=self._get_file_format(src),
                            source_url=source_url,
                            quality_score=self._calculate_quality_score(file_size, title, width, height) * 0.7  # 缩略图降低评分
                        )
                        
                        return self.add_wallpaper(wallpaper)
            except:
                pass
        
        return False
    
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
    
    def _calculate_quality_score(self, file_size: int, title: str, width: int = None, height: int = None) -> float:
        """计算质量评分 - 考虑多个因素"""
        score = 5.0  # 基础分
        
        # 根据分辨率评分（最重要的因素）
        if width and height:
            total_pixels = width * height
            if total_pixels >= 8294400:  # 4K (3840x2160)
                score += 4.0
            elif total_pixels >= 3686400:  # 2K (2560x1440) 
                score += 3.0
            elif total_pixels >= 2073600:  # 1080P (1920x1080)
                score += 2.0
            elif total_pixels >= 921600:   # 720P (1280x720)
                score += 1.0
            else:
                score -= 1.0  # 低分辨率扣分
        
        # 根据文件大小评分
        if file_size:
            if file_size > 5000000:  # > 5MB
                score += 2.0
            elif file_size > 2000000:  # > 2MB
                score += 1.5
            elif file_size > 1000000:  # > 1MB
                score += 1.0
            elif file_size > 500000:  # > 500KB
                score += 0.5
            else:
                score -= 0.5  # 文件太小扣分
        
        # 根据标题关键词评分
        if title:
            quality_keywords = {
                '4K': 2.0, '8K': 3.0, 'UHD': 2.0, 'HD': 1.0,
                '高清': 1.0, '超清': 1.5, '原画': 1.5,
                '精选': 0.5, '热门': 0.5, '推荐': 0.5
            }
            for keyword, points in quality_keywords.items():
                if keyword in title:
                    score += points
        
        # 宽高比合理性检查
        if width and height:
            ratio = width / height
            if 1.2 <= ratio <= 2.5:  # 合理的宽高比
                score += 0.5
            else:
                score -= 0.5  # 异常宽高比扣分
        
        return min(max(score, 0.0), 10.0)  # 限制在0-10分之间
    
    def _get_image_dimensions(self, image_url: str) -> tuple:
        """获取图片尺寸"""
        try:
            # 只获取图片的前几KB来读取尺寸信息
            headers = {'Range': 'bytes=0-2048'}  # 只下载前2KB
            response = self.session.get(image_url, headers=headers, timeout=10, stream=True)
            
            if response.status_code in [200, 206]:  # 206是部分内容响应
                try:
                    # 尝试从部分数据中获取尺寸
                    img = Image.open(BytesIO(response.content))
                    return img.size  # (width, height)
                except:
                    # 如果部分数据不够，下载完整图片头部
                    response = self.session.get(image_url, timeout=15, stream=True)
                    response.raise_for_status()
                    
                    # 只读取足够的数据来获取尺寸
                    img_data = BytesIO()
                    for chunk in response.iter_content(chunk_size=8192):
                        img_data.write(chunk)
                        try:
                            img_data.seek(0)
                            img = Image.open(img_data)
                            return img.size
                        except:
                            if img_data.tell() > 100000:  # 如果已经读取了100KB还不行，就放弃
                                break
                            continue
        except Exception as e:
            self.logger.debug(f"获取图片尺寸失败 {image_url}: {e}")
        
        return None, None
    
    def _extract_title(self, alt: str, url: str, category: str) -> str:
        """提取更好的标题"""
        if alt and alt.strip() and alt != category:
            return alt.strip()
        
        # 从URL中提取文件名作为标题
        try:
            filename = url.split('/')[-1].split('.')[0]
            if filename and len(filename) > 3:
                return f"{category} - {filename}"
        except:
            pass
        
        return f"{category}壁纸"
    
    def _extract_tags(self, alt: str, url: str, category: str, width: int = None, height: int = None) -> list:
        """提取标签"""
        tags = [category]
        
        # 根据分辨率添加标签
        if width and height:
            if width >= 3840 and height >= 2160:
                tags.extend(['4K', '超高清'])
            elif width >= 2560 and height >= 1440:
                tags.extend(['2K', '高清'])
            elif width >= 1920 and height >= 1080:
                tags.extend(['1080P', '全高清'])
            
            # 根据宽高比添加标签
            if width and height:
                ratio = width / height
                if 1.7 < ratio < 1.8:
                    tags.append('16:9')
                elif 1.5 < ratio < 1.7:
                    tags.append('16:10')
                elif 0.9 < ratio < 1.1:
                    tags.append('方形')
        
        # 从alt文本中提取关键词
        if alt:
            keywords = ['风景', '动漫', '游戏', '明星', '汽车', '动物', '建筑', '抽象', '科技']
            for keyword in keywords:
                if keyword in alt:
                    tags.append(keyword)
        
        # 从URL中提取信息
        if 'hd' in url.lower() or 'uhd' in url.lower():
            tags.append('高清')
        if '4k' in url.lower():
            tags.append('4K')
        
        return list(set(tags))  # 去重