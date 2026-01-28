#!/usr/bin/env python3
"""
智能壁纸系统启动脚本
整合所有组件：智能策略、爬虫调度、数据库管理、Web应用
"""
import sys
import os
import time
import threading
import logging
from datetime import datetime

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def setup_logging():
    """设置日志系统"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('intelligent_system.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )

def initialize_system():
    """初始化系统"""
    print("🚀 启动智能壁纸管理系统")
    print("=" * 60)
    
    # 初始化各个组件
    print("📊 初始化数据库...")
    from database.image_repository import ImageRepository
    repository = ImageRepository()
    
    print("🎯 初始化智能策略系统...")
    from intelligent_strategy import IntelligentStrategyAPI
    strategy_api = IntelligentStrategyAPI()
    
    print("🕷️  初始化智能爬虫系统...")
    from smart_crawler import SmartCrawlerAPI
    crawler_api = SmartCrawlerAPI()
    
    # 检查数据库状态
    print("\n📈 系统状态检查:")
    try:
        stats = repository.get_statistics()
        print(f"   - 数据库壁纸总数: {stats['total_wallpapers']}")
        print(f"   - 已下载壁纸数: {stats['downloaded_wallpapers']}")
        print(f"   - 分类数量: {len(stats.get('by_category', {}))}")
        print(f"   - 爬虫数量: {len(stats.get('by_crawler', {}))}")
    except Exception as e:
        print(f"   ⚠️  数据库状态检查失败: {e}")
    
    # 初始化爬虫数据
    print("\n🎯 执行智能初始化...")
    try:
        init_result = crawler_api.initialize()
        print(f"   - 初始化状态: {init_result['initialization']['status']}")
        print(f"   - 当前图片数量: {init_result.get('current_images_count', 0)}")
    except Exception as e:
        print(f"   ⚠️  智能初始化警告: {e}")
    
    return db_manager, strategy_api, crawler_api

def start_background_services(db_manager, strategy_api, crawler_api):
    """启动后台服务"""
    print("\n🔄 启动后台服务...")
    
    def auto_refresh_service():
        """自动刷新服务"""
        while True:
            try:
                time.sleep(1800)  # 每30分钟检查一次
                
                # 检查是否需要自动刷新
                result = strategy_api.handle_user_action("auto_refresh")
                if result.get('crawl_triggered'):
                    print(f"🔄 自动刷新触发: {datetime.now().strftime('%H:%M:%S')}")
                
            except Exception as e:
                print(f"⚠️  自动刷新服务错误: {e}")
                time.sleep(300)  # 出错后等待5分钟
    
    # 启动自动刷新服务
    refresh_thread = threading.Thread(target=auto_refresh_service, daemon=True)
    refresh_thread.start()
    print("   ✅ 自动刷新服务已启动")

def print_system_info():
    """打印系统信息"""
    print("\n📋 系统功能说明:")
    print("   🌐 Web界面: http://127.0.0.1:5000")
    print("   🎯 智能策略: 自动检测图片不足并触发爬取")
    print("   📱 用户交互: 下拉、筛选、分类、标签选择")
    print("   🕷️  爬虫轮换: 自动轮换多个爬虫源")
    print("   📊 实时统计: 动态显示系统状态")
    print("   🔄 自动刷新: 定期检查并更新内容")
    
    print("\n🎮 使用方法:")
    print("   1. 打开浏览器访问 http://127.0.0.1:5000")
    print("   2. 使用搜索、分类、标签等功能浏览图片")
    print("   3. 下拉到底部时自动加载更多图片")
    print("   4. 系统会智能判断何时需要爬取新内容")
    print("   5. 按 Ctrl+C 停止系统")

def main():
    """主函数"""
    setup_logging()
    
    try:
        # 初始化系统
        db_manager, strategy_api, crawler_api = initialize_system()
        
        # 启动后台服务
        start_background_services(db_manager, strategy_api, crawler_api)
        
        # 打印系统信息
        print_system_info()
        
        # 启动Web应用
        print(f"\n🌐 启动Web应用服务器...")
        print(f"   访问地址: http://127.0.0.1:5000")
        print(f"   启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        
        # 导入并启动Flask应用
        from web_app import app
        
        # 设置Flask应用的全局变量
        app.config['REPOSITORY'] = repository
        app.config['STRATEGY_API'] = strategy_api
        app.config['CRAWLER_API'] = crawler_api
        
        # 启动Flask应用
        app.run(debug=False, host='0.0.0.0', port=5000, threaded=True)
        
    except KeyboardInterrupt:
        print("\n\n⏹️  收到停止信号，正在关闭系统...")
        print("👋 智能壁纸管理系统已停止")
    except Exception as e:
        print(f"\n❌ 系统启动失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()