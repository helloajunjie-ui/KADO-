# -*- coding: utf-8 -*-
"""
KADO壁纸聚合系统 - 核心模块
"""

from .background_updater import (
    BackgroundUpdater, 
    UpdateTask, 
    UserActivityState,
    global_background_updater,
    create_cache_refresh_task,
    create_thumbnail_task,
    create_data_sync_task,
    create_quality_check_task,
    create_full_crawl_task,
    create_database_optimization_task
)

from .task_scheduler import (
    IntelligentTaskScheduler,
    TaskPriority,
    ScheduleRule,
    create_global_scheduler
)

from .performance_optimizer import (
    PerformanceOptimizer,
    PerformanceMetrics,
    global_optimizer
)

__all__ = [
    'BackgroundUpdater',
    'UpdateTask', 
    'UserActivityState',
    'global_background_updater',
    'create_cache_refresh_task',
    'create_thumbnail_task',
    'create_data_sync_task',
    'create_quality_check_task',
    'create_full_crawl_task',
    'create_database_optimization_task',
    'IntelligentTaskScheduler',
    'TaskPriority',
    'ScheduleRule',
    'create_global_scheduler',
    'PerformanceOptimizer',
    'PerformanceMetrics',
    'global_optimizer'
]