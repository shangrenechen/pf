@echo off
REM QD训练数据转换脚本
echo.
echo ========================================
echo 🔄 QD训练数据转换
echo ========================================
echo.

echo 📊 检查现有实验数据...

REM 检查实验结果目录
set TDW_RESULTS_DIR=C:\COELA\CoELA-master\CoELA-master\tdw_mat

if not exist "%TDW_RESULTS_DIR%\results_pf_merged_pf" (
    echo ❌ 找不到实验结果目录: %TDW_RESULTS_DIR%\results_pf_merged_pf
    echo 💡 请先运行TDW实验生成数据
    pause
    exit /b 1
)

echo ✅ 找到实验结果目录

REM 统计可用的episode数量
echo.
echo 📈 统计实验数据...

REM 简单的文件计数
dir /b "%TDW_RESULTS_DIR%\results_pf_merged_pf" | findstr "^[0-9]*$" > temp_episodes.txt
for /f %%i in ('find /c "^[0-9]*$" ^< temp_episodes.txt') do set EPISODE_COUNT=%%i

echo 📊 发现 %EPISODE_COUNT% 个实验episode

REM 运行Python转换脚本
echo.
echo 🔄 开始数据转换...
python prepare_qd_training_data.py

if errorlevel 1 (
    echo ❌ 数据转换失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo 🎉 数据转换完成！
echo ========================================
echo.

echo 📁 QD训练数据已保存到: experiments\qd_training_data\
echo.

echo 🚀 下一步: 运行QD训练
echo    python experiments\qd_offline_eval.py --results-dir experiments/qd_training_data
echo.

REM 清理临时文件
del temp_episodes.txt 2>nul

pause
