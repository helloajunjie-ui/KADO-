#!/usr/bin/env python3
"""
KADO壁纸聚合系统 - 快速启动脚本
"""
import sys
import os
import subprocess

def check_dependencies():
    """检查依赖包"""
    print("🔍 检查依赖包...")
    
    required_packages = [
        'flask',
        'requests', 
        'beautifulsoup4',
        'pillow',
        'lxml',
        'psutil'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"  ✅ {package}")
        except ImportError:
            missing_packages.append(package)
            print(f"  ❌ {package} (缺失)")
    
    if missing_packages:
        print(f"\n⚠️  发现缺失的依赖包: {', '.join(missing_packages)}")
        print("请运行以下命令安装:")
        print("pip install -r requirements.txt")
        return False
    
    print("✅ 所有依赖包已安装")
    return True

def start_system():
    """启动系统"""
    print("\n🚀 启动KADO壁纸聚合系统...")
    print("=" * 50)
    
    try:
        # 启动Web应用
        from web_app import app
        print("🌐 Web服务启动中...")
        print("📱 访问地址: http://127.0.0.1:5000")
        print("⏹️  按 Ctrl+C 停止服务")
        print("=" * 50)
        
        app.run(host='0.0.0.0', port=5000, debug=False)
        
    except KeyboardInterrupt:
        print("\n\n👋 系统已停止")
    except Exception as e:
        print(f"\n❌ 启动失败: {e}")
        print("请检查错误信息并重试")

def main():
    """主函数"""
    print("🎯 KADO壁纸聚合系统")
    print("=" * 50)
    
    # 检查依赖
    if not check_dependencies():
        sys.exit(1)
    
    # 启动系统
    start_system()

if __name__ == '__main__':
    main()