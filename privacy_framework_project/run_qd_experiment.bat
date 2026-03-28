@echo off
REM 运行带QD优化的TDW实验
echo.
echo ========================================
echo 🎯 运行带QD优化的TDW实验
echo ========================================
echo.
echo 🔧 当前配置状态:
echo    ✅ QD在线优化: 已启用
echo    ✅ 状态缓存: 已启用
echo    ✅ 状态转移图: 已启用
echo    ✅ 合并执行: 已启用
echo    ✅ Prompt压缩: 已启用
echo.
echo 📁 输出目录: results_pf_merged\
echo.

echo 🚀 开始实验...
echo.

REM 运行实验
python run_pf.py

echo.
echo ========================================
echo 🎉 实验完成！
echo ========================================
echo.

echo 📊 查看结果:
echo    type results_pf_merged\metrics.json
echo.

echo 🔍 关键指标:
echo    • 任务成功率 (avg_finish_rate)
echo    • 执行步数 (avg_steps)
echo    • Token消耗 (total_tokens)
echo    • 执行时间 (total_time)
echo.

echo 📈 QD优化预期效果:
echo    • 成功率: 70%%+
echo    • 步数: 减少20-30%%
echo    • Token: 减少30-40%%
echo.

pause
