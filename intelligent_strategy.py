#!/usr/bin/env python3
"""
智能策略系统
应用于下拉动作、筛选、分类选择、TAG选择等多个场景
当图片不够时自动触发更新
"""
import time
import threading
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import json
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from smart_crawler import SmartCrawlerAPI
from database.image_repository import ImageRepository

class TriggerType(Enum):
    """触发类型"""
    SCROLL_DOWN = "scroll_down"         # 下拉动作
    FILTER_CHANGE = "filter_change"     # 筛选变更
    CATEGORY_SELECT = "category_select" # 分类选择
    TAG_SELECT = "tag_select"           # 标签选择
    SEARCH_QUERY = "search_query"       # 搜索查询
    AUTO_REFRESH = "auto_refresh"       # 自动刷新

@dataclass
class IntelligentRequest:
    """智能请求"""
    trigger_type: TriggerType
    filters: Dict[str, Any]
    current_count: int
    required_count: int
    user_id: Optional[str] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

class IntelligentStrategy:
    """智能策略系统"""
    
    def __init__(self):
        self.repository = ImageRepository()
        self.smart_crawler = SmartCrawlerAPI()
        self.logger = logging.getLogger("intelligent.strategy")
        
        # 策略配置
        self.strategy_config = {
            # 不同场景的阈值配置
            'thresholds': {
                TriggerType.SCROLL_DOWN: {
                    'min_remaining': 10,    # 剩余图片少于10张时触发
                    'fetch_count': 20,      # 每次获取20张
                    'max_per_hour': 5       # 每小时最多触发5次
                },
                TriggerType.FILTER_CHANGE: {
                    'min_remaining': 5,     # 筛选后剩余少于5张时触发
                    'fetch_count': 15,      # 每次获取15张
                    'max_per_hour': 10      # 每小时最多触发10次
                },
                TriggerType.CATEGORY_SELECT: {
                    'min_remaining': 8,     # 分类下少于8张时触发
                    'fetch_count': 25,      # 每次获取25张
                    'max_per_hour': 8       # 每小时最多触发8次
                },
                TriggerType.TAG_SELECT: {
                    'min_remaining': 6,     # 标签下少于6张时触发
                    'fetch_count': 18,      # 每次获取18张
                    'max_per_hour': 12      # 每小时最多触发12次
                },
                TriggerType.SEARCH_QUERY: {
                    'min_remaining': 3,     # 搜索结果少于3张时触发
                    'fetch_count': 20,      # 每次获取20张
                    'max_per_hour': 15      # 每小时最多触发15次
                },
                TriggerType.AUTO_REFRESH: {
                    'min_remaining': 50,    # 总图片少于50张时触发
                    'fetch_count': 30,      # 每次获取30张
                    'max_per_hour': 2       # 每小时最多触发2次
                }
            },
            
            # 全局配置
            'global': {
                'max_concurrent_requests': 3,      # 最大并发请求数
                'request_timeout': 300,            # 请求超时时间(秒)
                'cache_duration': 1800,            # 缓存持续时间(秒)
                'min_quality_score': 4.0,          # 最小质量分数
            }
        }
        
        # 请求历史和状态
        self.request_history: List[IntelligentRequest] = []
        self.active_requests: Dict[str, IntelligentRequest] = {}
        self.category_cache: Dict[str, List[Dict[str, Any]]] = {}
        self.tag_cache: Dict[str, List[Dict[str, Any]]] = {}
        
        # 统计信息
        self.stats = {
            'total_requests': 0,
            'successful_requests': 0,
            'triggered_crawls': 0,
            'images_fetched': 0
        }
    
    def handle_scroll_down(self, current_page: int, per_page: int, 
                          filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """处理下拉动作"""
        if filters is None:
            filters = {}
        
        # 计算当前已显示的图片数量
        current_count = current_page * per_page
        
        # 获取总可用图片数量
        total_available = self._count_available_images(filters)
        remaining = max(0, total_available - current_count)
        
        request = IntelligentRequest(
            trigger_type=TriggerType.SCROLL_DOWN,
            filters=filters,
            current_count=current_count,
            required_count=per_page
        )
        
        return self._process_intelligent_request(request, remaining)
    
    def handle_filter_change(self, new_filters: Dict[str, Any]) -> Dict[str, Any]:
        """处理筛选变更"""
        # 获取筛选后的图片数量
        available_count = self._count_available_images(new_filters)
        
        request = IntelligentRequest(
            trigger_type=TriggerType.FILTER_CHANGE,
            filters=new_filters,
            current_count=0,
            required_count=20  # 默认需要20张
        )
        
        return self._process_intelligent_request(request, available_count)
    
    def handle_category_select(self, category: str, 
                              additional_filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """处理分类选择"""
        filters = {'category': category}
        if additional_filters:
            filters.update(additional_filters)
        
        # 检查缓存
        cache_key = f"category_{category}"
        if cache_key in self.category_cache:
            cached_data = self.category_cache[cache_key]
            if self._is_cache_valid(cache_key):
                return {
                    'status': 'cache_hit',
                    'images': cached_data,
                    'count': len(cached_data),
                    'source': 'cache'
                }
        
        # 获取分类下的图片数量
        available_count = self._count_available_images(filters)
        
        request = IntelligentRequest(
            trigger_type=TriggerType.CATEGORY_SELECT,
            filters=filters,
            current_count=0,
            required_count=25
        )
        
        result = self._process_intelligent_request(request, available_count)
        
        # 更新缓存
        if result['status'] == 'success' and result.get('images'):
            self.category_cache[cache_key] = result['images']
        
        return result
    
    def handle_tag_select(self, tags: List[str], 
                         additional_filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """处理标签选择"""
        filters = {'keywords': tags}
        if additional_filters:
            filters.update(additional_filters)
        
        # 检查缓存
        cache_key = f"tags_{'_'.join(sorted(tags))}"
        if cache_key in self.tag_cache:
            cached_data = self.tag_cache[cache_key]
            if self._is_cache_valid(cache_key):
                return {
                    'status': 'cache_hit',
                    'images': cached_data,
                    'count': len(cached_data),
                    'source': 'cache'
                }
        
        # 获取标签下的图片数量
        available_count = self._count_available_images(filters)
        
        request = IntelligentRequest(
            trigger_type=TriggerType.TAG_SELECT,
            filters=filters,
            current_count=0,
            required_count=18
        )
        
        result = self._process_intelligent_request(request, available_count)
        
        # 更新缓存
        if result['status'] == 'success' and result.get('images'):
            self.tag_cache[cache_key] = result['images']
        
        return result
    
    def handle_search_query(self, query: str, 
                           additional_filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """处理搜索查询"""
        filters = {'keywords': [query]}
        if additional_filters:
            filters.update(additional_filters)
        
        # 获取搜索结果数量
        available_count = self._count_available_images(filters)
        
        request = IntelligentRequest(
            trigger_type=TriggerType.SEARCH_QUERY,
            filters=filters,
            current_count=0,
            required_count=20
        )
        
        return self._process_intelligent_request(request, available_count)
    
    def auto_refresh_check(self) -> Dict[str, Any]:
        """自动刷新检查"""
        # 获取总图片数量
        stats = self.repository.get_statistics()
        total_count = stats['total_wallpapers']
        
        request = IntelligentRequest(
            trigger_type=TriggerType.AUTO_REFRESH,
            filters={},
            current_count=total_count,
            required_count=30
        )
        
        return self._process_intelligent_request(request, total_count)
    
    def _process_intelligent_request(self, request: IntelligentRequest, 
                                   available_count: int) -> Dict[str, Any]:
        """处理智能请求"""
        self.stats['total_requests'] += 1
        self.request_history.append(request)
        
        # 获取策略配置
        config = self.strategy_config['thresholds'][request.trigger_type]
        
        # 检查是否需要触发爬取
        should_crawl = self._should_trigger_crawl(request, available_count, config)
        
        if should_crawl:
            return self._trigger_intelligent_crawl(request, config)
        else:
            # 直接返回现有图片
            images = self._get_images_with_filters(request.filters, request.required_count)
            return {
                'status': 'success',
                'images': images,
                'count': len(images),
                'source': 'database',
                'crawl_triggered': False,
                'available_count': available_count
            }
    
    def _should_trigger_crawl(self, request: IntelligentRequest, 
                             available_count: int, config: Dict[str, Any]) -> bool:
        """判断是否应该触发爬取"""
        # 检查图片数量阈值
        if available_count >= config['min_remaining']:
            return False
        
        # 检查频率限制
        if not self._check_rate_limit(request.trigger_type, config['max_per_hour']):
            self.logger.warning(f"触发类型 {request.trigger_type.value} 达到频率限制")
            return False
        
        # 检查并发限制
        if len(self.active_requests) >= self.strategy_config['global']['max_concurrent_requests']:
            self.logger.warning("达到最大并发请求数限制")
            return False
        
        return True
    
    def _trigger_intelligent_crawl(self, request: IntelligentRequest, 
                                  config: Dict[str, Any]) -> Dict[str, Any]:
        """触发智能爬取"""
        self.logger.info(f"🎯 触发智能爬取: {request.trigger_type.value}")
        
        request_id = f"{request.trigger_type.value}_{int(time.time())}"
        self.active_requests[request_id] = request
        
        try:
            # 根据筛选条件调整爬取策略
            crawl_strategy = self._determine_crawl_strategy(request)
            
            # 触发爬取
            crawl_result = self._execute_targeted_crawl(crawl_strategy)
            
            # 等待一小段时间让爬虫工作
            time.sleep(3)
            
            # 获取更新后的图片
            images = self._get_images_with_filters(request.filters, request.required_count)
            
            self.stats['successful_requests'] += 1
            self.stats['triggered_crawls'] += 1
            self.stats['images_fetched'] += len(images)
            
            return {
                'status': 'success',
                'images': images,
                'count': len(images),
                'source': 'crawl',
                'crawl_triggered': True,
                'crawl_result': crawl_result,
                'request_id': request_id
            }
            
        except Exception as e:
            self.logger.error(f"智能爬取失败: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'crawl_triggered': True,
                'request_id': request_id
            }
        
        finally:
            # 清理活跃请求
            if request_id in self.active_requests:
                del self.active_requests[request_id]
    
    def _determine_crawl_strategy(self, request: IntelligentRequest) -> Dict[str, Any]:
        """确定爬取策略"""
        strategy = {
            'target_count': self.strategy_config['thresholds'][request.trigger_type]['fetch_count'],
            'filters': request.filters,
            'priority_categories': [],
            'priority_tags': []
        }
        
        # 根据请求类型调整策略
        if request.trigger_type == TriggerType.CATEGORY_SELECT:
            category = request.filters.get('category')
            if category:
                strategy['priority_categories'] = [category]
        
        elif request.trigger_type == TriggerType.TAG_SELECT:
            tags = request.filters.get('keywords', [])
            strategy['priority_tags'] = tags
        
        elif request.trigger_type == TriggerType.SEARCH_QUERY:
            keywords = request.filters.get('keywords', [])
            strategy['priority_tags'] = keywords
        
        return strategy
    
    def _execute_targeted_crawl(self, strategy: Dict[str, Any]) -> Dict[str, Any]:
        """执行定向爬取"""
        # 使用智能爬虫API
        return self.smart_crawler.load_more()
    
    def _count_available_images(self, filters: Dict[str, Any]) -> int:
        """计算可用图片数量"""
        # 添加质量过滤
        enhanced_filters = filters.copy()
        enhanced_filters['min_quality'] = self.strategy_config['global']['min_quality_score']
        
        images = self.repository.search_wallpapers(enhanced_filters, limit=1000)
        return len(images)
    
    def _get_images_with_filters(self, filters: Dict[str, Any], limit: int) -> List[Dict[str, Any]]:
        """根据筛选条件获取图片"""
        # 添加质量过滤
        enhanced_filters = filters.copy()
        enhanced_filters['min_quality'] = self.strategy_config['global']['min_quality_score']
        
        return self.repository.search_wallpapers(enhanced_filters, limit=limit)
    
    def _check_rate_limit(self, trigger_type: TriggerType, max_per_hour: int) -> bool:
        """检查频率限制"""
        now = datetime.now()
        one_hour_ago = now - timedelta(hours=1)
        
        # 统计过去一小时内同类型的请求数量
        recent_requests = [
            req for req in self.request_history
            if req.trigger_type == trigger_type and req.timestamp > one_hour_ago
        ]
        
        return len(recent_requests) < max_per_hour
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """检查缓存是否有效"""
        # 简化实现，实际应该记录缓存时间
        return len(self.category_cache.get(cache_key, [])) > 0
    
    def get_strategy_stats(self) -> Dict[str, Any]:
        """获取策略统计信息"""
        # 按触发类型统计
        trigger_stats = {}
        for trigger_type in TriggerType:
            requests = [req for req in self.request_history if req.trigger_type == trigger_type]
            trigger_stats[trigger_type.value] = {
                'total_requests': len(requests),
                'recent_requests': len([
                    req for req in requests 
                    if req.timestamp > datetime.now() - timedelta(hours=1)
                ])
            }
        
        return {
            'global_stats': self.stats,
            'trigger_stats': trigger_stats,
            'active_requests': len(self.active_requests),
            'cache_stats': {
                'category_cache_size': len(self.category_cache),
                'tag_cache_size': len(self.tag_cache)
            }
        }
    
    def clear_cache(self):
        """清理缓存"""
        self.category_cache.clear()
        self.tag_cache.clear()
        self.logger.info("缓存已清理")

class IntelligentStrategyAPI:
    """智能策略API接口"""
    
    def __init__(self):
        self.strategy = IntelligentStrategy()
        self.logger = logging.getLogger("intelligent.strategy.api")
    
    def handle_user_action(self, action_type: str, **kwargs) -> Dict[str, Any]:
        """处理用户动作"""
        self.logger.info(f"🎯 处理用户动作: {action_type}")
        
        try:
            if action_type == "scroll_down":
                return self.strategy.handle_scroll_down(
                    current_page=kwargs.get('page', 1),
                    per_page=kwargs.get('per_page', 20),
                    filters=kwargs.get('filters', {})
                )
            
            elif action_type == "filter_change":
                return self.strategy.handle_filter_change(
                    new_filters=kwargs.get('filters', {})
                )
            
            elif action_type == "category_select":
                return self.strategy.handle_category_select(
                    category=kwargs.get('category'),
                    additional_filters=kwargs.get('filters', {})
                )
            
            elif action_type == "tag_select":
                return self.strategy.handle_tag_select(
                    tags=kwargs.get('tags', []),
                    additional_filters=kwargs.get('filters', {})
                )
            
            elif action_type == "search":
                return self.strategy.handle_search_query(
                    query=kwargs.get('query', ''),
                    additional_filters=kwargs.get('filters', {})
                )
            
            elif action_type == "auto_refresh":
                return self.strategy.auto_refresh_check()
            
            else:
                return {
                    'status': 'error',
                    'error': f'Unknown action type: {action_type}'
                }
        
        except Exception as e:
            self.logger.error(f"处理用户动作失败: {e}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def get_recommendations(self, user_context: Dict[str, Any] = None) -> Dict[str, Any]:
        """获取推荐内容"""
        # 基于用户上下文和历史行为推荐内容
        if user_context is None:
            user_context = {}
        
        # 获取热门分类
        stats = self.strategy.repository.get_statistics()
        popular_categories = list(stats.get('by_category', {}).items())
        popular_categories.sort(key=lambda x: x[1], reverse=True)
        
        return {
            'popular_categories': popular_categories[:5],
            'recommended_tags': self._get_trending_tags(),
            'quality_images': self._get_high_quality_images(limit=10)
        }
    
    def _get_trending_tags(self) -> List[str]:
        """获取热门标签"""
        # 简化实现，实际应该分析标签使用频率
        return ['4K', '高清', '风景', '动漫', '抽象']
    
    def _get_high_quality_images(self, limit: int = 10) -> List[Dict[str, Any]]:
        """获取高质量图片"""
        filters = {'min_quality': 8.0, 'order_by': 'quality_score DESC'}
        return self.strategy.repository.search_wallpapers(filters, limit=limit)

def main():
    """主函数"""
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('intelligent_strategy.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    api = IntelligentStrategyAPI()
    
    if len(sys.argv) > 1:
        action = sys.argv[1]
        
        if action == "scroll":
            # 模拟下拉动作
            result = api.handle_user_action("scroll_down", page=2, per_page=20)
            print("📱 下拉动作结果:")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        elif action == "category":
            # 模拟分类选择
            category = sys.argv[2] if len(sys.argv) > 2 else "风景"
            result = api.handle_user_action("category_select", category=category)
            print(f"📁 分类选择结果 ({category}):")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        elif action == "search":
            # 模拟搜索
            query = sys.argv[2] if len(sys.argv) > 2 else "4K"
            result = api.handle_user_action("search", query=query)
            print(f"🔍 搜索结果 ({query}):")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        elif action == "stats":
            # 显示统计信息
            stats = api.strategy.get_strategy_stats()
            print("📊 策略统计:")
            print(json.dumps(stats, indent=2, ensure_ascii=False, default=str))
        
        elif action == "recommend":
            # 获取推荐
            recommendations = api.get_recommendations()
            print("💡 推荐内容:")
            print(json.dumps(recommendations, indent=2, ensure_ascii=False, default=str))
        
        else:
            print("❌ 未知动作")
            print("💡 可用动作:")
            print("   - scroll: 模拟下拉动作")
            print("   - category <分类>: 模拟分类选择")
            print("   - search <查询>: 模拟搜索")
            print("   - stats: 显示统计信息")
            print("   - recommend: 获取推荐内容")
    else:
        # 默认显示推荐
        recommendations = api.get_recommendations()
        print("💡 智能推荐:")
        print(f"热门分类: {[cat[0] for cat in recommendations['popular_categories']]}")
        print(f"推荐标签: {recommendations['recommended_tags']}")

if __name__ == '__main__':
    main()