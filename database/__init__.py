# -*- coding: utf-8 -*-
"""
KADO壁纸聚合系统 - 数据库模块
"""

from .image_repository import ImageRepository
from .batch_updater import BatchUpdater, UpdateResult, FieldCompleteness
from .update_manager import DataUpdateManager, UpdateStrategy, UpdateConfig
from .optimized_image_repository import OptimizedImageRepository

__all__ = [
    'ImageRepository',
    'BatchUpdater',
    'UpdateResult',
    'FieldCompleteness',
    'DataUpdateManager',
    'UpdateStrategy',
    'UpdateConfig',
    'OptimizedImageRepository'
]