"""
数据库管理
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import contextmanager
from database.models import ImageRecord, CrawlTask, ImageStatus, ImageQuality
from utils.logger import setup_logger
from config import BASE_DIR
import os

class DatabaseManager:
    """数据库管理器"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = os.path.join(BASE_DIR, 'data', 'crawler.db')
        
        self.db_path = db_path
        self.logger = setup_logger('database')
        
        # 确保数据目录存在
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # 初始化数据库
        self._init_database()
    
    def _init_database(self):
        """初始化数据库表"""
        with self.get_connection() as conn:
            # 创建图片记录表
            conn.execute('''
                CREATE TABLE IF NOT EXISTS images (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    source_url TEXT,
                    filename TEXT,
                    filepath TEXT,
                    file_size INTEGER DEFAULT 0,
                    width INTEGER DEFAULT 0,
                    height INTEGER DEFAULT 0,
                    format TEXT,
                    hash_md5 TEXT,
                    category TEXT DEFAULT 'default',
                    tags TEXT,
                    status TEXT DEFAULT 'pending',
                    quality TEXT DEFAULT 'medium',
                    download_time TEXT,
                    created_time TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}'
                )
            ''')
            
            # 创建爬取任务表
            conn.execute('''
                CREATE TABLE IF NOT EXISTS crawl_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    target_url TEXT NOT NULL,
                    crawler_type TEXT DEFAULT 'web',
                    category TEXT DEFAULT 'default',
                    max_pages INTEGER DEFAULT 10,
                    max_images INTEGER DEFAULT 1000,
                    status TEXT DEFAULT 'pending',
                    progress INTEGER DEFAULT 0,
                    total_found INTEGER DEFAULT 0,
                    total_downloaded INTEGER DEFAULT 0,
                    config TEXT DEFAULT '{}',
                    created_time TEXT NOT NULL,
                    started_time TEXT,
                    completed_time TEXT,
                    error_message TEXT DEFAULT ''
                )
            ''')
            
            # 创建索引
            conn.execute('CREATE INDEX IF NOT EXISTS idx_images_hash ON images(hash_md5)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_images_category ON images(category)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_images_status ON images(status)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_tasks_status ON crawl_tasks(status)')
            
            conn.commit()
            self.logger.info("数据库初始化完成")
    
    @contextmanager
    def get_connection(self):
        """获取数据库连接上下文管理器"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # 使结果可以按列名访问
        try:
            yield conn
        finally:
            conn.close()
    
    # 图片记录相关方法
    def add_image_record(self, record: ImageRecord) -> int:
        """添加图片记录"""
        with self.get_connection() as conn:
            cursor = conn.execute('''
                INSERT OR REPLACE INTO images 
                (url, source_url, filename, filepath, file_size, width, height, 
                 format, hash_md5, category, tags, status, quality, 
                 download_time, created_time, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                record.url, record.source_url, record.filename, record.filepath,
                record.file_size, record.width, record.height, record.format,
                record.hash_md5, record.category, ','.join(record.tags),
                record.status.value, record.quality.value,
                record.download_time.isoformat() if record.download_time else None,
                record.created_time.isoformat(), json.dumps(record.metadata)
            ))
            conn.commit()
            return cursor.lastrowid
    
    def get_image_record(self, image_id: int) -> Optional[ImageRecord]:
        """获取图片记录"""
        with self.get_connection() as conn:
            row = conn.execute('SELECT * FROM images WHERE id = ?', (image_id,)).fetchone()
            if row:
                return self._row_to_image_record(row)
            return None
    
    def get_images_by_category(self, category: str, limit: int = 100) -> List[ImageRecord]:
        """按分类获取图片记录"""
        with self.get_connection() as conn:
            rows = conn.execute(
                'SELECT * FROM images WHERE category = ? ORDER BY created_time DESC LIMIT ?',
                (category, limit)
            ).fetchall()
            return [self._row_to_image_record(row) for row in rows]
    
    def get_images_by_status(self, status: ImageStatus, limit: int = 100) -> List[ImageRecord]:
        """按状态获取图片记录"""
        with self.get_connection() as conn:
            rows = conn.execute(
                'SELECT * FROM images WHERE status = ? ORDER BY created_time DESC LIMIT ?',
                (status.value, limit)
            ).fetchall()
            return [self._row_to_image_record(row) for row in rows]
    
    def update_image_status(self, image_id: int, status: ImageStatus, **kwargs):
        """更新图片状态"""
        updates = ['status = ?']
        values = [status.value]
        
        for key, value in kwargs.items():
            if key in ['filepath', 'file_size', 'width', 'height', 'format', 'hash_md5']:
                updates.append(f'{key} = ?')
                values.append(value)
        
        if status == ImageStatus.SUCCESS:
            updates.append('download_time = ?')
            values.append(datetime.now().isoformat())
        
        values.append(image_id)
        
        with self.get_connection() as conn:
            conn.execute(
                f'UPDATE images SET {", ".join(updates)} WHERE id = ?',
                values
            )
            conn.commit()
    
    def check_duplicate_hash(self, hash_md5: str) -> bool:
        """检查是否存在重复的哈希值"""
        with self.get_connection() as conn:
            result = conn.execute(
                'SELECT COUNT(*) FROM images WHERE hash_md5 = ? AND status = ?',
                (hash_md5, ImageStatus.SUCCESS.value)
            ).fetchone()
            return result[0] > 0
    
    # 爬取任务相关方法
    def add_crawl_task(self, task: CrawlTask) -> int:
        """添加爬取任务"""
        with self.get_connection() as conn:
            cursor = conn.execute('''
                INSERT INTO crawl_tasks 
                (name, target_url, crawler_type, category, max_pages, max_images,
                 status, progress, total_found, total_downloaded, config, created_time,
                 started_time, completed_time, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                task.name, task.target_url, task.crawler_type, task.category,
                task.max_pages, task.max_images, task.status, task.progress,
                task.total_found, task.total_downloaded, json.dumps(task.config),
                task.created_time.isoformat(),
                task.started_time.isoformat() if task.started_time else None,
                task.completed_time.isoformat() if task.completed_time else None,
                task.error_message
            ))
            conn.commit()
            return cursor.lastrowid
    
    def update_task_progress(self, task_id: int, progress: int, **kwargs):
        """更新任务进度"""
        updates = ['progress = ?']
        values = [progress]
        
        for key, value in kwargs.items():
            if key in ['status', 'total_found', 'total_downloaded', 'error_message']:
                updates.append(f'{key} = ?')
                values.append(value)
        
        values.append(task_id)
        
        with self.get_connection() as conn:
            conn.execute(
                f'UPDATE crawl_tasks SET {", ".join(updates)} WHERE id = ?',
                values
            )
            conn.commit()
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self.get_connection() as conn:
            # 图片统计
            image_stats = {}
            for status in ImageStatus:
                count = conn.execute(
                    'SELECT COUNT(*) FROM images WHERE status = ?',
                    (status.value,)
                ).fetchone()[0]
                image_stats[status.value] = count
            
            # 分类统计
            category_stats = {}
            rows = conn.execute('''
                SELECT category, COUNT(*) as count 
                FROM images 
                WHERE status = 'success'
                GROUP BY category
            ''').fetchall()
            for row in rows:
                category_stats[row[0]] = row[1]
            
            # 任务统计
            task_stats = {}
            rows = conn.execute('''
                SELECT status, COUNT(*) as count 
                FROM crawl_tasks 
                GROUP BY status
            ''').fetchall()
            for row in rows:
                task_stats[row[0]] = row[1]
            
            return {
                'images': image_stats,
                'categories': category_stats,
                'tasks': task_stats,
                'total_images': sum(image_stats.values()),
                'successful_images': image_stats.get('success', 0)
            }
    
    def _row_to_image_record(self, row) -> ImageRecord:
        """将数据库行转换为ImageRecord对象"""
        return ImageRecord(
            id=row['id'],
            url=row['url'],
            source_url=row['source_url'] or '',
            filename=row['filename'] or '',
            filepath=row['filepath'] or '',
            file_size=row['file_size'] or 0,
            width=row['width'] or 0,
            height=row['height'] or 0,
            format=row['format'] or '',
            hash_md5=row['hash_md5'] or '',
            category=row['category'] or 'default',
            tags=row['tags'].split(',') if row['tags'] else [],
            status=ImageStatus(row['status']),
            quality=ImageQuality(row['quality']),
            download_time=datetime.fromisoformat(row['download_time']) if row['download_time'] else None,
            created_time=datetime.fromisoformat(row['created_time']),
            metadata=json.loads(row['metadata']) if row['metadata'] else {}
        )