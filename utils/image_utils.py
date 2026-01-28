"""
图片处理工具
"""
import os
import hashlib
from PIL import Image
from typing import Tuple, Optional, Dict, Any
from config import SUPPORTED_FORMATS, MIN_IMAGE_SIZE, MAX_IMAGE_SIZE

def is_valid_image_url(url: str) -> bool:
    """检查URL是否为有效的图片链接"""
    if not url:
        return False
    
    # 检查文件扩展名
    url_lower = url.lower()
    return any(url_lower.endswith(fmt) for fmt in SUPPORTED_FORMATS)

def get_image_hash(image_path: str) -> str:
    """获取图片的MD5哈希值"""
    with open(image_path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()

def validate_image(image_path: str) -> bool:
    """验证图片是否有效"""
    try:
        with Image.open(image_path) as img:
            # 检查图片尺寸
            if img.size[0] < MIN_IMAGE_SIZE[0] or img.size[1] < MIN_IMAGE_SIZE[1]:
                return False
            
            # 检查文件大小
            file_size = os.path.getsize(image_path)
            if file_size > MAX_IMAGE_SIZE:
                return False
            
            return True
    except Exception:
        return False

def get_safe_filename(url: str, index: int = 0) -> str:
    """生成安全的文件名"""
    # 从URL中提取文件扩展名
    ext = '.jpg'  # 默认扩展名
    for fmt in SUPPORTED_FORMATS:
        if url.lower().endswith(fmt):
            ext = fmt
            break
    
    # 生成基于URL哈希的文件名
    url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
    return f"img_{index:06d}_{url_hash}{ext}"

def resize_image(image_path: str, max_size: Tuple[int, int] = (1024, 1024)) -> bool:
    """调整图片大小"""
    try:
        with Image.open(image_path) as img:
            # 如果图片已经小于最大尺寸，则不需要调整
            if img.size[0] <= max_size[0] and img.size[1] <= max_size[1]:
                return True
            
            # 保持宽高比调整大小
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            img.save(image_path, optimize=True, quality=85)
            return True
    except Exception:
        return False

def check_image_criteria(image_path: str, criteria: Dict[str, Any]) -> Dict[str, Any]:
    """
    根据用户定义的标准检查图片是否符合要求
    
    Args:
        image_path: 图片路径
        criteria: 筛选标准字典
            - min_width: 最小宽度
            - min_height: 最小高度
            - max_width: 最大宽度
            - max_height: 最大高度
            - aspect_ratio_range: 宽高比范围 (min_ratio, max_ratio)
            - orientation: 方向要求 ('landscape', 'portrait', 'square', 'any')
            - min_resolution: 最小分辨率 (如 1080 表示至少1080p)
            - max_file_size: 最大文件大小(字节)
            - min_file_size: 最小文件大小(字节)
    
    Returns:
        检查结果字典，包含是否通过和详细信息
    """
    result = {
        'passed': False,
        'width': 0,
        'height': 0,
        'aspect_ratio': 0.0,
        'orientation': '',
        'file_size': 0,
        'reasons': []
    }
    
    try:
        with Image.open(image_path) as img:
            width, height = img.size
            aspect_ratio = width / height
            file_size = os.path.getsize(image_path)
            
            # 确定方向
            if aspect_ratio > 1.2:
                orientation = 'landscape'
            elif aspect_ratio < 0.8:
                orientation = 'portrait'
            else:
                orientation = 'square'
            
            result.update({
                'width': width,
                'height': height,
                'aspect_ratio': aspect_ratio,
                'orientation': orientation,
                'file_size': file_size
            })
            
            # 检查各项标准
            passed = True
            
            # 检查最小宽度
            if 'min_width' in criteria and width < criteria['min_width']:
                passed = False
                result['reasons'].append(f"宽度{width}小于要求的{criteria['min_width']}")
            
            # 检查最小高度
            if 'min_height' in criteria and height < criteria['min_height']:
                passed = False
                result['reasons'].append(f"高度{height}小于要求的{criteria['min_height']}")
            
            # 检查最大宽度
            if 'max_width' in criteria and width > criteria['max_width']:
                passed = False
                result['reasons'].append(f"宽度{width}超过限制{criteria['max_width']}")
            
            # 检查最大高度
            if 'max_height' in criteria and height > criteria['max_height']:
                passed = False
                result['reasons'].append(f"高度{height}超过限制{criteria['max_height']}")
            
            # 检查宽高比范围
            if 'aspect_ratio_range' in criteria:
                min_ratio, max_ratio = criteria['aspect_ratio_range']
                if aspect_ratio < min_ratio or aspect_ratio > max_ratio:
                    passed = False
                    result['reasons'].append(f"宽高比{aspect_ratio:.2f}不在要求范围{min_ratio}-{max_ratio}")
            
            # 检查方向要求
            if 'orientation' in criteria and criteria['orientation'] != 'any':
                if orientation != criteria['orientation']:
                    passed = False
                    result['reasons'].append(f"方向{orientation}不符合要求{criteria['orientation']}")
            
            # 检查最小分辨率（以短边为准）
            if 'min_resolution' in criteria:
                min_res = criteria['min_resolution']
                actual_res = min(width, height)
                if actual_res < min_res:
                    passed = False
                    result['reasons'].append(f"分辨率{actual_res}低于要求的{min_res}")
            
            # 检查文件大小
            if 'max_file_size' in criteria and file_size > criteria['max_file_size']:
                passed = False
                result['reasons'].append(f"文件大小{file_size}超过限制{criteria['max_file_size']}")
            
            if 'min_file_size' in criteria and file_size < criteria['min_file_size']:
                passed = False
                result['reasons'].append(f"文件大小{file_size}小于要求{criteria['min_file_size']}")
            
            result['passed'] = passed
            
    except Exception as e:
        result['reasons'].append(f"图片处理错误: {str(e)}")
    
    return result

def create_wallpaper_criteria(min_resolution: int = 1080) -> Dict[str, Any]:
    """
    创建壁纸筛选标准的预设
    
    Args:
        min_resolution: 最小分辨率，默认1080
    
    Returns:
        壁纸筛选标准字典
    """
    return {
        'min_width': min_resolution,
        'min_height': min_resolution,
        'orientation': 'landscape',  # 横屏
        'aspect_ratio_range': (1.2, 2.5),  # 常见显示器宽高比范围
        'min_file_size': 50 * 1024,  # 至少50KB，避免过小的图片
        'max_file_size': 10 * 1024 * 1024  # 最大10MB
    }

def create_portrait_criteria(min_resolution: int = 1080) -> Dict[str, Any]:
    """创建竖屏图片筛选标准"""
    return {
        'min_width': min_resolution,
        'min_height': min_resolution,
        'orientation': 'portrait',
        'aspect_ratio_range': (0.4, 0.8),
        'min_file_size': 50 * 1024,
        'max_file_size': 10 * 1024 * 1024
    }

def create_square_criteria(min_resolution: int = 1080) -> Dict[str, Any]:
    """创建方形图片筛选标准"""
    return {
        'min_width': min_resolution,
        'min_height': min_resolution,
        'orientation': 'square',
        'aspect_ratio_range': (0.8, 1.2),
        'min_file_size': 50 * 1024,
        'max_file_size': 10 * 1024 * 1024
    }