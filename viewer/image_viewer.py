#!/usr/bin/env python3
"""
图片查看器
处理图片的缩略图生成和显示
"""
import os
import hashlib
from PIL import Image
from typing import Dict, List, Any, Optional, Tuple

class ImageViewer:
    """图片查看器"""
    
    def __init__(self, repository):
        self.repository = repository
        self.thumbnail_dir = 'thumbnails'
        self.ensure_thumbnail_dir()
    
    def ensure_thumbnail_dir(self):
        """确保缩略图目录存在"""
        os.makedirs(self.thumbnail_dir, exist_ok=True)
    
    def get_thumbnail(self, image_data: Dict[str, Any], size: Tuple[int, int] = (300, 200)) -> Optional[str]:
        """获取图片缩略图路径"""
        if not image_data or not image_data.get('image_url'):
            return None
        
        # 生成缩略图文件名
        url_hash = hashlib.md5(image_data['image_url'].encode()).hexdigest()
        thumbnail_filename = f"{url_hash}_{size[0]}x{size[1]}.jpg"
        thumbnail_path = os.path.join(self.thumbnail_dir, thumbnail_filename)
        
        # 如果缩略图已存在，直接返回
        if os.path.exists(thumbnail_path):
            return thumbnail_path
        
        # 尝试生成缩略图
        try:
            return self._generate_thumbnail(image_data['image_url'], thumbnail_path, size)
        except Exception as e:
            print(f"生成缩略图失败 {image_data['image_url']}: {e}")
            return None
    
    def _generate_thumbnail(self, image_url: str, thumbnail_path: str, size: Tuple[int, int]) -> Optional[str]:
        """生成缩略图"""
        try:
            import requests
            from io import BytesIO
            
            # 下载图片
            response = requests.get(image_url, timeout=10, stream=True)
            if response.status_code != 200:
                return None
            
            # 打开图片
            image = Image.open(BytesIO(response.content))
            
            # 转换为RGB模式（如果需要）
            if image.mode in ('RGBA', 'LA', 'P'):
                image = image.convert('RGB')
            
            # 生成缩略图
            image.thumbnail(size, Image.Resampling.LANCZOS)
            
            # 保存缩略图
            image.save(thumbnail_path, 'JPEG', quality=85, optimize=True)
            
            return thumbnail_path
            
        except Exception as e:
            print(f"生成缩略图异常: {e}")
            return None
    
    def batch_load_thumbnails(self, images: List[Dict[str, Any]], size: Tuple[int, int] = (300, 200)) -> Dict[int, str]:
        """批量加载缩略图"""
        thumbnails = {}
        
        for image in images:
            if image.get('id'):
                thumbnail_path = self.get_thumbnail(image, size)
                if thumbnail_path:
                    thumbnails[image['id']] = thumbnail_path
        
        return thumbnails
    
    def cleanup_old_thumbnails(self, days: int = 30):
        """清理旧的缩略图"""
        import time
        
        if not os.path.exists(self.thumbnail_dir):
            return
        
        current_time = time.time()
        cutoff_time = current_time - (days * 24 * 60 * 60)
        
        removed_count = 0
        for filename in os.listdir(self.thumbnail_dir):
            file_path = os.path.join(self.thumbnail_dir, filename)
            if os.path.isfile(file_path):
                file_mtime = os.path.getmtime(file_path)
                if file_mtime < cutoff_time:
                    try:
                        os.remove(file_path)
                        removed_count += 1
                    except Exception as e:
                        print(f"删除缩略图失败 {file_path}: {e}")
        
        print(f"清理了 {removed_count} 个旧缩略图")
        return removed_count