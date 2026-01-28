"""
图片管理系统Web界面
"""
from flask import Flask, render_template, request, jsonify, send_file
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.image_repository import ImageRepository
from viewer.image_viewer import ImageViewer
from crawler.mature_strategy import MatureImageStrategy
from utils.rate_limiter import SmartAPIManager

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'

# 初始化组件
repository = ImageRepository()
viewer = ImageViewer(repository)
strategy = MatureImageStrategy()
api_manager = SmartAPIManager()

@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')

@app.route('/api/sources')
def get_sources():
    """获取图片源列表"""
    sources = [
        {'id': 'unsplash', 'name': 'Unsplash', 'type': 'photography', 'quality': 'excellent'},
        {'id': 'pexels', 'name': 'Pexels', 'type': 'photography', 'quality': 'excellent'},
        {'id': 'pixabay', 'name': 'Pixabay', 'type': 'mixed', 'quality': 'good'},
        {'id': 'wallhaven', 'name': 'WallHaven', 'type': 'wallpaper', 'quality': 'excellent'},
    ]
    
    # 添加API状态信息
    api_status = api_manager.get_all_api_status()
    for source in sources:
        source['status'] = api_status.get(source['id'], {'status': 'unknown'})
    
    return jsonify(sources)

@app.route('/api/search')
def search_images():
    """搜索图片"""
    # 获取搜索参数
    keyword = request.args.get('keyword', '')
    category = request.args.get('category', '')
    source = request.args.get('source', '')
    min_width = request.args.get('min_width', type=int)
    min_height = request.args.get('min_height', type=int)
    min_quality = request.args.get('min_quality', type=float, default=0.0)
    orientation = request.args.get('orientation', '')
    page = request.args.get('page', type=int, default=1)
    per_page = request.args.get('per_page', type=int, default=16)
    
    # 构建过滤条件
    filters = {}
    
    if category:
        filters['category'] = category
    if source:
        filters['source'] = source
    if min_width:
        filters['min_width'] = min_width
    if min_height:
        filters['min_height'] = min_height
    if min_quality > 0:
        filters['min_quality'] = min_quality
    
    # 处理方向过滤
    if orientation == 'landscape':
        filters['aspect_ratio_range'] = (1.2, 3.0)
    elif orientation == 'portrait':
        filters['aspect_ratio_range'] = (0.3, 0.8)
    elif orientation == 'square':
        filters['aspect_ratio_range'] = (0.8, 1.2)
    
    # 关键词搜索
    if keyword:
        filters['keywords'] = [keyword]
    
    # 执行搜索
    offset = (page - 1) * per_page
    images = repository.search_images(filters, limit=per_page, offset=offset)
    
    # 批量加载缩略图
    if images:
        thumbnails = viewer.batch_load_thumbnails(images, size=(300, 200))
        
        # 添加缩略图路径到结果
        for image in images:
            image['thumbnail_path'] = thumbnails.get(image['id'])
            # 转换为相对路径用于Web显示
            if image['thumbnail_path']:
                image['thumbnail_url'] = f"/api/thumbnail/{image['id']}"
    
    return jsonify({
        'images': images,
        'page': page,
        'per_page': per_page,
        'total': len(images)  # 这里简化了，实际应该查询总数
    })

@app.route('/api/thumbnail/<int:image_id>')
def get_thumbnail(image_id):
    """获取缩略图"""
    image_data = repository.get_image_by_id(image_id)
    if not image_data:
        return "Image not found", 404
    
    thumbnail_path = viewer.get_thumbnail(image_data)
    if thumbnail_path and os.path.exists(thumbnail_path):
        return send_file(thumbnail_path, mimetype='image/jpeg')
    
    return "Thumbnail not found", 404

@app.route('/api/image/<int:image_id>')
def get_image_info(image_id):
    """获取图片详细信息"""
    image_info = viewer.get_image_info(image_id)
    if image_info:
        return jsonify(image_info)
    return "Image not found", 404

@app.route('/api/download/<int:image_id>', methods=['POST'])
def download_image(image_id):
    """下载图片"""
    image_data = repository.get_image_by_id(image_id)
    if not image_data:
        return jsonify({'error': 'Image not found'}), 404
    
    try:
        local_path = viewer.download_image(image_data)
        if local_path:
            return jsonify({
                'success': True,
                'local_path': local_path,
                'message': '下载成功'
            })
        else:
            return jsonify({
                'success': False,
                'message': '下载失败'
            }), 500
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'下载错误: {str(e)}'
        }), 500

@app.route('/api/batch_download', methods=['POST'])
def batch_download():
    """批量下载"""
    data = request.get_json()
    image_ids = data.get('image_ids', [])
    
    if not image_ids:
        return jsonify({'error': 'No images selected'}), 400
    
    # 启动后台下载任务
    def download_progress(image_id, status, local_path, progress):
        # 这里可以通过WebSocket发送进度更新
        print(f"Image {image_id}: {status} - {progress}%")
    
    results = viewer.batch_download(image_ids, progress_callback=download_progress)
    
    return jsonify({
        'success': True,
        'downloaded_count': len(results),
        'total_count': len(image_ids),
        'results': results
    })

@app.route('/api/collect', methods=['POST'])
def collect_images():
    """采集新图片"""
    data = request.get_json()
    keyword = data.get('keyword', '')
    source = data.get('source', '')
    category = data.get('category', 'general')
    max_images = data.get('max_images', 50)
    
    if not keyword:
        return jsonify({'error': 'Keyword is required'}), 400
    
    try:
        # 使用成熟策略采集图片
        if source and hasattr(strategy, f'_collect_from_{source}'):
            images_data = strategy.collect_from_api_sources(keyword, source, max_images)
        else:
            # 自动选择最佳API
            best_api = api_manager.get_best_available_api('wallpaper' if category == 'wallpaper' else 'general')
            if best_api:
                images_data = strategy.collect_from_api_sources(keyword, best_api, max_images)
            else:
                return jsonify({'error': 'No available API'}), 503
        
        # 批量添加到数据库
        if images_data:
            # 设置分类
            for img_data in images_data:
                img_data['category'] = category
            
            image_ids = repository.batch_add_images(images_data)
            
            return jsonify({
                'success': True,
                'collected_count': len(image_ids),
                'message': f'成功采集 {len(image_ids)} 张图片'
            })
        else:
            return jsonify({
                'success': False,
                'message': '未找到图片'
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'采集失败: {str(e)}'
        }), 500

@app.route('/api/statistics')
def get_statistics():
    """获取统计信息"""
    stats = repository.get_statistics()
    cache_info = viewer.get_cache_size()
    
    return jsonify({
        'repository': stats,
        'cache': cache_info
    })

@app.route('/api/categories')
def get_categories():
    """获取分类列表"""
    # 这里可以从数据库动态获取，现在先返回预定义的
    categories = [
        {'id': 'wallpaper', 'name': '壁纸', 'icon': '🖼️'},
        {'id': 'nature', 'name': '自然', 'icon': '🌿'},
        {'id': 'city', 'name': '城市', 'icon': '🏙️'},
        {'id': 'abstract', 'name': '抽象', 'icon': '🎨'},
        {'id': 'technology', 'name': '科技', 'icon': '💻'},
        {'id': 'space', 'name': '太空', 'icon': '🚀'},
    ]
    return jsonify(categories)

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)