#!/usr/bin/env python3
"""
后台无感更新系统 - 在用户无操作时进行数据更新
"""
import asyncio
import threading
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum
import json
import queue

class UserActivityState(Enum):
    """用户活动状态"""
    ACTIVE = "active"           # 活跃
    IDLE = "idle"              # 空闲
    INACTIVE = "inactive"       # 非活跃
    AWAY = "away"              # 离开

@dataclass
class UpdateTask:
    """更新任务"""
    task_id: str
    task_type: str
    priority: int = 5           # 优先级 1-10，数字越小优先级越高
    estimated_time: float = 0.0 # 预估执行时间（秒）
    data: Dict[str, Any] = None
    callback: Optional[Callable] = None
    created_at: datetime = None
    
    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.data is None:
            self.data = {}

class BackgroundUpdater:
    """后台无感更新器"""
    
    def __init__(self):
        self.logger = logging.getLogger("background.updater")
        
        # 用户活动监控
        self.user_activity_state = UserActivityState.ACTIVE
        self.last_user_activity = datetime.now()
        self.activity_timeout = 30  # 30秒无操作视为空闲
        self.inactive_timeout = 300  # 5分钟无操作视为非活跃
        
        # 任务队列
        self.task_queue = queue.PriorityQueue()
        self.running_tasks: Dict[str, threading.Thread] = {}
        self.completed_tasks: List[str] = []
        
        # 更新控制
        self.is_running = False
        self.update_thread = None
        self.max_concurrent_tasks = 2
        self.update_interval = 5  # 检查间隔5秒
        
        # 更新策略配置
        self.update_strategies = {
            UserActivityState.ACTIVE: {
                'max_concurrent_tasks': 0,      # 活跃时不执行后台任务
                'allowed_task_types': [],
                'max_task_duration': 0
            },
            UserActivityState.IDLE: {
                'max_concurrent_tasks': 1,      # 空闲时执行轻量任务
                'allowed_task_types': ['cache_refresh', 'thumbnail_generation'],
                'max_task_duration': 10         # 最大10秒
            },
            UserActivityState.INACTIVE: {
                'max_concurrent_tasks': 2,      # 非活跃时执行中等任务
                'allowed_task_types': ['data_sync', 'cache_refresh', 'thumbnail_generation', 'quality_check'],
                'max_task_duration': 60         # 最大60秒
            },
            UserActivityState.AWAY: {
                'max_concurrent_tasks': 3,      # 离开时执行重量任务
                'allowed_task_types': ['full_crawl', 'data_sync', 'database_optimization', 'cache_refresh'],
                'max_task_duration': 300        # 最大5分钟
            }
        }
        
        # 统计信息
        self.stats = {
            'total_tasks_queued': 0,
            'total_tasks_completed': 0,
            'total_tasks_failed': 0,
            'total_update_time': 0.0,
            'user_activity_changes': 0,
            'background_updates_performed': 0
        }
    
    def start(self):
        """启动后台更新器"""
        if self.is_running:
            return
        
        self.is_running = True
        self.update_thread = threading.Thread(
            target=self._update_loop,
            daemon=True,
            name="background_updater"
        )
        self.update_thread.start()
        self.logger.info("后台更新器已启动")
    
    def stop(self):
        """停止后台更新器"""
        self.is_running = False
        if self.update_thread:
            self.update_thread.join(timeout=10)
        
        # 停止所有运行中的任务
        for task_id, thread in self.running_tasks.items():
            if thread.is_alive():
                self.logger.info(f"等待任务完成: {task_id}")
                thread.join(timeout=5)
        
        self.logger.info("后台更新器已停止")
    
    def record_user_activity(self):
        """记录用户活动"""
        old_state = self.user_activity_state
        self.last_user_activity = datetime.now()
        self.user_activity_state = UserActivityState.ACTIVE
        
        if old_state != UserActivityState.ACTIVE:
            self.stats['user_activity_changes'] += 1
            self.logger.debug(f"用户状态变更: {old_state.value} -> {self.user_activity_state.value}")
    
    def add_update_task(self, task: UpdateTask) -> bool:
        """添加更新任务"""
        try:
            # 使用优先级作为队列排序键
            self.task_queue.put((task.priority, task.task_id, task))
            self.stats['total_tasks_queued'] += 1
            self.logger.info(f"添加后台任务: {task.task_id} (优先级: {task.priority})")
            return True
        except Exception as e:
            self.logger.error(f"添加任务失败: {e}")
            return False
    
    def _update_loop(self):
        """更新循环"""
        while self.is_running:
            try:
                # 更新用户活动状态
                self._update_user_activity_state()
                
                # 处理任务队列
                self._process_task_queue()
                
                # 清理完成的任务
                self._cleanup_completed_tasks()
                
                time.sleep(self.update_interval)
            
            except Exception as e:
                self.logger.error(f"后台更新循环错误: {e}")
                time.sleep(self.update_interval)
    
    def _update_user_activity_state(self):
        """更新用户活动状态"""
        now = datetime.now()
        time_since_activity = (now - self.last_user_activity).total_seconds()
        
        old_state = self.user_activity_state
        
        if time_since_activity < self.activity_timeout:
            new_state = UserActivityState.ACTIVE
        elif time_since_activity < self.inactive_timeout:
            new_state = UserActivityState.IDLE
        elif time_since_activity < self.inactive_timeout * 3:  # 15分钟
            new_state = UserActivityState.INACTIVE
        else:
            new_state = UserActivityState.AWAY
        
        if old_state != new_state:
            self.user_activity_state = new_state
            self.stats['user_activity_changes'] += 1
            self.logger.info(f"用户活动状态变更: {old_state.value} -> {new_state.value}")
            
            # 如果用户变为活跃，暂停所有后台任务
            if new_state == UserActivityState.ACTIVE:
                self._pause_background_tasks()
    
    def _process_task_queue(self):
        """处理任务队列"""
        current_strategy = self.update_strategies[self.user_activity_state]
        
        # 检查是否可以执行任务
        if len(self.running_tasks) >= current_strategy['max_concurrent_tasks']:
            return
        
        if current_strategy['max_concurrent_tasks'] == 0:
            return  # 活跃状态不执行任务
        
        try:
            # 获取下一个任务
            if not self.task_queue.empty():
                priority, task_id, task = self.task_queue.get_nowait()
                
                # 检查任务类型是否允许
                if task.task_type not in current_strategy['allowed_task_types']:
                    self.logger.debug(f"任务类型不允许在当前状态执行: {task.task_type}")
                    # 重新放回队列
                    self.task_queue.put((priority, task_id, task))
                    return
                
                # 检查预估执行时间
                if task.estimated_time > current_strategy['max_task_duration']:
                    self.logger.debug(f"任务执行时间过长: {task.estimated_time}s")
                    # 重新放回队列，等待更合适的时机
                    self.task_queue.put((priority, task_id, task))
                    return
                
                # 执行任务
                self._execute_task(task)
        
        except queue.Empty:
            pass  # 队列为空
        except Exception as e:
            self.logger.error(f"处理任务队列错误: {e}")
    
    def _execute_task(self, task: UpdateTask):
        """执行任务"""
        def task_runner():
            start_time = time.time()
            try:
                self.logger.info(f"开始执行后台任务: {task.task_id}")
                
                # 根据任务类型执行相应操作
                success = self._run_task_by_type(task)
                
                execution_time = time.time() - start_time
                self.stats['total_update_time'] += execution_time
                
                if success:
                    self.stats['total_tasks_completed'] += 1
                    self.stats['background_updates_performed'] += 1
                    self.completed_tasks.append(task.task_id)
                    self.logger.info(f"后台任务完成: {task.task_id} (耗时: {execution_time:.2f}s)")
                    
                    # 调用回调函数
                    if task.callback:
                        try:
                            task.callback(task, success, execution_time)
                        except Exception as e:
                            self.logger.error(f"任务回调执行失败: {e}")
                else:
                    self.stats['total_tasks_failed'] += 1
                    self.logger.error(f"后台任务失败: {task.task_id}")
            
            except Exception as e:
                self.stats['total_tasks_failed'] += 1
                self.logger.error(f"执行后台任务异常: {task.task_id}, {e}")
            
            finally:
                # 从运行任务列表中移除
                if task.task_id in self.running_tasks:
                    del self.running_tasks[task.task_id]
        
        # 启动任务线程
        task_thread = threading.Thread(
            target=task_runner,
            name=f"bg_task_{task.task_id}",
            daemon=True
        )
        
        self.running_tasks[task.task_id] = task_thread
        task_thread.start()
    
    def _run_task_by_type(self, task: UpdateTask) -> bool:
        """根据任务类型执行任务"""
        try:
            if task.task_type == 'cache_refresh':
                return self._refresh_cache(task)
            elif task.task_type == 'thumbnail_generation':
                return self._generate_thumbnails(task)
            elif task.task_type == 'data_sync':
                return self._sync_data(task)
            elif task.task_type == 'quality_check':
                return self._check_quality(task)
            elif task.task_type == 'full_crawl':
                return self._full_crawl(task)
            elif task.task_type == 'database_optimization':
                return self._optimize_database(task)
            else:
                self.logger.error(f"未知任务类型: {task.task_type}")
                return False
        
        except Exception as e:
            self.logger.error(f"执行任务类型 {task.task_type} 失败: {e}")
            return False
    
    def _refresh_cache(self, task: UpdateTask) -> bool:
        """刷新缓存"""
        self.logger.info("执行缓存刷新")
        try:
            # 清理内存缓存
            import gc
            gc.collect()
            
            # 如果有缓存管理器，调用其刷新方法
            # 这里可以集成具体的缓存系统
            return True
        except Exception as e:
            self.logger.error(f"缓存刷新失败: {e}")
            return False
    
    def _generate_thumbnails(self, task: UpdateTask) -> bool:
        """生成缩略图"""
        self.logger.info("执行缩略图生成")
        try:
            # 获取需要生成缩略图的图片ID
            image_ids = task.data.get('image_ids', [])
            
            if not image_ids:
                # 如果没有指定图片，查找需要缩略图的图片
                # 这里可以集成图片查看器的缩略图生成功能
                self.logger.info("没有指定图片ID，跳过缩略图生成")
                return True
            
            # 模拟缩略图生成过程
            for image_id in image_ids:
                self.logger.debug(f"为图片 {image_id} 生成缩略图")
                # 这里会调用实际的缩略图生成逻辑
            
            return True
        except Exception as e:
            self.logger.error(f"缩略图生成失败: {e}")
            return False
    
    def _sync_data(self, task: UpdateTask) -> bool:
        """同步数据"""
        self.logger.info("执行数据同步")
        try:
            crawler_name = task.data.get('crawler_name', 'default')
            
            # 这里会调用智能爬虫系统进行数据同步
            # 可以集成 SmartCrawlerAPI 的 load_more 方法
            self.logger.info(f"同步爬虫 {crawler_name} 的数据")
            
            # 模拟数据同步过程
            import time
            time.sleep(2)  # 减少模拟时间
            
            return True
        except Exception as e:
            self.logger.error(f"数据同步失败: {e}")
            return False
    
    def _check_quality(self, task: UpdateTask) -> bool:
        """质量检查"""
        self.logger.info("执行质量检查")
        try:
            # 这里会调用质量检查器检查图片质量
            # 可以检查图片分辨率、文件大小、完整性等
            self.logger.info("检查图片质量和完整性")
            
            # 模拟质量检查过程
            import time
            time.sleep(3)  # 减少模拟时间
            
            return True
        except Exception as e:
            self.logger.error(f"质量检查失败: {e}")
            return False
    
    def _full_crawl(self, task: UpdateTask) -> bool:
        """完整爬取"""
        self.logger.info("执行完整爬取")
        try:
            crawler_name = task.data.get('crawler_name', 'scheduled')
            
            # 这里会调用爬虫管理器进行完整爬取
            # 可以集成 CrawlerManager 的相关方法
            self.logger.info(f"执行 {crawler_name} 的完整爬取")
            
            # 模拟完整爬取过程
            import time
            time.sleep(10)  # 减少模拟时间
            
            return True
        except Exception as e:
            self.logger.error(f"完整爬取失败: {e}")
            return False
    
    def _optimize_database(self, task: UpdateTask) -> bool:
        """优化数据库"""
        self.logger.info("执行数据库优化")
        try:
            # 这里会调用数据库优化器
            # 可以集成 OptimizedImageRepository 的优化方法
            self.logger.info("优化数据库索引和清理无效数据")
            
            # 模拟数据库优化过程
            import time
            time.sleep(5)  # 减少模拟时间
            
            return True
        except Exception as e:
            self.logger.error(f"数据库优化失败: {e}")
            return False
    
    def _pause_background_tasks(self):
        """暂停后台任务（用户变为活跃时）"""
        if self.running_tasks:
            self.logger.info("用户变为活跃，暂停后台任务")
            # 注意：这里不强制停止任务，而是让它们自然完成
            # 新任务会因为活跃状态而不被执行
    
    def _cleanup_completed_tasks(self):
        """清理已完成的任务"""
        # 保持完成任务列表大小
        if len(self.completed_tasks) > 100:
            self.completed_tasks = self.completed_tasks[-50:]
    
    def get_status(self) -> Dict[str, Any]:
        """获取状态信息"""
        return {
            'is_running': self.is_running,
            'user_activity_state': self.user_activity_state.value,
            'last_user_activity': self.last_user_activity.isoformat(),
            'time_since_activity': (datetime.now() - self.last_user_activity).total_seconds(),
            'queue_size': self.task_queue.qsize(),
            'running_tasks': list(self.running_tasks.keys()),
            'running_tasks_count': len(self.running_tasks),
            'completed_tasks_count': len(self.completed_tasks),
            'current_strategy': self.update_strategies[self.user_activity_state],
            'statistics': self.stats
        }
    
    def get_task_history(self, limit: int = 20) -> List[str]:
        """获取任务历史"""
        return self.completed_tasks[-limit:] if self.completed_tasks else []
    
    def configure_strategies(self, strategies: Dict[str, Dict[str, Any]]):
        """配置更新策略"""
        for state_name, strategy in strategies.items():
            try:
                state = UserActivityState(state_name)
                self.update_strategies[state].update(strategy)
                self.logger.info(f"更新策略配置: {state_name}")
            except ValueError:
                self.logger.error(f"无效的用户状态: {state_name}")
    
    def configure_timeouts(self, activity_timeout: int = None, inactive_timeout: int = None):
        """配置超时时间"""
        if activity_timeout is not None:
            self.activity_timeout = activity_timeout
        if inactive_timeout is not None:
            self.inactive_timeout = inactive_timeout
        
        self.logger.info(f"超时配置更新: 活动={self.activity_timeout}s, 非活跃={self.inactive_timeout}s")

# 创建任务的便捷函数
def create_cache_refresh_task(priority: int = 5) -> UpdateTask:
    """创建缓存刷新任务"""
    return UpdateTask(
        task_id=f"cache_refresh_{int(time.time())}",
        task_type="cache_refresh",
        priority=priority,
        estimated_time=3.0
    )

def create_thumbnail_task(image_ids: List[int], priority: int = 6) -> UpdateTask:
    """创建缩略图生成任务"""
    return UpdateTask(
        task_id=f"thumbnail_{int(time.time())}",
        task_type="thumbnail_generation",
        priority=priority,
        estimated_time=len(image_ids) * 0.5,
        data={'image_ids': image_ids}
    )

def create_data_sync_task(crawler_name: str, priority: int = 4) -> UpdateTask:
    """创建数据同步任务"""
    return UpdateTask(
        task_id=f"data_sync_{crawler_name}_{int(time.time())}",
        task_type="data_sync",
        priority=priority,
        estimated_time=15.0,
        data={'crawler_name': crawler_name}
    )

def create_quality_check_task(priority: int = 7) -> UpdateTask:
    """创建质量检查任务"""
    return UpdateTask(
        task_id=f"quality_check_{int(time.time())}",
        task_type="quality_check",
        priority=priority,
        estimated_time=10.0
    )

def create_full_crawl_task(crawler_name: str, priority: int = 8) -> UpdateTask:
    """创建完整爬取任务"""
    return UpdateTask(
        task_id=f"full_crawl_{crawler_name}_{int(time.time())}",
        task_type="full_crawl",
        priority=priority,
        estimated_time=60.0,
        data={'crawler_name': crawler_name}
    )

def create_database_optimization_task(priority: int = 9) -> UpdateTask:
    """创建数据库优化任务"""
    return UpdateTask(
        task_id=f"db_optimize_{int(time.time())}",
        task_type="database_optimization",
        priority=priority,
        estimated_time=30.0
    )

# 全局后台更新器实例
global_background_updater = BackgroundUpdater()