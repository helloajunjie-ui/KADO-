#!/usr/bin/env python3
"""
爬虫接口验证工具
确保所有爬虫都符合统一的数据接口规范
"""
import sys
import os
from typing import Dict, Any, List
import json

# 添加crawler目录到路径
sys.path.append(os.path.join(os.path.dirname(__file__), 'crawler'))

from crawler.base_crawler import BaseCrawler, WallpaperData, CrawlerResult
from crawler_manager import WallpaperCrawlerManager

class CrawlerValidator:
    """爬虫验证器"""
    
    def __init__(self):
        self.manager = WallpaperCrawlerManager()
    
    def validate_all_crawlers(self) -> Dict[str, Any]:
        """验证所有爬虫"""
        print("🔍 开始验证所有爬虫的接口规范...")
        print("=" * 60)
        
        results = {}
        crawler_list = self.manager.get_crawler_list()
        
        for crawler_name in crawler_list:
            print(f"\n📋 验证爬虫: {crawler_name}")
            result = self.validate_single_crawler(crawler_name)
            results[crawler_name] = result
            
            # 显示验证结果
            status = "✅ 通过" if result['valid'] else "❌ 失败"
            print(f"   状态: {status}")
            
            if result['valid']:
                print(f"   样本数量: {result['sample_count']}")
                print(f"   发现总数: {result['total_found']}")
                print(f"   有效数量: {result['total_valid']}")
            else:
                print(f"   错误信息:")
                for error in result.get('errors', []):
                    print(f"     - {error}")
        
        # 生成总结报告
        self._generate_validation_report(results)
        
        return results
    
    def validate_single_crawler(self, crawler_name: str) -> Dict[str, Any]:
        """验证单个爬虫"""
        return self.manager.validate_crawler_data_format(crawler_name)
    
    def _generate_validation_report(self, results: Dict[str, Any]):
        """生成验证报告"""
        total_crawlers = len(results)
        valid_crawlers = sum(1 for r in results.values() if r['valid'])
        invalid_crawlers = total_crawlers - valid_crawlers
        
        print(f"\n📊 验证报告")
        print("=" * 60)
        print(f"总爬虫数: {total_crawlers}")
        print(f"✅ 通过验证: {valid_crawlers}")
        print(f"❌ 验证失败: {invalid_crawlers}")
        print(f"📈 通过率: {(valid_crawlers/total_crawlers*100):.1f}%")
        
        if invalid_crawlers > 0:
            print(f"\n❌ 失败的爬虫:")
            for name, result in results.items():
                if not result['valid']:
                    print(f"   - {name}")
                    for error in result.get('errors', []):
                        print(f"     * {error}")
        
        # 保存详细报告
        report_data = {
            'validation_time': self.manager.api.results[-1].created_at if self.manager.api.results else None,
            'summary': {
                'total_crawlers': total_crawlers,
                'valid_crawlers': valid_crawlers,
                'invalid_crawlers': invalid_crawlers,
                'pass_rate': (valid_crawlers/total_crawlers*100) if total_crawlers > 0 else 0
            },
            'details': results
        }
        
        with open('crawler_validation_report.json', 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        
        print(f"\n💾 详细报告已保存到: crawler_validation_report.json")
    
    def check_interface_compliance(self, crawler_name: str) -> Dict[str, Any]:
        """检查爬虫接口合规性"""
        if crawler_name not in self.manager.registered_crawlers:
            return {'compliant': False, 'error': f'爬虫 {crawler_name} 不存在'}
        
        crawler_info = self.manager.registered_crawlers[crawler_name]
        crawler_instance = crawler_info['instance']
        
        compliance_issues = []
        
        # 检查基本属性
        required_attrs = ['name', 'website', 'logger']
        for attr in required_attrs:
            if not hasattr(crawler_instance, attr):
                compliance_issues.append(f'缺少必需属性: {attr}')
        
        # 检查必需方法
        required_methods = ['crawl', 'add_wallpaper', 'add_error', 'create_result']
        for method in required_methods:
            if not hasattr(crawler_instance, method):
                compliance_issues.append(f'缺少必需方法: {method}')
            elif not callable(getattr(crawler_instance, method)):
                compliance_issues.append(f'属性 {method} 不是可调用方法')
        
        # 检查继承关系
        if not isinstance(crawler_instance, BaseCrawler):
            compliance_issues.append('未继承自 BaseCrawler 基类')
        
        return {
            'compliant': len(compliance_issues) == 0,
            'issues': compliance_issues,
            'crawler_name': crawler_name,
            'website': getattr(crawler_instance, 'website', 'unknown')
        }
    
    def generate_crawler_template(self, crawler_name: str, website_url: str) -> str:
        """生成符合规范的爬虫模板"""
        template = f'''#!/usr/bin/env python3
"""
{crawler_name} 爬虫 - 使用统一API接口
{website_url}
"""
import requests
from bs4 import BeautifulSoup
import time
from urllib.parse import urljoin
from .base_crawler import BaseCrawler, WallpaperData, CrawlerResult, create_wallpaper_data

class {crawler_name.title().replace('_', '')}Crawler(BaseCrawler):
    """{crawler_name} 爬虫"""
    
    def __init__(self):
        super().__init__("{crawler_name}", "{website_url}")
        
        self.session = requests.Session()
        self.session.headers.update({{
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }})
        
        # 配置分类或搜索参数
        self.categories = {{
            '示例分类': '{website_url}/category/example/',
        }}
    
    def crawl(self) -> CrawlerResult:
        """执行爬取"""
        self.logger.info(f"开始爬取 {{self.name}}")
        
        total_found = 0
        
        for category_name, category_url in self.categories.items():
            try:
                found_count = self._crawl_category(category_name, category_url)
                total_found += found_count
                time.sleep(2)  # 分类间延迟
                
            except Exception as e:
                self.add_error(f"Failed to crawl category {{category_name}}: {{e}}")
        
        result = self.create_result(total_found)
        self.save_result(result)
        
        return result
    
    def _crawl_category(self, category_name: str, category_url: str) -> int:
        """爬取单个分类"""
        self.logger.info(f"爬取分类: {{category_name}}")
        
        try:
            response = self.session.get(category_url, timeout=15)
            if response.status_code != 200:
                self.add_error(f"Failed to access {{category_url}}: {{response.status_code}}")
                return 0
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # TODO: 实现具体的图片提取逻辑
            # 这里需要根据网站结构来实现
            
            found_count = 0
            # 示例代码 - 需要根据实际网站结构修改
            images = soup.find_all('img')
            for img in images:
                if self._process_image(img, category_name, category_url):
                    found_count += 1
            
            self.logger.info(f"分类 {{category_name}} 完成，发现 {{found_count}} 张图片")
            return found_count
            
        except Exception as e:
            self.add_error(f"Error crawling category {{category_name}}: {{e}}")
            return 0
    
    def _process_image(self, img, category_name: str, source_url: str) -> bool:
        """处理单张图片"""
        src = img.get('src', '')
        alt = img.get('alt', '')
        
        if not src:
            return False
        
        # TODO: 实现图片URL处理逻辑
        # 根据网站特点提取高清图片URL
        
        try:
            # 验证图片URL
            test_response = self.session.head(src, timeout=5)
            if test_response.status_code == 200:
                content_type = test_response.headers.get('content-type', '')
                if 'image' in content_type:
                    file_size = int(test_response.headers.get('content-length', 0))
                    
                    # 创建壁纸数据
                    wallpaper = create_wallpaper_data(
                        title=alt or f"{{category_name}}壁纸",
                        image_url=src,
                        category=category_name,
                        tags=[category_name, '高清壁纸'],
                        file_size=file_size,
                        file_format=self._get_file_format(src),
                        source_url=source_url,
                        quality_score=self._calculate_quality_score(file_size, alt)
                    )
                    
                    return self.add_wallpaper(wallpaper)
        except:
            pass
        
        return False
    
    def _get_file_format(self, url: str) -> str:
        """获取文件格式"""
        if '.png' in url.lower():
            return 'png'
        elif '.webp' in url.lower():
            return 'webp'
        elif '.jpeg' in url.lower():
            return 'jpeg'
        else:
            return 'jpg'
    
    def _calculate_quality_score(self, file_size: int, title: str) -> float:
        """计算质量评分"""
        score = 5.0  # 基础分
        
        # 根据文件大小评分
        if file_size > 2000000:  # > 2MB
            score += 3.0
        elif file_size > 1000000:  # > 1MB
            score += 2.0
        elif file_size > 500000:  # > 500KB
            score += 1.0
        
        # 根据标题关键词评分
        quality_keywords = ['4K', '8K', '高清', '超清', 'HD', 'UHD']
        for keyword in quality_keywords:
            if keyword in title:
                score += 0.5
        
        return min(score, 10.0)  # 最高10分
'''
        
        return template

def main():
    """主函数"""
    validator = CrawlerValidator()
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "validate":
            # 验证所有爬虫
            validator.validate_all_crawlers()
        elif command == "compliance":
            # 检查接口合规性
            print("🔍 检查爬虫接口合规性...")
            for crawler_name in validator.manager.get_crawler_list():
                result = validator.check_interface_compliance(crawler_name)
                status = "✅" if result['compliant'] else "❌"
                print(f"{status} {crawler_name}: {'合规' if result['compliant'] else '不合规'}")
                if not result['compliant']:
                    for issue in result['issues']:
                        print(f"     - {issue}")
        elif command == "template":
            # 生成爬虫模板
            if len(sys.argv) >= 4:
                crawler_name = sys.argv[2]
                website_url = sys.argv[3]
                template = validator.generate_crawler_template(crawler_name, website_url)
                
                filename = f"crawler/{crawler_name}_crawler.py"
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(template)
                
                print(f"✅ 爬虫模板已生成: {filename}")
            else:
                print("❌ 使用方法: python crawler_validator.py template <爬虫名称> <网站URL>")
        else:
            print("❌ 未知命令")
            print("💡 可用命令:")
            print("   - validate: 验证所有爬虫数据格式")
            print("   - compliance: 检查接口合规性")
            print("   - template <名称> <URL>: 生成爬虫模板")
    else:
        # 默认验证所有爬虫
        validator.validate_all_crawlers()

if __name__ == '__main__':
    main()