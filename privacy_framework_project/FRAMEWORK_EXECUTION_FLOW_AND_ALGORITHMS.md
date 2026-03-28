# 框架执行流程与算法分析

## 📋 概述

本文档详细分析任务混合拆解反馈框架执行TDW环境任务的完整流程、步骤和使用的算法。

> **重要说明**：在TDW环境中，隐私评估默认被禁用（`disable_privacy_evaluation=True`），因为TDW是低隐私、频繁决策的场景。框架专注于任务拆解、模型选择、依赖图构建、并行执行等功能。

---

## 🔄 完整执行流程

### 1. 入口层：任务提交

```
run_pf.py
  ↓
TdwExecutor.execute(subtask)
  ↓
根据 mode 选择执行路径：
  - baseline: 使用原始 lm_agent
  - pf: 使用任务混合拆解反馈框架的 TdwPFAgent
```

**关键组件**：
- `TdwExecutor`: TDW环境执行器
- `Subtask`: 任务配置（包含mode, lm_id, episodes等）

### 2. 环境初始化层

```
TdwExecutor._run_pf_mode()
  ↓
切换到 tdw_mat 工作目录
  ↓
导入 Challenge 和 TdwPFAgent
  ↓
创建 TdwPFAgent 实例
  ↓
创建 Challenge 实例（TDW环境管理器）
  ↓
调用 challenge.submit(agents, logger, eval_episodes)
```

**关键组件**：
- `Challenge`: TDW Unity环境管理器
- `TdwPFAgent`: PF智能体（继承自BaseLMAgent）

### 3. Episode循环层

```
Challenge.submit()
  ↓
for episode in eval_episodes:
    env.reset()              # 重置环境
    agent.reset()            # 重置智能体
    ↓
    while not done:
        agent.act(obs)       # 获取动作
        env.step(actions)    # 执行动作
        ↓
        检查完成状态
    ↓
    保存结果到 result_episode.json
```

**关键组件**：
- `env.reset()`: TDW Unity环境重置
- `agent.reset()`: 智能体状态重置
- `agent.act()`: 动作生成

### 4. 动作生成层

```
TdwPFAgent.act(obs)
  ↓
更新观察状态（obs, position, room等）
  ↓
检测可见物体（detect()）
  ↓
更新对象列表（get_new_object_list()）
  ↓
如果 plan 为 None，调用 LLM_plan() 生成新计划
  ↓
根据 plan 类型执行对应动作：
  - "go to <room>" → gotoroom()
  - "go grasp <object>" → gograsp()
  - "put <obj> into <container>" → putin()
  - "transport to bed" → goput()
  - "explore current room" → goexplore()
  ↓
返回动作字典
```

**关键组件**：
- `TdwPFAgent.act()`: 动作生成主方法
- `TdwPFAgent.LLM_plan()`: 调用PF决策器生成计划

### 5. 决策层（PF框架核心）

```
TdwPFAgent.LLM_plan()
  ↓
调用 self.LLM.run(...)
  ↓
self.LLM 是 PFDecisionMaker 实例
  ↓
PFDecisionMaker.run()
  ↓
构建可用动作列表：_get_available_actions()
  ↓
构建任务描述：_build_state_description()
  ↓
调用 TaskManager.process_task()
  ↓
从结果中提取动作：_extract_action_from_result()
  ↓
验证 plan 格式并返回
```

**关键组件**：
- `PFDecisionMaker`: 任务混合拆解反馈框架决策器
- `TaskManager`: 任务管理器（框架核心）

---

## 🧠 框架核心处理流程

### TaskManager.process_task() 详细流程

```
步骤1: 任务拆解（TaskDecomposer）
  ↓
步骤2: 模型选择（隐私评估已禁用）
  ├─ ⚡ 跳过隐私评估（TDW环境默认禁用）
  ├─ ModelSelector.estimate_complexity()  # 复杂度估计
  └─ ModelSelector.select_execution_mode() # 模型选择
  ↓
步骤3: 执行子任务
  ├─ 构建任务依赖图（SubtaskGraph）
  ├─ 拓扑排序（确定执行顺序）
  └─ 并行/顺序执行
  ↓
步骤4: 聚合结果（ResultAggregator）
  ↓
返回最终决策结果
```

**注意**：在TDW环境中，隐私评估默认被禁用（`disable_privacy_evaluation=True`），只保留其他功能。

---

## 🔬 使用的算法详解

> **TDW环境配置**：在TDW环境中，隐私评估默认被禁用，只保留任务拆解、模型选择、依赖图构建、并行执行等功能。

### 1. 任务拆解算法（TaskDecomposer）

#### 1.1 复杂度评估算法

**算法类型**：**多维度特征评估**

**评估维度**：
1. **描述长度**：文本长度（0-1归一化）
2. **关键词数量**：动作关键词密度
3. **依赖关系**：子任务依赖数量
4. **任务类型**：不同类型的基础复杂度

**计算公式**：
```python
complexity = (
    0.3 * length_score +
    0.3 * keyword_score +
    0.2 * dependency_score +
    0.2 * type_score
)
```

**复杂度分级**：
- **简单任务** (complexity < 0.3): 不拆解或最少拆解
- **中等任务** (0.3 ≤ complexity < 0.7): 拆成2-4个子任务
- **复杂任务** (complexity ≥ 0.7): 完整拆解（4-5个子任务）

#### 1.2 自适应拆解算法

**算法类型**：**规则基 + 启发式混合拆解**

**拆解策略**：

1. **规则基拆解**（`_rule_based_decompose`）：
   - 根据任务类型（TaskType）使用预定义规则
   - 例如：`TaskType.PLANNING` → 4个子任务
     - "状态分析" (complexity: 0.4)
     - "目标识别" (complexity: 0.5, depends: [0])
     - "策略规划" (complexity: 0.7, depends: [1])
     - "动作序列生成" (complexity: 0.6, depends: [2])

2. **启发式拆解**（`_heuristic_decompose`）：
   - 检测序列标记（"首先"、"然后"、"最后"）
   - 检测多个动作
   - 根据标点符号分割
   - 默认拆解（执行 + 验证）

3. **依赖关系识别**（`_identify_dependencies`）：
   - 检测并行标记（"同时"、"并行"）
   - 默认顺序依赖（前一个依赖后一个）

#### 1.3 Q-Learning强化学习拆解（可选）

**算法类型**：**Q-Learning（无模型时序差分强化学习）**

**核心公式**：
```
Q(s,a) ← Q(s,a) + α · [r + γ · max_{a'} Q(s',a') - Q(s,a)]
```

**参数**：
- `learning_rate (α) = 0.1`: 学习率
- `discount_factor (γ) = 0.9`: 折扣因子
- `epsilon (ε) = 0.2`: 探索率（ε-贪心策略）

**状态表示**：
```python
state = (
    task_type,              # 任务类型
    str(len(description)),  # 描述长度
    str(len(plan))          # 计划长度
)
```

**动作空间**：
- `decompose_fine`: 细粒度拆解（5-8个子任务）
- `decompose_coarse`: 粗粒度拆解（2-3个子任务）
- `decompose_medium`: 中等粒度拆解（3-5个子任务）

**奖励函数**：
```python
if success:
    efficiency = max(0, 1.0 - (steps / expected_steps))
    reward = 10.0 * efficiency
else:
    reward = -5.0
```

---

### 2. 隐私评估算法（PrivacyEvaluator）⚠️ TDW环境中已禁用

> **重要说明**：在TDW环境中，隐私评估默认被禁用（`disable_privacy_evaluation=True`），因为TDW是低隐私、频繁决策的场景。以下算法描述仅作为参考，实际执行中会被跳过。

#### 2.1 多维特征提取算法（已禁用）

**算法类型**：**特征工程 + 规则匹配**

**提取的特征**（在TDW中不执行）：

1. **敏感信息匹配**（权重: 0.35）
2. **文本熵**（权重: 0.15）
3. **关键词密度**（权重: 0.20）
4. **上下文风险**（权重: 0.15）
5. **数据量**（权重: 0.15）

#### 2.2 隐私风险评分算法（已禁用）

**算法类型**：**加权组合评分**

**在TDW中的实际行为**：
```python
# 直接设置为LOW级别，跳过所有评估
subtask.privacy_level = PrivacyLevel.LOW
subtask.privacy_risk_score = 0.0
```

#### 2.3 差分隐私量化算法（已禁用）

**在TDW中不执行差分隐私计算**

**TDW环境中的实际流程**：
- ✅ 跳过隐私评估
- ✅ 直接设置 `privacy_level = LOW`
- ✅ 直接设置 `privacy_risk_score = 0.0`
- ✅ 保留模型选择（复杂度估计、多目标优化）

---

### 3. 模型选择算法（ModelSelector）

#### 3.1 复杂度估计算法

**算法类型**：**多因素加权评估**

**评估因素**：

1. **文本长度**（权重: 0.35）：
   - > 500字符: +0.35
   - > 200字符: +0.25
   - > 100字符: +0.15
   - ≤ 100字符: +0.05

2. **关键词复杂度**（权重: 0.40）：
   - 复杂关键词（"分析"、"推理"、"生成"）: +0.15 each
   - 简单关键词（"提取"、"识别"、"检测"）: +0.10 each

3. **依赖关系数量**（权重: 0.15）：
   - 依赖越多，复杂度越高

4. **元数据提示**（权重: 0.10）：
   - 从metadata中获取复杂度提示

#### 3.2 多目标优化算法

**算法类型**：**Pareto最优 + 加权评分**

**优化目标**：

1. **能力 (capability)** - 权重: 0.30
   - 处理复杂任务的能力

2. **隐私 (privacy)** - 权重: 0.35
   - 隐私保护能力

3. **成本 (cost)** - 权重: 0.20
   - 执行成本（token消耗）

4. **延迟 (latency)** - 权重: 0.15
   - 响应时间

**执行模式配置**：

| 模式 | 能力 | 成本 | 延迟 | 隐私保护 |
|------|------|------|------|----------|
| LOCAL | 0.5 | 0.1 | 0.2 | 1.0 |
| CLOUD | 1.0 | 0.5 | 0.4 | 0.3 |
| SANITIZED_CLOUD | 0.9 | 0.6 | 0.5 | 0.7 |
| SECURE_CONTAINER | 0.8 | 0.8 | 0.6 | 0.95 |

**选择算法**：
```python
# 计算每个模式的综合得分
score = (
    0.30 * capability +
    0.35 * privacy_protection -
    0.20 * cost -
    0.15 * latency
)

# 选择得分最高的模式
selected_mode = argmax(score)
```

#### 3.3 自适应权重调整算法（可选）

**算法类型**：**历史性能反馈学习**

**调整策略**：
- 根据历史执行结果动态调整权重
- 如果某个目标表现不佳，增加其权重
- 使用滑动窗口平均历史性能

---

### 4. 依赖图构建与拓扑排序算法

#### 4.1 依赖图构建算法

**算法类型**：**有向无环图（DAG）构建**

**数据结构**：
- 使用 `NetworkX.DiGraph` 表示依赖图
- 节点：子任务（Subtask）
- 边：依赖关系（from → to）

**构建步骤**：
1. 添加所有子任务节点
2. 根据 `subtask.dependencies` 添加边
3. 检测循环依赖（如果存在则报错）

#### 4.2 拓扑排序算法

**算法类型**：**分层拓扑排序**

**算法流程**：
```python
layers = []
remaining_nodes = set(all_nodes)

while remaining_nodes:
    # 找到当前层：没有未处理的前置节点
    current_layer = []
    for node in remaining_nodes:
        if all predecessors are completed:
            current_layer.append(node)
            remaining_nodes.remove(node)
    
    if current_layer:
        layers.append(current_layer)
    else:
        break  # 检测到循环依赖
```

**结果**：
- 返回分层列表，每层内的任务可以并行执行
- 层与层之间按顺序执行

#### 4.3 AOE网络算法（Activity On Edge Network）

**算法类型**：**关键路径法（CPM - Critical Path Method）**

**核心概念**：
- **活动（Activity）**：子任务
- **事件（Event）**：活动的开始/结束节点
- **关键路径**：从开始到结束的最长路径
- **关键活动**：在关键路径上的活动

**时间参数计算**：
1. **最早开始时间（ES）**：从开始节点到当前节点的最长路径
2. **最早结束时间（EF）**：ES + 活动持续时间
3. **最晚开始时间（LS）**：从结束节点反向计算
4. **最晚结束时间（LF）**：LS + 活动持续时间
5. **总时差（TF）**：LS - ES（关键活动的TF = 0）

**关键路径计算**：
```python
# 使用动态规划计算最长路径
for event in topological_order:
    ES[event] = max(ES[predecessor] + duration for predecessor in predecessors)
    
# 反向计算LS
for event in reversed(topological_order):
    LS[event] = min(LS[successor] - duration for successor in successors)

# 关键活动：TF = 0
critical_activities = [activity for activity in activities if TF[activity] == 0]
```

---

### 5. 并行执行算法

#### 5.1 分层并行执行算法

**算法类型**：**线程池并行执行**

**执行流程**：
```python
for layer in layers:  # 按层执行
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(execute_subtask, subtask): subtask
            for subtask in layer
        }
        
        for future in as_completed(futures):
            result = future.result()
            # 处理结果
```

**并行度**：
- 同一层内的任务并行执行
- 不同层之间顺序执行
- `max_workers` 控制最大并发数

#### 5.2 重试机制算法

**算法类型**：**指数退避重试**

**重试策略**：
```python
for attempt in range(retry_limit):
    try:
        execute_subtask(subtask)
        return True
    except Exception as e:
        if attempt < retry_limit - 1:
            time.sleep(2 ** attempt)  # 指数退避：1s, 2s, 4s, ...
        else:
            return False
```

---

### 6. 路径规划算法（PathPlanner）

#### 6.1 A*算法（有网格时）

**算法类型**：**启发式搜索算法**

**核心公式**：
```
f(n) = g(n) + h(n)
```
- `g(n)`: 从起点到节点n的实际代价
- `h(n)`: 从节点n到终点的启发式估计（曼哈顿距离）

**算法流程**：
```python
open_set = PriorityQueue([start])
came_from = {}
g_score = {start: 0}
f_score = {start: h(start, goal)}

while open_set:
    current = open_set.pop()
    
    if current == goal:
        return reconstruct_path(came_from, current)
    
    for neighbor in neighbors(current):
        tentative_g = g_score[current] + cost(current, neighbor)
        
        if tentative_g < g_score.get(neighbor, inf):
            came_from[neighbor] = current
            g_score[neighbor] = tentative_g
            f_score[neighbor] = tentative_g + h(neighbor, goal)
            open_set.push(neighbor, f_score[neighbor])
```

#### 6.2 曼哈顿距离路径生成（无网格时）

**算法类型**：**轴优先组合策略**

**策略类型**：

1. **轴优先（axis_first）**：
   - 先沿X轴移动，再沿Y轴移动
   - 路径：`[(1,0), (1,0), ..., (0,1), (0,1), ...]`

2. **轴次优（axis_second）**：
   - 先沿Y轴移动，再沿X轴移动
   - 路径：`[(0,1), (0,1), ..., (1,0), (1,0), ...]`

3. **交替策略（alternating）**：
   - X和Y轴交替移动
   - 路径：`[(1,0), (0,1), (1,0), (0,1), ...]`

**生成多条路径**：
- 使用不同策略生成3条路径候选
- 计算每条路径的代价（步数、转弯次数）
- LLM选择最优路径

---

### 7. 结果聚合算法（ResultAggregator）

#### 7.1 智能子任务结果选择算法

**算法类型**：**优先级匹配策略**

**选择策略**（按优先级）：

1. **策略1：优先查找动作相关子任务**
   - 查找名字包含"动作序列生成"、"最优动作选择"等关键词的子任务

2. **策略2：倒序扫描，查找包含动作标识的结果**
   - 从最后一个子任务开始扫描
   - 查找包含 A/B/C 或关键动词的结果

3. **策略3：降级 - 使用第一个子任务**
   - 保持原有行为作为降级方案

4. **策略4：最后降级 - 使用第一个可用动作**
   - 如果所有策略都失败

#### 7.2 动作解析算法

**算法类型**：**多模式匹配**

**匹配模式**：

1. **选项字母匹配**：
   - 匹配 "A.", "B.", "C." 或 "选择A" 等

2. **关键词匹配**：
   - 提取动作的前3个关键词
   - 检查是否都在文本中

3. **核心动词匹配**：
   - 匹配核心动词：go, grasp, put, transport, explore

---

## 📊 算法复杂度分析

| 算法 | 时间复杂度 | 空间复杂度 | 说明 |
|------|------------|------------|------|
| 任务拆解 | O(n) | O(n) | n为任务描述长度 |
| 隐私评估 | O(n) | O(1) | n为文本长度 |
| 模型选择 | O(m) | O(1) | m为执行模式数量 |
| 拓扑排序 | O(V+E) | O(V+E) | V为节点数，E为边数 |
| AOE网络 | O(V+E) | O(V+E) | V为节点数，E为边数 |
| A*算法 | O(b^d) | O(b^d) | b为分支因子，d为深度 |
| 并行执行 | O(T/p) | O(p) | T为总时间，p为并行度 |

---

## 🎯 算法优化特性

### 1. 自适应拆解
- 根据任务复杂度自动调整拆解粒度
- 简单任务不拆解，复杂任务完整拆解

### 2. 多目标优化
- 平衡能力、隐私、成本、延迟四个目标
- 使用Pareto最优解

### 3. 并行执行
- 拓扑排序确定执行顺序
- 同层任务并行执行，提升效率

### 4. 智能路径规划
- 生成多条路径候选
- LLM选择最优路径

### 5. 降级保护
- 多层降级策略，确保功能始终可用

---

## 📚 总结

### TDW环境实际使用的算法

在TDW环境中，框架使用了以下算法和技术：

1. **任务拆解**：✅ 复杂度评估 + 规则基/启发式拆解 + Q-Learning（可选）
2. **隐私评估**：❌ **已禁用**（TDW低隐私场景，直接设置为LOW级别）
3. **模型选择**：✅ 多目标优化 + Pareto最优 + 自适应权重（可选）
4. **依赖管理**：✅ DAG构建 + 拓扑排序 + AOE网络（关键路径法）
5. **并行执行**：✅ 分层并行 + 线程池 + 指数退避重试
6. **路径规划**：✅ A*算法（有网格） + 曼哈顿距离（无网格）
7. **结果聚合**：✅ 智能子任务选择 + 多模式匹配

### 关键配置

- **隐私评估**：`disable_privacy_evaluation=True`（默认）
- **快速模式**：`fast_mode=True`（可选，跳过不必要的步骤）
- **轻量模式**：`lightweight_mode=True`（可选，简化任务拆解）

这些算法协同工作，实现了高效、智能、可扩展的任务处理框架。在TDW环境中，通过禁用隐私评估，框架专注于任务拆解、模型选择和并行执行，提升决策效率。

---

**最后更新**: 2025-11-28

