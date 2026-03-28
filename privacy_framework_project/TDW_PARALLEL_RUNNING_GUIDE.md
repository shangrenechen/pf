# TDW 并行运行指南

## 概述

是的，**使用不同端口号可以同时运行多个TDW任务场景**。每个TDW实例使用独立的Unity进程和ZMQ端口，因此可以并行运行。

## 工作原理

### 端口隔离

- 每个TDW实例需要一个独立的ZMQ端口（默认10001-10010范围）
- 每个实例启动独立的Unity进程
- 不同端口之间完全隔离，互不干扰

### 资源消耗

并行运行多个TDW实例会消耗：
- **CPU资源**：每个Unity实例需要CPU
- **内存资源**：每个Unity实例约占用1-2GB内存
- **GPU资源**：每个Unity实例需要GPU进行渲染
- **磁盘I/O**：每个实例独立写入日志和结果

## 使用方法

### 方法1：使用并行运行脚本（推荐）

使用提供的 `run_parallel_tdw.py` 脚本：

```bash
python run_parallel_tdw.py
```

**配置示例：**

```python
experiments = [
    {
        "name": "实验1",
        "config": {
            "port": 10011,  # 端口1
            "mode": "pf",
            "eval_episodes": [6],
            ...
        }
    },
    {
        "name": "实验2",
        "config": {
            "port": 10012,  # 端口2（必须不同）
            "mode": "pf",
            "eval_episodes": [7],
            ...
        }
    },
]
```

### 方法2：手动启动多个终端

**终端1：**
```bash
python run_pf.py  # 使用端口10011（在run_pf.py中配置）
```

**终端2：**
```bash
# 修改run_pf.py中的port为10012，然后运行
python run_pf.py  # 使用端口10012
```

### 方法3：使用批处理脚本

创建 `run_parallel.bat`：

```batch
@echo off
echo 启动实验1（端口10011）...
start "TDW-Experiment-1" cmd /k "conda activate tdw_mat && cd C:\cursor测试\privacy_framework_project && python run_pf.py"

timeout /t 5

echo 启动实验2（端口10012）...
start "TDW-Experiment-2" cmd /k "conda activate tdw_mat && cd C:\cursor测试\privacy_framework_project && python -c \"from run_pf import *; import sys; sys.argv=['run_pf.py']; metadata['port']=10012; metadata['eval_episodes']=[7]; main()\""
```

## 端口配置

### 推荐端口范围

- **10011-10020**：PF框架实验
- **10021-10030**：Baseline实验
- **10031-10040**：对比实验

### 检查端口占用

运行前检查端口是否可用：

```powershell
# PowerShell
Test-NetConnection -ComputerName localhost -Port 10011
Test-NetConnection -ComputerName localhost -Port 10012
```

如果显示 `TcpTestSucceeded : False`，说明端口可用。

## 注意事项

### 1. 系统资源限制

- **建议最多同时运行2-3个实例**（取决于你的硬件配置）
- 每个Unity实例需要：
  - CPU：1-2核心
  - 内存：1-2GB
  - GPU：独立渲染

### 2. 输出目录隔离

确保每个实验使用不同的输出目录：

```python
{
    "port": 10011,
    "output_dir": "results_parallel_1",  # 不同目录
    ...
},
{
    "port": 10012,
    "output_dir": "results_parallel_2",  # 不同目录
    ...
}
```

### 3. 日志文件隔离

每个实验会生成独立的日志文件，确保不会相互覆盖。

### 4. API调用限制

如果使用OpenAI API，注意：
- 每个实验都会调用API
- 并行运行会增加API调用频率
- 注意API的速率限制

### 5. Unity进程管理

- 实验结束后，Unity进程可能不会自动关闭
- 需要手动结束进程或重启计算机

## 常见场景

### 场景1：对比不同拆解模式

```python
experiments = [
    {
        "name": "Rule模式",
        "config": {
            "port": 10011,
            "decomposer_mode": "rule",
            "output_dir": "results_rule",
            ...
        }
    },
    {
        "name": "LLM模式",
        "config": {
            "port": 10012,
            "decomposer_mode": "llm",
            "output_dir": "results_llm",
            ...
        }
    },
]
```

### 场景2：批量运行不同Episode

```python
episodes = [6, 7, 8, 9, 10]
experiments = [
    {
        "name": f"Episode-{ep}",
        "config": {
            "port": 10011 + i,  # 递增端口
            "eval_episodes": [ep],
            "output_dir": f"results_ep{ep}",
            ...
        }
    }
    for i, ep in enumerate(episodes)
]
```

### 场景3：Baseline vs PF对比

```python
experiments = [
    {
        "name": "Baseline",
        "config": {
            "port": 10011,
            "mode": "baseline",
            "output_dir": "results_baseline",
            ...
        }
    },
    {
        "name": "PF框架",
        "config": {
            "port": 10012,
            "mode": "pf",
            "output_dir": "results_pf",
            ...
        }
    },
]
```

## 故障排查

### 问题1：端口仍被占用

**解决：**
```powershell
# 查找并结束占用进程
netstat -ano | findstr :10011
taskkill /PID <PID> /F
```

### 问题2：Unity进程未关闭

**解决：**
```powershell
# 结束所有Unity进程
taskkill /F /IM Unity.exe
```

### 问题3：内存不足

**解决：**
- 减少并行实例数量
- 降低screen_size（如从768降到256）
- 关闭不必要的程序

### 问题4：GPU资源不足

**解决：**
- 减少并行实例数量
- 降低screen_size
- 使用headless模式（如果支持）

## 性能优化建议

1. **合理分配端口**：使用连续的端口号便于管理
2. **错峰运行**：如果资源有限，可以错开启动时间
3. **监控资源**：使用任务管理器监控CPU、内存、GPU使用情况
4. **分批运行**：将大量实验分成多批，每批并行运行2-3个

## 总结

✅ **可以并行运行**：使用不同端口可以同时运行多个TDW任务场景

⚠️ **注意资源**：确保有足够的CPU、内存、GPU资源

🔧 **推荐方式**：使用 `run_parallel_tdw.py` 脚本进行并行运行

