#!/usr/bin/env python3
"""
KADO壁纸聚合系统 - 爬虫测试工具
提供爬虫功能测试、性能测试和调试功能
"""
import sys
import os
import time
import json
import logging
from datetime import datetime
from typing import Dict, Any, List
import argparse

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from crawler_manager import WallpaperCrawlerManager

class CrawlerTester:
    """爬虫测试器"""
    
    def __init__(self):
        self.manager = WallpaperCrawlerManager()
        self.setup_logging()
    
    def setup_logging(self):
        """设置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('crawler_test.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger("crawler.tester")
    
    def test_single_crawler(self, crawler_name: str, debug: bool = False) -> Dict[str, Any]:
        """测试单个爬虫"""
        print(f"🧪 测试爬虫: {crawler_name}")
        print("=" * 50)
        
        if debug:
            logging.getLogger().setLevel(logging.DEBUG)
        
        start_time = time.time()
        
        try:
            # 执行爬取
            result = self.manager.crawl_wallpapers(crawler_name)
            
            execution_time = time.time() - start_time
            
            # 分析结果
            test_result = {
                'crawler_name': crawler_name,
                'success': True,
                'execution_time': execution_time,
                'total_found': result.total_found,
                'total_valid': result.total_valid,
                'error_count': len(result.errors),
                'errors': result.errors[:5],  # 只保留前5个错误
                'sample_wallpapers': result.wallpapers[:3],  # 样本数据
                'timestamp': datetime.now().isoformat()
            }
            
            # 显示结果
            self._display_test_result(test_result)
            
            return test_result
            
        except Exception as e:
            execution_time = time.time() - start_time
            
            test_result = {
                'crawler_name': crawler_name,
                'success': False,
                'execution_time': execution_time,
                'error': str(e),
                'timestamp': datetime.now().isoformat()
            }
            
            print(f"❌ 测试失败: {e}")
            return test_result
    
    def test_all_crawlers(self, debug: bool = False) -> Dict[str, Any]:
        """测试所有爬虫"""
        print("🧪 测试所有爬虫")
        print("=" * 50)
        
        crawler_list = self.manager.get_crawler_list()
        results = {}
        summary = {
            'total_crawlers': len(crawler_list),
            'successful_crawlers': 0,
            'failed_crawlers': 0,
            'total_wallpapers': 0,
            'total_errors': 0,
            'start_time': datetime.now().isoformat()
        }
        
        for crawler_name in crawler_list:
            print(f"\n📋 测试 {crawler_name}...")
            
            result = self.test_single_crawler(crawler_name, debug=debug)
            results[crawler_name] = result
            
            if result['success']:
                summary['successful_crawlers'] += 1
                summary['total_wallpapers'] += result.get('total_valid', 0)
                summary['total_errors'] += result.get('error_count', 0)
            else:
                summary['failed_crawlers'] += 1
            
            # 爬虫间延迟
            time.sleep(2)
        
        summary['end_time'] = datetime.now().isoformat()
        
        # 显示总结
        self._display_summary(summary, results)
        
        # 保存结果
        self._save_test_results({
            'summary': summary,
            'results': results
        })
        
        return {'summary': summary, 'results': results}
    
    def performance_test(self, crawler_name: str, iterations: int = 3) -> Dict[str, Any]:
        """性能测试"""
        print(f"⚡ 性能测试: {crawler_name} (运行 {iterations} 次)")
        print("=" * 50)
        
        results = []
        
        for i in range(iterations):
            print(f"\n🔄 第 {i+1} 次运行...")
            
            start_time = time.time()
            result = self.manager.crawl_wallpapers(crawler_name)
            execution_time = time.time() - start_time
            
            run_result = {
                'iteration': i + 1,
                'execution_time': execution_time,
                'total_found': result.total_found,
                'total_valid': result.total_valid,
                'error_count': len(result.errors)
            }
            
            results.append(run_result)
            print(f"  ⏱️  执行时间: {execution_time:.2f}s")
            print(f"  📊 有效壁纸: {result.total_valid}")
            
            # 运行间延迟
            if i < iterations - 1:
                time.sleep(5)
        
        # 计算统计信息
        execution_times = [r['execution_time'] for r in results]
        valid_counts = [r['total_valid'] for r in results]
        
        performance_stats = {
            'crawler_name': crawler_name,
            'iterations': iterations,
            'avg_execution_time': sum(execution_times) / len(execution_times),
            'min_execution_time': min(execution_times),
            'max_execution_time': max(execution_times),
            'avg_valid_wallpapers': sum(valid_counts) / len(valid_counts),
            'min_valid_wallpapers': min(valid_counts),
            'max_valid_wallpapers': max(valid_counts),
            'results': results,
            'timestamp': datetime.now().isoformat()
        }
        
        # 显示性能统计
        self._display_performance_stats(performance_stats)
        
        return performance_stats
    
    def debug_crawler(self, crawler_name: str) -> Dict[str, Any]:
        """调试爬虫"""
        print(f"🐛 调试爬虫: {crawler_name}")
        print("=" * 50)
        
        # 启用详细日志
        logging.getLogger().setLevel(logging.DEBUG)
        
        # 获取爬虫实例
        if crawler_name not in self.manager.registered_crawlers:
            print(f"❌ 爬虫不存在: {crawler_name}")
            return {}
        
        crawler_info = self.manager.registered_crawlers[crawler_name]
        crawler = crawler_info['instance']
        
        debug_info = {
            'crawler_name': crawler_name,
            'website': crawler.website,
            'session_headers': dict(crawler.session.headers),
            'logger_level': crawler.logger.level,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"📋 爬虫信息:")
        print(f"  名称: {debug_info['crawler_name']}")
        print(f"  网站: {debug_info['website']}")
        print(f"  请求头: {len(debug_info['session_headers'])} 个")
        
        # 执行单步调试
        try:
            print(f"\n🔍 开始调试爬取...")
            result = crawler.crawl()
            
            debug_info.update({
                'crawl_success': True,
                'total_found': result.total_found,
                'total_valid': result.total_valid,
                'errors': result.errors,
                'sample_wallpapers': result.wallpapers[:2]
            })
            
            print(f"✅ 调试完成")
            print(f"  发现: {result.total_found}")
            print(f"  有效: {result.total_valid}")
            print(f"  错误: {len(result.errors)}")
            
        except Exception as e:
            debug_info.update({
                'crawl_success': False,
                'error': str(e)
            })
            print(f"❌ 调试失败: {e}")
        
        return debug_info
    
    def validate_crawler_data(self, crawler_name: str) -> Dict[str, Any]:
        """验证爬虫数据质量"""
        print(f"✅ 验证爬虫数据: {crawler_name}")
        print("=" * 50)
        
        validation_result = self.manager.validate_crawler_data_format(crawler_name)
        
        if validation_result['valid']:
            print(f"✅ 数据格式验证通过")
            print(f"  样本数量: {validation_result['sample_count']}")
            print(f"  发现总数: {validation_result['total_found']}")
            print(f"  有效数量: {validation_result['total_valid']}")
        else:
            print(f"❌ 数据格式验证失败")
            for error in validation_result.get('errors', []):
                print(f"  - {error}")
        
        return validation_result
    
    def _display_test_result(self, result: Dict[str, Any]):
        """显示测试结果"""
        if result['success']:
            print(f"✅ 测试成功")
            print(f"  ⏱️  执行时间: {result['execution_time']:.2f}s")
            print(f"  📊 发现壁纸: {result['total_found']}")
            print(f"  ✅ 有效壁纸: {result['total_valid']}")
            print(f"  ❌ 错误数量: {result['error_count']}")
            
            if result['errors']:
                print(f"  🔍 错误示例:")
                for error in result['errors']:
                    print(f"    - {error}")
            
            if result['sample_wallpapers']:
                print(f"  📷 样本数据:")
                for i, wallpaper in enumerate(result['sample_wallpapers'], 1):
                    print(f"    {i}. {wallpaper.title} ({wallpaper.resolution})")
        else:
            print(f"❌ 测试失败: {result.get('error', '未知错误')}")
    
    def _display_summary(self, summary: Dict[str, Any], results: Dict[str, Any]):
        """显示测试总结"""
        print(f"\n📊 测试总结")
        print("=" * 50)
        print(f"总爬虫数: {summary['total_crawlers']}")
        print(f"✅ 成功: {summary['successful_crawlers']}")
        print(f"❌ 失败: {summary['failed_crawlers']}")
        print(f"📷 总壁纸数: {summary['total_wallpapers']}")
        print(f"⚠️  总错误数: {summary['total_errors']}")
        
        success_rate = (summary['successful_crawlers'] / summary['total_crawlers']) * 100
        print(f"📈 成功率: {success_rate:.1f}%")
        
        if summary['failed_crawlers'] > 0:
            print(f"\n❌ 失败的爬虫:")
            for name, result in results.items():
                if not result['success']:
                    print(f"  - {name}: {result.get('error', '未知错误')}")
    
    def _display_performance_stats(self, stats: Dict[str, Any]):
        """显示性能统计"""
        print(f"\n📊 性能统计")
        print("=" * 30)
        print(f"平均执行时间: {stats['avg_execution_time']:.2f}s")
        print(f"最快执行时间: {stats['min_execution_time']:.2f}s")
        print(f"最慢执行时间: {stats['max_execution_time']:.2f}s")
        print(f"平均有效壁纸: {stats['avg_valid_wallpapers']:.1f}")
        print(f"最少有效壁纸: {stats['min_valid_wallpapers']}")
        print(f"最多有效壁纸: {stats['max_valid_wallpapers']}")
    
    def _save_test_results(self, results: Dict[str, Any]):
        """保存测试结果"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"crawler_test_results_{timestamp}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False, default=str)
        
        print(f"\n💾 测试结果已保存: {filename}")

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='KADO壁纸聚合系统 - 爬虫测试工具')
    parser.add_argument('--crawler', '-c', help='指定要测试的爬虫名称')
    parser.add_argument('--all', '-a', action='store_true', help='测试所有爬虫')
    parser.add_argument('--performance', '-p', action='store_true', help='性能测试')
    parser.add_argument('--debug', '-d', action='store_true', help='调试模式')
    parser.add_argument('--validate', '-v', action='store_true', help='验证数据格式')
    parser.add_argument('--iterations', '-i', type=int, default=3, help='性能测试迭代次数')
    parser.add_argument('--list', '-l', action='store_true', help='列出所有爬虫')
    
    args = parser.parse_args()
    
    tester = CrawlerTester()
    
    # 列出所有爬虫
    if args.list:
        crawlers = tester.manager.get_crawler_list()
        print("📋 可用爬虫:")
        for crawler in crawlers:
            print(f"  - {crawler}")
        return
    
    # 测试所有爬虫
    if args.all:
        tester.test_all_crawlers(debug=args.debug)
        return
    
    # 需要指定爬虫名称
    if not args.crawler:
        print("❌ 请指定爬虫名称 (--crawler) 或使用 --all 测试所有爬虫")
        print("💡 使用 --list 查看可用爬虫")
        return
    
    # 验证数据格式
    if args.validate:
        tester.validate_crawler_data(args.crawler)
        return
    
    # 性能测试
    if args.performance:
        tester.performance_test(args.crawler, args.iterations)
        return
    
    # 调试模式
    if args.debug:
        tester.debug_crawler(args.crawler)
        return
    
    # 默认单个爬虫测试
    tester.test_single_crawler(args.crawler, debug=args.debug)

if __name__ == '__main__':
    main()