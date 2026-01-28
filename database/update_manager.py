#!/usr/bin/env python3
"""
数据更新管理器 - 统一管理增量和大量更新
"""
import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from .optimized_image_repository import OptimizedImageRepository
from .batch_updater import UpdateResult

class UpdateStrategy(Enum):
    """更新策略"""
    AUTO = "auto"           # 自动选择
    INCREMENTAL = "incremental"  # 增量更新
    BULK = "bulk"          # 大量更新
    SMART = "smart"        # 智能更新

@dataclass
class UpdateConfig:
    """更新配置"""
    strategy: UpdateStrategy = UpdateStrategy.AUTO
    batch_size_threshold: int = 100
    enable_deduplication: bool = True
    enable_field_validation: bool = True
    enable_smart_skip: bool = True
    max_concurrent_updates: int = 3
    update_timeout: int = 300
    backup_before_update: bool = False

class DataUpdateManager:
    """数据更新管理器"""
    
    def __init__(self, db_path: str = 'data/image_repository.db'):
        self.repository = OptimizedImageRepository(db_path)
        self.logger = logging.getLogger("update.manager")
        
        # 默认配置
        self.config = UpdateConfig()
        
        # 更新历史
        self.update_history: List[Dict[str, Any]] = []
        
        # 性能监控
        self.performance_metrics = {
            'total_updates': 0,
            'successful_updates': 0,
            'failed_updates': 0,
            'avg_update_time': 0.0,
            'total_records_processed': 0
        }
    
    def update_wallpapers(self, wallpapers_data: List[Any], 
                         crawler_run_id: int = None,
                         strategy: UpdateStrategy = None) -> UpdateResult:
        """统一的壁纸更新接口"""
        start_time = time.time()
        
        # 确定更新策略
        if strategy is None:
            strategy = self._determine_update_strategy(wallpapers_data)
        
        self.logger.info(f"开始更新壁纸: {len(wallpapers_data)} 条记录，策略: {strategy.value}")
        
        try:
            # 执行更新
            if strategy == UpdateStrategy.INCREMENTAL:
                result = self._incremental_update(wallpapers_data, crawler_run_id)
            elif strategy == UpdateStrategy.BULK:
                result = self._bulk_update(wallpapers_data, crawler_run_id)
            elif strategy == UpdateStrategy.SMART:
                result = self._smart_update(wallpapers_data, crawler_run_id)
            else:  # AUTO
                result = self._auto_update(wallpapers_data, crawler_run_id)
            
            # 记录更新历史
            self._record_update_history(strategy, result, time.time() - start_time)
            
            # 更新性能指标
            self._update_performance_metrics(result, time.time() - start_time)
            
            return result
        
        except Exception as e:
            self.logger.error(f"更新失败: {e}")
            self.performance_metrics['failed_updates'] += 1
            
            return UpdateResult(
                total_processed=len(wallpapers_data),
                failed_records=len(wallpapers_data),
                errors=[str(e)],
                execution_time=time.time() - start_time
            )
    
    def _determine_update_strategy(self, wallpapers_data: List[Any]) -> UpdateStrategy:
        """确定最佳更新策略"""
        data_count = len(wallpapers_data)
        
        # 根据数据量选择策略
        if data_count <= 10:
            return UpdateStrategy.INCREMENTAL
        elif data_count <= self.config.batch_size_threshold:
            return UpdateStrategy.SMART
        else:
            return UpdateStrategy.BULK
    
    def _incremental_update(self, wallpapers_data: List[Any], 
                           crawler_run_id: int = None) -> UpdateResult:
        """增量更新"""
        self.logger.info("执行增量更新")
        return self.repository.batch_updater.incremental_update(
            self._convert_to_dict_list(wallpapers_data), crawler_run_id
        )
    
    def _bulk_update(self, wallpapers_data: List[Any], 
                    crawler_run_id: int = None) -> UpdateResult:
        """大量更新"""
        self.logger.info("执行大量更新")
        return self.repository.batch_updater.bulk_update(
            self._convert_to_dict_list(wallpapers_data), crawler_run_id, use_parallel=True
        )
    
    def _smart_update(self, wallpapers_data: List[Any], 
                     crawler_run_id: int = None) -> UpdateResult:
        """智能更新"""
        self.logger.info("执行智能更新")
        return self.repository.batch_updater.smart_update_from_crawler_data(
            wallpapers_data, crawler_run_id
        )
    
    def _auto_update(self, wallpapers_data: List[Any], 
                    crawler_run_id: int = None) -> UpdateResult:
        """自动选择更新方式"""
        data_count = len(wallpapers_data)
        
        if data_count <= 50:
            return self._incremental_update(wallpapers_data, crawler_run_id)
        else:
            return self._bulk_update(wallpapers_data, crawler_run_id)
    
    def _convert_to_dict_list(self, wallpapers_data: List[Any]) -> List[Dict[str, Any]]:
        """转换数据为字典列表"""
        dict_list = []
        
        for item in wallpapers_data:
            if isinstance(item, dict):
                dict_list.append(item)
            elif hasattr(item, 'to_dict'):
                dict_list.append(item.to_dict())
            elif hasattr(item, '__dict__'):
                dict_list.append(item.__dict__)
            else:
                try:
                    from dataclasses import asdict
                    dict_list.append(asdict(item))
                except:
                    self.logger.error(f"无法转换数据类型: {type(item)}")
                    continue
        
        return dict_list
    
    def _record_update_history(self, strategy: UpdateStrategy, 
                              result: UpdateResult, execution_time: float):
        """记录更新历史"""
        history_record = {
            'timestamp': datetime.now().isoformat(),
            'strategy': strategy.value,
            'total_processed': result.total_processed,
            'new_records': result.new_records,
            'updated_records': result.updated_records,
            'skipped_records': result.skipped_records,
            'failed_records': result.failed_records,
            'execution_time': execution_time,
            'success_rate': (result.total_processed - result.failed_records) / max(result.total_processed, 1)
        }
        
        self.update_history.append(history_record)
        
        # 保持历史记录数量限制
        if len(self.update_history) > 100:
            self.update_history = self.update_history[-100:]
    
    def _update_performance_metrics(self, result: UpdateResult, execution_time: float):
        """更新性能指标"""
        self.performance_metrics['total_updates'] += 1
        
        if result.failed_records == 0:
            self.performance_metrics['successful_updates'] += 1
        else:
            self.performance_metrics['failed_updates'] += 1
        
        # 更新平均执行时间
        total_time = (self.performance_metrics['avg_update_time'] * 
                     (self.performance_metrics['total_updates'] - 1) + execution_time)
        self.performance_metrics['avg_update_time'] = total_time / self.performance_metrics['total_updates']
        
        self.performance_metrics['total_records_processed'] += result.total_processed
    
    def get_update_statistics(self) -> Dict[str, Any]:
        """获取更新统计信息"""
        recent_updates = [h for h in self.update_history 
                         if datetime.fromisoformat(h['timestamp']) > datetime.now() - timedelta(hours=24)]
        
        return {
            'performance_metrics': self.performance_metrics,
            'recent_updates_24h': len(recent_updates),
            'recent_success_rate': sum(h['success_rate'] for h in recent_updates) / max(len(recent_updates), 1),
            'update_history_count': len(self.update_history),
            'database_stats': self.repository.batch_updater.get_update_statistics()
        }
    
    def optimize_database(self) -> Dict[str, Any]:
        """优化数据库"""
        self.logger.info("开始数据库优化")
        return self.repository.optimize_and_maintain()
    
    def configure_updates(self, config: Dict[str, Any]):
        """配置更新参数"""
        if 'strategy' in config:
            self.config.strategy = UpdateStrategy(config['strategy'])
        
        if 'batch_size_threshold' in config:
            self.config.batch_size_threshold = config['batch_size_threshold']
        
        if 'enable_deduplication' in config:
            self.config.enable_deduplication = config['enable_deduplication']
        
        if 'enable_field_validation' in config:
            self.config.enable_field_validation = config['enable_field_validation']
        
        if 'enable_smart_skip' in config:
            self.config.enable_smart_skip = config['enable_smart_skip']
        
        self.logger.info(f"更新配置已修改: {config}")
    
    def get_performance_report(self) -> Dict[str, Any]:
        """获取性能报告"""
        return {
            'update_manager_metrics': self.performance_metrics,
            'repository_metrics': self.repository.get_performance_metrics(),
            'recent_update_history': self.update_history[-10:],  # 最近10次更新
            'configuration': {
                'strategy': self.config.strategy.value,
                'batch_size_threshold': self.config.batch_size_threshold,
                'enable_deduplication': self.config.enable_deduplication,
                'enable_field_validation': self.config.enable_field_validation,
                'enable_smart_skip': self.config.enable_smart_skip
            }
        }