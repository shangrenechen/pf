# ALFRED 基准测试环境集成指南

本文档说明如何使用任务混合拆解反馈框架在 ALFRED 基准测试环境中运行实验。

## 📋 目录

1. [概述](#概述)
2. [安装和配置](#安装和配置)
3. [快速开始](#快速开始)
4. [使用框架功能](#使用框架功能)
5. [运行实验](#运行实验)
6. [API 文档](#api-文档)
7. [常见问题](#常见问题)

---

## 概述

### 集成架构

框架通过以下组件集成到 ALFRED 环境：

```
┌─────────────────────────────────────┐
│      ALFRED Environment              │
│  - AI2THOR Simulator                 │
│  - Task JSONs                        │
│  - Evaluator                         │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│      Integration Layer               │
│  - ALFREDTaskAdapter                 │
│  - ALFREDEnvironmentBridge           │
│  - ALFREDActionExecutor              │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│      Framework Layer                 │
│  - TaskManager (任务拆解)            │
│  - ModelSelector (模型选择)          │
│  - ParallelScheduler (并行调度)      │
│  - ResultAggregator (结果聚合)       │
└─────────────────────────────────────┘
```

### 核心组件

1. **ALFREDTaskAdapter**: 将 ALFRED 任务格式（JSON）转换为框架任务格式
2. **ALFREDEnvironmentBridge**: 连接 AI2THOR 环境和框架，处理观察和动作转换
3. **ALFREDActionExecutor**: 将框架子任务转换为 ALFRED 动作序列
4. **ALFREDAgent**: 整合所有组件的智能体，负责任务执行
5. **ALFREDTaskManager**: ALFRED 专用任务管理器，针对 ALFRED 环境优化
6. **ALFREDExecutor**: 实验执行器，用于批量运行任务和评估

---

## 安装和配置

### 前置要求

1. **ALFRED 环境已安装**
   - 参考 `ALFRED_INSTALLATION_GUIDE.md`
   - 确保 `ALFRED_ROOT` 环境变量已设置

2. **Python 依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **LLM API 配置**
   - 配置 OpenAI API key 或其他 LLM 服务
   - 参考框架的 LLM 配置文档

### 环境变量

```bash
# Windows PowerShell
$env:ALFRED_ROOT = "C:\ALFRED\alfred"

# Windows CMD
set ALFRED_ROOT=C:\ALFRED\alfred

# Linux/Mac
export ALFRED_ROOT=/path/to/alfred
```

---

## 快速开始

### 1. 测试集成

运行集成测试，确保所有组件正常工作：

```bash
python test_alfred_integration.py
```

### 2. 运行单个任务

```python
from privacy_framework.integration.alfred_agent import ALFREDAgent
import json

# 加载任务JSON
with open("path/to/task.json", "r") as f:
    task_data = json.load(f)

# 创建Agent
agent = ALFREDAgent({
    "model": "gpt-4",
    "decomposer_mode": "llm",
    "disable_privacy_evaluation": True,
})

# 设置任务
agent.set_task(task_data)

# 重置环境
scene_name = f"FloorPlan{task_data['scene']['scene_num']}"
agent.reset(scene_name_or_num=scene_name)

# 执行循环
done = False
while not done:
    observation = agent.env_bridge.get_observation()
    action = agent.act(observation)
    observation, done, info = agent.step(action)
    
    if action.get("action") == "Stop":
        break

# 停止
agent.stop()
```

### 3. 运行批量实验

```bash
python run_alfred_pf.py \
    --mode pf \
    --eval_split valid_seen \
    --model gpt-4 \
    --decomposer_mode llm \
    --max_steps 1000 \
    --output_dir results_alfred_pf
```

---

## 使用框架功能

### 任务拆解（Task Decomposition）

框架支持多种拆解模式：

- **LLM 模式**（推荐）: 使用 LLM 智能拆解 ALFRED 任务
- **规则模式**: 基于规则拆解（ALFRED 中不常用）
- **混合模式**: 结合规则和 LLM

```python
# LLM 模式（推荐）
agent = ALFREDAgent({
    "decomposer_mode": "llm",
    "model": "gpt-4",
})
```

### 模型选择（Model Selection）

框架会自动为每个子任务选择最优的执行模式（CLOUD/LOCAL），但在 ALFRED 中强制使用 CLOUD 模式以支持 LLM 规划。

### 并行调度（Parallel Scheduling）

虽然 ALFRED 任务主要是顺序执行，但框架仍会：
- 分析子任务依赖关系
- 构建依赖图（DAG）
- 优化执行顺序

```python
agent = ALFREDAgent({
    "enable_parallel": True,
    "max_workers": 2,
})
```

### 语义拓扑图（Semantic Topology）

框架支持构建语义拓扑图，理解物体和场景的关系：

```python
manager = ALFREDTaskManager(
    enable_semantic_topology=True,
)
```

### 进度监控和反馈（Progress Monitoring）

框架会：
- 监控任务进度
- 检测停滞和卡住情况
- 提供反馈并调整计划

### 结果聚合（Result Aggregation）

框架会自动聚合所有子任务的结果，生成完整的任务执行报告。

---

## 运行实验

### 使用命令行工具

```bash
# 基本用法
python run_alfred_pf.py --mode pf --eval_split valid_seen

# 完整参数
python run_alfred_pf.py \
    --mode pf \
    --eval_split valid_seen \
    --model gpt-4 \
    --decomposer_mode llm \
    --max_steps 1000 \
    --max_fails 10 \
    --enable_parallel \
    --max_workers 2 \
    --disable_privacy_evaluation \
    --output_dir results_alfred_pf
```

### 使用 Python API

```python
from privacy_framework.integration.alfred_executor import ALFREDExecutor
from privacy_framework.models.subtask import Subtask

executor = ALFREDExecutor()

subtask = Subtask(
    name="ALFRED实验",
    description="运行valid_seen数据集",
    metadata={
        "mode": "pf",
        "eval_split": "valid_seen",
        "model": "gpt-4",
        "decomposer_mode": "llm",
        "max_steps": 1000,
        "output_dir": "results_alfred_pf",
    },
)

result = executor.execute(subtask)
print(result)
```

### 评估指标

框架会计算以下 ALFRED 标准指标：

- **Success Rate (SR)**: 任务完成率
- **Goal Condition Success Rate**: 目标条件满足率
- **SPL (Success Weighted by Path Length)**: 路径加权成功率
- **Path Length**: 实际路径长度 vs 专家路径长度

结果会保存在 `results_alfred_pf/` 目录下的 JSON 文件中。

---

## API 文档

### ALFREDAgent

主要的智能体类，整合所有组件。

```python
from privacy_framework.integration.alfred_agent import ALFREDAgent

agent = ALFREDAgent(config={
    "model": "gpt-4",              # LLM模型ID
    "decomposer_mode": "llm",      # 拆解模式
    "disable_privacy_evaluation": True,  # 禁用隐私评估
    "max_steps": 1000,             # 最大步数
    "max_fails": 10,               # 最大失败次数
})

# 设置任务
agent.set_task(alfred_task_json)

# 重置环境
agent.reset(scene_name_or_num="FloorPlan1")

# 生成动作
action = agent.act(observation)

# 执行动作
observation, done, info = agent.step(action)

# 停止
agent.stop()
```

### ALFREDTaskAdapter

任务格式转换器。

```python
from privacy_framework.integration.alfred_task_adapter import ALFREDTaskAdapter

adapter = ALFREDTaskAdapter()
task = adapter.adapt_task(alfred_task_json)

# 提取信息
goal = adapter.extract_goal_description(alfred_task_json)
instructions = adapter.extract_step_instructions(alfred_task_json)
```

### ALFREDEnvironmentBridge

环境桥接器。

```python
from privacy_framework.integration.alfred_environment_bridge import ALFREDEnvironmentBridge

bridge = ALFREDEnvironmentBridge(thor_env)
bridge.set_env(thor_env)

# 获取观察
observation = bridge.get_observation()

# 执行动作
result = bridge.execute_action(action_dict)

# 重置环境
observation = bridge.reset(scene_name_or_num)

# 辅助方法
visible_objects = bridge.get_visible_objects()
held_objects = bridge.get_held_objects()
obj = bridge.get_object_by_id(object_id)
```

### ALFREDActionExecutor

动作执行器。

```python
from privacy_framework.integration.alfred_action_executor import ALFREDActionExecutor

executor = ALFREDActionExecutor(env_bridge)
executor.set_env_bridge(env_bridge)

# 执行子任务（生成动作序列）
result = executor.execute(subtask)

# 执行动作序列
results = executor.execute_action_sequence(action_sequence)
```

---

## 常见问题

### Q1: 如何禁用隐私评估？

ALFRED 环境默认禁用隐私评估（家庭环境低隐私风险）。在创建 Agent 时设置：

```python
agent = ALFREDAgent({
    "disable_privacy_evaluation": True,
})
```

### Q2: 是否需要下载训练数据和 ResNet 特征？

**不需要**。如果只是测试框架的任务规划能力，可以直接使用 AI2THOR 环境，不需要下载：
- 轨迹数据（trajectories）
- ResNet 特征（json_feat）

这些数据仅用于训练基线模型。

### Q3: 如何选择拆解模式？

**推荐使用 LLM 模式**，因为：
- ALFRED 任务描述清晰，LLM 可以很好地理解
- 任务类型多样，规则拆解难以覆盖所有情况
- LLM 模式已在 TDW 环境中验证

```python
agent = ALFREDAgent({
    "decomposer_mode": "llm",
    "model": "gpt-4",  # 或其他支持的模型
})
```

### Q4: 如何运行基线对比？

基线模型需要使用 ALFRED 官方的评估脚本：

```bash
cd $ALFRED_ROOT
python models/eval/eval_seq2seq.py \
    --model_path exp/seq2seq_pm_chkpt/best_seen.pth \
    --eval_split valid_seen \
    --data data/json_feat_2.1.0 \
    --model models.model.seq2seq_im_mask \
    --gpu
```

### Q5: 结果保存在哪里？

实验结果保存在 `results_alfred_pf/` 目录（或指定的输出目录），包含：
- `task_results_<timestamp>.json`: 所有任务的详细结果
- 统计信息和指标

### Q6: 如何查看任务执行日志？

框架使用 Python logging，可以通过配置日志级别查看详细信息：

```python
import logging
logging.basicConfig(level=logging.INFO)
```

### Q7: 支持哪些 ALFRED 任务类型？

框架支持所有 ALFRED 任务类型：
- `pick_and_place_simple`
- `pick_clean_then_place_in_recep`
- `pick_heat_then_place_in_recep`
- `pick_cool_then_place_in_recep`
- `pick_two_obj_and_place`
- `look_at_obj_in_light`
- `pick_and_place_with_movable_recep`

---

## 参考文档

- `ALFRED_INSTALLATION_GUIDE.md`: ALFRED 安装指南
- `ALFRED_FRAMEWORK_COMPATIBILITY_ANALYSIS.md`: 兼容性分析
- `ALFRED_BASELINE_EVALUATION_GUIDE.md`: 基线评估指南
- [ALFRED GitHub](https://github.com/askforalfred/alfred)
- [ALFRED 论文](https://arxiv.org/abs/1912.01734)

---

**文档版本**: v1.0  
**创建日期**: 2025-12-23  
**最后更新**: 2025-12-23

