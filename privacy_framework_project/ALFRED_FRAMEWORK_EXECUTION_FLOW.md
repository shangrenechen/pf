# 框架在ALFRED基准测试环境中的执行流程详解

## 📋 概述

本文档详细说明任务混合拆解反馈框架如何在ALFRED基准测试环境中工作，包括Agent的工作机制、框架执行流程、各组件协调方式等。

---

## 🏗️ 整体架构

### 核心组件

框架在ALFRED中的架构包含以下核心组件：

```
┌─────────────────────────────────────────────────────────────┐
│                    ALFREDExecutor                           │
│              (顶层执行器，管理整个实验)                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                    ALFREDAgent                              │
│        (智能体，整合所有组件，协调任务执行)                    │
│  ┌──────────────┬──────────────┬──────────────┐            │
│  │ TaskAdapter  │ TaskManager  │ EnvBridge    │            │
│  │ (任务适配)    │ (任务管理)    │ (环境桥接)    │            │
│  └──────────────┴──────────────┴──────────────┘            │
│  ┌──────────────┬──────────────┐                          │
│  │ActionExecutor│ ActionHistory│                          │
│  │(动作执行)     │ (动作历史)    │                          │
│  └──────────────┴──────────────┘                          │
└─────────────────────────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              ALFRED/AI2THOR Environment                     │
│           (物理仿真环境，执行实际动作)                        │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔄 完整执行流程

### 阶段1: 实验初始化

#### 1.1 启动脚本 (`run_alfred_pf.py`)

```python
# 用户运行命令
python run_alfred_pf.py --mode pf --eval_split valid_seen --model gpt-4
```

**执行步骤**：

1. **解析命令行参数**
   - `mode`: 执行模式（pf=框架模式，baseline=基线模式）
   - `eval_split`: 数据集分割（valid_seen, valid_unseen等）
   - `model`: LLM模型（gpt-4等）
   - `decomposer_mode`: 拆解模式（llm推荐）
   - `max_steps`: 最大步数（默认1000）
   - 其他配置参数

2. **创建ALFREDExecutor**
   ```python
   executor = ALFREDExecutor()
   ```

3. **构建实验配置**
   ```python
   metadata = {
       "mode": "pf",
       "eval_split": "valid_seen",
       "model": "gpt-4",
       "decomposer_mode": "llm",
       "max_steps": 1000,
       ...
   }
   ```

4. **创建顶层子任务并执行**
   ```python
   subtask = Subtask(name="ALFRED实验", description="...", metadata=metadata)
   result = executor.execute(subtask)
   ```

#### 1.2 执行器初始化 (`ALFREDExecutor`)

**执行步骤**：

1. **切换到ALFRED目录**
   ```python
   os.chdir(ALFRED_ROOT)  # 确保在正确的工作目录
   ```

2. **创建ALFREDAgent**
   ```python
   self.agent = ALFREDAgent(config={
       "model": config.model,
       "decomposer_mode": config.decomposer_mode,
       "disable_privacy_evaluation": True,
       "max_steps": config.max_steps,
       "max_fails": config.max_fails,
   })
   ```

3. **加载任务列表**
   ```python
   tasks = self._load_tasks(eval_split, data_path)
   # 递归查找所有 traj_data.json 文件
   # 默认限制为10个任务（用于测试）
   ```

---

### 阶段2: Agent初始化 (`ALFREDAgent`)

#### 2.1 组件初始化

**执行步骤**：

1. **初始化环境桥接器 (`ALFREDEnvironmentBridge`)**
   ```python
   # 尝试初始化ThorEnv（AI2THOR环境）
   if THOR_ENV_AVAILABLE:
       self.env = ThorEnv()
   self.env_bridge = ALFREDEnvironmentBridge(self.env)
   ```
   - 如果环境可用，创建AI2THOR环境实例
   - 创建环境桥接器，用于与环境交互

2. **初始化动作执行器 (`ALFREDActionExecutor`)**
   ```python
   self.action_executor = ALFREDActionExecutor(self.env_bridge)
   ```
   - 负责将框架子任务转换为ALFRED动作
   - 处理动作执行历史

3. **初始化任务适配器 (`ALFREDTaskAdapter`)**
   ```python
   self.task_adapter = ALFREDTaskAdapter()
   ```
   - 将ALFRED任务JSON格式转换为框架的Task格式

4. **初始化任务管理器 (`ALFREDTaskManager`)**
   ```python
   self.task_manager = ALFREDTaskManager(
       config={...},
       enable_parallel=True,
       max_workers=2,
       disable_privacy_evaluation=True,  # ALFRED默认禁用
       model="gpt-4",
       decomposer_mode="llm",  # 推荐使用LLM拆解
       enable_semantic_topology=True,  # 可选：语义拓扑图
   )
   ```
   - **关键配置**：
     - `disable_privacy_evaluation=True`: ALFRED是家庭环境，隐私风险低
     - `decomposer_mode="llm"`: ALFRED任务描述清晰，适合LLM拆解
     - `enable_semantic_topology=True`: 可选，支持场景理解

5. **初始化状态跟踪**
   ```python
   self.current_task = None
   self.current_step = 0
   self.current_fails = 0
   self.action_history = []
   ```

---

### 阶段3: 单个任务执行循环

#### 3.1 任务设置 (`set_task`)

**执行步骤**：

1. **任务适配 (`ALFREDTaskAdapter.adapt_task`)**
   ```python
   task = self.task_adapter.adapt_task(alfred_task_json)
   ```
   
   **转换过程**：
   - 提取任务ID: `task_data["task_id"]`
   - 提取任务类型: `task_data["task_type"]`
   - 构建任务描述: 从`turk_annotations`提取`goal`和`instructions`
   - 创建框架的`Task`对象
   
   **示例转换**：
   ```python
   # ALFRED格式
   {
       "task_id": "trial_T20190909_044715_250790",
       "task_type": "look_at_obj_in_light",
       "turk_annotations": {
           "task_desc": "look at the clock under the lamp"
       }
   }
   
   # 转换为框架格式
   Task(
       task_id="trial_T20190909_044715_250790",
       description="Goal: look at the clock under the lamp\nInstructions: ...",
       task_type=TaskType.GENERAL
   )
   ```

2. **保存当前任务**
   ```python
   self.current_task = task
   ```

#### 3.2 环境重置 (`reset`)

**执行步骤**：

1. **重置AI2THOR环境**
   ```python
   if self.env and scene_name_or_num:
       self.env.reset(scene_name_or_num)  # 例如: "FloorPlan323"
   ```

2. **重置Agent状态**
   ```python
   self.current_step = 0
   self.current_fails = 0
   self.action_history = []
   self.action_executor.clear_action_history()
   # 注意：current_task 不会清空（保留任务信息）
   ```

#### 3.3 执行循环 (`_run_single_task`)

**主循环结构**：

```python
while not done and step < max_steps:
    # 1. 获取观察
    observation = self.agent.env_bridge.get_observation()
    
    # 2. 生成动作
    action = self.agent.act(observation)
    
    # 3. 检查停止条件
    if action.get("action") == "Stop":
        break
    
    # 4. 执行动作
    observation, done, info = self.agent.step(action)
    
    # 5. 记录动作
    action_history.append(action)
    
    # 6. 检查失败次数
    if not info.get("success", False):
        fails += 1
        if fails >= max_fails:
            break
    
    step += 1
```

---

### 阶段4: 动作生成 (`agent.act`)

这是框架的核心逻辑，包含完整的任务处理流程。

#### 4.1 前置检查

```python
# 检查步数限制
if self.current_step >= self.config.max_steps:
    return {"action": "Stop", "reason": "max_steps_reached"}

# 检查失败次数限制
if self.current_fails >= self.config.max_fails:
    return {"action": "Stop", "reason": "max_fails_reached"}

# 检查任务是否存在
if self.current_task is None:
    return {"action": "Stop", "reason": "no_task"}
```

#### 4.2 获取观察 (`get_observation`)

**执行步骤**：

1. **从环境获取事件数据**
   ```python
   if self.env and self.env.last_event:
       event = self.env.last_event
   ```

2. **提取观察信息**
   - **视觉观察**: RGB图像（`event.frame`）
   - **深度信息**: 深度图（`event.depth_frame`）
   - **场景状态**: 
     - Agent位置和旋转
     - 手持物体列表
     - 可见物体列表
     - 场景元数据

3. **构建观察字典**
   ```python
   observation = {
       "image": rgb_image,  # numpy array
       "depth": depth_image,  # numpy array (可选)
       "agent": {
           "position": [x, y, z],
           "rotation": {"x": ..., "y": ..., "z": ...},
           "camera_horizon": ...,
       },
       "objects": [
           {
               "object_id": "...",
               "object_type": "...",
               "visible": True/False,
               "position": [...],
           },
           ...
       ],
       "inventory": [...],  # 手持物体
   }
   ```

#### 4.3 构建任务描述（包含当前状态）

```python
task_description = self._build_task_description_with_state(observation)
```

**构建过程**：

1. **基础任务描述**
   - 从`self.current_task.description`获取原始任务描述
   - 包含goal和instructions

2. **添加当前状态信息**
   ```
   Goal: look at the clock under the lamp
   
   Current state:
   - Agent position: [x, y, z]
   - Agent rotation: {y: ...}
   - Holding: nothing
   - Visible objects: Bed, Lamp, Clock, ...
   ```

3. **返回完整描述**
   - 这样LLM可以根据当前状态做出决策

#### 4.4 任务管理器处理 (`task_manager.process_task`)

这是框架的核心处理逻辑，包含多个步骤：

##### 步骤1: 任务拆解 (Task Decomposition)

```python
subtasks = self.decomposer.decompose(task)
```

**LLM拆解模式流程**：

1. **构建拆解提示词**
   ```
   你现在是一个任务规划专家。请阅读下面的任务描述，并将其拆解为一条有序的子任务链。
   
   要求：
   - 只输出 JSON，不要有任何其他文字
   - 不要使用 markdown 代码块标记
   - 直接返回纯 JSON 格式
   
   JSON 格式必须为：
   {
     "subtasks": [
       {
         "id": "s1",
         "name": "子任务名称",
         "description": "对子任务要做什么的详细说明",
         "depends_on": [],
         "complexity_hint": 0.5,
         "preferred_mode": "cloud"
       }
     ]
   }
   
   任务描述：
   [任务描述和当前状态]
   ```

2. **调用LLM (CloudExecutor)**
   ```python
   temp_subtask = Subtask(name="Task Decomposition (LLM)", description=prompt)
   cloud = CloudExecutor(model="gpt-4")
   cloud.execute(temp_subtask)
   ```

3. **解析LLM返回的JSON**
   ```python
   # 提取JSON部分（去除markdown代码块）
   content = raw_result.strip()
   if "```json" in content:
       content = content.split("```json")[1].split("```")[0].strip()
   
   # 解析JSON
   data = json.loads(content)
   subtasks_data = data.get("subtasks", [])
   ```

4. **转换为Subtask对象**
   ```python
   for item in subtasks_data:
       subtask = Subtask(
           name=item["name"],
           description=item["description"],
           metadata={
               "llm_id": item["id"],
               "depends_on": item["depends_on"],
               "complexity_hint": item["complexity_hint"],
           }
       )
       subtasks.append(subtask)
   ```

**示例拆解结果**：
```
任务: "look at the clock under the lamp"

拆解为：
1. 确认台灯位置
2. 接近台灯
3. 寻找台灯下的钟
4. 观察钟表
```

5. **回退机制**
   - 如果JSON解析失败，自动回退到规则拆解模式
   - 规则拆解基于启发式方法，不依赖LLM

##### 步骤2: 模型选择 (Model Selection)

```python
for subtask in subtasks:
    # 跳过隐私评估（ALFRED禁用）
    if self.disable_privacy_evaluation:
        subtask.privacy_level = PrivacyLevel.LOW
        subtask.privacy_risk_score = 0.0
    
    # 评估复杂度
    self.model_selector.estimate_complexity(subtask)
    
    # 选择执行模式
    self.model_selector.select_execution_mode(subtask)
    
    # 🔄 ALFRED强制使用CLOUD模式（需要LLM规划）
    if subtask.execution_mode != ExecutionMode.CLOUD:
        subtask.execution_mode = ExecutionMode.CLOUD
```

**关键点**：
- ALFRED中**强制使用CLOUD模式**，因为需要LLM进行规划和理解
- 隐私评估被禁用（家庭环境，低隐私风险）

##### 步骤3: 语义拓扑图构建 (可选)

```python
if self.enable_semantic_topology and self.topological_planner:
    self._build_semantic_topology(subtasks, current_observation)
```

**功能**：
- 分析场景中物体的空间关系
- 构建语义拓扑图，理解"台灯下"、"桌子上"等关系
- 用于优化执行顺序

##### 步骤4: 执行子任务

**并行执行模式**：

```python
if self.enable_parallel:
    exec_stats = self._execute_parallel(subtasks)
```

**执行流程**：

1. **构建依赖图 (DAG)**
   ```python
   self.subtask_graph.build_from_subtasks(subtasks)
   # 分析子任务之间的依赖关系
   # 例如: "接近台灯" 依赖于 "确认台灯位置"
   ```

2. **计算执行顺序**
   ```python
   execution_order = self.subtask_graph.get_execution_order()
   # 返回: [[subtask1, subtask2], [subtask3], ...]
   # 同一层的子任务可以并行执行
   ```

3. **构建AOE网络**
   ```python
   self.aoe_network.build_from_subtasks(subtasks)
   self.aoe_network.calculate_critical_path()
   # 计算关键路径，优化执行顺序
   ```

4. **逐层执行**
   ```python
   for layer in execution_order:
       # 并行执行当前层的所有子任务
       results = self._execute_layer_parallel(layer)
   ```

**子任务执行过程**：

对于每个子任务（CLOUD模式）：

```python
# 1. 创建子任务提示词
prompt = f"""
执行以下子任务：{subtask.description}

当前观察：
[观察信息]

请输出执行结果。
"""

# 2. 调用LLM (CloudExecutor)
cloud = CloudExecutor(model="gpt-4")
result = cloud.execute(subtask)

# 3. 解析结果
subtask.result = {
    "result": result.get("result", ""),
    "content": result.get("content", ""),
    "tokens": result.get("tokens", 0),
    "action_sequence": [...],  # 如果有生成动作序列
}
```

##### 步骤5: 结果聚合

```python
aggregated_result = self.result_aggregator.aggregate(subtasks, task)
```

**聚合内容**：
- 合并所有子任务的结果
- 统计成功/失败数量
- 计算总token消耗
- 生成任务摘要

**返回结果结构**：
```python
{
    "summary": "任务执行摘要...",
    "subtasks": [subtask1, subtask2, ...],  # 包含结果的Subtask对象
    "statistics": {
        "total_subtasks": 4,
        "successful": 4,
        "failed": 0,
        "total_tokens": 1122,
    },
}
```

#### 4.5 动作提取 (`_extract_action_from_result`)

从任务管理器的结果中提取具体的ALFRED动作。

**提取流程**（多种方法依次尝试）：

1. **方法1: 从子任务结果中提取**
   ```python
   for subtask in subtasks:
       if hasattr(subtask, 'result') and isinstance(subtask.result, dict):
           action_sequence = subtask.result.get("action_sequence", [])
           if action_sequence:
               return action_sequence[0]  # 返回第一个动作
   ```

2. **方法2: 使用动作执行器生成**
   ```python
   # 如果子任务没有动作序列，根据描述生成
   temp_result = self.action_executor.execute(first_subtask)
   action_sequence = temp_result.get("action_sequence", [])
   if action_sequence:
       return action_sequence[0]
   ```
   
   **动作生成逻辑** (`ALFREDActionExecutor`):
   - 根据子任务描述的关键词匹配
   - 例如: "接近台灯" → `{"action": "MoveAhead"}`
   - 例如: "向左转" → `{"action": "RotateLeft"}`
   - 例如: "抓取物体" → `{"action": "PickupObject", "object_id": "..."}`

3. **方法3: 从summary文本推断**
   ```python
   summary_lower = summary.lower()
   if "move" in summary_lower or "前进" in summary_lower:
       return {"action": "MoveAhead"}
   elif "turn left" in summary_lower:
       return {"action": "RotateLeft"}
   # ... 其他关键词匹配
   ```

4. **方法4: 智能默认动作**
   ```python
   # 如果所有方法都失败，使用默认动作
   default_actions = [
       {"action": "RotateLeft"},
       {"action": "RotateRight"},
       {"action": "MoveAhead"},
       {"action": "LookUp"},
       {"action": "LookDown"},
   ]
   # 根据步数循环使用，避免卡在同一位置
   action_idx = self.current_step % len(default_actions)
   return default_actions[action_idx]
   ```

**ALFRED动作格式**：
```python
# 基本移动动作
{"action": "MoveAhead"}
{"action": "RotateLeft"}
{"action": "RotateRight"}
{"action": "LookUp"}
{"action": "LookDown"}

# 交互动作
{"action": "PickupObject", "object_id": "Apple_01"}
{"action": "PutObject", "object_id": "Apple_01", "receptacle_object_id": "CounterTop_01"}
{"action": "OpenObject", "object_id": "Microwave_01"}
{"action": "ToggleObject", "object_id": "LightSwitch_01"}
```

---

### 阶段5: 动作执行 (`agent.step`)

#### 5.1 执行动作

```python
result = self.env_bridge.execute_action(action)
```

**执行流程** (`ALFREDEnvironmentBridge.execute_action`):

1. **检查环境是否可用**
   ```python
   if not self.env:
       return {"success": False, "error_message": "环境未初始化"}
   ```

2. **转换动作格式**
   ```python
   # 框架动作格式 → ALFRED API格式
   alfred_action = self._convert_action(action)
   # 例如: {"action": "MoveAhead"} → {"action": "MoveAhead", "moveMagnitude": 0.25}
   ```

3. **调用AI2THOR环境**
   ```python
   event = self.env.step(alfred_action)
   # event包含执行结果、新观察、元数据等
   ```

4. **检查执行结果**
   ```python
   success = event.metadata.get("lastActionSuccess", False)
   if not success:
       error = event.metadata.get("errorMessage", "Unknown error")
       # 如果是阻挡错误，可以尝试回避
       if "blocking" in error.lower():
           # 尝试旋转回避
           rotate_action = {"action": "RotateLeft"}
           rotate_result = self.execute_action(rotate_action)
   ```

5. **返回结果**
   ```python
   return {
       "success": success,
       "observation": self.get_observation(),
       "error_message": error if not success else None,
       "metadata": event.metadata,
   }
   ```

#### 5.2 检查任务完成

```python
done = self._check_task_completion(observation)
```

**检查流程** (`_check_task_completion`):

1. **调用环境桥接器的检查方法**
   ```python
   if self.env_bridge:
       return self.env_bridge.check_task_completion(self.current_task, observation)
   ```

2. **检查目标条件** (`ALFREDEnvironmentBridge._check_goal_conditions`)
   ```python
   # 从任务数据中提取目标条件
   goal_conditions = task_data.get("pddl_params", {}).get("goal_conditions", [])
   
   # 检查每个条件是否满足
   for condition in goal_conditions:
       if not self._check_condition(condition, observation):
           return False
   
   return True  # 所有条件都满足
   ```

**ALFRED目标条件示例**：
```python
goal_conditions = [
    {
        "type": "visible",
        "object_id": "Clock_01",
    },
    {
        "type": "under",
        "object_id": "Clock_01",
        "reference_object": "Lamp_01",
    },
]
```

#### 5.3 更新状态

```python
# 更新失败计数
if not success:
    self.current_fails += 1

# 获取新观察
observation = result.get("observation", self.env_bridge.get_observation())

# 构建返回信息
info = {
    "success": success,
    "step": self.current_step,
    "fails": self.current_fails,
    "action": action,
}
```

---

### 阶段6: 任务评估和结果保存

#### 6.1 评估任务完成情况

```python
goal_satisfied = self._check_goal_satisfied(task_data, observation)
goal_conditions_met = self._check_goal_conditions(task_data, observation)
```

**计算指标**：

1. **Success Rate**
   ```python
   success = goal_satisfied  # True/False
   ```

2. **Goal Condition Success Rate**
   ```python
   goal_condition_success_rate = satisfied_conditions / total_conditions
   ```

3. **Path Length Weighted Success Rate (SPL)**
   ```python
   expert_path_length = len(task_data["plan"]["low_actions"])
   agent_path_length = step
   spl = success * min(1.0, expert_path_length / max(agent_path_length, 1))
   ```

#### 6.2 保存结果

```python
result = {
    "task_id": task_id,
    "task_type": task_data.get("task_type"),
    "success": goal_satisfied,
    "goal_condition_success": goal_condition_success_rate == 1.0,
    "path_length": step,
    "expert_path_length": expert_path_length,
    "spl": spl,
    "goal_condition_success_rate": goal_condition_success_rate,
    "action_history": action_history,
}

# 保存到文件
self._save_results(all_results)
```

---

## 🔍 Agent工作机制详解

### Agent的核心职责

`ALFREDAgent`是一个**协调器**，负责整合所有组件：

1. **任务管理**: 通过`TaskManager`进行任务拆解和规划
2. **环境交互**: 通过`EnvironmentBridge`获取观察和执行动作
3. **动作生成**: 通过`ActionExecutor`生成ALFRED动作
4. **状态跟踪**: 维护当前任务、步数、失败次数等状态

### Agent的状态机

```
[初始化]
    ↓
[设置任务] (set_task)
    ↓
[重置环境] (reset)
    ↓
[执行循环开始]
    ↓
    ├─→ [获取观察] (get_observation)
    │       ↓
    │   [生成动作] (act)
    │       ├─→ [检查限制] (步数/失败次数)
    │       ├─→ [任务管理器处理] (拆解、规划、执行)
    │       └─→ [提取动作]
    │       ↓
    │   [执行动作] (step)
    │       ├─→ [环境执行] (execute_action)
    │       ├─→ [检查完成] (check_task_completion)
    │       └─→ [更新状态]
    │       ↓
    ├─→ [检查停止条件]
    │       ├─→ 完成? → [结束]
    │       ├─→ 超步数? → [结束]
    │       └─→ 失败过多? → [结束]
    │       ↓
    └─→ [继续循环]
            ↓
        [评估和保存结果]
```

---

## 🎯 框架在ALFRED中的关键特性

### 1. 任务拆解 (Task Decomposition)

**LLM模式优势**：
- 理解自然语言任务描述
- 自动识别关键步骤
- 灵活适应不同任务类型

**示例**：
```
输入: "look at the clock under the lamp"
拆解: ["确认台灯位置", "接近台灯", "寻找台灯下的钟", "观察钟表"]
```

### 2. 强制CLOUD模式

**原因**：
- ALFRED任务需要理解自然语言指令
- 需要根据观察做出决策
- LLM擅长这种场景

**实现**：
```python
# 无论模型选择器选择什么模式，都强制为CLOUD
subtask.execution_mode = ExecutionMode.CLOUD
```

### 3. 隐私评估禁用

**原因**：
- ALFRED是家庭环境仿真
- 任务不涉及敏感信息
- 降低计算开销

**实现**：
```python
self.disable_privacy_evaluation = True
self.privacy_evaluator.enable_ml = False
```

### 4. 并行执行优化

**虽然ALFRED任务主要是顺序的，但框架仍会**：
- 分析依赖关系
- 构建DAG
- 识别可并行部分
- 优化执行顺序

### 5. 语义拓扑图 (可选)

**功能**：
- 理解场景中物体的空间关系
- 例如："台灯下"、"桌子上"、"冰箱里"
- 优化执行顺序

### 6. 智能动作提取

**多种方法**：
- 从LLM结果中提取动作序列
- 根据描述生成动作
- 关键词匹配推断
- 智能默认动作（避免卡住）

### 7. 错误处理和恢复

**机制**：
- 阻挡错误自动回避（旋转）
- 失败次数跟踪
- 步数限制保护
- JSON解析失败回退到规则拆解

---

## 📊 执行示例

### 完整流程示例

**任务**: "look at the clock under the lamp"

**执行步骤**：

1. **任务设置**
   ```
   Task ID: trial_T20190909_044715_250790
   Scene: FloorPlan323
   ```

2. **环境重置**
   ```
   重置场景: FloorPlan323
   Agent位置: [0, 0, 0]
   手持: nothing
   ```

3. **第一次动作生成 (Step 0)**

   **观察**:
   ```
   Agent position: [0, 0, 0]
   Visible objects: Bed, Window, Door
   ```

   **任务拆解** (LLM):
   ```
   1. 确认台灯位置
   2. 接近台灯
   3. 寻找台灯下的钟
   4. 观察钟表
   ```

   **子任务执行**:
   ```
   子任务1 (确认台灯位置):
   → LLM分析: "需要寻找台灯，可能在不同房间"
   → 结果: "台灯可能在卧室或客厅"
   → 动作: {"action": "RotateLeft"} (探索)
   ```

   **提取动作**: `{"action": "RotateLeft"}`

4. **执行动作 (Step 0)**
   ```
   动作: RotateLeft
   结果: Success
   新观察: Agent旋转了15度，可见物体更新
   ```

5. **第二次动作生成 (Step 1)**

   **观察**:
   ```
   Agent position: [0, 0, 0]
   Rotation: 15度
   Visible objects: Bed, Lamp, Clock
   ```

   **任务拆解** (基于新观察):
   ```
   1. 确认台灯位置 ✓ (已看到)
   2. 接近台灯
   3. 寻找台灯下的钟 ✓ (已看到)
   4. 观察钟表
   ```

   **子任务执行**:
   ```
   子任务2 (接近台灯):
   → LLM分析: "需要移动到台灯附近"
   → 动作: {"action": "MoveAhead"}
   ```

   **提取动作**: `{"action": "MoveAhead"}`

6. **执行动作 (Step 1)**
   ```
   动作: MoveAhead
   结果: Success
   新观察: Agent向前移动，更接近台灯
   ```

7. **继续执行...**
   ```
   Step 2: MoveAhead (继续接近)
   Step 3: LookDown (向下看，寻找钟)
   Step 4: (检查完成条件)
   → Goal Condition: Clock visible under Lamp ✓
   → Task Complete!
   ```

8. **任务评估**
   ```
   Success: True
   Goal Condition Success: True
   Path Length: 4 steps
   Expert Path Length: 5 steps
   SPL: 1.0 * (5/4) = 1.25 (capped at 1.0) = 1.0
   ```

---

## 🎨 框架优势

### 1. 智能规划

- **LLM理解能力**: 理解自然语言任务描述
- **自适应拆解**: 根据任务复杂度自动调整拆解粒度
- **依赖管理**: 自动识别和管理子任务依赖

### 2. 鲁棒性

- **多层备用机制**: JSON解析失败 → 规则拆解，动作提取失败 → 智能默认
- **错误恢复**: 阻挡自动回避，失败重试
- **状态跟踪**: 完整的动作历史和状态管理

### 3. 可扩展性

- **模块化设计**: 各组件独立，易于替换和扩展
- **适配器模式**: 易于适配新的环境（已适配TDW、StarDojo、ALFRED）
- **配置灵活**: 支持多种拆解模式、执行模式

### 4. 可解释性

- **清晰的执行流程**: 每个步骤都有日志记录
- **依赖图可视化**: 生成子任务依赖图
- **结果可追溯**: 完整的动作历史和中间结果

---

## 📝 总结

框架在ALFRED中的工作流程可以概括为：

1. **初始化**: 创建Agent、环境桥接、任务管理器等组件
2. **任务适配**: 将ALFRED任务JSON转换为框架Task格式
3. **环境重置**: 重置AI2THOR环境到指定场景
4. **执行循环**: 
   - 获取观察
   - 任务拆解（LLM）
   - 模型选择（强制CLOUD）
   - 执行子任务（LLM规划）
   - 提取动作
   - 执行动作
   - 检查完成
5. **评估保存**: 计算指标，保存结果

**核心特点**：
- 使用LLM进行任务理解和规划
- 强制CLOUD模式（需要LLM）
- 禁用隐私评估（家庭环境）
- 多层备用机制（提高鲁棒性）
- 智能动作提取（多种方法）

---

**文档版本**: v1.0  
**创建日期**: 2025-12-24  
**最后更新**: 2025-12-24

