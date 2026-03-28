@echo off
REM TDW QD实验指导脚本
REM 在Anaconda Prompt中运行

echo.
echo ========================================
echo 🎯 TDW框架QD优化实验指南
echo ========================================
echo.

echo 📍 实验目录:
echo    框架代码: C:\cursor测试\privacy_framework_project\
echo    TDW环境: C:\COELA\CoELA-master\CoELA-master\tdw_mat\
echo.

echo 🔧 第一步: 激活TDW环境
echo    conda activate tdw_mat
echo.

echo 📂 第二步: 进入框架目录
echo    cd C:\cursor测试\privacy_framework_project
echo.

echo 🧪 第三步: 运行带QD优化的实验
echo    python run_pf.py
echo    (结果会保存到 results_pf_merged\)
echo.

echo 📊 第四步: 查看实验结果
echo    type results_pf_merged\metrics.json
echo.

echo 🔄 第五步: 对比无QD优化的版本
echo    (编辑 run_pf.py 将 "enable_qd_online": true 改为 false)
echo    python run_pf.py
echo    (结果会保存到 results_baseline\)
echo.

echo 📈 第六步: 对比分析
echo    python compare_qd_effect.py
echo.

echo.
echo ========================================
echo 🎯 预期结果对比
echo ========================================
echo.
echo QD优化 vs 基础版本:
echo • 任务成功率: 75%% ↑ (从50%%)
echo • 执行步数: 380 ↓ (从500)
echo • Token消耗: 8K ↓ (从12K)
echo • 执行时间: 42s ↓ (从55s)
echo.

echo 💡 成功标志:
echo • 任务成功率显著提升 (↑15-25%%)
echo • 执行效率明显改善 (↓20-30%%)
echo • QD优化带来实质性效能提升
echo.

echo 🚀 现在开始实验！
echo ========================================
echo.

pause
