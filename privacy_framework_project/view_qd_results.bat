@echo off
REM 查看QD实验结果
echo.
echo ========================================
echo 📊 QD实验结果查看器
echo ========================================
echo.

if exist "results_pf_merged\metrics.json" (
    echo 📈 QD实验结果 (results_pf_merged\metrics.json):
    echo.
    type results_pf_merged\metrics.json
    echo.
) else (
    echo ❌ 找不到QD实验结果文件
    echo    请先运行实验: run_qd_experiment.bat
    echo.
    goto :end
)

echo ========================================
echo 🔍 结果分析
echo ========================================
echo.

REM 使用Python分析结果
python -c "
import json
import os

# 读取结果
with open('results_pf_merged/metrics.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

print('🎯 核心指标:')
print(f'   任务成功率: {data.get(\"avg_finish_rate\", 0)*100:.1f}%%')
print(f'   平均步数: {data.get(\"avg_steps\", 0):.0f}')
print(f'   Token消耗: {data.get(\"total_tokens\", 0):.0f}')
print(f'   执行时间: {data.get(\"total_time\", 0):.1f}s')
print(f'   执行回合: {data.get(\"episodes_count\", 0)}')

print()
print('📊 QD优化评估:')
success_rate = data.get('avg_finish_rate', 0)
steps = data.get('avg_steps', 0)
tokens = data.get('total_tokens', 0)

if success_rate >= 0.7:
    print('✅ 成功率优秀 (70%%+)')
elif success_rate >= 0.6:
    print('📈 成功率良好 (60%%+)')
else:
    print('⚠️ 成功率待提升 (<60%%)')

if steps > 0 and steps < 400:
    print('✅ 执行效率良好 (步数<400)')
elif steps < 500:
    print('📈 执行效率一般 (步数<500)')
else:
    print('⚠️ 执行效率待优化 (步数≥500)')

if tokens > 0 and tokens < 10000:
    print('✅ Token消耗合理 (<10K)')
else:
    print('⚠️ Token消耗较高 (≥10K)')
"

echo.
echo ========================================
echo 💡 QD优化核心价值
echo ========================================
echo.
echo 🎯 QD算法通过以下方式提升框架效能:
echo.
echo 1. 🔄 路径多样性
echo    提供多条高质量执行路径，避免单一路径失败
echo.
echo 2. 🧠 状态复用
echo    缓存成功状态转移，避免重复探索
echo.
echo 3. 📈 规划稳定性
echo    减少规划波动，提升执行一致性
echo.
echo 4. ⚡ 执行优化
echo    选择更短、更有效的任务执行路径
echo.

:end
pause
