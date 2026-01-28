#!/usr/bin/env python3
"""
智能任务调度器 - 根据系统状态和用户行为智能调度后台任务
"""
import threading
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

from .background_updater import (
    BackgroundUpdater, UpdateTask, UserActivityState,
    create_cache_refresh_task, create_thumbnail_task, create_data_sync_task,
    create_quality_check_task, create_full_crawl_task, create_database_optimization_task
)

class TaskPriority(Enum):
    """任务优先级"""
    CRITICAL = 1    # 关键任务
    HIGH = 3        # 高优先级
    NORMAL = 5      # 普通优先级
    LOW = 7         # 低优先级
    BACKGROUND = 9  # 后台任务

@dataclass
class ScheduleRule:
    """调度规则"""
    task_type: str
    trigger_condition: str      # 触发条件
    min_interval: int          # 最小间隔（秒）
    max_interval: int          # 最大间隔（秒）
    priority: TaskPriority     # 任务优先级
    user_states: List[UserActivityState]  # 允许执行的用户状态
    enabled: bool = True

class IntelligentTaskScheduler:
    """智能任务调度器"""
    
    def __init__(self, background_updater: BackgroundUpdater):
        self.background_updater = background_updater
        self.logger = logging.getLogger("task.scheduler")
        
        # 调度规则
        self.schedule_rules = {
            'cache_refresh': ScheduleRule(
                task_type='cache_refresh',
                trigger_condition='time_based',
                min_interval=300,   # 5分钟
                max_interval=1800,  # 30分钟
                priority=TaskPriority.NORMAL,
                user_states=[UserActivityState.IDLE, UserActivityState.INACTIVE, UserActivityState.AWAY]
            ),
            'thumbnail_generation': ScheduleRule(
                task_type='thumbnail_generation',
                trigger_condition='on_demand',
                min_interval=60,    # 1分钟
                max_interval=600,   # 10分钟
                priority=TaskPriority.HIGH,
                user_states=[UserActivityState.IDLE, UserActivityState.INACTIVE, UserActivityState.AWAY]
            ),
            'data_sync': ScheduleRule(
                task_type='data_sync',
                trigger_condition='adaptive',
                min_interval=600,   # 10分钟
                max_interval=3600,  # 1小时
                priority=TaskPriority.NORMAL,
                user_states=[UserActivityState.INACTIVE, UserActivityState.AWAY]
            ),
            'quality_check': ScheduleRule(
                task_type='quality_check',
                trigger_condition='periodic',
                min_interval=1800,  # 30分钟
                max_interval=7200,  # 2小时
                priority=TaskPriority.LOW,
                user_states=[UserActivityState.AWAY]
            ),
            'full_crawl': ScheduleRule(
                task_type='full_crawl',
                trigger_condition='scheduled',
                min_interval=3600,  # 1小时
                max_interval=14400, # 4小时
                priority=TaskPriority.BACKGROUND,
                user_states=[UserActivityState.AWAY]
            ),
            'database_optimization': ScheduleRule(
                task_type='database_optimization',
                trigger_condition='maintenance',
                min_interval=7200,  # 2小时
                max_interval=86400, # 24小时
                priority=TaskPriority.BACKGROUND,
                user_states=[UserActivityState.AWAY]
            )
        }
        
        # 任务执行历史
        self.task_history: Dict[str, datetime] = {}
        
        # 调度器状态
        self.is_running = False
        self.scheduler_thread = None
        self.schedule_interval = 30  # 调度检查间隔30秒
        
        # 系统状态监控
        self.system_load_threshold = 0.8
        self.memory_usage_threshold = 0.85
        
        # 统计信息
        self.scheduler_stats = {
            'tasks_scheduled': 0,
            'tasks_skipped': 0,
            'adaptive_adjustments': 0,
            'rule_violations': 0
        }
    
    def start(self):
        """启动任务调度器"""
        if self.is_running:
            return
        
        self.is_running = True
        self.scheduler_thread = threading.Thread(
            target=self._scheduling_loop,
            daemon=True,
            name="task_scheduler"
        )
        self.scheduler_thread.start()
        self.logger.info("智能任务调度器已启动")
    
    def stop(self):
        """停止任务调度器"""
        self.is_running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=10)
        self.logger.info("智能任务调度器已停止")
    
    def _scheduling_loop(self):
        """调度循环"""
        while self.is_running:
            try:
                # 检查并调度任务
                self._check_and_schedule_tasks()
                
                time.sleep(self.schedule_interval)
            
            except Exception as e:
                self.logger.error(f"任务调度循环错误: {e}")
                time.sleep(self.schedule_interval)
    
    def _check_and_schedule_tasks(self):
        """检查并调度任务"""
        current_time = datetime.now()
        user_state = self.background_updater.user_activity_state
        
        for task_type, rule in self.schedule_rules.items():
            if not rule.enabled:
                continue
            
            # 检查用户状态是否允许
            if user_state not in rule.user_states:
                continue
            
            # 检查是否需要调度
            if self._should_schedule_task(task_type, rule, current_time):
                task = self._create_task_by_type(task_type, rule.priority)
                if task:
                    success = self.background_updater.add_update_task(task)
                    if success:
                        self.task_history[task_type] = current_time
                        self.scheduler_stats['tasks_scheduled'] += 1
                        self.logger.info(f"调度任务: {task_type}")
                    else:
                        self.scheduler_stats['tasks_skipped'] += 1
    
    def _should_schedule_task(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """判断是否应该调度任务"""
        # 检查最小间隔
        if task_type in self.task_history:
            last_run = self.task_history[task_type]
            time_since_last = (current_time - last_run).total_seconds()
            
            if time_since_last < rule.min_interval:
                return False
        
        # 根据触发条件判断
        if rule.trigger_condition == 'time_based':
            return self._check_time_based_trigger(task_type, rule, current_time)
        elif rule.trigger_condition == 'adaptive':
            return self._check_adaptive_trigger(task_type, rule, current_time)
        elif rule.trigger_condition == 'periodic':
            return self._check_periodic_trigger(task_type, rule, current_time)
        elif rule.trigger_condition == 'scheduled':
            return self._check_scheduled_trigger(task_type, rule, current_time)
        elif rule.trigger_condition == 'maintenance':
            return self._check_maintenance_trigger(task_type, rule, current_time)
        elif rule.trigger_condition == 'on_demand':
            return self._check_on_demand_trigger(task_type, rule, current_time)
        
        return False
    
    def _check_time_based_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查基于时间的触发条件"""
        if task_type not in self.task_history:
            return True  # 首次运行
        
        last_run = self.task_history[task_type]
        time_since_last = (current_time - last_run).total_seconds()
        
        # 根据用户活动状态调整间隔
        user_state = self.background_updater.user_activity_state
        if user_state == UserActivityState.IDLE:
            target_interval = rule.min_interval * 2
        elif user_state == UserActivityState.INACTIVE:
            target_interval = rule.min_interval * 1.5
        else:  # AWAY
            target_interval = rule.min_interval
        
        return time_since_last >= target_interval
    
    def _check_adaptive_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查自适应触发条件"""
        # 根据系统负载和用户行为自适应调整
        base_interval = rule.min_interval
        
        # 根据系统负载调整
        try:
            import psutil
            cpu_usage = psutil.cpu_percent()
            memory_usage = psutil.virtual_memory().percent
            
            if cpu_usage > 80 or memory_usage > 80:
                base_interval *= 2  # 系统负载高时延长间隔
            
        except:
            pass
        
        # 根据用户活动调整
        user_state = self.background_updater.user_activity_state
        if user_state == UserActivityState.INACTIVE:
            base_interval *= 0.8  # 用户不活跃时缩短间隔
        elif user_state == UserActivityState.AWAY:
            base_interval *= 0.6  # 用户离开时进一步缩短间隔
        
        if task_type not in self.task_history:
            return True
        
        last_run = self.task_history[task_type]
        time_since_last = (current_time - last_run).total_seconds()
        
        self.scheduler_stats['adaptive_adjustments'] += 1
        return time_since_last >= base_interval
    
    def _check_periodic_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查周期性触发条件"""
        if task_type not in self.task_history:
            return True
        
        last_run = self.task_history[task_type]
        time_since_last = (current_time - last_run).total_seconds()
        
        return time_since_last >= rule.max_interval
    
    def _check_scheduled_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查计划触发条件"""
        # 在特定时间点触发（如凌晨2点）
        if current_time.hour == 2 and current_time.minute < 30:
            if task_type not in self.task_history:
                return True
            
            last_run = self.task_history[task_type]
            # 确保每天只运行一次
            return (current_time - last_run).days >= 1
        
        return False
    
    def _check_maintenance_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查维护触发条件"""
        # 在系统空闲时进行维护
        user_state = self.background_updater.user_activity_state
        if user_state != UserActivityState.AWAY:
            return False
        
        if task_type not in self.task_history:
            return True
        
        last_run = self.task_history[task_type]
        time_since_last = (current_time - last_run).total_seconds()
        
        # 至少间隔2小时
        return time_since_last >= 7200
    
    def _check_on_demand_trigger(self, task_type: str, rule: ScheduleRule, current_time: datetime) -> bool:
        """检查按需触发条件"""
        # 按需任务通常由外部事件触发，这里返回False
        return False
    
    def _create_task_by_type(self, task_type: str, priority: TaskPriority) -> Optional[UpdateTask]:
        """根据类型创建任务"""
        priority_value = priority.value
        
        if task_type == 'cache_refresh':
            return create_cache_refresh_task(priority_value)
        elif task_type == 'thumbnail_generation':
            # 这里可以根据需要生成缩略图的图片数量创建任务
            return create_thumbnail_task([], priority_value)
        elif task_type == 'data_sync':
            return create_data_sync_task("scheduled", priority_value)
        elif task_type == 'quality_check':
            return create_quality_check_task(priority_value)
        elif task_type == 'full_crawl':
            return create_full_crawl_task("scheduled", priority_value)
        elif task_type == 'database_optimization':
            return create_database_optimization_task(priority_value)
        
        return None
    
    def schedule_immediate_task(self, task_type: str, priority: TaskPriority = TaskPriority.HIGH) -> bool:
        """立即调度任务"""
        task = self._create_task_by_type(task_type, priority)
        if task:
            success = self.background_updater.add_update_task(task)
            if success:
                self.task_history[task_type] = datetime.now()
                self.scheduler_stats['tasks_scheduled'] += 1
                self.logger.info(f"立即调度任务: {task_type}")
            return success
        return False
    
    def update_rule(self, task_type: str, **kwargs):
        """更新调度规则"""
        if task_type in self.schedule_rules:
            rule = self.schedule_rules[task_type]
            for key, value in kwargs.items():
                if hasattr(rule, key):
                    setattr(rule, key, value)
            self.logger.info(f"更新调度规则: {task_type}")
    
    def get_scheduler_status(self) -> Dict[str, Any]:
        """获取调度器状态"""
        return {
            'is_running': self.is_running,
            'schedule_rules': {
                task_type: {
                    'trigger_condition': rule.trigger_condition,
                    'min_interval': rule.min_interval,
                    'max_interval': rule.max_interval,
                    'priority': rule.priority.name,
                    'enabled': rule.enabled,
                    'last_run': self.task_history.get(task_type, '从未运行').isoformat() if isinstance(self.task_history.get(task_type), datetime) else '从未运行'
                }
                for task_type, rule in self.schedule_rules.items()
            },
            'statistics': self.scheduler_stats,
            'next_check_in': self.schedule_interval
        }

# 创建全局调度器实例
def create_global_scheduler(background_updater: BackgroundUpdater) -> IntelligentTaskScheduler:
    """创建全局调度器实例"""
    return IntelligentTaskScheduler(background_updater)