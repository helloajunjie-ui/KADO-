#!/usr/bin/env python3
"""
优化的图片仓库 - 集成批量更新和高性能读取
"""
import sqlite3
import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import threading
from contextlib import contextmanager

from .batch_updater import BatchUpdater, UpdateResult
from .image_repository import ImageRepository

class OptimizedImageRepository(ImageRepository):
    """优化的图片仓库"""
    
    def __init__(self, db_path: str = 'data/image_repository.db'):
        super().__init__(db_path)
        self.batch_updater = BatchUpdater(db_path)
        self.logger = logging.getLogger("optimized.repository")
        
        # 读取缓存
        self.read_cache = {}
        self.cache_lock = threading.Lock()
        self.cache_ttl = 300  # 5分钟缓存
        
        # 性能配置
        self.performance_config = {
            'enable_read_cache': True,
            'enable_query_optimization': True,
            'enable_connection_pooling': True,
            'batch_size_threshold': 50
        }
        
        self._setup_performance_optimizations()
    
    def _setup_performance_optimizations(self):
        """设置性能优化"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                # 启用WAL模式
                conn.execute('PRAGMA journal_mode=WAL')
                
                # 优化内存设置
                conn.execute('PRAGMA cache_size=10000')  # 10MB缓存
                conn.execute('PRAGMA temp_store=MEMORY')
                
                # 优化同步设置
                conn.execute('PRAGMA synchronous=NORMAL')
                
                # 启用查询优化器
                conn.execute('PRAGMA optimize')
                
                self.logger.info("数据库性能优化设置完成")
        
        except Exception as e:
            self.logger.error(f"性能优化设置失败: {e}")
    
    @contextmanager
    def get_optimized_connection(self, read_only: bool = False):
        """获取优化的数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        
        if read_only:
            conn.execute('PRAGMA query_only = ON')
        
        # 设置连接级优化
        conn.execute('PRAGMA cache_size=5000')
        
        try:
            yield conn
        finally:
            conn.close()
    
    def batch_add_wallpapers_optimized(self, wallpapers_data: List['WallpaperData'], 
                                      crawler_run_id: int = None) -> UpdateResult:
        """优化的批量添加壁纸"""
        self.logger.info(f"开始优化批量添加: {len(wallpapers_data)} 条记录")
        
        # 使用批量更新器
        result = self.batch_updater.smart_update_from_crawler_data(
            wallpapers_data, crawler_run_id
        )
        
        # 清理读取缓存
        self._clear_read_cache()
        
        return result
    
    def search_wallpapers_optimized(self, filters: Dict[str, Any], 
                                   limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """优化的搜索壁纸"""
        # 生成缓存键
        cache_key = self._generate_cache_key(filters, limit, offset)
        
        # 检查缓存
        if self.performance_config['enable_read_cache']:
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                return cached_result
        
        # 构建优化的查询
        query, params = self._build_optimized_query(filters, limit, offset)
        
        try:
            with self.get_optimized_connection(read_only=True) as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                
                results = []
                for row in cursor.fetchall():
                    wallpaper_data = dict(row)
                    # 解析JSON字段
                    wallpaper_data['tags'] = json.loads(wallpaper_data['tags'] or '[]')
                    if wallpaper_data['extra_data']:
                        wallpaper_data['extra_data'] = json.loads(wallpaper_data['extra_data'])
                    else:
                        wallpaper_data['extra_data'] = {}
                    results.append(wallpaper_data)
                
                # 缓存结果
                if self.performance_config['enable_read_cache']:
                    self._cache_result(cache_key, results)
                
                return results
        
        except Exception as e:
            self.logger.error(f"优化搜索失败: {e}")
            # 回退到原始方法
            return super().search_wallpapers(filters, limit, offset)
    
    def _build_optimized_query(self, filters: Dict[str, Any], 
                              limit: int, offset: int) -> tuple:
        """构建优化的查询"""
        # 基础查询
        query = '''
            SELECT id, title, image_url, thumbnail_url, category, tags, 
                   resolution, width, height, file_size, file_format,
                   source_name, crawler_name, quality_score, created_at,
                   extra_data, view_count, is_downloaded
            FROM wallpapers 
            WHERE is_available = 1
        '''
        params = []
        
        # 添加索引友好的过滤条件
        index_conditions = []
        
        # 分类过滤（有索引）
        if 'category' in filters and filters['category']:
            index_conditions.append('category = ?')
            params.append(filters['category'])
        
        # 爬虫过滤（有索引）
        if 'crawler_name' in filters and filters['crawler_name']:
            index_conditions.append('crawler_name = ?')
            params.append(filters['crawler_name'])
        
        # 质量过滤（有索引）
        if 'min_quality' in filters and filters['min_quality']:
            index_conditions.append('quality_score >= ?')
            params.append(filters['min_quality'])
        
        # 尺寸过滤（有索引）
        if 'min_width' in filters and filters['min_width']:
            index_conditions.append('width >= ?')
            params.append(filters['min_width'])
        
        if 'min_height' in filters and filters['min_height']:
            index_conditions.append('height >= ?')
            params.append(filters['min_height'])
        
        # 横竖屏筛选（优化版本）
        if 'orientation' in filters and filters['orientation']:
            orientation = filters['orientation']
            if orientation == 'landscape':
                index_conditions.append('width > height AND width IS NOT NULL AND height IS NOT NULL')
            elif orientation == 'portrait':
                index_conditions.append('height > width AND width IS NOT NULL AND height IS NOT NULL')
            elif orientation == 'square':
                index_conditions.append('width IS NOT NULL AND height IS NOT NULL AND ABS(CAST(width AS FLOAT)/height - 1.0) <= 0.1')
        
        # 添加索引条件
        if index_conditions:
            query += ' AND ' + ' AND '.join(index_conditions)
        
        # 非索引条件（放在后面）
        non_index_conditions = []
        
        # 关键词搜索
        if 'keywords' in filters and filters['keywords']:
            keyword_conditions = []
            for keyword in filters['keywords']:
                keyword_conditions.append('(tags LIKE ? OR title LIKE ?)')
                params.extend([f'%{keyword}%', f'%{keyword}%'])
            
            if keyword_conditions:
                non_index_conditions.append('(' + ' OR '.join(keyword_conditions) + ')')
        
        # 添加非索引条件
        if non_index_conditions:
            query += ' AND ' + ' AND '.join(non_index_conditions)
        
        # 排序（使用索引）
        order_by = filters.get('order_by', 'quality_score DESC, created_at DESC')
        query += f' ORDER BY {order_by}'
        
        # 分页
        query += ' LIMIT ? OFFSET ?'
        params.extend([limit, offset])
        
        return query, params
    
    def _generate_cache_key(self, filters: Dict[str, Any], limit: int, offset: int) -> str:
        """生成缓存键"""
        import hashlib
        
        # 创建稳定的缓存键
        cache_data = {
            'filters': sorted(filters.items()) if filters else [],
            'limit': limit,
            'offset': offset
        }
        
        cache_str = json.dumps(cache_data, sort_keys=True)
        return hashlib.md5(cache_str.encode()).hexdigest()
    
    def _get_from_cache(self, cache_key: str) -> Optional[List[Dict[str, Any]]]:
        """从缓存获取结果"""
        with self.cache_lock:
            if cache_key in self.read_cache:
                cached_data, timestamp = self.read_cache[cache_key]
                
                # 检查缓存是否过期
                if (datetime.now() - timestamp).total_seconds() < self.cache_ttl:
                    return cached_data
                else:
                    # 删除过期缓存
                    del self.read_cache[cache_key]
        
        return None
    
    def _cache_result(self, cache_key: str, result: List[Dict[str, Any]]):
        """缓存结果"""
        with self.cache_lock:
            # 限制缓存大小
            if len(self.read_cache) >= 100:
                # 删除最旧的缓存项
                oldest_key = min(self.read_cache.keys(), 
                               key=lambda k: self.read_cache[k][1])
                del self.read_cache[oldest_key]
            
            self.read_cache[cache_key] = (result, datetime.now())
    
    def _clear_read_cache(self):
        """清理读取缓存"""
        with self.cache_lock:
            self.read_cache.clear()
    
    def get_wallpaper_by_id_optimized(self, wallpaper_id: int) -> Optional[Dict[str, Any]]:
        """优化的根据ID获取壁纸"""
        cache_key = f"wallpaper_id_{wallpaper_id}"
        
        # 检查缓存
        if self.performance_config['enable_read_cache']:
            cached_result = self._get_from_cache(cache_key)
            if cached_result is not None:
                return cached_result[0] if cached_result else None
        
        try:
            with self.get_optimized_connection(read_only=True) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM wallpapers WHERE id = ?', (wallpaper_id,))
                row = cursor.fetchone()
                
                if row:
                    wallpaper_data = dict(row)
                    wallpaper_data['tags'] = json.loads(wallpaper_data['tags'] or '[]')
                    if wallpaper_data['extra_data']:
                        wallpaper_data['extra_data'] = json.loads(wallpaper_data['extra_data'])
                    else:
                        wallpaper_data['extra_data'] = {}
                    
                    # 缓存结果
                    if self.performance_config['enable_read_cache']:
                        self._cache_result(cache_key, [wallpaper_data])
                    
                    return wallpaper_data
        
        except Exception as e:
            self.logger.error(f"优化获取壁纸失败: {e}")
            # 回退到原始方法
            return super().get_wallpaper_by_id(wallpaper_id)
        
        return None
    
    def get_statistics_optimized(self) -> Dict[str, Any]:
        """优化的获取统计信息"""
        cache_key = "statistics"
        
        # 检查缓存（统计信息缓存时间更长）
        with self.cache_lock:
            if cache_key in self.read_cache:
                cached_data, timestamp = self.read_cache[cache_key]
                if (datetime.now() - timestamp).total_seconds() < 600:  # 10分钟缓存
                    return cached_data
        
        try:
            with self.get_optimized_connection(read_only=True) as conn:
                cursor = conn.cursor()
                
                # 使用单个查询获取多个统计信息
                stats_query = '''
                    SELECT 
                        COUNT(*) as total_wallpapers,
                        COUNT(CASE WHEN is_downloaded = 1 THEN 1 END) as downloaded_wallpapers,
                        AVG(quality_score) as avg_quality,
                        MAX(created_at) as latest_created,
                        COUNT(DISTINCT category) as category_count,
                        COUNT(DISTINCT crawler_name) as crawler_count
                    FROM wallpapers 
                    WHERE is_available = 1
                '''
                
                cursor.execute(stats_query)
                basic_stats = cursor.fetchone()
                
                # 分类统计
                cursor.execute('''
                    SELECT category, COUNT(*) 
                    FROM wallpapers 
                    WHERE is_available = 1 AND category IS NOT NULL 
                    GROUP BY category 
                    ORDER BY COUNT(*) DESC 
                    LIMIT 20
                ''')
                by_category = dict(cursor.fetchall())
                
                # 爬虫统计
                cursor.execute('''
                    SELECT crawler_name, COUNT(*) 
                    FROM wallpapers 
                    WHERE is_available = 1 AND crawler_name IS NOT NULL 
                    GROUP BY crawler_name 
                    ORDER BY COUNT(*) DESC
                ''')
                by_crawler = dict(cursor.fetchall())
                
                # 分辨率统计
                cursor.execute('''
                    SELECT resolution, COUNT(*) 
                    FROM wallpapers 
                    WHERE is_available = 1 AND resolution IS NOT NULL 
                    GROUP BY resolution 
                    ORDER BY COUNT(*) DESC 
                    LIMIT 10
                ''')
                by_resolution = dict(cursor.fetchall())
                
                result = {
                    'total_wallpapers': basic_stats[0],
                    'downloaded_wallpapers': basic_stats[1],
                    'avg_quality': round(basic_stats[2], 2) if basic_stats[2] else 0,
                    'latest_created': basic_stats[3],
                    'category_count': basic_stats[4],
                    'crawler_count': basic_stats[5],
                    'by_category': by_category,
                    'by_crawler': by_crawler,
                    'by_resolution': by_resolution
                }
                
                # 缓存结果
                with self.cache_lock:
                    self.read_cache[cache_key] = (result, datetime.now())
                
                return result
        
        except Exception as e:
            self.logger.error(f"优化统计信息获取失败: {e}")
            # 回退到原始方法
            return super().get_statistics()
    
    def optimize_and_maintain(self) -> Dict[str, Any]:
        """优化和维护数据库"""
        self.logger.info("开始数据库优化和维护")
        
        # 清理缓存
        self._clear_read_cache()
        
        # 使用批量更新器优化数据库
        optimize_result = self.batch_updater.optimize_database()
        
        # 获取更新统计
        update_stats = self.batch_updater.get_update_statistics()
        
        # 重新设置性能优化
        self._setup_performance_optimizations()
        
        return {
            'optimize_result': optimize_result,
            'update_statistics': update_stats,
            'cache_cleared': True
        }
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """获取性能指标"""
        return {
            'cache_size': len(self.read_cache),
            'cache_hit_rate': getattr(self, '_cache_hits', 0) / max(getattr(self, '_cache_requests', 1), 1),
            'batch_updater_stats': self.batch_updater.get_update_statistics(),
            'performance_config': self.performance_config
        }
    
    def configure_performance(self, config: Dict[str, Any]):
        """配置性能参数"""
        self.performance_config.update(config)
        
        if 'cache_ttl' in config:
            self.cache_ttl = config['cache_ttl']
        
        self.logger.info(f"性能配置已更新: {self.performance_config}")
    
    # 重写父类方法以使用优化版本
    def search_wallpapers(self, filters: Dict[str, Any], 
                         limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """搜索壁纸（自动选择优化版本）"""
        if self.performance_config['enable_query_optimization']:
            return self.search_wallpapers_optimized(filters, limit, offset)
        else:
            return super().search_wallpapers(filters, limit, offset)
    
    def get_wallpaper_by_id(self, wallpaper_id: int) -> Optional[Dict[str, Any]]:
        """根据ID获取壁纸（自动选择优化版本）"""
        if self.performance_config['enable_read_cache']:
            return self.get_wallpaper_by_id_optimized(wallpaper_id)
        else:
            return super().get_wallpaper_by_id(wallpaper_id)
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息（自动选择优化版本）"""
        if self.performance_config['enable_read_cache']:
            return self.get_statistics_optimized()
        else:
            return super().get_statistics()
    
    def batch_add_wallpapers_from_crawler(self, wallpapers_data: List['WallpaperData'], 
                                         crawler_run_id: int = None) -> List[int]:
        """批量添加爬虫壁纸数据（自动选择优化版本）"""
        if len(wallpapers_data) >= self.performance_config['batch_size_threshold']:
            result = self.batch_add_wallpapers_optimized(wallpapers_data, crawler_run_id)
            # 返回新增记录的ID列表（简化版本）
            return list(range(result.new_records))
        else:
            return super().batch_add_wallpapers_from_crawler(wallpapers_data, crawler_run_id)