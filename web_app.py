"""
图片管理Web应用 - 集成智能策略系统
"""
from flask import Flask, render_template, request, jsonify, send_file, abort
import os
import sys
import json
from typing import Dict, Any, List

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database.image_repository import ImageRepository
from viewer.image_viewer import ImageViewer
from intelligent_strategy import IntelligentStrategyAPI
from smart_crawler import SmartCrawlerAPI
from core.background_updater import global_background_updater, create_cache_refresh_task, create_data_sync_task

app = Flask(__name__, template_folder='web/templates', static_folder='web/static')
app.config['SECRET_KEY'] = 'your-secret-key-here'

# 初始化组件
repository = ImageRepository()
viewer = ImageViewer(repository)
intelligent_api = IntelligentStrategyAPI()
smart_crawler_api = SmartCrawlerAPI()

# 启动后台更新器
global_background_updater.start()

@app.before_request
def before_request():
    """请求前处理 - 记录用户活动"""
    global_background_updater.record_user_activity()

@app.route('/api/user-activity', methods=['POST'])
def record_user_activity():
    """记录用户活动API"""
    global_background_updater.record_user_activity()
    return jsonify({'status': 'recorded'})

@app.route('/api/background-status')
def get_background_status():
    """获取后台更新状态"""
    try:
        status = global_background_updater.get_status()
        return jsonify(status)
    except Exception as e:
        app.logger.error(f"获取后台状态失败: {e}")
        return jsonify({'error': '获取状态失败'}), 500

@app.route('/')
def index():
    """主页"""
    return render_template('index.html')

@app.route('/api/images')
def get_images():
    """获取图片列表API - 集成智能策略"""
    # 获取查询参数
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    category = request.args.get('category', '')
    orientation = request.args.get('orientation', '')  # 横竖屏筛选
    min_width = request.args.get('min_width', type=int)
    min_height = request.args.get('min_height', type=int)
    keywords = request.args.get('keywords', '').split(',') if request.args.get('keywords') else []
    order_by = request.args.get('order_by', 'quality_score DESC')
    action_type = request.args.get('action_type', 'scroll_down')  # 动作类型
    
    # 调试日志
    app.logger.info(f"筛选参数: category={category}, orientation={orientation}, action_type={action_type}")
    
    # 构建过滤条件
    filters = {'order_by': order_by}
    if category:
        filters['category'] = category
    if orientation:
        filters['orientation'] = orientation
    if min_width:
        filters['min_width'] = min_width
    if min_height:
        filters['min_height'] = min_height
    if keywords:
        filters['keywords'] = [k.strip() for k in keywords if k.strip()]
    
    # 使用智能策略处理请求
    try:
        if action_type == 'scroll_down':
            # 下拉动作
            strategy_result = intelligent_api.handle_user_action(
                "scroll_down",
                page=page,
                per_page=per_page,
                filters=filters
            )
        elif action_type == 'filter_change':
            # 筛选变更
            strategy_result = intelligent_api.handle_user_action(
                "filter_change",
                filters=filters
            )
        elif action_type == 'category_select':
            # 分类选择
            strategy_result = intelligent_api.handle_user_action(
                "category_select",
                category=category,
                filters=filters
            )
        else:
            # 默认处理
            strategy_result = intelligent_api.handle_user_action(
                "scroll_down",
                page=page,
                per_page=per_page,
                filters=filters
            )
        
        # 如果智能策略返回了图片，使用这些图片
        if strategy_result.get('status') == 'success' and strategy_result.get('images'):
            images = strategy_result['images']
        else:
            # 回退到传统查询
            offset = (page - 1) * per_page
            images = repository.search_wallpapers(filters, limit=per_page, offset=offset)
            
            # 如果图片不足，添加后台更新任务
            if len(images) < per_page // 2:
                from core.background_updater import global_background_updater, create_data_sync_task
                task = create_data_sync_task("auto_refresh", priority=3)
                global_background_updater.add_update_task(task)
        
        # 获取缩略图
        thumbnails = viewer.batch_load_thumbnails(images, size=(300, 200))
        
        # 组装响应数据
        result = []
        for img in images:
            img_data = {
                'id': img['id'],
                'title': img['title'] or f"Image {img['id']}",
                'width': img['width'],
                'height': img['height'],
                'source_name': img['source_name'],
                'category': img['category'],
                'quality_score': img['quality_score'],
                'tags': img['tags'],
                'thumbnail_url': f"/api/thumbnail/{img['id']}" if img['id'] in thumbnails else None,
                'is_downloaded': img['is_downloaded'],
                'view_count': img['view_count'],
                'file_size': img.get('file_size'),
                'resolution': img.get('resolution'),
                'crawler_name': img.get('crawler_name')
            }
            result.append(img_data)
        
        return jsonify({
            'images': result,
            'page': page,
            'per_page': per_page,
            'has_more': len(images) == per_page,
            'strategy_info': {
                'crawl_triggered': strategy_result.get('crawl_triggered', False),
                'source': strategy_result.get('source', 'database'),
                'available_count': strategy_result.get('available_count', 0)
            }
        })
        
    except Exception as e:
        app.logger.error(f"智能策略处理失败: {e}")
        # 回退到传统方式
        offset = (page - 1) * per_page
        images = repository.search_wallpapers(filters, limit=per_page, offset=offset)
        thumbnails = viewer.batch_load_thumbnails(images, size=(300, 200))
        
        result = []
        for img in images:
            img_data = {
                'id': img['id'],
                'title': img['title'] or f"Image {img['id']}",
                'width': img['width'],
                'height': img['height'],
                'source_name': img['source_name'],
                'category': img['category'],
                'quality_score': img['quality_score'],
                'tags': img['tags'],
                'thumbnail_url': f"/api/thumbnail/{img['id']}" if img['id'] in thumbnails else None,
                'is_downloaded': img['is_downloaded'],
                'view_count': img['view_count']
            }
            result.append(img_data)
        
        return jsonify({
            'images': result,
            'page': page,
            'per_page': per_page,
            'has_more': len(images) == per_page,
            'strategy_info': {
                'crawl_triggered': False,
                'source': 'database',
                'error': str(e)
            }
        })

@app.route('/api/categories')
def get_categories():
    """获取分类列表"""
    stats = repository.get_statistics()
    categories = stats.get('by_category', {})
    
    # 按图片数量排序
    sorted_categories = sorted(categories.items(), key=lambda x: x[1], reverse=True)
    
    return jsonify({
        'categories': [
            {'name': name, 'count': count}
            for name, count in sorted_categories
        ]
    })

@app.route('/api/tags')
def get_tags():
    """获取热门标签"""
    # 获取推荐标签
    recommendations = intelligent_api.get_recommendations()
    
    return jsonify({
        'popular_tags': recommendations.get('recommended_tags', []),
        'trending_tags': recommendations.get('recommended_tags', [])
    })

@app.route('/api/search')
def search_images():
    """搜索图片"""
    query = request.args.get('q', '')
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    if not query:
        return jsonify({'error': '请输入搜索关键词'}), 400
    
    # 使用智能策略处理搜索
    try:
        strategy_result = intelligent_api.handle_user_action(
            "search",
            query=query,
            filters={}
        )
        
        if strategy_result.get('status') == 'success' and strategy_result.get('images'):
            images = strategy_result['images']
        else:
            # 回退到传统搜索
            filters = {'keywords': [query]}
            offset = (page - 1) * per_page
            images = repository.search_wallpapers(filters, limit=per_page, offset=offset)
        
        # 获取缩略图
        thumbnails = viewer.batch_load_thumbnails(images, size=(300, 200))
        
        # 组装响应数据
        result = []
        for img in images:
            img_data = {
                'id': img['id'],
                'title': img['title'] or f"Image {img['id']}",
                'category': img['category'],
                'quality_score': img['quality_score'],
                'tags': img['tags'],
                'thumbnail_url': f"/api/thumbnail/{img['id']}" if img['id'] in thumbnails else None,
                'resolution': img.get('resolution'),
                'file_size': img.get('file_size')
            }
            result.append(img_data)
        
        return jsonify({
            'images': result,
            'query': query,
            'page': page,
            'per_page': per_page,
            'has_more': len(images) == per_page,
            'strategy_info': {
                'crawl_triggered': strategy_result.get('crawl_triggered', False),
                'source': strategy_result.get('source', 'database')
            }
        })
        
    except Exception as e:
        app.logger.error(f"搜索处理失败: {e}")
        return jsonify({'error': '搜索失败'}), 500

@app.route('/api/recommendations')
def get_recommendations():
    """获取推荐内容"""
    try:
        recommendations = intelligent_api.get_recommendations()
        return jsonify(recommendations)
    except Exception as e:
        app.logger.error(f"获取推荐失败: {e}")
        return jsonify({'error': '获取推荐失败'}), 500

@app.route('/api/stats')
def get_stats():
    """获取统计信息"""
    try:
        # 数据库统计
        db_stats = repository.get_statistics()
        
        # 智能策略统计
        strategy_stats = intelligent_api.strategy.get_strategy_stats()
        
        return jsonify({
            'database': db_stats,
            'strategy': strategy_stats
        })
    except Exception as e:
        app.logger.error(f"获取统计信息失败: {e}")
        return jsonify({'error': '获取统计信息失败'}), 500

@app.route('/api/crawlers')
def get_crawlers():
    """获取爬虫列表"""
    try:
        # 获取已注册的爬虫信息
        crawlers_info = []
        
        # 从智能爬虫API获取爬虫信息
        if hasattr(smart_crawler_api, 'crawler_manager') and smart_crawler_api.crawler_manager:
            crawler_manager = smart_crawler_api.crawler_manager
            
            for crawler_name, crawler_instance in crawler_manager.crawlers.items():
                crawlers_info.append({
                    'name': crawler_name,
                    'display_name': getattr(crawler_instance, 'display_name', crawler_name.title()),
                    'base_url': getattr(crawler_instance, 'base_url', ''),
                    'status': 'active',  # 可以根据实际状态设置
                    'description': getattr(crawler_instance, 'description', f'{crawler_name} 爬虫')
                })
        
        return jsonify(crawlers_info)
    except Exception as e:
        app.logger.error(f"获取爬虫列表失败: {e}")
        # 返回默认的爬虫列表
        default_crawlers = [
            {'name': 'bizhihui', 'display_name': '壁纸汇', 'base_url': 'https://www.bizhihui.com/', 'status': 'active'},
            {'name': '4kwallpapers', 'display_name': '4K壁纸', 'base_url': 'https://4kwallpapers.com/', 'status': 'active'},
            {'name': 'wallhaven', 'display_name': 'WallHaven', 'base_url': 'https://wallhaven.cc/', 'status': 'active'}
        ]
        return jsonify(default_crawlers)

@app.route('/api/image/<int:image_id>')
def get_image_detail(image_id):
    """获取单张图片的详细信息"""
    try:
        image_data = repository.get_wallpaper_by_id(image_id)
        if not image_data:
            return jsonify({'error': '图片不存在'}), 404
        
        # 确保有大图和小图地址
        result = {
            'id': image_data.get('id'),
            'title': image_data.get('title', ''),
            'url': image_data.get('image_url', ''),  # 大图地址
            'thumbnail_url': image_data.get('thumbnail_url', image_data.get('image_url', '')),  # 小图地址
            'width': image_data.get('width'),
            'height': image_data.get('height'),
            'resolution': image_data.get('resolution', ''),
            'file_size': image_data.get('file_size'),
            'file_format': image_data.get('file_format', 'jpg'),
            'quality_score': image_data.get('quality_score', 0),
            'category': image_data.get('category', ''),
            'tags': [],  # 先设置为空数组
            'crawler_name': image_data.get('crawler_name', ''),
            'source_url': image_data.get('source_url', ''),
            'created_at': image_data.get('created_at', ''),
            'description': image_data.get('extra_data', '')
        }
        
        # 安全地解析tags
        try:
            tags_data = image_data.get('tags', '')
            if tags_data:
                if isinstance(tags_data, str):
                    result['tags'] = json.loads(tags_data)
                elif isinstance(tags_data, list):
                    result['tags'] = tags_data
        except (json.JSONDecodeError, TypeError):
            result['tags'] = []
        
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"获取图片详情失败: {e}")
        return jsonify({'error': '获取图片详情失败'}), 500

@app.route('/api/thumbnail/<int:image_id>')
def get_thumbnail(image_id):
    """获取缩略图"""
    image_data = repository.get_wallpaper_by_id(image_id)
    if not image_data:
        abort(404)
    
    thumbnail_path = viewer.get_thumbnail(image_data)
    if thumbnail_path and os.path.exists(thumbnail_path):
        return send_file(thumbnail_path, mimetype='image/jpeg')
    else:
        abort(404)

@app.route('/api/trigger_crawl', methods=['POST'])
def trigger_crawl():
    """手动触发爬取"""
    try:
        result = smart_crawler_api.load_more()
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"手动触发爬取失败: {e}")
        return jsonify({'error': '触发爬取失败'}), 500

@app.route('/api/auto_refresh', methods=['POST'])
def auto_refresh():
    """自动刷新检查"""
    try:
        result = intelligent_api.handle_user_action("auto_refresh")
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"自动刷新失败: {e}")
        return jsonify({'error': '自动刷新失败'}), 500

@app.route('/api/set-wallpaper/<int:image_id>', methods=['POST'])
def set_wallpaper(image_id):
    """设置图片为桌面壁纸"""
    try:
        # 获取图片信息
        image_data = repository.get_wallpaper_by_id(image_id)
        if not image_data:
            return jsonify({'error': '图片不存在'}), 404
        
        # 导入壁纸设置工具
        from utils.wallpaper_setter import wallpaper_setter
        
        # 设置壁纸
        result = wallpaper_setter.set_wallpaper_from_url(
            image_data.get('image_url', ''),
            image_data.get('title', f'KADO壁纸_{image_id}')
        )
        
        if result['success']:
            app.logger.info(f"壁纸设置成功: {image_id}")
            return jsonify({
                'success': True,
                'message': result['message']
            })
        else:
            app.logger.error(f"壁纸设置失败: {result.get('error', '未知错误')}")
            return jsonify({
                'success': False,
                'error': result.get('error', '设置壁纸失败')
            }), 500
            
    except Exception as e:
        app.logger.error(f"设置壁纸API失败: {e}")
        return jsonify({
            'success': False,
            'error': f'设置壁纸失败: {str(e)}'
        }), 500

if __name__ == '__main__':
    # 初始化智能系统
    try:
        print("🎯 初始化智能爬虫系统...")
        init_result = smart_crawler_api.initialize()
        print(f"✅ 初始化完成，当前图片数量: {init_result.get('current_images_count', 0)}")
        
        # 启动任务调度器
        from core.task_scheduler import create_global_scheduler
        scheduler = create_global_scheduler(global_background_updater)
        scheduler.start()
        print("📅 智能任务调度器已启动")
        
        # 添加初始后台任务
        cache_task = create_cache_refresh_task(priority=5)
        global_background_updater.add_update_task(cache_task)
        print("🔄 已添加初始缓存刷新任务")
        
    except Exception as e:
        print(f"⚠️  初始化警告: {e}")
    
    print("🚀 启动Web应用...")
    try:
        app.run(debug=True, host='0.0.0.0', port=5000)
    finally:
        # 清理资源
        global_background_updater.stop()
        if 'scheduler' in locals():
            scheduler.stop()
        print("🧹 系统资源已清理")