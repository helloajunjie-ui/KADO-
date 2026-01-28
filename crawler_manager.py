#!/usr/bin/env python3
"""
统一爬虫管理器
管理所有爬虫，提供统一的API接口
自动检测和加载新爬虫
"""
import logging
import sys
import os
import importlib
import importlib.util
import inspect
from datetime import datetime
from typing import List, Dict, Any, Type
from pathlib import Path

# 添加crawler目录到路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'crawler'))

from crawler.base_crawler import CrawlerAPI, WallpaperData, CrawlerResult, BaseCrawler

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('crawler.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

class WallpaperCrawlerManager:
    """壁纸爬虫管理器 - 自动检测和管理所有爬虫"""
    
    def __init__(self):
        self.api = CrawlerAPI()
        self.logger = logging.getLogger("crawler.manager")
        self.crawler_directory = os.path.join(os.path.dirname(__file__), 'crawler')
        self.registered_crawlers = {}
        self._auto_discover_and_register_crawlers()
    
    def _auto_discover_and_register_crawlers(self):
        """自动发现并注册所有爬虫"""
        self.logger.info("开始自动发现爬虫...")
        
        if not os.path.exists(self.crawler_directory):
            self.logger.warning(f"爬虫目录不存在: {self.crawler_directory}")
            return
        
        discovered_count = 0
        
        # 遍历crawler目录下的所有Python文件
        for file_path in Path(self.crawler_directory).glob("*_crawler.py"):
            try:
                crawler_class = self._load_crawler_from_file(file_path)
                if crawler_class:
                    self._register_crawler_class(crawler_class)
                    discovered_count += 1
            except Exception as e:
                self.logger.error(f"加载爬虫文件 {file_path} 失败: {e}")
        
        self.logger.info(f"自动发现并注册了 {discovered_count} 个爬虫")
        self.logger.info(f"已注册爬虫: {list(self.registered_crawlers.keys())}")
    
    def _load_crawler_from_file(self, file_path: Path) -> Type[BaseCrawler]:
        """从文件加载爬虫类"""
        module_name = file_path.stem  # 文件名不含扩展名
        
        try:
            # 动态导入模块
            spec = importlib.util.spec_from_file_location(module_name, file_path)
            module = importlib.util.module_from_spec(spec)
            
            # 添加到sys.modules以支持相对导入
            sys.modules[module_name] = module
            
            # 执行模块
            spec.loader.exec_module(module)
            
            # 查找继承自BaseCrawler的类
            for name, obj in inspect.getmembers(module, inspect.isclass):
                if (obj != BaseCrawler and 
                    issubclass(obj, BaseCrawler) and 
                    obj.__module__ == module_name):
                    
                    # 验证爬虫类是否符合接口规范
                    if self._validate_crawler_class(obj):
                        self.logger.info(f"发现有效爬虫类: {name} 来自 {file_path.name}")
                        return obj
                    else:
                        self.logger.warning(f"爬虫类 {name} 不符合接口规范")
            
        except Exception as e:
            self.logger.error(f"导入模块 {module_name} 失败: {e}")
        
        return None
    
    def _validate_crawler_class(self, crawler_class: Type[BaseCrawler]) -> bool:
        """验证爬虫类是否符合接口规范"""
        try:
            # 检查必需的方法
            required_methods = ['crawl']
            for method_name in required_methods:
                if not hasattr(crawler_class, method_name):
                    self.logger.error(f"爬虫类 {crawler_class.__name__} 缺少必需方法: {method_name}")
                    return False
            
            # 尝试实例化（基本验证）
            try:
                instance = crawler_class()
                if not hasattr(instance, 'name') or not hasattr(instance, 'website'):
                    self.logger.error(f"爬虫类 {crawler_class.__name__} 缺少必需属性: name 或 website")
                    return False
            except Exception as e:
                self.logger.error(f"爬虫类 {crawler_class.__name__} 实例化失败: {e}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"验证爬虫类 {crawler_class.__name__} 时出错: {e}")
            return False
    
    def _register_crawler_class(self, crawler_class: Type[BaseCrawler]):
        """注册爬虫类"""
        try:
            # 实例化爬虫
            crawler_instance = crawler_class()
            crawler_name = crawler_instance.name
            
            # 检查是否已注册
            if crawler_name in self.registered_crawlers:
                self.logger.warning(f"爬虫 {crawler_name} 已存在，跳过注册")
                return
            
            # 注册到API
            self.api.register_crawler(crawler_instance)
            self.registered_crawlers[crawler_name] = {
                'class': crawler_class,
                'instance': crawler_instance,
                'website': crawler_instance.website,
                'registered_at': datetime.now().isoformat()
            }
            
            self.logger.info(f"成功注册爬虫: {crawler_name} ({crawler_instance.website})")
            
        except Exception as e:
            self.logger.error(f"注册爬虫类 {crawler_class.__name__} 失败: {e}")
    
    def refresh_crawlers(self):
        """刷新爬虫列表，检测新增爬虫"""
        self.logger.info("刷新爬虫列表...")
        old_count = len(self.registered_crawlers)
        
        # 重新扫描
        self._auto_discover_and_register_crawlers()
        
        new_count = len(self.registered_crawlers)
        if new_count > old_count:
            self.logger.info(f"发现 {new_count - old_count} 个新爬虫")
        else:
            self.logger.info("没有发现新爬虫")
    
    def get_crawler_info(self) -> Dict[str, Any]:
        """获取爬虫信息"""
        return {
            'total_crawlers': len(self.registered_crawlers),
            'crawlers': {
                name: {
                    'website': info['website'],
                    'registered_at': info['registered_at']
                }
                for name, info in self.registered_crawlers.items()
            }
        }
    
    def validate_crawler_data_format(self, crawler_name: str) -> Dict[str, Any]:
        """验证爬虫数据格式是否符合标准"""
        if crawler_name not in self.registered_crawlers:
            return {'valid': False, 'error': f'爬虫 {crawler_name} 不存在'}
        
        try:
            crawler = self.registered_crawlers[crawler_name]['instance']
            
            # 执行一次小规模测试爬取
            self.logger.info(f"验证爬虫 {crawler_name} 的数据格式...")
            
            # 临时修改爬虫配置以减少测试数据量
            original_categories = getattr(crawler, 'categories', None)
            if hasattr(crawler, 'categories') and isinstance(crawler.categories, (list, dict)):
                if isinstance(crawler.categories, dict):
                    # 只取第一个分类进行测试
                    first_key = list(crawler.categories.keys())[0]
                    crawler.categories = {first_key: crawler.categories[first_key]}
                elif isinstance(crawler.categories, list):
                    crawler.categories = crawler.categories[:1]
            
            # 执行测试爬取
            result = crawler.crawl()
            
            # 恢复原始配置
            if original_categories is not None:
                crawler.categories = original_categories
            
            # 验证结果格式
            validation_result = self._validate_crawler_result(result)
            
            return validation_result
            
        except Exception as e:
            return {
                'valid': False,
                'error': f'验证爬虫 {crawler_name} 时出错: {str(e)}'
            }
    
    def _validate_crawler_result(self, result: CrawlerResult) -> Dict[str, Any]:
        """验证爬虫结果格式"""
        validation_errors = []
        
        # 检查CrawlerResult基本字段
        required_fields = ['crawler_name', 'source_website', 'total_found', 'total_valid', 'wallpapers']
        for field in required_fields:
            if not hasattr(result, field):
                validation_errors.append(f'缺少必需字段: {field}')
        
        # 检查壁纸数据格式
        if hasattr(result, 'wallpapers') and result.wallpapers:
            for i, wallpaper in enumerate(result.wallpapers[:3]):  # 只检查前3个
                if not isinstance(wallpaper, WallpaperData):
                    validation_errors.append(f'壁纸数据 {i} 不是 WallpaperData 类型')
                    continue
                
                # 检查必需字段
                wp_required_fields = ['title', 'image_url', 'category']
                for field in wp_required_fields:
                    if not getattr(wallpaper, field, None):
                        validation_errors.append(f'壁纸数据 {i} 缺少必需字段: {field}')
                
                # 验证数据完整性
                if not wallpaper.validate():
                    validation_errors.append(f'壁纸数据 {i} 验证失败')
        
        return {
            'valid': len(validation_errors) == 0,
            'errors': validation_errors,
            'sample_count': len(result.wallpapers) if hasattr(result, 'wallpapers') else 0,
            'crawler_name': getattr(result, 'crawler_name', 'unknown'),
            'total_found': getattr(result, 'total_found', 0),
            'total_valid': getattr(result, 'total_valid', 0)
        }
    
    def run_single_crawler(self, crawler_name: str, store_to_db: bool = True) -> CrawlerResult:
        """运行单个爬虫"""
        self.logger.info(f"Running single crawler: {crawler_name}")
        
        try:
            result = self.api.run_crawler(crawler_name)
            self._print_result_summary(result)
            
            # 自动存储到数据库
            if store_to_db:
                self._store_result_to_database(result)
            
            return result
        except Exception as e:
            self.logger.error(f"Failed to run crawler {crawler_name}: {e}")
            raise
    
    def run_all_crawlers(self, store_to_db: bool = True) -> List[CrawlerResult]:
        """运行所有爬虫"""
        self.logger.info("Running all crawlers")
        
        results = self.api.run_all_crawlers()
        
        # 自动存储到数据库
        if store_to_db:
            for result in results:
                self._store_result_to_database(result)
        
        # 保存合并结果
        self.api.save_combined_results("all_crawlers_results.json")
        
        # 打印总体统计
        self._print_overall_summary(results)
        
        return results
    
    def _store_result_to_database(self, result: CrawlerResult):
        """将爬虫结果存储到数据库"""
        try:
            # 延迟导入避免循环依赖
            from database.image_repository import ImageRepository
            
            repository = ImageRepository()
            
            # 记录爬虫运行
            crawler_run_id = repository.record_crawler_run(result)
            
            # 存储壁纸数据
            wallpaper_ids = repository.batch_add_wallpapers_from_crawler(
                result.wallpapers, crawler_run_id
            )
            
            self.logger.info(f"Stored {len(wallpaper_ids)} wallpapers to database (run_id: {crawler_run_id})")
            
        except Exception as e:
            self.logger.error(f"Failed to store crawler result to database: {e}")
    
    def get_all_wallpapers(self) -> List[WallpaperData]:
        """获取所有壁纸数据"""
        return self.api.get_all_wallpapers()
    
    def get_crawler_list(self) -> List[str]:
        """获取爬虫列表"""
        return list(self.api.crawlers.keys())
    
    def _print_result_summary(self, result: CrawlerResult):
        """打印单个结果摘要"""
        print(f"\n🕷️  {result.crawler_name} 爬取结果")
        print("=" * 50)
        print(f"✅ 成功获取: {result.total_valid} 张壁纸")
        print(f"📊 发现总数: {result.total_found} 张")
        print(f"📈 成功率: {result.success_rate:.1f}%")
        print(f"⏱️  执行时间: {result.execution_time:.2f}s")
        
        if result.errors:
            print(f"❌ 错误数: {len(result.errors)}")
        
        # 按分类统计
        if result.wallpapers:
            categories = {}
            for wp in result.wallpapers:
                categories[wp.category] = categories.get(wp.category, 0) + 1
            
            print(f"\n📁 分类统计:")
            for category, count in categories.items():
                print(f"   - {category}: {count} 张")
            
            # 显示示例
            print(f"\n📋 壁纸示例:")
            for i, wp in enumerate(result.wallpapers[:3]):
                print(f"   {i+1}. {wp.title[:50]}")
                print(f"      分类: {wp.category}")
                print(f"      分辨率: {wp.resolution}")
                print(f"      大小: {wp.file_size} bytes")
                print(f"      评分: {wp.quality_score:.1f}/10")
                print()
    
    def _print_overall_summary(self, results: List[CrawlerResult]):
        """打印总体摘要"""
        total_wallpapers = sum(r.total_valid for r in results)
        total_found = sum(r.total_found for r in results)
        total_time = sum(r.execution_time for r in results)
        
        print(f"\n🏆 总体爬取结果")
        print("=" * 60)
        print(f"🕷️  运行爬虫: {len(results)} 个")
        print(f"✅ 成功获取: {total_wallpapers} 张壁纸")
        print(f"📊 发现总数: {total_found} 张")
        print(f"📈 总体成功率: {(total_wallpapers/total_found*100):.1f}%")
        print(f"⏱️  总执行时间: {total_time:.2f}s")
        
        # 按爬虫统计
        print(f"\n📊 爬虫统计:")
        for result in results:
            print(f"   - {result.crawler_name}: {result.total_valid} 张 ({result.success_rate:.1f}%)")
        
        # 按分类统计
        all_wallpapers = self.get_all_wallpapers()
        if all_wallpapers:
            categories = {}
            for wp in all_wallpapers:
                categories[wp.category] = categories.get(wp.category, 0) + 1
            
            print(f"\n📁 总分类统计:")
            for category, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
                print(f"   - {category}: {count} 张")
        
        print(f"\n💾 结果已保存到: all_crawlers_results.json")

def main():
    """主函数"""
    print("🚀 壁纸爬虫管理系统 (自动检测版)")
    print("=" * 60)
    
    manager = WallpaperCrawlerManager()
    
    # 显示爬虫信息
    crawler_info = manager.get_crawler_info()
    print(f"📋 发现 {crawler_info['total_crawlers']} 个爬虫:")
    for name, info in crawler_info['crawlers'].items():
        print(f"   - {name}: {info['website']}")
    
    # 检查命令行参数
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "all":
            # 运行所有爬虫
            manager.run_all_crawlers()
        elif command == "refresh":
            # 刷新爬虫列表
            manager.refresh_crawlers()
        elif command == "validate":
            # 验证所有爬虫数据格式
            print("\n🔍 验证爬虫数据格式...")
            for crawler_name in manager.get_crawler_list():
                result = manager.validate_crawler_data_format(crawler_name)
                status = "✅" if result['valid'] else "❌"
                print(f"{status} {crawler_name}: {'通过' if result['valid'] else '失败'}")
                if not result['valid']:
                    for error in result.get('errors', []):
                        print(f"     - {error}")
        elif command in manager.get_crawler_list():
            # 运行指定爬虫
            manager.run_single_crawler(command)
        else:
            print(f"❌ 未知命令: {command}")
            print(f"💡 可用命令:")
            print(f"   - all: 运行所有爬虫")
            print(f"   - refresh: 刷新爬虫列表")
            print(f"   - validate: 验证爬虫数据格式")
            print(f"   - 爬虫名称: {', '.join(manager.get_crawler_list())}")
    else:
        # 默认运行所有爬虫
        print("🔄 运行所有爬虫...")
        manager.run_all_crawlers()

if __name__ == '__main__':
    main()