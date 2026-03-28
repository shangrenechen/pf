"""
检查 ALFRED 和 AI2THOR 安装状态
"""

import os
import sys
from pathlib import Path

def check_alfred_installation():
    """检查 ALFRED 安装状态"""
    print("=" * 60)
    print("ALFRED 安装检查")
    print("=" * 60)
    
    # 1. 检查环境变量
    alfred_root = os.environ.get('ALFRED_ROOT', '')
    if alfred_root:
        print(f"[OK] ALFRED_ROOT 环境变量: {alfred_root}")
    else:
        print("[X] ALFRED_ROOT 环境变量未设置")
        return False
    
    # 2. 检查目录是否存在
    alfred_path = Path(alfred_root)
    if alfred_path.exists():
        print(f"[OK] ALFRED 目录存在: {alfred_path}")
    else:
        print(f"[X] ALFRED 目录不存在: {alfred_path}")
        return False
    
    # 3. 检查关键文件
    key_files = [
        "env/thor_env.py",
        "env/tasks.py",
        "models/eval/eval_task.py",
        "README.md",
    ]
    
    all_files_exist = True
    for file_path in key_files:
        full_path = alfred_path / file_path
        if full_path.exists():
            print(f"[OK] {file_path}")
        else:
            print(f"[X] {file_path} 不存在")
            all_files_exist = False
    
    # 4. 检查数据目录
    data_path = alfred_path / "data" / "json_2.1.0" / "valid_seen"
    if data_path.exists():
        # 统计任务文件数量
        json_files = list(data_path.rglob("traj_data.json"))
        print(f"[OK] 数据目录存在，找到 {len(json_files)} 个任务文件")
    else:
        print(f"[WARN] 数据目录不存在: {data_path}")
        print("   提示：如果只需要测试框架功能，可以不下载数据")
    
    # 5. 检查 Python 路径
    if str(alfred_path) in sys.path:
        print(f"[OK] ALFRED 路径已在 sys.path 中")
    else:
        print(f"[WARN] ALFRED 路径不在 sys.path 中（代码会自动添加）")
    
    return all_files_exist


def check_ai2thor_installation():
    """检查 AI2THOR 安装状态"""
    print("\n" + "=" * 60)
    print("AI2THOR 安装检查")
    print("=" * 60)
    
    try:
        import ai2thor
        print(f"[OK] AI2THOR 已安装")
        if hasattr(ai2thor, '__version__'):
            print(f"   版本: {ai2thor.__version__}")
        return True
    except ImportError:
        print("[X] AI2THOR 未安装")
        print("   安装命令: pip install ai2thor")
        return False


def check_alfred_dependencies():
    """检查 ALFRED 依赖模块"""
    print("\n" + "=" * 60)
    print("ALFRED 依赖检查")
    print("=" * 60)
    
    alfred_root = os.environ.get('ALFRED_ROOT', '')
    if not alfred_root:
        print("[WARN] 无法检查依赖（ALFRED_ROOT 未设置）")
        return False
    
    # 添加 ALFRED 路径
    if alfred_root not in sys.path:
        sys.path.insert(0, alfred_root)
    
    # 添加 gen 目录（graph 模块在这里）
    gen_path = os.path.join(alfred_root, 'gen')
    if os.path.exists(gen_path) and gen_path not in sys.path:
        sys.path.insert(0, gen_path)
    
    dependencies = [
        ("env.thor_env", "ThorEnv"),
        ("env.tasks", "get_task"),
        ("graph.graph_obj", "Graph"),
    ]
    
    all_imported = True
    for module_name, item_name in dependencies:
        try:
            module = __import__(module_name, fromlist=[item_name])
            if hasattr(module, item_name):
                print(f"[OK] {module_name}.{item_name}")
            else:
                print(f"[WARN] {module_name} 已导入，但找不到 {item_name}")
                all_imported = False
        except ImportError as e:
            print(f"[X] {module_name}: {e}")
            all_imported = False
        except Exception as e:
            print(f"[WARN] {module_name}: {e}")
            all_imported = False
    
    return all_imported


def check_python_packages():
    """检查 Python 包"""
    print("\n" + "=" * 60)
    print("Python 包检查")
    print("=" * 60)
    
    packages = [
        "torch",
        "torchvision",
        "numpy",
        "pillow",
        "opencv-python",  # cv2
    ]
    
    for package in packages:
        try:
            if package == "opencv-python":
                import cv2
                print(f"[OK] opencv-python (cv2)")
            elif package == "pillow":
                # Pillow 的导入名称是 PIL
                import PIL
                version = getattr(PIL, '__version__', 'unknown')
                print(f"[OK] pillow: {version}")
            else:
                module = __import__(package)
                version = getattr(module, '__version__', 'unknown')
                print(f"[OK] {package}: {version}")
        except ImportError:
            print(f"[X] {package}: 未安装")
        except Exception as e:
            print(f"[WARN] {package}: {e}")


def main():
    """主函数"""
    print("\n" + "=" * 60)
    print("ALFRED 和 AI2THOR 安装状态检查")
    print("=" * 60 + "\n")
    
    results = {
        "ALFRED": check_alfred_installation(),
        "AI2THOR": check_ai2thor_installation(),
        "Dependencies": check_alfred_dependencies(),
    }
    
    check_python_packages()
    
    # 总结
    print("\n" + "=" * 60)
    print("检查总结")
    print("=" * 60)
    
    if results["ALFRED"]:
        print("[OK] ALFRED 安装基本完整")
    else:
        print("[X] ALFRED 安装不完整，请检查上述错误")
    
    if results["AI2THOR"]:
        print("[OK] AI2THOR 已安装")
    else:
        print("[X] AI2THOR 未安装，请运行: pip install ai2thor")
    
    if results["Dependencies"]:
        print("[OK] ALFRED 依赖模块可以正常导入")
    else:
        print("[WARN] ALFRED 依赖模块导入有问题，可能缺少某些模块")
        print("   提示：确保在 ALFRED 目录下运行，或者安装了所有依赖")
    
    print("\n" + "=" * 60)
    print("安装建议")
    print("=" * 60)
    
    if not results["AI2THOR"]:
        print("1. 安装 AI2THOR:")
        print("   pip install ai2thor")
        print("   # 或指定版本: pip install ai2thor==2.1.0")
    
    if not results["Dependencies"]:
        print("2. 安装 ALFRED 依赖:")
        print("   cd $ALFRED_ROOT")
        print("   pip install -r requirements.txt")
    
    print("\n如果只是测试框架的任务规划功能，可以不安装完整的 ALFRED 环境")
    print("框架会在缺少环境时使用简化模式运行")


if __name__ == "__main__":
    main()

