#!/usr/bin/env python3
"""
基础爬虫类和统一数据结构
所有爬虫都继承这个基类，使用统一的API接口
"""
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod
import json
import logging
from datetime import datetime

@dataclass
class WallpaperData:
    """标准化壁纸数据结构"""
    title: str                          # 壁纸标题
    image_url: str                      # 原图URL
    thumbnail_url: str                  # 缩略图URL
    category: str                       # 分类
    tags: List[str]                     # 标签列表
    resolution: str                     # 分辨率 (如: "1920x1080")
    file_size: Optional[int] = None     # 文件大小(bytes)
    file_format: str = "jpg"            # 文件格式
    wallpaper_type: str = "static"      # 壁纸类型: static/dynamic/video
    source_name: str = ""               # 来源网站名称
    source_url: str = ""                # 来源页面URL
    download_url: str = ""              # 实际下载URL(如果与image_url不同)
    quality_score: float = 0.0          # 质量评分(0-10)
    created_at: str = ""                # 创建时间
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.download_url:
            self.download_url = self.image_url
        if not self.thumbnail_url:
            self.thumbnail_url = self.image_url
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    def validate(self) -> bool:
        """验证数据完整性"""
        required_fields = ['title', 'image_url', 'category']
        for field in required_fields:
            if not getattr(self, field):
                return False
        return True

@dataclass 
class CrawlerResult:
    """爬虫结果数据结构"""
    crawler_name: str                   # 爬虫名称
    source_website: str                 # 源网站
    total_found: int                    # 发现的壁纸总数
    total_valid: int                    # 有效的壁纸数量
    wallpapers: List[WallpaperData]     # 壁纸数据列表
    errors: List[str] = None            # 错误信息
    execution_time: float = 0.0         # 执行时间(秒)
    success_rate: float = 0.0           # 成功率
    created_at: str = ""                # 创建时间
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if self.errors is None:
            self.errors = []
        if self.total_valid > 0:
            self.success_rate = (self.total_valid / self.total_found) * 100 if self.total_found > 0 else 0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'crawler_name': self.crawler_name,
            'source_website': self.source_website,
            'total_found': self.total_found,
            'total_valid': self.total_valid,
            'wallpapers': [wp.to_dict() for wp in self.wallpapers],
            'errors': self.errors,
            'execution_time': self.execution_time,
            'success_rate': self.success_rate,
            'created_at': self.created_at
        }

class BaseCrawler(ABC):
    """基础爬虫抽象类"""
    
    def __init__(self, name: str, website: str):
        self.name = name
        self.website = website
        self.logger = logging.getLogger(f"crawler.{name}")
        self.wallpapers: List[WallpaperData] = []
        self.errors: List[str] = []
        self.start_time = None
        
        # 运行控制
        self.is_running = False
        self.should_stop = False
        self.max_wallpapers_per_run = 50  # 每次运行最大壁纸数
        self.max_categories_per_run = 3   # 每次运行最大分类数
        self.request_delay = 2.0          # 请求间延迟(秒)
        self.category_delay = 5.0         # 分类间延迟(秒)
        
    @abstractmethod
    def crawl(self) -> CrawlerResult:
        """抽象爬取方法，子类必须实现"""
        pass
    
    def stop_crawling(self):
        """停止爬取"""
        self.should_stop = True
        self.logger.info(f"收到停止信号: {self.name}")
    
    def check_should_stop(self) -> bool:
        """检查是否应该停止"""
        if self.should_stop:
            self.logger.info(f"爬虫 {self.name} 收到停止信号")
            return True
        
        # 检查壁纸数量限制
        if len(self.wallpapers) >= self.max_wallpapers_per_run:
            self.logger.info(f"爬虫 {self.name} 达到最大壁纸数限制: {self.max_wallpapers_per_run}")
            return True
        
        # 检查运行时间限制
        if self.start_time:
            elapsed = (datetime.now() - self.start_time).total_seconds()
            if elapsed > 300:  # 5分钟限制
                self.logger.info(f"爬虫 {self.name} 达到最大运行时间限制: 300秒")
                return True
        
        return False
    
    def controlled_delay(self, delay_seconds: float):
        """可控制的延迟"""
        if self.should_stop:
            return
        
        # 分段延迟，便于响应停止信号
        remaining = delay_seconds
        while remaining > 0 and not self.should_stop:
            sleep_time = min(remaining, 1.0)  # 每次最多睡眠1秒
            time.sleep(sleep_time)
            remaining -= sleep_time
    
    def add_wallpaper(self, wallpaper: WallpaperData) -> bool:
        """添加壁纸数据"""
        if wallpaper.validate():
            wallpaper.source_name = self.name
            self.wallpapers.append(wallpaper)
            return True
        else:
            self.add_error(f"Invalid wallpaper data: {wallpaper.title}")
            return False
    
    def add_error(self, error: str):
        """添加错误信息"""
        self.errors.append(error)
        self.logger.error(error)
    
    def create_result(self, total_found: int = None) -> CrawlerResult:
        """创建爬取结果"""
        if total_found is None:
            total_found = len(self.wallpapers)
        
        execution_time = 0.0
        if self.start_time:
            execution_time = (datetime.now() - self.start_time).total_seconds()
        
        return CrawlerResult(
            crawler_name=self.name,
            source_website=self.website,
            total_found=total_found,
            total_valid=len(self.wallpapers),
            wallpapers=self.wallpapers,
            errors=self.errors,
            execution_time=execution_time
        )
    
    def save_result(self, result: CrawlerResult, filename: str = None):
        """保存爬取结果"""
        if filename is None:
            filename = f"{self.name}_result.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Results saved to: {filename}")
    
    def log_summary(self, result: CrawlerResult):
        """记录摘要信息"""
        self.logger.info(f"Crawler: {result.crawler_name}")
        self.logger.info(f"Website: {result.source_website}")
        self.logger.info(f"Found: {result.total_found} wallpapers")
        self.logger.info(f"Valid: {result.total_valid} wallpapers")
        self.logger.info(f"Success Rate: {result.success_rate:.1f}%")
        self.logger.info(f"Execution Time: {result.execution_time:.2f}s")
        if result.errors:
            self.logger.warning(f"Errors: {len(result.errors)}")

class CrawlerAPI:
    """统一爬虫API接口"""
    
    def __init__(self):
        self.crawlers: Dict[str, BaseCrawler] = {}
        self.results: List[CrawlerResult] = []
        self.logger = logging.getLogger("crawler.api")
    
    def register_crawler(self, crawler: BaseCrawler):
        """注册爬虫"""
        self.crawlers[crawler.name] = crawler
        self.logger.info(f"Registered crawler: {crawler.name}")
    
    def run_crawler(self, crawler_name: str) -> CrawlerResult:
        """运行指定爬虫"""
        if crawler_name not in self.crawlers:
            raise ValueError(f"Crawler '{crawler_name}' not found")
        
        crawler = self.crawlers[crawler_name]
        self.logger.info(f"Running crawler: {crawler_name}")
        
        crawler.start_time = datetime.now()
        result = crawler.crawl()
        
        self.results.append(result)
        crawler.log_summary(result)
        
        return result
    
    def run_all_crawlers(self) -> List[CrawlerResult]:
        """运行所有注册的爬虫"""
        results = []
        for crawler_name in self.crawlers:
            try:
                result = self.run_crawler(crawler_name)
                results.append(result)
            except Exception as e:
                self.logger.error(f"Failed to run crawler {crawler_name}: {e}")
        
        return results
    
    def get_all_wallpapers(self) -> List[WallpaperData]:
        """获取所有爬虫的壁纸数据"""
        all_wallpapers = []
        for result in self.results:
            all_wallpapers.extend(result.wallpapers)
        return all_wallpapers
    
    def save_combined_results(self, filename: str = "combined_results.json"):
        """保存合并的结果"""
        combined_data = {
            'total_crawlers': len(self.crawlers),
            'total_results': len(self.results),
            'total_wallpapers': sum(r.total_valid for r in self.results),
            'results': [r.to_dict() for r in self.results],
            'created_at': datetime.now().isoformat()
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(combined_data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Combined results saved to: {filename}")

# 工具函数
def create_wallpaper_data(
    title: str,
    image_url: str,
    category: str,
    **kwargs
) -> WallpaperData:
    """便捷创建壁纸数据的工具函数"""
    return WallpaperData(
        title=title,
        image_url=image_url,
        thumbnail_url=kwargs.get('thumbnail_url', image_url),
        category=category,
        tags=kwargs.get('tags', []),
        resolution=kwargs.get('resolution', ''),
        file_size=kwargs.get('file_size'),
        file_format=kwargs.get('file_format', 'jpg'),
        wallpaper_type=kwargs.get('wallpaper_type', 'static'),
        source_url=kwargs.get('source_url', ''),
        download_url=kwargs.get('download_url', image_url),
        quality_score=kwargs.get('quality_score', 0.0)
    )