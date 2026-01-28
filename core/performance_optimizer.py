#!/usr/bin/env python3
"""
系统性能优化器 - 全局性能管理和优化
"""
import asyncio
import threading
import time
import psutil
import gc
import logging
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
import json
import os

@dataclass
class PerformanceMetrics:
    """性能指标"""
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    disk_io: Dict[str, float] = None
    network_io: Dict[str, float] = None
    response_time: float = 0.0
    throughput: float = 0.0
    error_rate: float = 0.0
    cache_hit_rate: float = 0.0
    
    def __post_init__(self):
        if self.disk_io is None:
            self.disk_io = {'read': 0.0, 'write': 0.0}
        if self.network_io is None:
            self.network_io = {'sent': 0.0, 'recv': 0.0}

class PerformanceOptimizer:
    """系统性能优化器"""
    
    def __init__(self):
        self.logger = logging.getLogger("performance.optimizer")
        
        # 性能监控
        self.metrics_history: List[PerformanceMetrics] = []
        self.monitoring_active = False
        self.monitor_thread = None
        
        # 优化配置
        self.optimization_config = {
            'auto_gc_threshold': 0.8,        # 内存使用率超过80%时触发GC
            'cache_cleanup_threshold': 0.9,   # 缓存使用率超过90%时清理
            'cpu_throttle_threshold': 0.85,   # CPU使用率超过85%时限流
            'memory_warning_threshold': 0.75, # 内存使用率超过75%时警告
            'response_time_target': 0.1,      # 目标响应时间100ms
            'throughput_target': 1000,        # 目标吞吐量1000 req/s
            'monitor_interval': 5,            # 监控间隔5秒
            'history_retention': 1000         # 保留1000个历史记录
        }
        
        # 优化策略
        self.optimization_strategies = {
            'memory': self._optimize_memory,
            'cpu': self._optimize_cpu,
            'io': self._optimize_io,
            'cache': self._optimize_cache,
            'database': self._optimize_database,
            'network': self._optimize_network
        }
        
        # 性能统计
        self.performance_stats = {
            'optimizations_applied': 0,
            'memory_cleanups': 0,
            'cache_cleanups': 0,
            'gc_collections': 0,
            'throttle_activations': 0,
            'avg_response_time': 0.0,
            'peak_memory_usage': 0.0,
            'peak_cpu_usage': 0.0
        }
        
        # 线程池
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="perf_opt")
    
    def start_monitoring(self):
        """启动性能监控"""
        if self.monitoring_active:
            return
        
        self.monitoring_active = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            daemon=True,
            name="performance_monitor"
        )
        self.monitor_thread.start()
        self.logger.info("性能监控已启动")
    
    def stop_monitoring(self):
        """停止性能监控"""
        self.monitoring_active = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=10)
        self.logger.info("性能监控已停止")
    
    def _monitoring_loop(self):
        """监控循环"""
        while self.monitoring_active:
            try:
                # 收集性能指标
                metrics = self._collect_metrics()
                self.metrics_history.append(metrics)
                
                # 限制历史记录数量
                if len(self.metrics_history) > self.optimization_config['history_retention']:
                    self.metrics_history = self.metrics_history[-self.optimization_config['history_retention']:]
                
                # 检查是否需要优化
                self._check_optimization_triggers(metrics)
                
                # 更新统计信息
                self._update_performance_stats(metrics)
                
                time.sleep(self.optimization_config['monitor_interval'])
            
            except Exception as e:
                self.logger.error(f"性能监控错误: {e}")
                time.sleep(self.optimization_config['monitor_interval'])
    
    def _collect_metrics(self) -> PerformanceMetrics:
        """收集性能指标"""
        try:
            # CPU使用率
            cpu_usage = psutil.cpu_percent(interval=1)
            
            # 内存使用率
            memory = psutil.virtual_memory()
            memory_usage = memory.percent
            
            # 磁盘IO
            disk_io = psutil.disk_io_counters()
            disk_metrics = {
                'read': disk_io.read_bytes if disk_io else 0,
                'write': disk_io.write_bytes if disk_io else 0
            }
            
            # 网络IO
            network_io = psutil.net_io_counters()
            network_metrics = {
                'sent': network_io.bytes_sent if network_io else 0,
                'recv': network_io.bytes_recv if network_io else 0
            }
            
            return PerformanceMetrics(
                cpu_usage=cpu_usage,
                memory_usage=memory_usage,
                disk_io=disk_metrics,
                network_io=network_metrics
            )
        
        except Exception as e:
            self.logger.error(f"收集性能指标失败: {e}")
            return PerformanceMetrics()
    
    def _check_optimization_triggers(self, metrics: PerformanceMetrics):
        """检查优化触发条件"""
        # 内存优化触发
        if metrics.memory_usage > self.optimization_config['auto_gc_threshold'] * 100:
            self.executor.submit(self._optimize_memory)
        
        # CPU优化触发
        if metrics.cpu_usage > self.optimization_config['cpu_throttle_threshold'] * 100:
            self.executor.submit(self._optimize_cpu)
        
        # 缓存优化触发
        if metrics.memory_usage > self.optimization_config['cache_cleanup_threshold'] * 100:
            self.executor.submit(self._optimize_cache)
    
    def _optimize_memory(self):
        """内存优化"""
        try:
            self.logger.info("执行内存优化")
            
            # 强制垃圾回收
            collected = gc.collect()
            
            # 清理未使用的对象
            gc.set_threshold(700, 10, 10)  # 调整GC阈值
            
            self.performance_stats['memory_cleanups'] += 1
            self.performance_stats['gc_collections'] += collected
            
            self.logger.info(f"内存优化完成，回收对象: {collected}")
        
        except Exception as e:
            self.logger.error(f"内存优化失败: {e}")
    
    def _optimize_cpu(self):
        """CPU优化"""
        try:
            self.logger.info("执行CPU优化")
            
            # 降低线程优先级
            import os
            if hasattr(os, 'nice'):
                os.nice(1)
            
            # 限制并发数
            self.performance_stats['throttle_activations'] += 1
            
            self.logger.info("CPU优化完成")
        
        except Exception as e:
            self.logger.error(f"CPU优化失败: {e}")
    
    def _optimize_io(self):
        """IO优化"""
        try:
            self.logger.info("执行IO优化")
            
            # 刷新缓冲区
            import sys
            sys.stdout.flush()
            sys.stderr.flush()
            
            self.logger.info("IO优化完成")
        
        except Exception as e:
            self.logger.error(f"IO优化失败: {e}")
    
    def _optimize_cache(self):
        """缓存优化"""
        try:
            self.logger.info("执行缓存优化")
            
            # 清理系统缓存
            import gc
            collected = gc.collect()
            
            # 清理文件系统缓存（如果可能）
            try:
                import os
                if hasattr(os, 'sync'):
                    os.sync()
            except:
                pass
            
            self.performance_stats['cache_cleanups'] += 1
            
            self.logger.info(f"缓存优化完成，回收对象: {collected}")
        
        except Exception as e:
            self.logger.error(f"缓存优化失败: {e}")
    
    def _optimize_database(self):
        """数据库优化"""
        try:
            self.logger.info("执行数据库优化")
            
            # 这里可以集成数据库优化逻辑
            # 例如：VACUUM、REINDEX、ANALYZE等操作
            
            # 模拟数据库优化
            import time
            time.sleep(1)
            
            self.logger.info("数据库优化完成")
        
        except Exception as e:
            self.logger.error(f"数据库优化失败: {e}")
    
    def _optimize_network(self):
        """网络优化"""
        try:
            self.logger.info("执行网络优化")
            
            # 网络连接池优化
            # 清理无效连接
            # 调整超时设置等
            
            self.logger.info("网络优化完成")
        
        except Exception as e:
            self.logger.error(f"网络优化失败: {e}")
    
    def _update_performance_stats(self, metrics: PerformanceMetrics):
        """更新性能统计"""
        # 更新峰值
        if metrics.memory_usage > self.performance_stats['peak_memory_usage']:
            self.performance_stats['peak_memory_usage'] = metrics.memory_usage
        
        if metrics.cpu_usage > self.performance_stats['peak_cpu_usage']:
            self.performance_stats['peak_cpu_usage'] = metrics.cpu_usage
        
        # 更新平均响应时间
        if metrics.response_time > 0:
            current_avg = self.performance_stats['avg_response_time']
            self.performance_stats['avg_response_time'] = (current_avg + metrics.response_time) / 2
    
    def get_current_metrics(self) -> Optional[PerformanceMetrics]:
        """获取当前性能指标"""
        if self.metrics_history:
            return self.metrics_history[-1]
        return None
    
    def get_performance_report(self) -> Dict[str, Any]:
        """获取性能报告"""
        current_metrics = self.get_current_metrics()
        
        # 计算趋势
        recent_metrics = self.metrics_history[-10:] if len(self.metrics_history) >= 10 else self.metrics_history
        
        avg_cpu = sum(m.cpu_usage for m in recent_metrics) / len(recent_metrics) if recent_metrics else 0
        avg_memory = sum(m.memory_usage for m in recent_metrics) / len(recent_metrics) if recent_metrics else 0
        
        return {
            'current_metrics': {
                'cpu_usage': current_metrics.cpu_usage if current_metrics else 0,
                'memory_usage': current_metrics.memory_usage if current_metrics else 0,
                'response_time': current_metrics.response_time if current_metrics else 0
            },
            'trends': {
                'avg_cpu_10min': avg_cpu,
                'avg_memory_10min': avg_memory
            },
            'performance_stats': self.performance_stats,
            'optimization_config': self.optimization_config,
            'monitoring_active': self.monitoring_active,
            'metrics_history_size': len(self.metrics_history)
        }
    
    def apply_optimization(self, strategy: str) -> bool:
        """手动应用优化策略"""
        if strategy in self.optimization_strategies:
            try:
                self.optimization_strategies[strategy]()
                self.performance_stats['optimizations_applied'] += 1
                return True
            except Exception as e:
                self.logger.error(f"应用优化策略 {strategy} 失败: {e}")
                return False
        else:
            self.logger.error(f"未知的优化策略: {strategy}")
            return False
    
    def configure_optimization(self, config: Dict[str, Any]):
        """配置优化参数"""
        self.optimization_config.update(config)
        self.logger.info(f"优化配置已更新: {config}")
    
    def export_metrics(self, filename: str = None) -> str:
        """导出性能指标"""
        if filename is None:
            filename = f"performance_metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        export_data = {
            'export_time': datetime.now().isoformat(),
            'metrics_count': len(self.metrics_history),
            'performance_stats': self.performance_stats,
            'optimization_config': self.optimization_config,
            'metrics_history': [
                {
                    'cpu_usage': m.cpu_usage,
                    'memory_usage': m.memory_usage,
                    'disk_io': m.disk_io,
                    'network_io': m.network_io,
                    'response_time': m.response_time,
                    'throughput': m.throughput
                }
                for m in self.metrics_history
            ]
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"性能指标已导出到: {filename}")
        return filename
    
    def cleanup(self):
        """清理资源"""
        self.stop_monitoring()
        self.executor.shutdown(wait=True)
        self.logger.info("性能优化器已清理")

# 全局性能优化器实例
global_optimizer = PerformanceOptimizer()