#!/usr/bin/env python3
"""
批量数据更新器 - 优化的增量和大量更新系统
支持智能跳过、覆盖写入、字段完整性检查
"""
import sqlite3
import json
import hashlib
import time
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
from contextlib import contextmanager

@dataclass
class UpdateResult:
    """更新结果"""
    total_processed: int = 0
    new_records: int = 0
    updated_records: int = 0
    skipped_records: int = 0
    failed_records: int = 0
    execution_time: float = 0.0
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []

@dataclass
class FieldCompleteness:
    """字段完整性检查"""
    required_fields: Set[str]
    optional_fields: Set[str]
    missing_fields: Set[str] = None
    completeness_score: float = 0.0
    
    def __post_init__(self):
        if self.missing_fields is None:
            self.missing_fields = set()

class BatchUpdater:
    """批量更新器"""
    
    def __init__(self, db_path: str = 'data/image_repository.db'):
        self.db_path = db_path
        self.logger = logging.getLogger("batch.updater")
        self.lock = threading.Lock()
        
        # 配置
        self.config = {
            'batch_size': 1000,           # 批处理大小
            'max_workers': 4,             # 最大工作线程数
            'commit_interval': 100,       # 提交间隔
            'duplicate_check': True,      # 重复检查
            'field_validation': True,     # 字段验证
            'auto_backup': True,          # 自动备份
            'performance_logging': True   # 性能日志
        }
        
        # 字段定义
        self.field_definitions = {
            'required_fields': {
                'title', 'image_url', 'category', 'source_name'
            },
            'optional_fields': {
                'thumbnail_url', 'download_url', 'subcategory', 'tags',
                'resolution', 'width', 'height', 'file_size', 'file_format',
                'wallpaper_type', 'source_website', 'source_url', 'crawler_name',
                'source_id', 'quality_score', 'extra_data'
            },
            'auto_generated_fields': {
                'id', 'url_hash', 'created_at', 'updated_at', 'view_count',
                'download_count', 'favorite_count', 'is_downloaded', 'is_available'
            }
        }
        
        # 性能统计
        self.performance_stats = {
            'total_operations': 0,
            'avg_batch_time': 0.0,
            'peak_memory_usage': 0,
            'cache_hit_rate': 0.0
        }
        
        # 缓存
        self.url_hash_cache: Dict[str, int] = {}
        self.category_cache: Set[str] = set()
        self._load_caches()
    
    def _load_caches(self):
        """加载缓存数据"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                # 加载URL hash缓存
                cursor = conn.cursor()
                cursor.execute('SELECT id, url_hash FROM wallpapers')
                self.url_hash_cache = {row[1]: row[0] for row in cursor.fetchall()}
                
                # 加载分类缓存
                cursor.execute('SELECT DISTINCT category FROM wallpapers WHERE category IS NOT NULL')
                self.category_cache = {row[0] for row in cursor.fetchall()}
                
                self.logger.info(f"缓存加载完成: {len(self.url_hash_cache)} 个URL hash, {len(self.category_cache)} 个分类")
        except Exception as e:
            self.logger.error(f"缓存加载失败: {e}")
    
    @contextmanager
    def get_connection(self, read_only: bool = False):
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        if read_only:
            conn.execute('PRAGMA query_only = ON')
        try:
            yield conn
        finally:
            conn.close()
    
    def incremental_update(self, wallpapers_data: List[Dict[str, Any]], 
                          crawler_run_id: int = None) -> UpdateResult:
        """增量更新 - 适用于少量新数据"""
        start_time = time.time()
        result = UpdateResult()
        
        self.logger.info(f"开始增量更新: {len(wallpapers_data)} 条记录")
        
        try:
            with self.get_connection() as conn:
                conn.execute('BEGIN TRANSACTION')
                
                for i, wallpaper_data in enumerate(wallpapers_data):
                    try:
                        update_type = self._process_single_record(
                            conn, wallpaper_data, crawler_run_id
                        )
                        
                        if update_type == 'new':
                            result.new_records += 1
                        elif update_type == 'updated':
                            result.updated_records += 1
                        elif update_type == 'skipped':
                            result.skipped_records += 1
                        
                        result.total_processed += 1
                        
                        # 定期提交
                        if (i + 1) % self.config['commit_interval'] == 0:
                            conn.commit()
                            conn.execute('BEGIN TRANSACTION')
                            self.logger.debug(f"增量更新进度: {i + 1}/{len(wallpapers_data)}")
                    
                    except Exception as e:
                        result.failed_records += 1
                        result.errors.append(f"记录 {i}: {str(e)}")
                        self.logger.error(f"处理记录失败: {e}")
                
                conn.commit()
                
        except Exception as e:
            result.errors.append(f"增量更新失败: {str(e)}")
            self.logger.error(f"增量更新失败: {e}")
        
        result.execution_time = time.time() - start_time
        self._log_update_result("增量更新", result)
        
        return result
    
    def bulk_update(self, wallpapers_data: List[Dict[str, Any]], 
                   crawler_run_id: int = None, use_parallel: bool = True) -> UpdateResult:
        """大量更新 - 适用于大批量数据，支持并行处理"""
        start_time = time.time()
        result = UpdateResult()
        
        self.logger.info(f"开始大量更新: {len(wallpapers_data)} 条记录")
        
        # 数据预处理和验证
        validated_data = self._validate_bulk_data(wallpapers_data)
        result.total_processed = len(validated_data)
        
        if use_parallel and len(validated_data) > self.config['batch_size']:
            result = self._parallel_bulk_update(validated_data, crawler_run_id)
        else:
            result = self._sequential_bulk_update(validated_data, crawler_run_id)
        
        result.execution_time = time.time() - start_time
        self._log_update_result("大量更新", result)
        
        return result
    
    def _validate_bulk_data(self, wallpapers_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """验证大量数据"""
        validated_data = []
        
        for i, data in enumerate(wallpapers_data):
            try:
                # 字段完整性检查
                completeness = self._check_field_completeness(data)
                
                if completeness.completeness_score >= 0.7:  # 70%完整度阈值
                    # 数据清理和标准化
                    cleaned_data = self._clean_and_normalize_data(data)
                    validated_data.append(cleaned_data)
                else:
                    self.logger.warning(f"记录 {i} 字段完整度不足: {completeness.completeness_score:.2f}")
            
            except Exception as e:
                self.logger.error(f"验证记录 {i} 失败: {e}")
        
        self.logger.info(f"数据验证完成: {len(validated_data)}/{len(wallpapers_data)} 条记录通过验证")
        return validated_data
    
    def _check_field_completeness(self, data: Dict[str, Any]) -> FieldCompleteness:
        """检查字段完整性"""
        required_fields = self.field_definitions['required_fields']
        optional_fields = self.field_definitions['optional_fields']
        
        present_fields = set(k for k, v in data.items() if v is not None and v != '')
        missing_required = required_fields - present_fields
        present_optional = optional_fields & present_fields
        
        # 计算完整度分数
        required_score = (len(required_fields) - len(missing_required)) / len(required_fields)
        optional_score = len(present_optional) / len(optional_fields)
        completeness_score = required_score * 0.8 + optional_score * 0.2
        
        return FieldCompleteness(
            required_fields=required_fields,
            optional_fields=optional_fields,
            missing_fields=missing_required,
            completeness_score=completeness_score
        )
    
    def _clean_and_normalize_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """清理和标准化数据"""
        cleaned_data = data.copy()
        
        # 清理字符串字段
        string_fields = ['title', 'category', 'subcategory', 'source_name', 'resolution']
        for field in string_fields:
            if field in cleaned_data and cleaned_data[field]:
                cleaned_data[field] = str(cleaned_data[field]).strip()
        
        # 标准化URL
        url_fields = ['image_url', 'thumbnail_url', 'download_url', 'source_url']
        for field in url_fields:
            if field in cleaned_data and cleaned_data[field]:
                cleaned_data[field] = self._normalize_url(cleaned_data[field])
        
        # 处理标签
        if 'tags' in cleaned_data:
            if isinstance(cleaned_data['tags'], str):
                try:
                    cleaned_data['tags'] = json.loads(cleaned_data['tags'])
                except:
                    cleaned_data['tags'] = [tag.strip() for tag in cleaned_data['tags'].split(',')]
            elif not isinstance(cleaned_data['tags'], list):
                cleaned_data['tags'] = []
        
        # 处理数值字段
        numeric_fields = ['width', 'height', 'file_size', 'quality_score']
        for field in numeric_fields:
            if field in cleaned_data and cleaned_data[field] is not None:
                try:
                    cleaned_data[field] = float(cleaned_data[field]) if field == 'quality_score' else int(cleaned_data[field])
                except (ValueError, TypeError):
                    cleaned_data[field] = None
        
        # 生成URL hash
        if 'image_url' in cleaned_data:
            cleaned_data['url_hash'] = hashlib.md5(cleaned_data['image_url'].encode()).hexdigest()
        
        return cleaned_data
    
    def _normalize_url(self, url: str) -> str:
        """标准化URL"""
        if not url:
            return url
        
        url = url.strip()
        
        # 移除重复的协议
        if url.count('http://') > 1:
            url = 'http://' + url.split('http://')[-1]
        elif url.count('https://') > 1:
            url = 'https://' + url.split('https://')[-1]
        
        # 确保有协议
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        return url
    
    def _sequential_bulk_update(self, wallpapers_data: List[Dict[str, Any]], 
                               crawler_run_id: int = None) -> UpdateResult:
        """顺序大量更新"""
        result = UpdateResult()
        batch_size = self.config['batch_size']
        
        try:
            with self.get_connection() as conn:
                for i in range(0, len(wallpapers_data), batch_size):
                    batch = wallpapers_data[i:i + batch_size]
                    batch_result = self._process_batch(conn, batch, crawler_run_id)
                    
                    # 合并结果
                    result.new_records += batch_result.new_records
                    result.updated_records += batch_result.updated_records
                    result.skipped_records += batch_result.skipped_records
                    result.failed_records += batch_result.failed_records
                    result.errors.extend(batch_result.errors)
                    
                    self.logger.info(f"批次 {i//batch_size + 1} 完成: {len(batch)} 条记录")
        
        except Exception as e:
            result.errors.append(f"顺序更新失败: {str(e)}")
            self.logger.error(f"顺序更新失败: {e}")
        
        result.total_processed = len(wallpapers_data)
        return result
    
    def _parallel_bulk_update(self, wallpapers_data: List[Dict[str, Any]], 
                             crawler_run_id: int = None) -> UpdateResult:
        """并行大量更新"""
        result = UpdateResult()
        batch_size = self.config['batch_size']
        max_workers = self.config['max_workers']
        
        # 分割数据为批次
        batches = [wallpapers_data[i:i + batch_size] 
                  for i in range(0, len(wallpapers_data), batch_size)]
        
        try:
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 提交所有批次任务
                future_to_batch = {
                    executor.submit(self._process_batch_isolated, batch, crawler_run_id): i
                    for i, batch in enumerate(batches)
                }
                
                # 收集结果
                for future in as_completed(future_to_batch):
                    batch_index = future_to_batch[future]
                    try:
                        batch_result = future.result()
                        
                        # 合并结果
                        result.new_records += batch_result.new_records
                        result.updated_records += batch_result.updated_records
                        result.skipped_records += batch_result.skipped_records
                        result.failed_records += batch_result.failed_records
                        result.errors.extend(batch_result.errors)
                        
                        self.logger.info(f"并行批次 {batch_index + 1} 完成")
                    
                    except Exception as e:
                        result.errors.append(f"并行批次 {batch_index + 1} 失败: {str(e)}")
                        self.logger.error(f"并行批次失败: {e}")
        
        except Exception as e:
            result.errors.append(f"并行更新失败: {str(e)}")
            self.logger.error(f"并行更新失败: {e}")
        
        result.total_processed = len(wallpapers_data)
        return result
    
    def _process_batch_isolated(self, batch: List[Dict[str, Any]], 
                               crawler_run_id: int = None) -> UpdateResult:
        """处理独立批次（用于并行处理）"""
        with self.get_connection() as conn:
            return self._process_batch(conn, batch, crawler_run_id)
    
    def _process_batch(self, conn: sqlite3.Connection, batch: List[Dict[str, Any]], 
                      crawler_run_id: int = None) -> UpdateResult:
        """处理单个批次"""
        result = UpdateResult()
        
        try:
            conn.execute('BEGIN TRANSACTION')
            
            for wallpaper_data in batch:
                try:
                    update_type = self._process_single_record(conn, wallpaper_data, crawler_run_id)
                    
                    if update_type == 'new':
                        result.new_records += 1
                    elif update_type == 'updated':
                        result.updated_records += 1
                    elif update_type == 'skipped':
                        result.skipped_records += 1
                
                except Exception as e:
                    result.failed_records += 1
                    result.errors.append(str(e))
            
            conn.commit()
        
        except Exception as e:
            conn.rollback()
            result.errors.append(f"批次处理失败: {str(e)}")
            raise
        
        return result
    
    def _process_single_record(self, conn: sqlite3.Connection, wallpaper_data: Dict[str, Any], 
                              crawler_run_id: int = None) -> str:
        """处理单条记录"""
        url_hash = wallpaper_data.get('url_hash')
        if not url_hash:
            raise ValueError("缺少 url_hash")
        
        cursor = conn.cursor()
        
        # 检查是否存在
        cursor.execute('SELECT id, updated_at FROM wallpapers WHERE url_hash = ?', (url_hash,))
        existing = cursor.fetchone()
        
        if existing:
            existing_id, existing_updated_at = existing
            
            # 智能跳过检查
            if self._should_skip_update(wallpaper_data, existing_updated_at):
                return 'skipped'
            
            # 覆盖更新
            self._update_existing_record(cursor, existing_id, wallpaper_data, crawler_run_id)
            
            # 更新缓存
            self.url_hash_cache[url_hash] = existing_id
            
            return 'updated'
        else:
            # 插入新记录
            new_id = self._insert_new_record(cursor, wallpaper_data, crawler_run_id)
            
            # 更新缓存
            self.url_hash_cache[url_hash] = new_id
            if wallpaper_data.get('category'):
                self.category_cache.add(wallpaper_data['category'])
            
            return 'new'
    
    def _should_skip_update(self, new_data: Dict[str, Any], existing_updated_at: str) -> bool:
        """判断是否应该跳过更新"""
        if not self.config['duplicate_check']:
            return False
        
        # 检查数据是否有实质性变化
        # 如果新数据的字段完整度更低，跳过更新
        completeness = self._check_field_completeness(new_data)
        if completeness.completeness_score < 0.8:
            return True
        
        # 检查更新时间（如果新数据没有更新时间或更新时间较旧，跳过）
        if 'updated_at' in new_data:
            try:
                new_updated_at = datetime.fromisoformat(new_data['updated_at'])
                existing_updated_at = datetime.fromisoformat(existing_updated_at)
                if new_updated_at <= existing_updated_at:
                    return True
            except:
                pass
        
        return False
    
    def _update_existing_record(self, cursor: sqlite3.Cursor, record_id: int, 
                               wallpaper_data: Dict[str, Any], crawler_run_id: int = None):
        """更新现有记录"""
        # 构建更新字段
        update_fields = []
        update_values = []
        
        # 可更新的字段
        updatable_fields = {
            'title', 'thumbnail_url', 'download_url', 'category', 'subcategory',
            'tags', 'resolution', 'width', 'height', 'file_size', 'file_format',
            'wallpaper_type', 'source_website', 'source_url', 'source_id',
            'quality_score', 'extra_data'
        }
        
        for field in updatable_fields:
            if field in wallpaper_data and wallpaper_data[field] is not None:
                update_fields.append(f"{field} = ?")
                
                if field == 'tags' and isinstance(wallpaper_data[field], list):
                    update_values.append(json.dumps(wallpaper_data[field], ensure_ascii=False))
                elif field == 'extra_data' and isinstance(wallpaper_data[field], dict):
                    update_values.append(json.dumps(wallpaper_data[field], ensure_ascii=False))
                else:
                    update_values.append(wallpaper_data[field])
        
        # 添加系统字段
        if crawler_run_id:
            update_fields.append("crawler_run_id = ?")
            update_values.append(crawler_run_id)
        
        update_fields.append("updated_at = CURRENT_TIMESTAMP")
        update_values.append(record_id)
        
        # 执行更新
        update_sql = f"UPDATE wallpapers SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(update_sql, update_values)
    
    def _insert_new_record(self, cursor: sqlite3.Cursor, wallpaper_data: Dict[str, Any], 
                          crawler_run_id: int = None) -> int:
        """插入新记录"""
        # 解析分辨率
        width, height = self._parse_resolution(wallpaper_data.get('resolution', ''))
        if not wallpaper_data.get('width') and width:
            wallpaper_data['width'] = width
        if not wallpaper_data.get('height') and height:
            wallpaper_data['height'] = height
        
        # 准备插入数据
        insert_data = {
            'url_hash': wallpaper_data['url_hash'],
            'title': wallpaper_data.get('title', ''),
            'image_url': wallpaper_data.get('image_url', ''),
            'thumbnail_url': wallpaper_data.get('thumbnail_url', wallpaper_data.get('image_url', '')),
            'download_url': wallpaper_data.get('download_url', wallpaper_data.get('image_url', '')),
            'category': wallpaper_data.get('category', ''),
            'subcategory': wallpaper_data.get('subcategory'),
            'tags': json.dumps(wallpaper_data.get('tags', []), ensure_ascii=False),
            'resolution': wallpaper_data.get('resolution', ''),
            'width': wallpaper_data.get('width'),
            'height': wallpaper_data.get('height'),
            'file_size': wallpaper_data.get('file_size'),
            'file_format': wallpaper_data.get('file_format', 'jpg'),
            'wallpaper_type': wallpaper_data.get('wallpaper_type', 'static'),
            'source_name': wallpaper_data.get('source_name', ''),
            'source_website': wallpaper_data.get('source_website', ''),
            'source_url': wallpaper_data.get('source_url', ''),
            'crawler_name': wallpaper_data.get('crawler_name', wallpaper_data.get('source_name', '')),
            'crawler_run_id': crawler_run_id,
            'source_id': wallpaper_data.get('source_id', ''),
            'quality_score': wallpaper_data.get('quality_score', 0.0),
            'extra_data': json.dumps(wallpaper_data.get('extra_data', {}), ensure_ascii=False) if wallpaper_data.get('extra_data') else None,
            'created_at': wallpaper_data.get('created_at', datetime.now().isoformat())
        }
        
        # 构建插入SQL
        fields = list(insert_data.keys())
        placeholders = ', '.join(['?' for _ in fields])
        values = [insert_data[field] for field in fields]
        
        insert_sql = f"INSERT INTO wallpapers ({', '.join(fields)}) VALUES ({placeholders})"
        cursor.execute(insert_sql, values)
        
        return cursor.lastrowid
    
    def _parse_resolution(self, resolution_str: str) -> Tuple[Optional[int], Optional[int]]:
        """解析分辨率字符串"""
        if not resolution_str:
            return None, None
        
        # 尝试解析 "1920x1080" 格式
        if 'x' in resolution_str:
            try:
                parts = resolution_str.split('x')
                if len(parts) == 2:
                    return int(parts[0]), int(parts[1])
            except:
                pass
        
        # 预设分辨率
        resolution_map = {
            '4K': (3840, 2160),
            '2K': (2560, 1440),
            '1080P': (1920, 1080),
            '720P': (1280, 720),
            'FHD': (1920, 1080),
            'HD': (1280, 720)
        }
        
        resolution_upper = resolution_str.upper()
        if resolution_upper in resolution_map:
            return resolution_map[resolution_upper]
        
        return None, None
    
    def _log_update_result(self, operation_type: str, result: UpdateResult):
        """记录更新结果"""
        self.logger.info(f"{operation_type}完成:")
        self.logger.info(f"  总处理: {result.total_processed}")
        self.logger.info(f"  新增: {result.new_records}")
        self.logger.info(f"  更新: {result.updated_records}")
        self.logger.info(f"  跳过: {result.skipped_records}")
        self.logger.info(f"  失败: {result.failed_records}")
        self.logger.info(f"  耗时: {result.execution_time:.2f}秒")
        
        if result.errors:
            self.logger.warning(f"  错误数: {len(result.errors)}")
            for error in result.errors[:5]:  # 只显示前5个错误
                self.logger.warning(f"    - {error}")
    
    def smart_update_from_crawler_data(self, wallpapers_data: List['WallpaperData'], 
                                      crawler_run_id: int = None) -> UpdateResult:
        """从爬虫数据智能更新"""
        # 转换为字典格式
        dict_data = []
        for wp in wallpapers_data:
            if hasattr(wp, 'to_dict'):
                dict_data.append(wp.to_dict())
            elif isinstance(wp, dict):
                dict_data.append(wp)
            else:
                # 尝试转换dataclass
                try:
                    from dataclasses import asdict
                    dict_data.append(asdict(wp))
                except:
                    self.logger.error(f"无法转换数据类型: {type(wp)}")
                    continue
        
        # 根据数据量选择更新策略
        if len(dict_data) <= 100:
            return self.incremental_update(dict_data, crawler_run_id)
        else:
            return self.bulk_update(dict_data, crawler_run_id)
    
    def optimize_database(self) -> Dict[str, Any]:
        """优化数据库"""
        start_time = time.time()
        
        try:
            with self.get_connection() as conn:
                # 分析表
                conn.execute('ANALYZE wallpapers')
                
                # 重建索引
                indexes = [
                    'idx_wallpapers_category',
                    'idx_wallpapers_source',
                    'idx_wallpapers_quality',
                    'idx_wallpapers_size',
                    'idx_wallpapers_crawler',
                    'idx_wallpapers_resolution',
                    'idx_wallpapers_created'
                ]
                
                for index in indexes:
                    try:
                        conn.execute(f'REINDEX {index}')
                    except:
                        pass
                
                # 清理无效数据
                cursor = conn.cursor()
                cursor.execute('DELETE FROM wallpapers WHERE image_url IS NULL OR image_url = ""')
                deleted_count = cursor.rowcount
                
                # 更新统计信息
                cursor.execute('SELECT COUNT(*) FROM wallpapers')
                total_count = cursor.fetchone()[0]
                
                conn.commit()
        
        except Exception as e:
            self.logger.error(f"数据库优化失败: {e}")
            return {'success': False, 'error': str(e)}
        
        execution_time = time.time() - start_time
        
        # 重新加载缓存
        self._load_caches()
        
        return {
            'success': True,
            'deleted_invalid_records': deleted_count,
            'total_records': total_count,
            'execution_time': execution_time
        }
    
    def get_update_statistics(self) -> Dict[str, Any]:
        """获取更新统计信息"""
        try:
            with self.get_connection(read_only=True) as conn:
                cursor = conn.cursor()
                
                # 基本统计
                cursor.execute('SELECT COUNT(*) FROM wallpapers')
                total_count = cursor.fetchone()[0]
                
                # 最近更新统计
                cursor.execute('''
                    SELECT COUNT(*) FROM wallpapers 
                    WHERE updated_at > datetime('now', '-1 day')
                ''')
                recent_updates = cursor.fetchone()[0]
                
                # 字段完整性统计
                cursor.execute('''
                    SELECT 
                        COUNT(CASE WHEN title IS NOT NULL AND title != '' THEN 1 END) as has_title,
                        COUNT(CASE WHEN category IS NOT NULL AND category != '' THEN 1 END) as has_category,
                        COUNT(CASE WHEN resolution IS NOT NULL AND resolution != '' THEN 1 END) as has_resolution,
                        COUNT(CASE WHEN width IS NOT NULL AND height IS NOT NULL THEN 1 END) as has_dimensions,
                        COUNT(CASE WHEN quality_score > 0 THEN 1 END) as has_quality
                    FROM wallpapers
                ''')
                completeness = cursor.fetchone()
                
                return {
                    'total_records': total_count,
                    'recent_updates_24h': recent_updates,
                    'cache_size': len(self.url_hash_cache),
                    'field_completeness': {
                        'title': completeness[0] / total_count if total_count > 0 else 0,
                        'category': completeness[1] / total_count if total_count > 0 else 0,
                        'resolution': completeness[2] / total_count if total_count > 0 else 0,
                        'dimensions': completeness[3] / total_count if total_count > 0 else 0,
                        'quality': completeness[4] / total_count if total_count > 0 else 0
                    },
                    'performance_stats': self.performance_stats
                }
        
        except Exception as e:
            self.logger.error(f"获取统计信息失败: {e}")
            return {'error': str(e)}