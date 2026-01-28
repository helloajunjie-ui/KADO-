"""
API速率限制管理器
"""
import time
import json
import os
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import threading

class RateLimiter:
    """API速率限制管理器"""
    
    def __init__(self, config_file: str = 'data/rate_limits.json'):
        self.config_file = config_file
        self.locks = {}  # 每个API的锁
        self.call_history = {}  # 调用历史
        
        # 预定义的API限制配置
        self.api_limits = {
            'unsplash': {
                'requests_per_hour': 50,
                'requests_per_day': 5000,
                'min_interval': 1.2,  # 最小间隔秒数
                'burst_limit': 5  # 突发请求限制
            },
            'pexels': {
                'requests_per_hour': 200,
                'requests_per_day': 20000,
                'min_interval': 0.3,
                'burst_limit': 10
            },
            'pixabay': {
                'requests_per_hour': 5000,
                'requests_per_minute': 100,
                'min_interval': 0.6,
                'burst_limit': 20
            },
            'wallhaven': {
                'requests_per_hour': 300,  # 估算值，无官方限制
                'min_interval': 2.0,  # 友好间隔
                'burst_limit': 3
            }
        }
        
        self._load_history()
    
    def can_make_request(self, api_name: str) -> tuple[bool, float]:
        """
        检查是否可以发起请求
        
        Args:
            api_name: API名称
        
        Returns:
            (是否可以请求, 需要等待的秒数)
        """
        if api_name not in self.api_limits:
            return True, 0.0
        
        limits = self.api_limits[api_name]
        history = self.call_history.get(api_name, [])
        now = time.time()
        
        # 清理过期的历史记录
        history = [t for t in history if now - t < 3600]  # 保留1小时内的记录
        self.call_history[api_name] = history
        
        # 检查小时限制
        if 'requests_per_hour' in limits:
            hour_requests = len(history)
            if hour_requests >= limits['requests_per_hour']:
                # 计算需要等待的时间
                oldest_request = min(history)
                wait_time = 3600 - (now - oldest_request)
                return False, max(0, wait_time)
        
        # 检查分钟限制
        if 'requests_per_minute' in limits:
            minute_requests = len([t for t in history if now - t < 60])
            if minute_requests >= limits['requests_per_minute']:
                oldest_in_minute = min([t for t in history if now - t < 60])
                wait_time = 60 - (now - oldest_in_minute)
                return False, max(0, wait_time)
        
        # 检查最小间隔
        if history and 'min_interval' in limits:
            last_request = max(history)
            time_since_last = now - last_request
            if time_since_last < limits['min_interval']:
                wait_time = limits['min_interval'] - time_since_last
                return False, wait_time
        
        # 检查突发限制
        if 'burst_limit' in limits:
            recent_requests = [t for t in history if now - t < 10]  # 10秒内的请求
            if len(recent_requests) >= limits['burst_limit']:
                return False, 10.0  # 等待10秒
        
        return True, 0.0
    
    def record_request(self, api_name: str):
        """记录API请求"""
        if api_name not in self.call_history:
            self.call_history[api_name] = []
        
        self.call_history[api_name].append(time.time())
        self._save_history()
    
    def wait_if_needed(self, api_name: str) -> bool:
        """
        如果需要等待则等待
        
        Returns:
            是否进行了等待
        """
        can_request, wait_time = self.can_make_request(api_name)
        
        if not can_request and wait_time > 0:
            print(f"API {api_name} 达到速率限制，等待 {wait_time:.1f} 秒...")
            time.sleep(wait_time)
            return True
        
        return False
    
    def get_api_status(self, api_name: str) -> Dict[str, Any]:
        """获取API状态信息"""
        if api_name not in self.api_limits:
            return {'status': 'unknown'}
        
        limits = self.api_limits[api_name]
        history = self.call_history.get(api_name, [])
        now = time.time()
        
        # 统计各时间段的请求数
        hour_requests = len([t for t in history if now - t < 3600])
        minute_requests = len([t for t in history if now - t < 60])
        
        can_request, wait_time = self.can_make_request(api_name)
        
        return {
            'status': 'available' if can_request else 'limited',
            'wait_time': wait_time,
            'requests_this_hour': hour_requests,
            'requests_this_minute': minute_requests,
            'hour_limit': limits.get('requests_per_hour', 'unlimited'),
            'minute_limit': limits.get('requests_per_minute', 'unlimited'),
            'last_request': max(history) if history else None
        }
    
    def _load_history(self):
        """加载调用历史"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    data = json.load(f)
                    self.call_history = data.get('call_history', {})
        except Exception:
            self.call_history = {}
    
    def _save_history(self):
        """保存调用历史"""
        try:
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            data = {
                'call_history': self.call_history,
                'last_updated': time.time()
            }
            with open(self.config_file, 'w') as f:
                json.dump(data, f)
        except Exception as e:
            print(f"保存速率限制历史失败: {e}")

class SmartAPIManager:
    """智能API管理器"""
    
    def __init__(self):
        self.rate_limiter = RateLimiter()
        self.api_priority = {
            'wallpaper': ['wallhaven', 'unsplash', 'pexels', 'pixabay'],
            'photography': ['unsplash', 'pexels', 'pixabay'],
            'general': ['pixabay', 'pexels', 'unsplash']
        }
    
    def get_best_available_api(self, intent: str = 'general') -> Optional[str]:
        """
        获取当前最佳可用的API
        
        Args:
            intent: 使用意图
        
        Returns:
            最佳API名称，如果都不可用则返回None
        """
        apis = self.api_priority.get(intent, self.api_priority['general'])
        
        for api in apis:
            can_request, wait_time = self.rate_limiter.can_make_request(api)
            if can_request:
                return api
            elif wait_time < 60:  # 如果等待时间少于1分钟，也可以考虑
                return api
        
        return None
    
    def execute_with_fallback(self, apis: list, request_func, *args, **kwargs):
        """
        使用备用API执行请求
        
        Args:
            apis: API列表，按优先级排序
            request_func: 请求函数
            *args, **kwargs: 请求参数
        
        Returns:
            请求结果
        """
        for api in apis:
            try:
                # 检查速率限制
                self.rate_limiter.wait_if_needed(api)
                
                # 执行请求
                result = request_func(api, *args, **kwargs)
                
                # 记录请求
                self.rate_limiter.record_request(api)
                
                if result:  # 如果有结果，返回
                    return result
                    
            except Exception as e:
                print(f"API {api} 请求失败: {e}")
                continue
        
        return None
    
    def get_all_api_status(self) -> Dict[str, Dict[str, Any]]:
        """获取所有API的状态"""
        status = {}
        for api in ['unsplash', 'pexels', 'pixabay', 'wallhaven']:
            status[api] = self.rate_limiter.get_api_status(api)
        return status
    
    def suggest_collection_strategy(self, target_images: int, 
                                  intent: str = 'general') -> Dict[str, Any]:
        """
        建议采集策略
        
        Args:
            target_images: 目标图片数量
            intent: 采集意图
        
        Returns:
            策略建议
        """
        apis = self.api_priority.get(intent, self.api_priority['general'])
        strategy = {
            'total_target': target_images,
            'estimated_time': 0,
            'api_allocation': {},
            'warnings': []
        }
        
        remaining = target_images
        
        for api in apis:
            status = self.rate_limiter.get_api_status(api)
            
            if status['status'] == 'available':
                # 计算这个API可以贡献多少图片
                hour_limit = status.get('hour_limit', 1000)
                if isinstance(hour_limit, int):
                    available_requests = hour_limit - status['requests_this_hour']
                    allocation = min(remaining, available_requests, 50)  # 每次最多50张
                    
                    if allocation > 0:
                        strategy['api_allocation'][api] = allocation
                        remaining -= allocation
                        
                        # 估算时间
                        min_interval = self.rate_limiter.api_limits.get(api, {}).get('min_interval', 1)
                        strategy['estimated_time'] += allocation * min_interval
            
            if remaining <= 0:
                break
        
        if remaining > 0:
            strategy['warnings'].append(f"无法满足全部需求，还缺少 {remaining} 张图片")
            strategy['warnings'].append("建议降低目标数量或等待API限制重置")
        
        strategy['estimated_time'] = max(strategy['estimated_time'], target_images * 0.5)  # 最少估算
        
        return strategy