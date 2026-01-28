#!/usr/bin/env python3
"""
WallHaven API爬虫 - 使用统一API接口
https://wallhaven.cc/
"""
import requests
import time
import sys
import os

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crawler.base_crawler import BaseCrawler, WallpaperData, CrawlerResult, create_wallpaper_data

class WallhavenCrawler(BaseCrawler):
    """WallHaven API爬虫"""
    
    def __init__(self, api_key: str = None):
        super().__init__("wallhaven", "https://wallhaven.cc/")
        
        self.api_key = api_key
        self.api_base = "https://wallhaven.cc/api/v1"
        self.session = requests.Session()
        
        # API请求头
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        if api_key:
            headers['X-API-Key'] = api_key
        
        self.session.headers.update(headers)
        
        # 搜索配置
        self.search_configs = [
            {'q': 'nature', 'categories': '100', 'purity': '100', 'sorting': 'toplist'},
            {'q': 'abstract', 'categories': '111', 'purity': '100', 'sorting': 'date_added'},
            {'q': 'anime', 'categories': '010', 'purity': '100', 'sorting': 'favorites'},
            {'q': 'cars', 'categories': '100', 'purity': '100', 'sorting': 'views'},
        ]
    
    def crawl(self) -> CrawlerResult:
        """执行爬取"""
        self.logger.info("开始爬取WallHaven")
        
        total_found = 0
        
        for config in self.search_configs:
            try:
                found_count = self._search_wallpapers(config)
                total_found += found_count
                time.sleep(1)  # API请求间延迟
                
            except Exception as e:
                self.add_error(f"Failed to search with config {config}: {e}")
        
        result = self.create_result(total_found)
        self.save_result(result)
        
        return result
    
    def _search_wallpapers(self, search_config: dict) -> int:
        """搜索壁纸"""
        query = search_config.get('q', '')
        self.logger.info(f"搜索壁纸: {query}")
        
        try:
            # 构建API请求参数
            params = {
                'page': 1,
                'per_page': 24,  # 每页24张
                **search_config
            }
            
            response = self.session.get(f"{self.api_base}/search", params=params, timeout=15)
            
            if response.status_code != 200:
                self.add_error(f"API request failed: {response.status_code}")
                return 0
            
            data = response.json()
            wallpapers_data = data.get('data', [])
            
            found_count = 0
            for wallpaper_info in wallpapers_data:
                if self._process_wallpaper_info(wallpaper_info, query):
                    found_count += 1
            
            self.logger.info(f"搜索 {query} 完成，发现 {found_count} 张壁纸")
            return found_count
            
        except Exception as e:
            self.add_error(f"Error searching wallpapers for {query}: {e}")
            return 0
    
    def _process_wallpaper_info(self, wallpaper_info: dict, category: str) -> bool:
        """处理单张壁纸信息"""
        try:
            # 提取基本信息
            wallpaper_id = wallpaper_info.get('id')
            if not wallpaper_id:
                return False
            
            # 获取图片URL
            path = wallpaper_info.get('path')
            if not path:
                return False
            
            # 构建完整URL
            image_url = path
            thumb_url = wallpaper_info.get('thumbs', {}).get('large', path)
            
            # 提取其他信息
            resolution = f"{wallpaper_info.get('dimension_x', 0)}x{wallpaper_info.get('dimension_y', 0)}"
            file_size = wallpaper_info.get('file_size', 0)
            file_type = wallpaper_info.get('file_type', 'jpg')
            
            # 提取标签
            tags = [tag.get('name', '') for tag in wallpaper_info.get('tags', [])]
            tags.append(category)
            tags = [tag for tag in tags if tag]  # 过滤空标签
            
            # 生成标题
            title = f"{category.title()} Wallpaper {wallpaper_id}"
            if tags:
                title = f"{' '.join(tags[:3])} - {title}"
            
            # 创建壁纸数据
            wallpaper = create_wallpaper_data(
                title=title,
                image_url=image_url,
                thumbnail_url=thumb_url,
                category=category,
                tags=tags,
                resolution=resolution,
                file_size=file_size,
                file_format=file_type,
                source_url=f"https://wallhaven.cc/w/{wallpaper_id}",
                quality_score=self._calculate_quality_score(wallpaper_info)
            )
            
            return self.add_wallpaper(wallpaper)
            
        except Exception as e:
            self.add_error(f"Error processing wallpaper info: {e}")
            return False
    
    def _calculate_quality_score(self, wallpaper_info: dict) -> float:
        """计算质量评分"""
        score = 5.0  # 基础分
        
        # 根据分辨率评分
        width = wallpaper_info.get('dimension_x', 0)
        height = wallpaper_info.get('dimension_y', 0)
        
        if width >= 3840 and height >= 2160:  # 4K+
            score += 3.0
        elif width >= 2560 and height >= 1440:  # 2K+
            score += 2.0
        elif width >= 1920 and height >= 1080:  # 1080p+
            score += 1.0
        
        # 根据文件大小评分
        file_size = wallpaper_info.get('file_size', 0)
        if file_size > 5000000:  # > 5MB
            score += 1.5
        elif file_size > 2000000:  # > 2MB
            score += 1.0
        elif file_size > 1000000:  # > 1MB
            score += 0.5
        
        # 根据收藏数评分
        favorites = wallpaper_info.get('favorites', 0)
        if favorites > 1000:
            score += 1.0
        elif favorites > 500:
            score += 0.5
        
        # 根据浏览数评分
        views = wallpaper_info.get('views', 0)
        if views > 100000:
            score += 0.5
        
        return min(score, 10.0)