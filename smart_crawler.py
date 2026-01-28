#!/usr/bin/env python3
"""
智能爬虫系统
实现按需加载和智能更新机制
"""
import time
import threading
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import json
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from crawler_manager import WallpaperCrawlerManager
from database.image_repository import ImageRepository

@dataclass
class SmartCrawlSession:
    """智能爬取会话"""
    session_id: str
    crawler_name: str
    current_page: int = 1
    images_per_page: int = 20
    total_fetched: int = 0
    max_pages_per_batch: int = 3
    last_fetch_time: Optional[datetime] = None
    is_active: bool = True
    user_requested: bool = False

class SmartCrawler:
    """智能爬虫系统"""
    
    def __init__(self):
        self.manager = WallpaperCrawlerManager()
        self.repository = ImageRepository()
        self.logger = logging.getLogger("smart.crawler")
        
        # 会话管理
        self.active_sessions: Dict[str, SmartCrawlSession] = {}
        self.crawler_queue = []
        self.current_crawler_index = 0
        
        # 配置
        self.config = {
            'initial_batch_size': 40,      # 初始加载图片数
            'user_batch_size': 20,         # 用户请求时的批次大小
            'max_concurrent_sessions': 2,   # 最大并发会话数
            'session_timeout': 1800,       # 会话超时时间(秒)
            'auto_refresh_interval': 3600,  # 自动刷新间隔(秒)
            'min_images_threshold': 100,    # 最小图片阈值
        }
        
        self._initialize_crawler_queue()
    
    def _initialize_crawler_queue(self):
        """初始化爬虫队列"""
        self.crawler_queue = self.manager.get_crawler_list()
        self.logger.info(f"初始化爬虫队列: {self.crawler_queue}")
    
    def start_initial_crawl(self) -> Dict[str, Any]:
        """启动初始爬取"""
        self.logger.info("🚀 启动智能初始爬取")
        
        # 检查数据库中的图片数量
        stats = self.repository.get_statistics()
        current_count = stats['total_wallpapers']
        
        if current_count >= self.config['min_images_threshold']:
            self.logger.info(f"数据库已有 {current_count} 张图片，跳过初始爬取")
            return {
                'status': 'skipped',
                'reason': 'sufficient_images',
                'current_count': current_count
            }
        
        # 创建初始爬取会话
        session_id = f"initial_{int(time.time())}"
        crawler_name = self._get_next_crawler()
        
        session = SmartCrawlSession(
            session_id=session_id,
            crawler_name=crawler_name,
            images_per_page=self.config['initial_batch_size'] // 2,
            max_pages_per_batch=2
        )
        
        self.active_sessions[session_id] = session
        
        # 异步执行爬取
        threading.Thread(
            target=self._execute_smart_crawl,
            args=(session,),
            daemon=True
        ).start()
        
        return {
            'status': 'started',
            'session_id': session_id,
            'crawler_name': crawler_name,
            'expected_images': self.config['initial_batch_size']
        }
    
    def request_more_images(self, user_trigger: bool = True) -> Dict[str, Any]:
        """请求更多图片（用户下拉触发）"""
        self.logger.info(f"📱 用户请求更多图片 (trigger: {user_trigger})")
        
        # 创建用户请求会话
        session_id = f"user_{int(time.time())}"
        crawler_name = self._get_next_crawler()
        
        session = SmartCrawlSession(
            session_id=session_id,
            crawler_name=crawler_name,
            images_per_page=self.config['user_batch_size'] // 2,
            max_pages_per_batch=2,
            user_requested=user_trigger
        )
        
        # 检查并发限制
        if len(self.active_sessions) >= self.config['max_concurrent_sessions']:
            self._cleanup_old_sessions()
        
        self.active_sessions[session_id] = session
        
        # 异步执行爬取
        threading.Thread(
            target=self._execute_smart_crawl,
            args=(session,),
            daemon=True
        ).start()
        
        return {
            'status': 'started',
            'session_id': session_id,
            'crawler_name': crawler_name,
            'expected_images': self.config['user_batch_size']
        }
    
    def _get_next_crawler(self) -> str:
        """获取下一个爬虫（轮换机制）"""
        if not self.crawler_queue:
            self._initialize_crawler_queue()
        
        crawler_name = self.crawler_queue[self.current_crawler_index]
        self.current_crawler_index = (self.current_crawler_index + 1) % len(self.crawler_queue)
        
        return crawler_name
    
    def _execute_smart_crawl(self, session: SmartCrawlSession):
        """执行智能爬取"""
        self.logger.info(f"开始智能爬取会话: {session.session_id}")
        
        try:
            session.last_fetch_time = datetime.now()
            
            # 获取爬虫实例
            crawler = self.manager.registered_crawlers[session.crawler_name]['instance']
            
            # 重置爬虫状态
            crawler.wallpapers = []
            crawler.errors = []
            crawler.should_stop = False
            
            # 设置限制参数
            original_max_wallpapers = getattr(crawler, 'max_wallpapers_per_run', 50)
            crawler.max_wallpapers_per_run = session.images_per_page * session.max_pages_per_batch
            
            # 限制分类数量
            self._limit_crawler_categories(crawler, session.max_pages_per_batch)
            
            # 执行爬取
            result = crawler.crawl()
            
            # 恢复原始设置
            crawler.max_wallpapers_per_run = original_max_wallpapers
            
            # 存储结果
            if result.wallpapers:
                crawler_run_id = self.repository.record_crawler_run(result)
                wallpaper_ids = self.repository.batch_add_wallpapers_from_crawler(
                    result.wallpapers, crawler_run_id
                )
                
                session.total_fetched = len(wallpaper_ids)
                self.logger.info(f"✅ 会话 {session.session_id} 完成，获取 {len(wallpaper_ids)} 张图片")
            else:
                self.logger.warning(f"⚠️  会话 {session.session_id} 未获取到图片")
            
        except Exception as e:
            self.logger.error(f"❌ 会话 {session.session_id} 执行失败: {e}")
        
        finally:
            # 标记会话完成
            session.is_active = False
    
    def _limit_crawler_categories(self, crawler, max_categories: int):
        """限制爬虫的分类数量"""
        if hasattr(crawler, 'categories'):
            if isinstance(crawler.categories, dict):
                # 只取前N个分类
                items = list(crawler.categories.items())[:max_categories]
                crawler.categories = dict(items)
            elif isinstance(crawler.categories, list):
                # 只取前N个分类
                crawler.categories = crawler.categories[:max_categories]
        
        # 对于特殊的搜索配置
        if hasattr(crawler, 'search_configs'):
            crawler.search_configs = crawler.search_configs[:max_categories]
    
    def _cleanup_old_sessions(self):
        """清理旧会话"""
        now = datetime.now()
        timeout = timedelta(seconds=self.config['session_timeout'])
        
        to_remove = []
        for session_id, session in self.active_sessions.items():
            if (not session.is_active and 
                session.last_fetch_time and 
                now - session.last_fetch_time > timeout):
                to_remove.append(session_id)
        
        for session_id in to_remove:
            del self.active_sessions[session_id]
            self.logger.info(f"清理过期会话: {session_id}")
    
    def get_session_status(self, session_id: str = None) -> Dict[str, Any]:
        """获取会话状态"""
        if session_id:
            session = self.active_sessions.get(session_id)
            if session:
                return {
                    'session_id': session.session_id,
                    'crawler_name': session.crawler_name,
                    'current_page': session.current_page,
                    'total_fetched': session.total_fetched,
                    'is_active': session.is_active,
                    'last_fetch_time': session.last_fetch_time.isoformat() if session.last_fetch_time else None
                }
            return {'error': 'Session not found'}
        
        # 返回所有会话状态
        return {
            'active_sessions': len(self.active_sessions),
            'sessions': {
                sid: {
                    'crawler_name': s.crawler_name,
                    'total_fetched': s.total_fetched,
                    'is_active': s.is_active
                }
                for sid, s in self.active_sessions.items()
            }
        }
    
    def get_recent_images(self, limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
        """获取最近的图片"""
        filters = {'order_by': 'created_at DESC'}
        return self.repository.search_wallpapers(filters, limit=limit, offset=offset)
    
    def check_auto_refresh_needed(self) -> bool:
        """检查是否需要自动刷新"""
        stats = self.repository.get_statistics()
        
        # 检查最近是否有新图片
        recent_images = self.get_recent_images(limit=1)
        if not recent_images:
            return True
        
        last_image_time = datetime.fromisoformat(recent_images[0]['created_at'])
        time_since_last = datetime.now() - last_image_time
        
        return time_since_last.total_seconds() > self.config['auto_refresh_interval']
    
    def auto_refresh_if_needed(self) -> Dict[str, Any]:
        """如果需要则自动刷新"""
        if self.check_auto_refresh_needed():
            self.logger.info("🔄 触发自动刷新")
            return self.request_more_images(user_trigger=False)
        
        return {'status': 'not_needed'}

class SmartCrawlerAPI:
    """智能爬虫API接口"""
    
    def __init__(self):
        self.smart_crawler = SmartCrawler()
        self.logger = logging.getLogger("smart.crawler.api")
    
    def initialize(self) -> Dict[str, Any]:
        """初始化系统"""
        self.logger.info("🎯 初始化智能爬虫系统")
        
        # 启动初始爬取
        result = self.smart_crawler.start_initial_crawl()
        
        # 获取当前图片数量
        recent_images = self.smart_crawler.get_recent_images(limit=20)
        
        return {
            'initialization': result,
            'current_images_count': len(recent_images),
            'recent_images': recent_images[:10]  # 返回前10张作为预览
        }
    
    def load_more(self) -> Dict[str, Any]:
        """加载更多图片（用户下拉触发）"""
        self.logger.info("📱 用户触发加载更多")
        
        # 请求更多图片
        result = self.smart_crawler.request_more_images(user_trigger=True)
        
        # 等待一小段时间让爬虫开始工作
        time.sleep(2)
        
        # 返回最新的图片
        recent_images = self.smart_crawler.get_recent_images(limit=20)
        
        return {
            'crawl_request': result,
            'new_images': recent_images
        }
    
    def get_images(self, page: int = 1, per_page: int = 20) -> Dict[str, Any]:
        """获取图片列表"""
        offset = (page - 1) * per_page
        images = self.smart_crawler.get_recent_images(limit=per_page, offset=offset)
        
        # 检查是否需要自动刷新
        auto_refresh = self.smart_crawler.auto_refresh_if_needed()
        
        return {
            'images': images,
            'page': page,
            'per_page': per_page,
            'has_more': len(images) == per_page,
            'auto_refresh': auto_refresh
        }
    
    def get_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        stats = self.smart_crawler.repository.get_statistics()
        sessions = self.smart_crawler.get_session_status()
        
        return {
            'database_stats': stats,
            'crawler_sessions': sessions,
            'system_status': 'running'
        }

def main():
    """主函数"""
    # 配置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('smart_crawler.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    api = SmartCrawlerAPI()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "init":
            # 初始化系统
            result = api.initialize()
            print("🎯 智能爬虫系统初始化结果:")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        elif command == "load":
            # 加载更多
            result = api.load_more()
            print("📱 加载更多图片结果:")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        elif command == "images":
            # 获取图片
            page = int(sys.argv[2]) if len(sys.argv) > 2 else 1
            result = api.get_images(page=page)
            print(f"🖼️  第 {page} 页图片 ({len(result['images'])} 张):")
            for i, img in enumerate(result['images'], 1):
                print(f"  {i}. {img.get('title', 'Unknown')} - {img.get('category', 'Unknown')}")
        
        elif command == "status":
            # 获取状态
            result = api.get_status()
            print("📊 系统状态:")
            print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
        
        else:
            print("❌ 未知命令")
            print("💡 可用命令:")
            print("   - init: 初始化系统")
            print("   - load: 加载更多图片")
            print("   - images [页码]: 获取图片列表")
            print("   - status: 获取系统状态")
    else:
        # 默认初始化
        result = api.initialize()
        print("🎯 智能爬虫系统已初始化")
        print(f"当前图片数量: {result['current_images_count']}")

if __name__ == '__main__':
    main()