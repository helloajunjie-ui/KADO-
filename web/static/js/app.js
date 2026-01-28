// 智能图片管理系统前端逻辑

class IntelligentImageManager {
    constructor() {
        this.currentPage = 1;
        this.perPage = 20;
        this.hasMore = true;
        this.selectedImages = new Set();
        this.isLoading = false;
        this.currentFilters = {};
        this.images = [];
        
        // 智能策略相关
        this.intelligentMode = true;
        this.lastActionType = 'scroll_down';
        this.crawlInProgress = false;
        this.selectedCategory = '';
        this.selectedTags = [];
        this.searchQuery = '';
        
        // 用户活动监控
        this.lastActivityTime = Date.now();
        this.activityTimer = null;
        this.activityReportInterval = 30000; // 30秒报告一次活动
        
        this.init();
    }
    
    init() {
        this.bindEvents();
        this.loadCategories();
        this.loadTags();
        this.loadStats();
        this.loadWebsiteList();  // 加载网站列表
        this.loadInitialImages();
        this.setupInfiniteScroll();
        this.setupUserActivityMonitoring(); // 设置用户活动监控
        this.startBackgroundStatusCheck(); // 启动后台状态检查
    }
    
    bindEvents() {
        // 搜索功能
        const searchInput = document.getElementById('searchInput');
        const searchBtn = document.getElementById('searchBtn');
        
        if (searchInput && searchBtn) {
            searchBtn.addEventListener('click', () => this.handleSearch());
            searchInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') this.handleSearch();
            });
        }

        // 分类筛选
        const categorySelect = document.getElementById('categorySelect');
        if (categorySelect) {
            categorySelect.addEventListener('change', (e) => {
                this.handleCategoryChange(e.target.value);
            });
        }

        // 横竖屏筛选
        const orientationSelect = document.getElementById('orientationSelect');
        if (orientationSelect) {
            orientationSelect.addEventListener('change', (e) => {
                this.handleOrientationChange(e.target.value);
            });
        }

        // 手动刷新按钮
        const refreshBtn = document.getElementById('refreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.handleManualRefresh());
        }

        // 智能模式切换
        const intelligentToggle = document.getElementById('intelligentToggle');
        if (intelligentToggle) {
            intelligentToggle.addEventListener('change', (e) => {
                this.intelligentMode = e.target.checked;
                this.showNotification(
                    this.intelligentMode ? '🎯 智能模式已开启' : '📋 智能模式已关闭',
                    'info'
                );
            });
        }
        
        // 全部网站选择
        const allWebsitesBtn = document.querySelector('[data-source="all"]');
        if (allWebsitesBtn) {
            allWebsitesBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.handleWebsiteSelect('all');
            });
        }
    }

    async loadInitialImages() {
        this.showLoading(true);
        try {
            const response = await this.fetchImages(1, 'scroll_down');
            this.images = response.images;
            this.hasMore = response.has_more;
            this.renderImages();
            
            // 显示策略信息
            if (response.strategy_info) {
                this.handleStrategyInfo(response.strategy_info);
            }
        } catch (error) {
            this.showError('加载图片失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
    }

    async fetchImages(page = 1, actionType = 'scroll_down') {
        const params = new URLSearchParams({
            page: page,
            per_page: this.perPage,
            action_type: actionType,
            ...this.currentFilters
        });

        const response = await fetch(`/api/images?${params}`);
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        return await response.json();
    }

    async handleSearch() {
        const searchInput = document.getElementById('searchInput');
        const query = searchInput.value.trim();
        
        if (!query) {
            this.showNotification('请输入搜索关键词', 'warning');
            return;
        }

        this.searchQuery = query;
        this.currentPage = 1;
        this.images = [];
        
        this.showLoading(true);
        try {
            const response = await fetch(`/api/search?q=${encodeURIComponent(query)}&page=1&per_page=${this.perPage}`);
            const data = await response.json();
            
            if (data.error) {
                throw new Error(data.error);
            }
            
            this.images = data.images;
            this.hasMore = data.has_more;
            this.renderImages();
            
            // 显示搜索结果信息
            this.showNotification(`🔍 找到 ${data.images.length} 个搜索结果`, 'success');
            
            // 处理策略信息
            if (data.strategy_info) {
                this.handleStrategyInfo(data.strategy_info);
            }
            
        } catch (error) {
            this.showError('搜索失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
    }

    async handleCategoryChange(category) {
        this.selectedCategory = category;
        this.currentFilters.category = category;
        this.currentPage = 1;
        this.images = [];
        
        this.showLoading(true);
        try {
            const response = await this.fetchImages(1, 'category_select');
            this.images = response.images;
            this.hasMore = response.has_more;
            this.renderImages();
            
            this.showNotification(`📁 已切换到分类: ${category || '全部'}`, 'info');
            
            // 处理策略信息
            if (response.strategy_info) {
                this.handleStrategyInfo(response.strategy_info);
            }
            
        } catch (error) {
            this.showError('切换分类失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
    }

    async handleOrientationChange(orientation) {
        // 根据横竖屏设置筛选条件
        if (orientation === 'landscape') {
            // 横屏：宽度大于高度
            this.currentFilters.orientation = 'landscape';
        } else if (orientation === 'portrait') {
            // 竖屏：高度大于宽度
            this.currentFilters.orientation = 'portrait';
        } else if (orientation === 'square') {
            // 方形：宽高接近
            this.currentFilters.orientation = 'square';
        } else {
            // 全部
            delete this.currentFilters.orientation;
        }
        
        this.currentPage = 1;
        this.images = [];
        
        this.showLoading(true);
        try {
            const response = await this.fetchImages(1, 'filter_change');
            this.images = response.images;
            this.hasMore = response.has_more;
            this.renderImages();
            
            const orientationText = {
                'landscape': '横屏',
                'portrait': '竖屏', 
                'square': '方形',
                '': '全部方向'
            };
            
            this.showNotification(`📐 已切换到: ${orientationText[orientation] || '全部方向'}`, 'info');
            
            // 处理策略信息
            if (response.strategy_info) {
                this.handleStrategyInfo(response.strategy_info);
            }
            
        } catch (error) {
            this.showError('切换方向筛选失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
    }

    async handleManualRefresh() {
        if (this.crawlInProgress) {
            this.showNotification('爬取正在进行中，请稍候...', 'warning');
            return;
        }

        this.showLoading(true);
        try {
            const response = await fetch('/api/trigger_crawl', { method: 'POST' });
            const data = await response.json();
            
            if (data.error) {
                throw new Error(data.error);
            }
            
            this.crawlInProgress = true;
            this.showNotification('🚀 正在获取新图片...', 'info');
            
            // 等待几秒后刷新图片列表
            setTimeout(() => {
                this.loadInitialImages();
                this.crawlInProgress = false;
            }, 5000);
            
        } catch (error) {
            this.showError('手动刷新失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
    }

    setupInfiniteScroll() {
        let isScrolling = false;
        
        window.addEventListener('scroll', () => {
            if (isScrolling || this.isLoading || !this.hasMore) return;
            
            const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
            const windowHeight = window.innerHeight;
            const documentHeight = document.documentElement.scrollHeight;
            
            // 当滚动到距离底部200px时触发加载
            if (scrollTop + windowHeight >= documentHeight - 200) {
                isScrolling = true;
                this.loadMoreImages().finally(() => {
                    isScrolling = false;
                });
            }
        });
    }

    async loadMoreImages() {
        if (this.isLoading || !this.hasMore) return;
        
        this.isLoading = true;
        this.currentPage++;
        
        try {
            const response = await this.fetchImages(this.currentPage, 'scroll_down');
            
            // 合并新图片
            this.images = [...this.images, ...response.images];
            this.hasMore = response.has_more;
            
            // 只渲染新图片
            this.renderNewImages(response.images);
            
            // 处理策略信息
            if (response.strategy_info) {
                this.handleStrategyInfo(response.strategy_info);
            }
            
        } catch (error) {
            this.showError('加载更多图片失败: ' + error.message);
            this.currentPage--; // 回退页码
        } finally {
            this.isLoading = false;
        }
    }

    handleStrategyInfo(strategyInfo) {
        if (!strategyInfo) return;
        
        // 显示策略执行信息
        if (strategyInfo.crawl_triggered) {
            this.showNotification('🎯 智能策略已触发新图片获取', 'success');
            this.crawlInProgress = true;
            
            // 显示来源信息
            setTimeout(() => {
                this.showNotification(`📊 图片来源: ${strategyInfo.source}`, 'info');
                this.crawlInProgress = false;
            }, 2000);
        }
        
        // 显示可用图片数量
        if (strategyInfo.available_count !== undefined) {
            const statusElement = document.getElementById('imageStatus');
            if (statusElement) {
                statusElement.textContent = `可用图片: ${strategyInfo.available_count}`;
            }
        }
    }

    async loadCategories() {
        try {
            const response = await fetch('/api/categories');
            const data = await response.json();
            
            const categorySelect = document.getElementById('categorySelect');
            if (categorySelect && data.categories) {
                // 清空现有选项
                categorySelect.innerHTML = '<option value="">全部分类</option>';
                
                // 添加分类选项
                data.categories.forEach(category => {
                    const option = document.createElement('option');
                    option.value = category.name;
                    option.textContent = `${category.name} (${category.count})`;
                    categorySelect.appendChild(option);
                });
            }
        } catch (error) {
            console.error('加载分类失败:', error);
        }
    }

    async loadTags() {
        try {
            const response = await fetch('/api/tags');
            const data = await response.json();
            
            const tagsContainer = document.getElementById('tagsContainer');
            if (tagsContainer && data.popular_tags) {
                tagsContainer.innerHTML = '';
                
                data.popular_tags.forEach(tag => {
                    const tagElement = document.createElement('span');
                    tagElement.className = 'tag';
                    tagElement.textContent = tag;
                    tagElement.addEventListener('click', () => this.handleTagClick(tag));
                    tagsContainer.appendChild(tagElement);
                });
            }
        } catch (error) {
            console.error('加载标签失败:', error);
        }
    }

    async handleTagClick(tag) {
        // 切换标签选择状态
        const index = this.selectedTags.indexOf(tag);
        if (index > -1) {
            this.selectedTags.splice(index, 1);
        } else {
            this.selectedTags.push(tag);
        }
        
        // 更新筛选条件
        this.currentFilters.keywords = this.selectedTags.join(',');
        this.currentPage = 1;
        this.images = [];
        
        this.showLoading(true);
        try {
            const response = await this.fetchImages(1, 'tag_select');
            this.images = response.images;
            this.hasMore = response.has_more;
            this.renderImages();
            
            this.showNotification(`🏷️  已选择标签: ${this.selectedTags.join(', ')}`, 'info');
            
            // 处理策略信息
            if (response.strategy_info) {
                this.handleStrategyInfo(response.strategy_info);
            }
            
        } catch (error) {
            this.showError('标签筛选失败: ' + error.message);
        } finally {
            this.showLoading(false);
        }
        
        // 更新标签显示状态
        this.updateTagsDisplay();
    }

    updateTagsDisplay() {
        const tagElements = document.querySelectorAll('.tag');
        tagElements.forEach(tagElement => {
            const tag = tagElement.textContent;
            if (this.selectedTags.includes(tag)) {
                tagElement.classList.add('selected');
            } else {
                tagElement.classList.remove('selected');
            }
        });
    }

    async loadStats() {
        try {
            const response = await fetch('/api/stats');
            const stats = await response.json();
            
            this.renderStats(stats);
        } catch (error) {
            console.error('加载统计信息失败:', error);
        }
    }
    
    renderStats(stats) {
        const statsContainer = document.getElementById('statsInfo');
        if (!statsContainer) return;
        
        const dbStats = stats.database || {};
        const strategyStats = stats.strategy || {};
        
        const html = `
            <div class="stats-grid">
                <div class="stats-item">
                    <span class="stats-number">${dbStats.total_wallpapers || 0}</span>
                    <span class="stats-label">总壁纸数</span>
                </div>
                <div class="stats-item">
                    <span class="stats-number">${dbStats.downloaded_wallpapers || 0}</span>
                    <span class="stats-label">已下载</span>
                </div>
                <div class="stats-item">
                    <span class="stats-number">${strategyStats.global_stats?.triggered_crawls || 0}</span>
                    <span class="stats-label">智能触发</span>
                </div>
                <div class="stats-item">
                    <span class="stats-number">${strategyStats.global_stats?.images_fetched || 0}</span>
                    <span class="stats-label">智能获取</span>
                </div>
            </div>
            ${Object.keys(dbStats.by_category || {}).length > 0 ? `
                <div class="category-stats">
                    <h6>热门分类</h6>
                    ${Object.entries(dbStats.by_category).slice(0, 5).map(([category, count]) => `
                        <div class="category-item">
                            <span>${category}</span>
                            <span class="count">${count}</span>
                        </div>
                    `).join('')}
                </div>
            ` : ''}
        `;
        
        statsContainer.innerHTML = html;
    }

    async loadWebsiteList() {
        try {
            const response = await fetch('/api/crawlers');
            const crawlers = await response.json();
            
            this.renderWebsiteList(crawlers);
        } catch (error) {
            console.error('加载网站列表失败:', error);
        }
    }
    
    renderWebsiteList(crawlers) {
        const websiteList = document.getElementById('websiteList');
        if (!websiteList) return;
        
        // 获取统计信息
        fetch('/api/stats')
            .then(response => response.json())
            .then(stats => {
                const byCrawler = stats.database?.by_crawler || {};
                
                const html = crawlers.map(crawler => {
                    const count = byCrawler[crawler.name] || 0;
                    const statusClass = crawler.status === 'active' ? 'text-success' : 'text-muted';
                    
                    return `
                        <a href="#" class="list-group-item list-group-item-action py-2 small" data-source="${crawler.name}">
                            <div class="d-flex justify-content-between align-items-center">
                                <div>
                                    <i class="bi bi-globe2 ${statusClass} me-1"></i>
                                    <span>${crawler.display_name || crawler.name}</span>
                                </div>
                                <span class="badge bg-secondary rounded-pill">${count}</span>
                            </div>
                        </a>
                    `;
                }).join('');
                
                websiteList.innerHTML = html;
                
                // 绑定网站选择事件
                websiteList.querySelectorAll('.list-group-item').forEach(item => {
                    item.addEventListener('click', (e) => {
                        e.preventDefault();
                        this.handleWebsiteSelect(e.currentTarget.dataset.source);
                    });
                });
            })
            .catch(error => {
                console.error('获取统计信息失败:', error);
                websiteList.innerHTML = '<div class="text-muted small">加载失败</div>';
            });
    }
    
    handleWebsiteSelect(source) {
        // 更新选中状态
        document.querySelectorAll('#websiteList .list-group-item, .list-group-item[data-source="all"]').forEach(item => {
            item.classList.remove('active');
        });
        
        const selectedItem = document.querySelector(`[data-source="${source}"]`);
        if (selectedItem) {
            selectedItem.classList.add('active');
        }
        
        // 更新筛选条件
        if (source === 'all') {
            delete this.currentFilters.crawler;
        } else {
            this.currentFilters.crawler = source;
        }
        
        // 重新加载图片
        this.currentPage = 1;
        this.images = [];
        this.loadInitialImages();
    }

    renderImages(replace = true) {
        const grid = document.getElementById('imageGrid');
        if (!grid) return;
        
        if (replace) {
            grid.innerHTML = '';
        }
        
        this.images.forEach((image, index) => {
            if (replace || index >= this.images.length - this.perPage) {
                const imageCard = this.createImageCard(image);
                grid.appendChild(imageCard);
            }
        });
        
        // 更新结果计数
        const resultCount = document.getElementById('resultCount');
        if (resultCount) {
            resultCount.textContent = `共 ${this.images.length}${this.hasMore ? '+' : ''} 张图片`;
        }
    }

    renderNewImages(newImages) {
        const grid = document.getElementById('imageGrid');
        if (!grid) return;
        
        newImages.forEach(image => {
            const imageCard = this.createImageCard(image);
            grid.appendChild(imageCard);
        });
        
        // 更新结果计数
        const resultCount = document.getElementById('resultCount');
        if (resultCount) {
            resultCount.textContent = `共 ${this.images.length}${this.hasMore ? '+' : ''} 张图片`;
        }
    }
    
    createImageCard(image) {
        const col = document.createElement('div');
        col.className = 'col-lg-3 col-md-4 col-sm-6 mb-3';
        
        const qualityColor = image.quality_score >= 8 ? 'success' : 
                           image.quality_score >= 6 ? 'warning' : 'secondary';
        
        col.innerHTML = `
            <div class="image-card" data-image-id="${image.id}">
                <div class="quality-badge bg-${qualityColor}">
                    ${Math.round(image.quality_score * 10)/10}
                </div>
                ${image.thumbnail_url ? 
                    `<img src="${image.thumbnail_url}" alt="${image.title}" loading="lazy">` :
                    '<div class="loading-placeholder">加载中...</div>'
                }
                <div class="card-info">
                    <div class="card-title">${image.title}</div>
                    <div class="card-meta">
                        <span>${image.resolution || (image.width && image.height ? `${image.width}×${image.height}` : '未知分辨率')}</span>
                        <span class="text-muted">${image.source_name || 'Unknown'}</span>
                    </div>
                    ${image.tags && image.tags.length > 0 ? `
                        <div class="tag-list">
                            ${image.tags.slice(0, 3).map(tag => 
                                `<span class="tag-item">${tag}</span>`
                            ).join('')}
                        </div>
                    ` : ''}
                    ${image.crawler_name ? `
                        <div class="crawler-info">来源: ${image.crawler_name}</div>
                    ` : ''}
                </div>
            </div>
        `;
        
        // 绑定点击事件查看大图
        const card = col.querySelector('.image-card');
        card.addEventListener('click', (e) => {
            this.showImageDetail(image.id);
        });
        
        return col;
    }
    
    async showImageDetail(imageId) {
        try {
            // 获取图片详细信息
            const response = await fetch(`/api/image/${imageId}`);
            if (!response.ok) {
                throw new Error('获取图片详情失败');
            }
            
            const image = await response.json();
            this.displayImageModal(image);
            
        } catch (error) {
            console.error('显示图片详情失败:', error);
            this.showError('无法加载图片详情');
        }
    }
    
    displayImageModal(image) {
        const modal = document.getElementById('imageModal');
        const modalTitle = document.getElementById('imageModalTitle');
        const modalBody = document.getElementById('imageModalBody');
        
        if (!modal || !modalTitle || !modalBody) {
            console.error('找不到模态框元素');
            return;
        }
        
        // 设置标题
        modalTitle.textContent = image.title || '图片详情';
        
        // 设置内容
        modalBody.innerHTML = `
            <div class="row">
                <div class="col-md-8">
                    <div class="text-center">
                        <img src="${image.url}" class="img-fluid rounded" alt="${image.title}" 
                             style="max-height: 70vh; cursor: zoom-in;" onclick="this.requestFullscreen()">
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="image-details">
                        <h6>图片信息</h6>
                        <table class="table table-sm">
                            <tr>
                                <td>分辨率:</td>
                                <td><strong>${image.width || '?'} × ${image.height || '?'}</strong></td>
                            </tr>
                            <tr>
                                <td>文件大小:</td>
                                <td>${image.file_size ? this.formatFileSize(image.file_size) : '未知'}</td>
                            </tr>
                            <tr>
                                <td>质量评分:</td>
                                <td>
                                    <span class="badge bg-${image.quality_score >= 8 ? 'success' : image.quality_score >= 6 ? 'warning' : 'secondary'}">
                                        ${Math.round(image.quality_score * 10)/10}/10
                                    </span>
                                </td>
                            </tr>
                            <tr>
                                <td>来源:</td>
                                <td>${image.crawler_name || '未知'}</td>
                            </tr>
                            <tr>
                                <td>分类:</td>
                                <td>${image.category || '未分类'}</td>
                            </tr>
                            ${image.created_at ? `
                            <tr>
                                <td>添加时间:</td>
                                <td>${new Date(image.created_at).toLocaleString()}</td>
                            </tr>
                            ` : ''}
                        </table>
                        
                        ${image.tags && image.tags.length > 0 ? `
                        <div class="mt-3">
                            <h6>标签</h6>
                            <div class="tags-container">
                                ${image.tags.map(tag => `<span class="tag">${tag}</span>`).join('')}
                            </div>
                        </div>
                        ` : ''}
                        
                        ${image.description ? `
                        <div class="mt-3">
                            <h6>描述</h6>
                            <p class="small text-muted">${image.description}</p>
                        </div>
                        ` : ''}
                    </div>
                </div>
            </div>
        `;
        
        // 设置下载按钮
        const downloadBtn = document.getElementById('downloadSingleBtn');
        if (downloadBtn) {
            downloadBtn.onclick = () => this.downloadImage(image);
        }
        
        // 设置壁纸按钮
        const setWallpaperBtn = document.getElementById('setWallpaperBtn');
        if (setWallpaperBtn) {
            setWallpaperBtn.onclick = () => this.setWallpaper(image);
        }
        
        // 显示模态框
        const bsModal = new bootstrap.Modal(modal);
        bsModal.show();
    }
    
    formatFileSize(bytes) {
        if (!bytes) return '未知';
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(1024));
        return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i];
    }
    
    async downloadImage(image) {
        try {
            this.showNotification('开始下载图片...', 'info');
            
            // 创建下载链接
            const link = document.createElement('a');
            link.href = image.url;
            link.download = `${image.title || 'wallpaper'}_${image.id}.${image.url.split('.').pop()}`;
            link.target = '_blank';
            
            // 触发下载
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            
            this.showNotification('图片下载已开始', 'success');
            
        } catch (error) {
            console.error('下载图片失败:', error);
            this.showError('下载失败，请重试');
        }
    }
    
    async setWallpaper(image) {
        try {
            this.showNotification('正在设置桌面壁纸...', 'info');
            
            const response = await fetch(`/api/set-wallpaper/${image.id}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showNotification('✅ 桌面壁纸设置成功！', 'success');
            } else {
                throw new Error(result.error || '设置壁纸失败');
            }
            
        } catch (error) {
            console.error('设置壁纸失败:', error);
            this.showError('设置壁纸失败: ' + error.message);
        }
    }

    showLoading(show) {
        const indicator = document.getElementById('loadingIndicator');
        if (indicator) {
            indicator.style.display = show ? 'block' : 'none';
        }
    }
    
    showNotification(message, type = 'info') {
        // 创建简单的提示框
        const toast = document.createElement('div');
        toast.className = `alert alert-${type} alert-dismissible fade show position-fixed`;
        toast.style.cssText = 'top: 20px; right: 20px; z-index: 9999; min-width: 300px;';
        toast.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        document.body.appendChild(toast);
        
        // 自动移除
        setTimeout(() => {
            if (toast.parentNode) {
                toast.parentNode.removeChild(toast);
            }
        }, 5000);
    }
    
    showError(message) {
        this.showNotification(message, 'danger');
    }
    
    setupUserActivityMonitoring() {
        // 设置用户活动监控
        // 监控各种用户交互事件
        const events = ['click', 'scroll', 'keypress', 'mousemove', 'touchstart'];
        
        events.forEach(eventType => {
            document.addEventListener(eventType, () => {
                this.recordUserActivity();
            }, { passive: true });
        });
        
        // 定期报告用户活动状态
        setInterval(() => {
            this.reportUserActivity();
        }, this.activityReportInterval);
        
        console.log('用户活动监控已启动');
    }
    
    recordUserActivity() {
        // 记录用户活动
        this.lastActivityTime = Date.now();
        
        // 清除之前的定时器
        if (this.activityTimer) {
            clearTimeout(this.activityTimer);
        }
        
        // 设置新的定时器，延迟报告活动
        this.activityTimer = setTimeout(() => {
            this.reportUserActivity();
        }, 5000); // 5秒后报告
    }
    
    async reportUserActivity() {
        // 向服务器报告用户活动
        try {
            await fetch('/api/user-activity', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });
        } catch (error) {
            console.debug('报告用户活动失败:', error);
        }
    }
    
    startBackgroundStatusCheck() {
        // 启动后台状态检查
        // 每30秒检查一次后台状态
        setInterval(async () => {
            try {
                const response = await fetch('/api/background-status');
                const status = await response.json();
                
                this.updateBackgroundStatusDisplay(status);
            } catch (error) {
                console.debug('获取后台状态失败:', error);
            }
        }, 30000);
    }
    
    updateBackgroundStatusDisplay(status) {
        // 更新后台状态显示
        const statusElement = document.getElementById('crawlerStatus');
        const backgroundTasksElement = document.getElementById('backgroundTasks');
        const userStateElement = document.getElementById('userActivityState');
        const progressElement = document.getElementById('backgroundProgress');
        
        if (statusElement && status) {
            let statusText = '就绪';
            let statusClass = 'text-success';
            
            if (status.running_tasks_count > 0) {
                statusText = `更新中`;
                statusClass = 'text-info';
                
                // 显示进度条
                if (progressElement) {
                    progressElement.style.display = 'block';
                }
            } else {
                // 隐藏进度条
                if (progressElement) {
                    progressElement.style.display = 'none';
                }
                
                if (status.user_activity_state === 'idle') {
                    statusText = '空闲';
                    statusClass = 'text-warning';
                } else if (status.user_activity_state === 'inactive') {
                    statusText = '待机';
                    statusClass = 'text-secondary';
                } else if (status.user_activity_state === 'away') {
                    statusText = '深度优化';
                    statusClass = 'text-primary';
                }
            }
            
            statusElement.textContent = statusText;
            statusElement.className = statusClass;
            
            // 更新后台任务数量
            if (backgroundTasksElement) {
                backgroundTasksElement.textContent = status.running_tasks_count || 0;
            }
            
            // 更新用户状态
            if (userStateElement) {
                const stateMap = {
                    'active': '活跃',
                    'idle': '空闲',
                    'inactive': '非活跃',
                    'away': '离开'
                };
                userStateElement.textContent = stateMap[status.user_activity_state] || '未知';
            }
            
            // 更新最后更新时间
            const lastUpdateElement = document.getElementById('lastUpdate');
            if (lastUpdateElement && status.statistics && status.statistics.background_updates_performed > 0) {
                const timeSinceActivity = Math.floor(status.time_since_activity || 0);
                if (timeSinceActivity < 60) {
                    lastUpdateElement.textContent = '刚刚';
                } else if (timeSinceActivity < 3600) {
                    lastUpdateElement.textContent = `${Math.floor(timeSinceActivity / 60)}分钟前`;
                } else {
                    lastUpdateElement.textContent = `${Math.floor(timeSinceActivity / 3600)}小时前`;
                }
            }
        }
    }
}

// 初始化应用
document.addEventListener('DOMContentLoaded', () => {
    new IntelligentImageManager();
});