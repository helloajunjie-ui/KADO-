"""
数据模型定义
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, List
from enum import Enum

class ImageStatus(Enum):
    """图片状态枚举"""
    PENDING = "pending"      # 待下载
    DOWNLOADING = "downloading"  # 下载中
    SUCCESS = "success"      # 下载成功
    FAILED = "failed"        # 下载失败
    DUPLICATE = "duplicate"  # 重复图片
    INVALID = "invalid"      # 无效图片

class ImageQuality(Enum):
    """图片质量枚举"""
    LOW = "low"         # 低质量 (<300px)
    MEDIUM = "medium"   # 中等质量 (300-800px)
    HIGH = "high"       # 高质量 (>800px)

@dataclass
class ImageRecord:
    """图片记录数据模型"""
    id: Optional[int] = None
    url: str = ""
    source_url: str = ""  # 来源页面URL
    filename: str = ""
    filepath: str = ""
    file_size: int = 0
    width: int = 0
    height: int = 0
    format: str = ""  # jpg, png, gif等
    hash_md5: str = ""
    category: str = "default"
    tags: List[str] = field(default_factory=list)
    status: ImageStatus = ImageStatus.PENDING
    quality: ImageQuality = ImageQuality.MEDIUM
    download_time: Optional[datetime] = None
    created_time: datetime = field(default_factory=datetime.now)
    metadata: Dict = field(default_factory=dict)  # 额外元数据
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'id': self.id,
            'url': self.url,
            'source_url': self.source_url,
            'filename': self.filename,
            'filepath': self.filepath,
            'file_size': self.file_size,
            'width': self.width,
            'height': self.height,
            'format': self.format,
            'hash_md5': self.hash_md5,
            'category': self.category,
            'tags': ','.join(self.tags) if self.tags else '',
            'status': self.status.value,
            'quality': self.quality.value,
            'download_time': self.download_time.isoformat() if self.download_time else None,
            'created_time': self.created_time.isoformat(),
            'metadata': str(self.metadata) if self.metadata else '{}'
        }

@dataclass
class CrawlTask:
    """爬取任务数据模型"""
    id: Optional[int] = None
    name: str = ""
    target_url: str = ""
    crawler_type: str = "web"  # web, api, selenium等
    category: str = "default"
    max_pages: int = 10
    max_images: int = 1000
    status: str = "pending"  # pending, running, completed, failed
    progress: int = 0  # 进度百分比
    total_found: int = 0  # 发现的图片总数
    total_downloaded: int = 0  # 已下载数量
    config: Dict = field(default_factory=dict)  # 爬虫配置
    created_time: datetime = field(default_factory=datetime.now)
    started_time: Optional[datetime] = None
    completed_time: Optional[datetime] = None
    error_message: str = ""
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'id': self.id,
            'name': self.name,
            'target_url': self.target_url,
            'crawler_type': self.crawler_type,
            'category': self.category,
            'max_pages': self.max_pages,
            'max_images': self.max_images,
            'status': self.status,
            'progress': self.progress,
            'total_found': self.total_found,
            'total_downloaded': self.total_downloaded,
            'config': str(self.config) if self.config else '{}',
            'created_time': self.created_time.isoformat(),
            'started_time': self.started_time.isoformat() if self.started_time else None,
            'completed_time': self.completed_time.isoformat() if self.completed_time else None,
            'error_message': self.error_message
        }