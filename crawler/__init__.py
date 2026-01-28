#!/usr/bin/env python3
"""
统一爬虫包
提供标准化的壁纸爬虫接口
"""

from .base_crawler import BaseCrawler, WallpaperData, CrawlerResult, CrawlerAPI, create_wallpaper_data
from .bizhihui_crawler import BizhihuiCrawler
from .fourk_crawler import FourKCrawler
from .wallhaven_crawler import WallhavenCrawler

__all__ = [
    'BaseCrawler',
    'WallpaperData', 
    'CrawlerResult',
    'CrawlerAPI',
    'create_wallpaper_data',
    'BizhihuiCrawler',
    'FourKCrawler', 
    'WallhavenCrawler'
]

__version__ = '1.0.0'
__author__ = 'Wallpaper Crawler System'