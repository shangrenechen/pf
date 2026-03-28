#!/usr/bin/env python3
"""
清理 gpt-4.json 文件中的空结果
"""
import json
import os

def clean_empty_results(file_path):
    """删除文件中的空结果"""
    valid_results = []
    empty_count = 0
    
    with open(file_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            
            try:
                data = json.loads(line)
                result = data.get("result", {})
                task_steps = result.get("task_steps", [])
                task_nodes = result.get("task_nodes", [])
                
                # 检查是否为空结果
                if not task_steps and not task_nodes:
                    empty_count += 1
                    continue
                
                valid_results.append(line)
            except json.JSONDecodeError as e:
                print(f"⚠️ JSON 解析错误: {e}")
                continue
    
    # 备份原文件
    backup_path = file_path + ".backup"
    if not os.path.exists(backup_path):
        import shutil
        shutil.copy2(file_path, backup_path)
        print(f"✅ 已备份原文件到: {backup_path}")
    
    # 写入清理后的结果
    with open(file_path, 'w', encoding='utf-8') as f:
        for line in valid_results:
            f.write(line + '\n')
    
    print(f"✅ 清理完成:")
    print(f"   删除空结果: {empty_count} 个")
    print(f"   保留有效结果: {len(valid_results)} 个")
    print(f"   文件路径: {file_path}")

if __name__ == "__main__":
    file_path = r"C:\TaskBench\JARVIS\taskbench\data_dailylifeapis\predictions\dailylifeapis_test\gpt-4.json"
    clean_empty_results(file_path)

