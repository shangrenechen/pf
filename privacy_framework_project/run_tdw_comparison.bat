@echo off
REM TDW QD对比实验脚本
REM 自动运行有QD和无QD的对比实验

echo.
echo ========================================
echo 🔬 TDW QD优化对比实验
echo ========================================
echo.

echo 📋 实验计划:
echo 1. 运行无QD优化的baseline实验
echo 2. 运行带QD优化的实验
echo 3. 自动对比分析结果
echo.

echo ⚠️  注意: 确保已激活tdw_mat环境
echo     conda activate tdw_mat
echo.

pause

echo.
echo ========================================
echo 📊 第一阶段: Baseline实验 (无QD优化)
echo ========================================
echo.

REM 禁用QD功能
echo 🔧 禁用QD优化...
python toggle_qd_config.py disable

echo 🧪 运行baseline实验...
python run_pf.py

echo ✅ Baseline实验完成
echo.

echo ========================================
echo 🎯 第二阶段: QD优化实验
echo ========================================
echo.

REM 启用QD功能
echo 🔧 启用QD优化...
python toggle_qd_config.py enable

echo 🧪 运行QD优化实验...
python run_pf.py

echo ✅ QD实验完成
echo.

echo ========================================
echo 📈 第三阶段: 结果对比分析
echo ========================================
echo.

echo 📊 生成对比分析...
python compare_qd_effect.py

echo.
echo ========================================
echo 🎉 实验完成！
echo ========================================
echo.

echo 📋 查看完整结果:
echo • Baseline结果: results_baseline\metrics.json
echo • QD结果: results_pf_merged\metrics.json
echo • 对比分析: 见上方输出

echo.
echo 💡 关键指标关注:
echo • 任务成功率 (avg_finish_rate) 是否提升
echo • 执行步数 (avg_steps) 是否减少
echo • Token消耗 (total_tokens) 是否降低

echo.
echo 🎯 如果看到显著提升，说明QD优化成功！
echo ========================================

pause
