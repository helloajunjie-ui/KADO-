"""
图片资源库管理
"""
import sqlite3
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Any, Optional
import os

class ImageRepository:
    """图片资源库"""
    
    def __init__(self, db_path: str = 'data/image_repository.db'):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """初始化数据库"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS wallpapers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url_hash TEXT UNIQUE NOT NULL,
                    
                    -- 基本信息
                    title TEXT,
                    image_url TEXT NOT NULL,
                    thumbnail_url TEXT,
                    download_url TEXT,
                    
                    -- 分类和标签
                    category TEXT,
                    subcategory TEXT,
                    tags TEXT,  -- JSON array
                    
                    -- 技术参数
                    resolution TEXT,
                    width INTEGER,
                    height INTEGER,
                    file_size INTEGER,
                    file_format TEXT DEFAULT 'jpg',
                    wallpaper_type TEXT DEFAULT 'static',  -- static/dynamic/video
                    
                    -- 来源信息
                    source_name TEXT NOT NULL,
                    source_website TEXT,
                    source_url TEXT,
                    crawler_name TEXT,
                    crawler_run_id INTEGER,  -- 关联到具体的爬虫运行记录
                    source_id TEXT,  -- 来源网站的原始ID
                    
                    -- 质量和统计
                    quality_score REAL DEFAULT 0.0,
                    view_count INTEGER DEFAULT 0,
                    download_count INTEGER DEFAULT 0,
                    favorite_count INTEGER DEFAULT 0,
                    
                    -- 状态
                    is_downloaded BOOLEAN DEFAULT FALSE,
                    local_path TEXT,
                    is_available BOOLEAN DEFAULT TRUE,
                    
                    -- 扩展字段 (JSON格式存储爬虫特有数据)
                    extra_data TEXT,  -- JSON object
                    
                    -- 时间戳
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    
                    -- 外键约束
                    FOREIGN KEY (crawler_run_id) REFERENCES crawler_runs (id)
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS crawler_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    crawler_name TEXT NOT NULL,
                    source_website TEXT,
                    total_found INTEGER DEFAULT 0,
                    total_valid INTEGER DEFAULT 0,
                    success_rate REAL DEFAULT 0.0,
                    execution_time REAL DEFAULT 0.0,
                    errors TEXT,  -- JSON array
                    run_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS collections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    description TEXT,
                    category TEXT,
                    keywords TEXT,  -- JSON array
                    image_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.execute('''
                CREATE TABLE IF NOT EXISTS collection_images (
                    collection_id INTEGER,
                    image_id INTEGER,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (collection_id, image_id),
                    FOREIGN KEY (collection_id) REFERENCES collections (id),
                    FOREIGN KEY (image_id) REFERENCES wallpapers (id)
                )
            ''')
            
            # 创建索引
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_category ON wallpapers (category)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_source ON wallpapers (source_name)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_quality ON wallpapers (quality_score)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_size ON wallpapers (width, height)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_crawler ON wallpapers (crawler_name)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_crawler_run ON wallpapers (crawler_run_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_source_id ON wallpapers (source_id)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_resolution ON wallpapers (resolution)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_wallpapers_created ON wallpapers (created_at)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_crawler_runs_name ON crawler_runs (crawler_name)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_crawler_runs_time ON crawler_runs (run_at)')
    
    def add_wallpaper_from_crawler(self, wallpaper_data: 'WallpaperData', crawler_run_id: int = None) -> int:
        """
        从爬虫数据添加壁纸到数据库
        
        Args:
            wallpaper_data: WallpaperData对象
            crawler_run_id: 爬虫运行记录ID
        
        Returns:
            壁纸ID
        """
        url_hash = hashlib.md5(wallpaper_data.image_url.encode()).hexdigest()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 检查是否已存在
            cursor.execute('SELECT id FROM wallpapers WHERE url_hash = ?', (url_hash,))
            existing = cursor.fetchone()
            if existing:
                # 更新查看次数和爬虫运行ID
                cursor.execute('''
                    UPDATE wallpapers 
                    SET view_count = view_count + 1, 
                        crawler_run_id = COALESCE(?, crawler_run_id),
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (crawler_run_id, existing[0]))
                return existing[0]
            
            # 解析分辨率
            width, height = self._parse_resolution(wallpaper_data.resolution)
            
            # 准备扩展数据
            extra_data = {}
            if hasattr(wallpaper_data, 'wallpaper_type'):
                extra_data['wallpaper_type'] = wallpaper_data.wallpaper_type
            
            # 提取来源ID（如果URL中包含）
            source_id = self._extract_source_id(wallpaper_data.image_url, wallpaper_data.source_url)
            
            # 插入新壁纸
            cursor.execute('''
                INSERT INTO wallpapers (
                    url_hash, title, image_url, thumbnail_url, download_url,
                    category, tags, resolution, width, height, file_size, file_format,
                    wallpaper_type, source_name, source_website, source_url, crawler_name,
                    crawler_run_id, source_id, quality_score, extra_data, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                url_hash,
                wallpaper_data.title,
                wallpaper_data.image_url,
                wallpaper_data.thumbnail_url,
                wallpaper_data.download_url,
                wallpaper_data.category,
                json.dumps(wallpaper_data.tags, ensure_ascii=False),
                wallpaper_data.resolution,
                width,
                height,
                wallpaper_data.file_size,
                wallpaper_data.file_format,
                wallpaper_data.wallpaper_type,
                wallpaper_data.source_name,
                getattr(wallpaper_data, 'source_website', ''),
                wallpaper_data.source_url,
                wallpaper_data.source_name,  # crawler_name使用source_name
                crawler_run_id,
                source_id,
                wallpaper_data.quality_score,
                json.dumps(extra_data, ensure_ascii=False) if extra_data else None,
                wallpaper_data.created_at
            ))
            
            return cursor.lastrowid
    
    def batch_add_wallpapers_from_crawler(self, wallpapers_data: List['WallpaperData'], crawler_run_id: int = None) -> List[int]:
        """批量添加爬虫壁纸数据"""
        wallpaper_ids = []
        for wallpaper_data in wallpapers_data:
            try:
                wallpaper_id = self.add_wallpaper_from_crawler(wallpaper_data, crawler_run_id)
                wallpaper_ids.append(wallpaper_id)
            except Exception as e:
                print(f"添加壁纸失败 {wallpaper_data.title}: {e}")
        return wallpaper_ids
    
    def _extract_source_id(self, image_url: str, source_url: str = None) -> str:
        """从URL中提取来源ID"""
        import re
        
        # 尝试从图片URL提取ID
        patterns = [
            r'/(\d+)\.(?:jpg|jpeg|png|webp)',  # 文件名中的数字
            r'/(\d+)/',  # 路径中的数字
            r'id[=_](\d+)',  # id参数
            r'wallpaper[_-](\d+)',  # wallpaper_数字
            r'/w/([a-zA-Z0-9]+)',  # wallhaven格式
        ]
        
        for pattern in patterns:
            match = re.search(pattern, image_url)
            if match:
                return match.group(1)
        
        # 尝试从来源URL提取ID
        if source_url:
            for pattern in patterns:
                match = re.search(pattern, source_url)
                if match:
                    return match.group(1)
        
        # 如果都没找到，使用URL的hash作为ID
        return hashlib.md5(image_url.encode()).hexdigest()[:8]
    
    def record_crawler_run(self, crawler_result: 'CrawlerResult') -> int:
        """记录爬虫运行结果"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO crawler_runs (
                    crawler_name, source_website, total_found, total_valid,
                    success_rate, execution_time, errors, run_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                crawler_result.crawler_name,
                crawler_result.source_website,
                crawler_result.total_found,
                crawler_result.total_valid,
                crawler_result.success_rate,
                crawler_result.execution_time,
                json.dumps(crawler_result.errors, ensure_ascii=False),
                crawler_result.created_at
            ))
            return cursor.lastrowid
    
    def _parse_resolution(self, resolution_str: str) -> tuple:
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
        
        # 尝试解析 "1920_1080" 格式
        if '_' in resolution_str:
            try:
                parts = resolution_str.split('_')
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
    
    def search_wallpapers(self, filters: Dict[str, Any], 
                         limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
        """
        搜索壁纸
        
        Args:
            filters: 搜索过滤条件
                - category: 分类
                - crawler_name: 爬虫名称
                - min_width, max_width: 宽度范围
                - min_height, max_height: 高度范围
                - min_quality: 最小质量分数
                - resolution: 分辨率
                - file_format: 文件格式
                - wallpaper_type: 壁纸类型
                - keywords: 关键词列表
                - has_thumbnail: 是否有缩略图
            limit: 返回数量限制
            offset: 偏移量
        
        Returns:
            壁纸列表
        """
        query = 'SELECT * FROM wallpapers WHERE is_available = 1'
        params = []
        
        # 构建查询条件
        if 'category' in filters and filters['category']:
            query += ' AND category = ?'
            params.append(filters['category'])
        
        if 'crawler_name' in filters and filters['crawler_name']:
            query += ' AND crawler_name = ?'
            params.append(filters['crawler_name'])
        
        if 'min_width' in filters and filters['min_width']:
            query += ' AND width >= ?'
            params.append(filters['min_width'])
        
        if 'max_width' in filters and filters['max_width']:
            query += ' AND width <= ?'
            params.append(filters['max_width'])
        
        if 'min_height' in filters and filters['min_height']:
            query += ' AND height >= ?'
            params.append(filters['min_height'])
        
        if 'max_height' in filters and filters['max_height']:
            query += ' AND height <= ?'
            params.append(filters['max_height'])
        
        if 'min_quality' in filters and filters['min_quality']:
            query += ' AND quality_score >= ?'
            params.append(filters['min_quality'])
        
        if 'resolution' in filters and filters['resolution']:
            query += ' AND resolution LIKE ?'
            params.append(f'%{filters["resolution"]}%')
        
        if 'file_format' in filters and filters['file_format']:
            query += ' AND file_format = ?'
            params.append(filters['file_format'])
        
        if 'wallpaper_type' in filters and filters['wallpaper_type']:
            query += ' AND wallpaper_type = ?'
            params.append(filters['wallpaper_type'])
        
        if 'crawler_run_id' in filters and filters['crawler_run_id']:
            query += ' AND crawler_run_id = ?'
            params.append(filters['crawler_run_id'])
        
        if 'source_id' in filters and filters['source_id']:
            query += ' AND source_id = ?'
            params.append(filters['source_id'])
        
        if 'has_thumbnail' in filters:
            if filters['has_thumbnail']:
                query += ' AND thumbnail_url IS NOT NULL AND thumbnail_url != ""'
            else:
                query += ' AND (thumbnail_url IS NULL OR thumbnail_url = "")'
        
        # 横竖屏筛选
        if 'orientation' in filters and filters['orientation']:
            orientation = filters['orientation']
            if orientation == 'landscape':
                # 横屏：宽度大于高度
                query += ' AND width > height AND width IS NOT NULL AND height IS NOT NULL'
            elif orientation == 'portrait':
                # 竖屏：高度大于宽度
                query += ' AND height > width AND width IS NOT NULL AND height IS NOT NULL'
            elif orientation == 'square':
                # 方形：宽高比接近1:1 (0.9-1.1之间)
                query += ' AND width IS NOT NULL AND height IS NOT NULL AND ABS(CAST(width AS FLOAT)/height - 1.0) <= 0.1'
        
        if 'keywords' in filters and filters['keywords']:
            # 关键词搜索
            keyword_conditions = []
            for keyword in filters['keywords']:
                keyword_conditions.append('(tags LIKE ? OR title LIKE ? OR category LIKE ?)')
                params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
            
            if keyword_conditions:
                query += ' AND (' + ' OR '.join(keyword_conditions) + ')'
        
        # 排序
        order_by = filters.get('order_by', 'quality_score DESC, created_at DESC')
        query += f' ORDER BY {order_by}'
        
        # 分页
        query += ' LIMIT ? OFFSET ?'
        params.extend([limit, offset])
        
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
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
            
            return results
    
    def get_wallpaper_by_id(self, wallpaper_id: int) -> Optional[Dict[str, Any]]:
        """根据ID获取壁纸"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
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
                return wallpaper_data
        
        return None
    
    def get_crawler_statistics(self) -> Dict[str, Any]:
        """获取爬虫统计信息"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 按爬虫统计壁纸数量
            cursor.execute('''
                SELECT crawler_name, COUNT(*) as count, 
                       AVG(quality_score) as avg_quality,
                       MAX(created_at) as last_crawl
                FROM wallpapers 
                WHERE crawler_name IS NOT NULL
                GROUP BY crawler_name
                ORDER BY count DESC
            ''')
            crawler_stats = []
            for row in cursor.fetchall():
                crawler_stats.append({
                    'crawler_name': row[0],
                    'wallpaper_count': row[1],
                    'avg_quality': round(row[2], 2) if row[2] else 0,
                    'last_crawl': row[3]
                })
            
            # 最近的爬虫运行记录
            cursor.execute('''
                SELECT * FROM crawler_runs 
                ORDER BY run_at DESC 
                LIMIT 10
            ''')
            recent_runs = []
            for row in cursor.fetchall():
                recent_runs.append({
                    'id': row[0],
                    'crawler_name': row[1],
                    'source_website': row[2],
                    'total_found': row[3],
                    'total_valid': row[4],
                    'success_rate': row[5],
                    'execution_time': row[6],
                    'errors': json.loads(row[7] or '[]'),
                    'run_at': row[8]
                })
            
            return {
                'crawler_stats': crawler_stats,
                'recent_runs': recent_runs
            }
    
    def update_download_status(self, image_id: int, local_path: str):
        """更新下载状态"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                UPDATE images 
                SET is_downloaded = TRUE, local_path = ?, download_count = download_count + 1,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (local_path, image_id))
    
    def increment_view_count(self, image_id: int):
        """增加查看次数"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                UPDATE images 
                SET view_count = view_count + 1, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (image_id,))
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 总壁纸数
            cursor.execute('SELECT COUNT(*) FROM wallpapers WHERE is_available = 1')
            total_wallpapers = cursor.fetchone()[0]
            
            # 按来源统计
            cursor.execute('SELECT source_name, COUNT(*) FROM wallpapers WHERE is_available = 1 GROUP BY source_name')
            by_source = dict(cursor.fetchall())
            
            # 按分类统计
            cursor.execute('SELECT category, COUNT(*) FROM wallpapers WHERE is_available = 1 AND category IS NOT NULL GROUP BY category')
            by_category = dict(cursor.fetchall())
            
            # 按爬虫统计
            cursor.execute('SELECT crawler_name, COUNT(*) FROM wallpapers WHERE is_available = 1 AND crawler_name IS NOT NULL GROUP BY crawler_name')
            by_crawler = dict(cursor.fetchall())
            
            # 按分辨率统计
            cursor.execute('SELECT resolution, COUNT(*) FROM wallpapers WHERE is_available = 1 AND resolution IS NOT NULL GROUP BY resolution ORDER BY COUNT(*) DESC LIMIT 10')
            by_resolution = dict(cursor.fetchall())
            
            # 按文件格式统计
            cursor.execute('SELECT file_format, COUNT(*) FROM wallpapers WHERE is_available = 1 GROUP BY file_format')
            by_format = dict(cursor.fetchall())
            
            # 已下载统计
            cursor.execute('SELECT COUNT(*) FROM wallpapers WHERE is_downloaded = 1')
            downloaded_count = cursor.fetchone()[0]
            
            # 质量分布
            cursor.execute('''
                SELECT 
                    CASE 
                        WHEN quality_score >= 8 THEN 'excellent'
                        WHEN quality_score >= 6 THEN 'good'
                        WHEN quality_score >= 4 THEN 'average'
                        ELSE 'low'
                    END as quality_level,
                    COUNT(*)
                FROM wallpapers 
                WHERE is_available = 1
                GROUP BY quality_level
            ''')
            quality_distribution = dict(cursor.fetchall())
            
            # 文件大小分布
            cursor.execute('''
                SELECT 
                    CASE 
                        WHEN file_size >= 5000000 THEN '5MB+'
                        WHEN file_size >= 2000000 THEN '2-5MB'
                        WHEN file_size >= 1000000 THEN '1-2MB'
                        WHEN file_size >= 500000 THEN '500KB-1MB'
                        ELSE '<500KB'
                    END as size_range,
                    COUNT(*)
                FROM wallpapers 
                WHERE is_available = 1 AND file_size IS NOT NULL
                GROUP BY size_range
            ''')
            size_distribution = dict(cursor.fetchall())
            
            return {
                'total_wallpapers': total_wallpapers,
                'downloaded_wallpapers': downloaded_count,
                'by_source': by_source,
                'by_category': by_category,
                'by_crawler': by_crawler,
                'by_resolution': by_resolution,
                'by_format': by_format,
                'quality_distribution': quality_distribution,
                'size_distribution': size_distribution
            }
    
    def create_collection(self, name: str, description: str = '', 
                         category: str = '', keywords: List[str] = None) -> int:
        """创建图片集合"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO collections (name, description, category, keywords)
                VALUES (?, ?, ?, ?)
            ''', (name, description, category, json.dumps(keywords or [])))
            return cursor.lastrowid
    
    def add_to_collection(self, collection_id: int, image_ids: List[int]):
        """将图片添加到集合"""
        with sqlite3.connect(self.db_path) as conn:
            for image_id in image_ids:
                try:
                    conn.execute('''
                        INSERT OR IGNORE INTO collection_images (collection_id, image_id)
                        VALUES (?, ?)
                    ''', (collection_id, image_id))
                except:
                    pass
            
            # 更新集合图片数量
            conn.execute('''
                UPDATE collections 
                SET image_count = (
                    SELECT COUNT(*) FROM collection_images 
                    WHERE collection_id = ?
                )
                WHERE id = ?
            ''', (collection_id, collection_id))
    
    def get_display_fields(self, wallpaper_data: Dict[str, Any]) -> Dict[str, Any]:
        """获取用于显示的字段，过滤空值"""
        display_data = {}
        
        # 基本显示字段
        basic_fields = {
            'id': '编号',
            'title': '标题',
            'category': '分类',
            'resolution': '分辨率',
            'file_size': '文件大小',
            'file_format': '格式',
            'quality_score': '质量评分',
            'source_name': '来源',
            'crawler_name': '爬虫'
        }
        
        for field, label in basic_fields.items():
            value = wallpaper_data.get(field)
            if value is not None and value != '' and value != 0:
                if field == 'file_size' and isinstance(value, int):
                    # 格式化文件大小
                    if value >= 1024*1024:
                        display_data[label] = f"{value/(1024*1024):.1f} MB"
                    elif value >= 1024:
                        display_data[label] = f"{value/1024:.1f} KB"
                    else:
                        display_data[label] = f"{value} B"
                elif field == 'quality_score' and isinstance(value, (int, float)):
                    display_data[label] = f"{value:.1f}/10"
                else:
                    display_data[label] = value
        
        # 处理标签
        tags = wallpaper_data.get('tags', [])
        if tags and isinstance(tags, list):
            display_data['标签'] = ', '.join(tags)
        
        # 处理尺寸信息
        width = wallpaper_data.get('width')
        height = wallpaper_data.get('height')
        if width and height:
            display_data['尺寸'] = f"{width} × {height}"
        
        # 处理URL信息
        urls = {}
        if wallpaper_data.get('image_url'):
            urls['原图'] = wallpaper_data['image_url']
        if wallpaper_data.get('thumbnail_url') and wallpaper_data['thumbnail_url'] != wallpaper_data.get('image_url'):
            urls['缩略图'] = wallpaper_data['thumbnail_url']
        if wallpaper_data.get('source_url'):
            urls['来源页面'] = wallpaper_data['source_url']
        
        if urls:
            display_data['链接'] = urls
        
        # 处理扩展数据
        extra_data = wallpaper_data.get('extra_data', {})
        if extra_data and isinstance(extra_data, dict):
            for key, value in extra_data.items():
                if value is not None and value != '':
                    display_data[f'扩展_{key}'] = value
        
        return display_data