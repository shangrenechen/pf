"""
调试版本：详细诊断 PF 模式运行问题
"""

import warnings
import os
import sys

# 过滤 Gym 库的兼容性警告（不影响功能）
warnings.filterwarnings('ignore', category=DeprecationWarning, module='gym')
warnings.filterwarnings('ignore', category=UserWarning, module='gym')

from privacy_framework.executors.tdw_executor import TdwExecutor
from privacy_framework.models.subtask import Subtask

def main():
    print("🔍 开始调试 PF 模式...")
    
    # 检查环境变量
    print(f"OPENAI_API_KEY: {'已设置' if os.getenv('OPENAI_API_KEY') else '未设置'}")
    print(f"OPENAI_API_BASE: {os.getenv('OPENAI_API_BASE', '未设置')}")
    
    # 创建执行器
    executor = TdwExecutor()
    
    # 创建调试任务（更简单的配置）
    subtask = Subtask(
        name="TDW-PF-Debug",
        description="调试任务混合拆解反馈框架 TDW 集成",
        metadata={
            "mode": "pf",
            "lm_id": "gpt-4",
            "eval_episodes": [0],  # 只测试一个 episode
            "port": 10012,  # 使用不同端口避免冲突
            "screen_size": 256,  # 低分辨率
            "max_frames": 100,   # 限制步数，快速测试
            "output_dir": "debug_results",
            "data_path": "test_env.json",
        },
    )
    
    print(f"📋 任务配置:")
    for key, value in subtask.metadata.items():
        print(f"   {key}: {value}")
    
    try:
        print(f"\n🚀 开始执行...")
        result = executor.execute(subtask)
        
        print(f"\n✅ 执行完成!")
        print(f"📊 结果分析:")
        print(f"   成功: {result.get('success', False)}")
        print(f"   模式: {result.get('mode', 'unknown')}")
        print(f"   Episodes: {result.get('episodes', [])}")
        print(f"   完成率: {result.get('avg_finish_rate', 0):.1%}")
        print(f"   平均步数: {result.get('avg_steps', 0)}")
        print(f"   总耗时: {result.get('total_time', 0):.1f}s")
        print(f"   Token消耗: {result.get('total_tokens', 0)}")
        
        # 诊断建议
        if result.get('avg_steps', 0) == 0:
            print(f"\n🔧 诊断建议:")
            print(f"   1. 检查 debug_results/ 目录下的日志")
            print(f"   2. 确认 TDW 环境是否正确启动")
            print(f"   3. 验证 LLM API 连接")
            
        if result.get('total_tokens', 0) == 0:
            print(f"   4. LLM 没有被调用，可能是决策流程问题")
            
        # 检查输出目录
        output_dir = "debug_results"
        if os.path.exists(output_dir):
            print(f"\n📁 输出文件:")
            for file in os.listdir(output_dir):
                file_path = os.path.join(output_dir, file)
                if os.path.isfile(file_path):
                    size = os.path.getsize(file_path)
                    print(f"   {file}: {size} bytes")
        
    except Exception as e:
        print(f"\n❌ 执行异常: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
