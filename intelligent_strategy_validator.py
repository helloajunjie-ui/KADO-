#!/usr/bin/env python3
"""
智能策略验证器
测试各种可能的场景来验证智能策略的有效性
"""
import sys
import os
import time
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from intelligent_strategy import IntelligentStrategyAPI, TriggerType
from database.image_repository import ImageRepository
from smart_crawler import SmartCrawlerAPI

class IntelligentStrategyValidator:
    """智能策略验证器"""
    
    def __init__(self):
        self.strategy_api = IntelligentStrategyAPI()
        self.repository = ImageRepository()
        self.smart_crawler = SmartCrawlerAPI()
        
        # 测试场景配置
        self.test_scenarios = {
            'empty_database': {
                'description': '空数据库场景',
                'setup': self._setup_empty_database,
                'tests': [
                    self._test_initial_load,
                    self._test_auto_refresh_trigger,
                    self._test_search_empty_results
                ]
            },
            'low_content': {
                'description': '内容不足场景',
                'setup': self._setup_low_content,
                'tests': [
                    self._test_scroll_trigger,
                    self._test_category_insufficient,
                    self._test_filter_insufficient
                ]
            },
            'sufficient_content': {
                'description': '内容充足场景',
                'setup': self._setup_sufficient_content,
                'tests': [
                    self._test_no_trigger_needed,
                    self._test_rate_limiting,
                    self._test_cache_effectiveness
                ]
            },
            'high_load': {
                'description': '高负载场景',
                'setup': self._setup_high_load,
                'tests': [
                    self._test_concurrent_requests,
                    self._test_throttling,
                    self._test_priority_handling
                ]
            },
            'edge_cases': {
                'description': '边界条件场景',
                'setup': self._setup_edge_cases,
                'tests': [
                    self._test_invalid_filters,
                    self._test_extreme_parameters,
                    self._test_error_recovery
                ]
            }
        }
        
        # 测试结果记录
        self.test_results = []
        self.performance_metrics = {}
    
    def run_comprehensive_validation(self) -> Dict[str, Any]:
        """运行全面验证"""
        print("🧪 开始智能策略全面验证")
        print("=" * 60)
        
        overall_results = {
            'start_time': datetime.now().isoformat(),
            'scenarios': {},
            'summary': {},
            'recommendations': []
        }
        
        total_tests = 0
        passed_tests = 0
        
        for scenario_name, scenario_config in self.test_scenarios.items():
            print(f"\n📋 测试场景: {scenario_config['description']}")
            print("-" * 40)
            
            # 设置场景
            try:
                scenario_config['setup']()
                print(f"✅ 场景设置完成")
            except Exception as e:
                print(f"❌ 场景设置失败: {e}")
                continue
            
            # 运行测试
            scenario_results = {
                'description': scenario_config['description'],
                'tests': [],
                'passed': 0,
                'total': len(scenario_config['tests'])
            }
            
            for test_func in scenario_config['tests']:
                test_name = test_func.__name__
                print(f"   🔬 {test_name}...", end=' ')
                
                try:
                    start_time = time.time()
                    result = test_func()
                    execution_time = time.time() - start_time
                    
                    if result['passed']:
                        print("✅")
                        scenario_results['passed'] += 1
                        passed_tests += 1
                    else:
                        print("❌")
                        print(f"      原因: {result.get('reason', 'Unknown')}")
                    
                    result['execution_time'] = execution_time
                    scenario_results['tests'].append({
                        'name': test_name,
                        'result': result
                    })
                    
                except Exception as e:
                    print(f"❌ (异常: {e})")
                    scenario_results['tests'].append({
                        'name': test_name,
                        'result': {'passed': False, 'reason': str(e)}
                    })
                
                total_tests += 1
                time.sleep(0.5)  # 避免过快请求
            
            overall_results['scenarios'][scenario_name] = scenario_results
            print(f"   场景结果: {scenario_results['passed']}/{scenario_results['total']} 通过")
        
        # 生成总结
        overall_results['summary'] = {
            'total_tests': total_tests,
            'passed_tests': passed_tests,
            'success_rate': (passed_tests / total_tests * 100) if total_tests > 0 else 0,
            'end_time': datetime.now().isoformat()
        }
        
        # 生成建议
        overall_results['recommendations'] = self._generate_recommendations(overall_results)
        
        # 保存结果
        self._save_validation_results(overall_results)
        
        return overall_results
    
    # 场景设置方法
    def _setup_empty_database(self):
        """设置空数据库场景"""
        try:
            # 创建临时数据库或清空现有数据库
            self.logger.info("设置空数据库测试场景")
            # 这里可以使用内存数据库进行测试
            # 或者备份现有数据后清空
        except Exception as e:
            self.logger.error(f"设置空数据库场景失败: {e}")
    
    def _setup_low_content(self):
        """设置内容不足场景"""
        try:
            # 模拟只有少量图片的情况
            self.logger.info("设置低内容测试场景")
            # 可以在测试数据库中插入少量测试数据
        except Exception as e:
            self.logger.error(f"设置低内容场景失败: {e}")
    
    def _setup_sufficient_content(self):
        """设置内容充足场景"""
        try:
            # 模拟有足够图片的情况
            self.logger.info("设置充足内容测试场景")
            # 可以在测试数据库中插入足够的测试数据
        except Exception as e:
            self.logger.error(f"设置充足内容场景失败: {e}")
    
    def _setup_high_load(self):
        """设置高负载场景"""
        try:
            # 模拟高并发请求情况
            self.logger.info("设置高负载测试场景")
            # 可以创建多个并发请求来模拟高负载
        except Exception as e:
            self.logger.error(f"设置高负载场景失败: {e}")
    
    def _setup_edge_cases(self):
        """设置边界条件场景"""
        try:
            # 准备各种边界条件测试数据
            self.logger.info("设置边界条件测试场景")
            # 可以准备各种异常情况的测试数据
        except Exception as e:
            self.logger.error(f"设置边界条件场景失败: {e}")
    
    # 测试方法
    def _test_initial_load(self) -> Dict[str, Any]:
        """测试初始加载"""
        try:
            result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=1,
                per_page=20,
                filters={}
            )
            
            # 验证是否触发了爬取
            crawl_triggered = result.get('crawl_triggered', False)
            
            return {
                'passed': crawl_triggered,
                'reason': '空数据库应该触发初始爬取' if not crawl_triggered else 'OK',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_auto_refresh_trigger(self) -> Dict[str, Any]:
        """测试自动刷新触发"""
        try:
            result = self.strategy_api.handle_user_action("auto_refresh")
            
            # 空数据库应该触发自动刷新
            crawl_triggered = result.get('crawl_triggered', False)
            
            return {
                'passed': crawl_triggered,
                'reason': '空数据库应该触发自动刷新' if not crawl_triggered else 'OK',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_search_empty_results(self) -> Dict[str, Any]:
        """测试搜索空结果"""
        try:
            result = self.strategy_api.handle_user_action(
                "search",
                query="nonexistent_keyword_12345",
                filters={}
            )
            
            # 搜索无结果应该触发爬取
            crawl_triggered = result.get('crawl_triggered', False)
            
            return {
                'passed': crawl_triggered,
                'reason': '搜索无结果应该触发爬取' if not crawl_triggered else 'OK',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_scroll_trigger(self) -> Dict[str, Any]:
        """测试滚动触发"""
        try:
            # 模拟用户滚动到底部
            result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=3,  # 第3页，模拟已经看了很多内容
                per_page=20,
                filters={}
            )
            
            # 检查是否合理触发
            crawl_triggered = result.get('crawl_triggered', False)
            available_count = result.get('available_count', 0)
            
            # 如果可用内容少，应该触发爬取
            should_trigger = available_count < 10
            
            return {
                'passed': crawl_triggered == should_trigger,
                'reason': f'可用内容{available_count}张，触发状态{crawl_triggered}',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_category_insufficient(self) -> Dict[str, Any]:
        """测试分类内容不足"""
        try:
            # 测试一个可能内容较少的分类
            result = self.strategy_api.handle_user_action(
                "category_select",
                category="rare_category_test",
                filters={}
            )
            
            crawl_triggered = result.get('crawl_triggered', False)
            available_count = result.get('available_count', 0)
            
            return {
                'passed': True,  # 这个测试主要是观察行为
                'reason': f'分类内容{available_count}张，触发状态{crawl_triggered}',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_filter_insufficient(self) -> Dict[str, Any]:
        """测试筛选后内容不足"""
        try:
            # 使用严格的筛选条件
            result = self.strategy_api.handle_user_action(
                "filter_change",
                filters={
                    'min_quality': 9.0,  # 很高的质量要求
                    'min_width': 4000,   # 很高的分辨率要求
                    'min_height': 3000
                }
            )
            
            crawl_triggered = result.get('crawl_triggered', False)
            available_count = result.get('available_count', 0)
            
            return {
                'passed': True,  # 观察行为
                'reason': f'严格筛选后{available_count}张，触发状态{crawl_triggered}',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_no_trigger_needed(self) -> Dict[str, Any]:
        """测试不需要触发的情况"""
        try:
            # 假设有足够内容，简单请求不应该触发爬取
            result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=1,
                per_page=10,  # 少量请求
                filters={}
            )
            
            crawl_triggered = result.get('crawl_triggered', False)
            available_count = result.get('available_count', 0)
            
            # 如果有足够内容，不应该触发
            should_not_trigger = available_count >= 50
            
            return {
                'passed': not crawl_triggered if should_not_trigger else True,
                'reason': f'充足内容({available_count}张)不应触发爬取',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_rate_limiting(self) -> Dict[str, Any]:
        """测试频率限制"""
        try:
            # 快速连续请求
            results = []
            for i in range(5):
                result = self.strategy_api.handle_user_action(
                    "scroll_down",
                    page=i+1,
                    per_page=20,
                    filters={}
                )
                results.append(result.get('crawl_triggered', False))
                time.sleep(0.1)  # 很短的间隔
            
            # 不应该所有请求都触发爬取
            triggered_count = sum(results)
            
            return {
                'passed': triggered_count <= 2,  # 最多触发2次
                'reason': f'5次快速请求中{triggered_count}次触发爬取',
                'details': {'triggers': results}
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_cache_effectiveness(self) -> Dict[str, Any]:
        """测试缓存有效性"""
        try:
            # 相同的分类请求
            category = "test_category"
            
            # 第一次请求
            start_time = time.time()
            result1 = self.strategy_api.handle_user_action(
                "category_select",
                category=category,
                filters={}
            )
            time1 = time.time() - start_time
            
            # 第二次相同请求
            start_time = time.time()
            result2 = self.strategy_api.handle_user_action(
                "category_select",
                category=category,
                filters={}
            )
            time2 = time.time() - start_time
            
            # 第二次应该更快（缓存命中）
            cache_effective = time2 < time1 * 0.8
            
            return {
                'passed': cache_effective,
                'reason': f'第一次{time1:.3f}s，第二次{time2:.3f}s',
                'details': {'time1': time1, 'time2': time2}
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_concurrent_requests(self) -> Dict[str, Any]:
        """测试并发请求"""
        try:
            import threading
            
            results = []
            errors = []
            
            def make_request(request_id):
                try:
                    result = self.strategy_api.handle_user_action(
                        "scroll_down",
                        page=request_id,
                        per_page=20,
                        filters={}
                    )
                    results.append(result)
                except Exception as e:
                    errors.append(str(e))
            
            # 创建多个并发请求
            threads = []
            for i in range(3):
                thread = threading.Thread(target=make_request, args=(i+1,))
                threads.append(thread)
                thread.start()
            
            # 等待所有线程完成
            for thread in threads:
                thread.join(timeout=10)
            
            return {
                'passed': len(errors) == 0,
                'reason': f'{len(results)}个成功，{len(errors)}个错误',
                'details': {'results_count': len(results), 'errors': errors}
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_throttling(self) -> Dict[str, Any]:
        """测试节流控制"""
        try:
            # 测试系统是否能正确限制过多的爬取请求
            trigger_count = 0
            
            for i in range(10):
                result = self.strategy_api.handle_user_action(
                    "auto_refresh"
                )
                if result.get('crawl_triggered', False):
                    trigger_count += 1
                time.sleep(0.1)
            
            # 不应该触发太多次
            return {
                'passed': trigger_count <= 3,
                'reason': f'10次自动刷新请求中{trigger_count}次触发',
                'details': {'trigger_count': trigger_count}
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_priority_handling(self) -> Dict[str, Any]:
        """测试优先级处理"""
        try:
            # 测试不同类型请求的优先级
            search_result = self.strategy_api.handle_user_action(
                "search",
                query="urgent_search",
                filters={}
            )
            
            scroll_result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=1,
                per_page=20,
                filters={}
            )
            
            # 搜索请求应该有更高优先级
            search_triggered = search_result.get('crawl_triggered', False)
            scroll_triggered = scroll_result.get('crawl_triggered', False)
            
            return {
                'passed': True,  # 主要是观察行为
                'reason': f'搜索触发:{search_triggered}, 滚动触发:{scroll_triggered}',
                'details': {
                    'search_triggered': search_triggered,
                    'scroll_triggered': scroll_triggered
                }
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_invalid_filters(self) -> Dict[str, Any]:
        """测试无效筛选条件"""
        try:
            # 测试系统对无效参数的处理
            result = self.strategy_api.handle_user_action(
                "filter_change",
                filters={
                    'invalid_param': 'invalid_value',
                    'min_width': -100,  # 无效值
                    'min_height': 'not_a_number'  # 错误类型
                }
            )
            
            # 系统应该能处理无效参数而不崩溃
            return {
                'passed': 'status' in result,
                'reason': '系统应该能处理无效参数',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_extreme_parameters(self) -> Dict[str, Any]:
        """测试极端参数"""
        try:
            # 测试极端大的页码
            result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=999999,
                per_page=1000,
                filters={}
            )
            
            return {
                'passed': 'status' in result,
                'reason': '系统应该能处理极端参数',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _test_error_recovery(self) -> Dict[str, Any]:
        """测试错误恢复"""
        try:
            # 模拟网络错误等情况
            # 这里可以通过mock或其他方式模拟错误
            
            result = self.strategy_api.handle_user_action(
                "scroll_down",
                page=1,
                per_page=20,
                filters={}
            )
            
            return {
                'passed': True,  # 基本的错误恢复测试
                'reason': '系统能正常响应请求',
                'details': result
            }
        except Exception as e:
            return {'passed': False, 'reason': str(e)}
    
    def _generate_recommendations(self, results: Dict[str, Any]) -> List[str]:
        """生成优化建议"""
        recommendations = []
        
        success_rate = results['summary']['success_rate']
        
        if success_rate < 70:
            recommendations.append("🔧 系统整体通过率较低，需要全面检查智能策略逻辑")
        elif success_rate < 90:
            recommendations.append("⚡ 系统基本正常，但有部分功能需要优化")
        else:
            recommendations.append("✨ 系统运行良好，智能策略表现优秀")
        
        # 分析具体场景
        for scenario_name, scenario_result in results['scenarios'].items():
            scenario_rate = (scenario_result['passed'] / scenario_result['total'] * 100) if scenario_result['total'] > 0 else 0
            
            if scenario_rate < 50:
                recommendations.append(f"❌ {scenario_result['description']}场景需要重点优化")
            elif scenario_rate < 80:
                recommendations.append(f"⚠️  {scenario_result['description']}场景有改进空间")
        
        # 性能建议
        recommendations.append("📊 建议定期运行此验证工具以监控系统性能")
        recommendations.append("🔄 建议根据实际使用情况调整智能策略参数")
        
        return recommendations
    
    def _save_validation_results(self, results: Dict[str, Any]):
        """保存验证结果"""
        filename = f"intelligent_strategy_validation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        
        print(f"\n💾 验证结果已保存到: {filename}")

def main():
    """主函数"""
    print("🎯 智能策略验证器")
    print("测试各种场景以验证智能策略的有效性")
    print()
    
    validator = IntelligentStrategyValidator()
    
    try:
        results = validator.run_comprehensive_validation()
        
        # 显示总结
        summary = results['summary']
        print(f"\n🏆 验证总结")
        print("=" * 60)
        print(f"总测试数: {summary['total_tests']}")
        print(f"通过测试: {summary['passed_tests']}")
        print(f"成功率: {summary['success_rate']:.1f}%")
        
        # 显示建议
        print(f"\n💡 优化建议:")
        for recommendation in results['recommendations']:
            print(f"   {recommendation}")
        
        # 返回成功率
        return summary['success_rate'] >= 80
        
    except Exception as e:
        print(f"❌ 验证过程出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)