#!/usr/bin/env python3
"""
Windows壁纸设置工具
"""
import os
import sys
import requests
import tempfile
from pathlib import Path
import ctypes
from ctypes import wintypes
import logging

class WindowsWallpaperSetter:
    """Windows壁纸设置器"""
    
    def __init__(self):
        self.logger = logging.getLogger("wallpaper.setter")
        
        # Windows API常量
        self.SPI_SETDESKWALLPAPER = 0x0014
        self.SPIF_UPDATEINIFILE = 0x01
        self.SPIF_SENDCHANGE = 0x02
        
    def set_wallpaper_from_url(self, image_url: str, image_title: str = "KADO壁纸") -> dict:
        """
        从URL下载图片并设置为壁纸
        
        Args:
            image_url: 图片URL
            image_title: 图片标题（用于文件名）
            
        Returns:
            操作结果字典
        """
        try:
            # 下载图片到临时文件
            temp_file = self._download_image(image_url, image_title)
            if not temp_file:
                return {
                    'success': False,
                    'error': '下载图片失败'
                }
            
            # 设置为壁纸
            success = self._set_wallpaper_file(temp_file)
            
            if success:
                return {
                    'success': True,
                    'message': f'壁纸设置成功: {image_title}',
                    'file_path': temp_file
                }
            else:
                return {
                    'success': False,
                    'error': '设置壁纸失败'
                }
                
        except Exception as e:
            self.logger.error(f"设置壁纸失败: {e}")
            return {
                'success': False,
                'error': f'设置壁纸失败: {str(e)}'
            }
    
    def _download_image(self, image_url: str, image_title: str) -> str:
        """下载图片到临时文件"""
        try:
            # 创建临时文件路径
            temp_dir = Path(tempfile.gettempdir()) / "KADO_wallpapers"
            temp_dir.mkdir(exist_ok=True)
            
            # 获取文件扩展名
            file_ext = self._get_file_extension(image_url)
            
            # 清理文件名
            safe_title = self._sanitize_filename(image_title)
            temp_file = temp_dir / f"{safe_title}{file_ext}"
            
            # 下载图片
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(image_url, headers=headers, timeout=30, stream=True)
            response.raise_for_status()
            
            # 保存到文件
            with open(temp_file, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            self.logger.info(f"图片下载成功: {temp_file}")
            return str(temp_file)
            
        except Exception as e:
            self.logger.error(f"下载图片失败: {e}")
            return None
    
    def _set_wallpaper_file(self, file_path: str) -> bool:
        """设置本地文件为壁纸"""
        try:
            # 确保文件存在
            if not os.path.exists(file_path):
                self.logger.error(f"文件不存在: {file_path}")
                return False
            
            # 使用Windows API设置壁纸
            result = ctypes.windll.user32.SystemParametersInfoW(
                self.SPI_SETDESKWALLPAPER,
                0,
                file_path,
                self.SPIF_UPDATEINIFILE | self.SPIF_SENDCHANGE
            )
            
            if result:
                self.logger.info(f"壁纸设置成功: {file_path}")
                return True
            else:
                self.logger.error("Windows API调用失败")
                return False
                
        except Exception as e:
            self.logger.error(f"设置壁纸文件失败: {e}")
            return False
    
    def _get_file_extension(self, url: str) -> str:
        """从URL获取文件扩展名"""
        try:
            # 从URL中提取扩展名
            path = url.split('?')[0]  # 移除查询参数
            ext = Path(path).suffix.lower()
            
            # 支持的图片格式
            supported_formats = ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp']
            
            if ext in supported_formats:
                return ext
            else:
                return '.jpg'  # 默认扩展名
                
        except:
            return '.jpg'
    
    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名，移除非法字符"""
        # Windows文件名非法字符
        illegal_chars = '<>:"/\\|?*'
        
        # 替换非法字符
        safe_name = filename
        for char in illegal_chars:
            safe_name = safe_name.replace(char, '_')
        
        # 限制长度
        if len(safe_name) > 100:
            safe_name = safe_name[:100]
        
        return safe_name or "wallpaper"
    
    def get_current_wallpaper(self) -> str:
        """获取当前壁纸路径"""
        try:
            # 创建缓冲区
            buffer = ctypes.create_unicode_buffer(260)
            
            # 调用Windows API获取当前壁纸
            result = ctypes.windll.user32.SystemParametersInfoW(
                0x0073,  # SPI_GETDESKWALLPAPER
                260,
                buffer,
                0
            )
            
            if result:
                return buffer.value
            else:
                return ""
                
        except Exception as e:
            self.logger.error(f"获取当前壁纸失败: {e}")
            return ""

# 全局实例
wallpaper_setter = WindowsWallpaperSetter()