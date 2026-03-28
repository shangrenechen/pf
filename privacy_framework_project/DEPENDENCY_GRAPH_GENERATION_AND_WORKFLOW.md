# 依赖图生成与工作机制深度分析

> **目的**：深入分析框架中依赖图（Dependency Graph）的生成方式、图结构构建机制，以及LLM如何根据图结构执行任务。

---

## 📋 目录

1. [依赖图生成方式](#一依赖图生成方式)
2. [图结构构建机制](#二图结构构建机制)
3. [图结构如何工作](#三图结构如何工作)
4. [LLM与图结构的交互](#四llm与图结构的交互)
5. [实际执行流程](#五实际执行流程)
6. [代码实现细节](#六代码实现细节)

---

## 一、依赖图生成方式

### 1.1 两种生成模式

框架支持**两种依赖图生成模式**：

#### 模式1：规则模式（Rule Mode）

**生成方式**：使用**预定义的规则模板**，不调用LLM

**特点**：
- ✅ **不依赖LLM**：完全基于规则，速度快
- ✅ **结构固定**：相同任务类型总是生成相同的依赖结构
- ✅ **可预测**：结果稳定，便于调试

**规则定义示例**（`task_decomposer.py`）：

```python
TaskType.PLANNING: [
    {"name": "状态分析", "complexity": 0.4, "dependencies": []},
    {"name": "目标识别", "complexity": 0.5, "dependencies": [0]},
    {"name": "策略规划", "complexity": 0.7, "dependencies": [1]},
    {"name": "动作序列生成", "complexity": 0.6, "dependencies": [2]}
]
```

**生成的依赖关系**：
```
状态分析 (无依赖)
    ↓
目标识别 (依赖: 状态分析)
    ↓
策略规划 (依赖: 目标识别)
    ↓
动作序列生成 (依赖: 策略规划)
```

**代码位置**：`privacy_framework/core/task_decomposer.py` → `_rule_based_decompose()`

#### 模式2：LLM模式（LLM Mode）

**生成方式**：通过**提示词调用LLM**，让模型生成子任务和依赖关系

**特点**：
- ✅ **灵活性强**：LLM根据任务内容动态生成依赖关系
- ✅ **语义理解**：能够理解任务语义，生成更合理的依赖
- ⚠️ **需要API调用**：依赖LLM API，可能有延迟和成本
- ⚠️ **结果不稳定**：相同任务可能生成不同的依赖结构

**提示词模板**（`task_decomposer.py` → `_decompose_with_llm()`）：

```python
prompt = f"""
你现在是一个任务规划专家。请阅读下面的任务描述，并将其拆解为一条有序的子任务链。

要求：
- 只输出 JSON，无需任何解释性文字。
- JSON 格式必须为：
{{
  "subtasks": [
    {{
      "id": "s1",
      "name": "子任务名称",
      "description": "对子任务要做什么的详细说明",
      "depends_on": [],
      "complexity_hint": 0.5,
      "preferred_mode": "cloud"
    }}
  ]
}}
- id 为字符串，如 "s1"、"s2"...
- depends_on 是 id 列表，用于表示依赖关系，可以为空列表。
- preferred_mode 只能是 "cloud"、"local" 或 "secure"。

任务描述：
{task.description}
"""
```

**LLM输出示例**：

```json
{
  "subtasks": [
    {
      "id": "s1",
      "name": "确认台灯位置",
      "description": "在场景中找到台灯的位置",
      "depends_on": [],
      "complexity_hint": 0.3,
      "preferred_mode": "cloud"
    },
    {
      "id": "s2",
      "name": "接近台灯",
      "description": "移动到台灯附近",
      "depends_on": ["s1"],
      "complexity_hint": 0.4,
      "preferred_mode": "cloud"
    },
    {
      "id": "s3",
      "name": "打开台灯",
      "description": "执行打开台灯的动作",
      "depends_on": ["s2"],
      "complexity_hint": 0.5,
      "preferred_mode": "cloud"
    }
  ]
}
```

**生成的依赖关系**：
```
确认台灯位置 (无依赖)
    ↓
接近台灯 (依赖: s1)
    ↓
打开台灯 (依赖: s2)
```

**代码位置**：`privacy_framework/core/task_decomposer.py` → `_decompose_with_llm()`

### 1.2 TaskBench专用模式

对于TaskBench环境，框架提供了**专用的拆解器**（`TaskBenchTaskDecomposer`），支持两种依赖类型：

#### Resource依赖类型

**特点**：依赖关系基于**资源依赖**（如工具的输出作为另一个工具的输入）

**提示词特点**：
- 强调工具参数必须与`input-type`字段对齐
- 使用`<node-j>`引用其他节点的输出
- 依赖关系必须与参数依赖对齐

**示例**：
```json
{
  "subtasks": [
    {
      "id": "s1",
      "name": "读取文件",
      "tool": "read_file",
      "arguments": ["file.txt"],
      "depends_on": []
    },
    {
      "id": "s2",
      "name": "处理文本",
      "tool": "process_text",
      "arguments": ["<node-0>"],  // 引用s1的输出
      "depends_on": ["s1"]  // 资源依赖
    }
  ]
}
```

#### Temporal依赖类型

**特点**：依赖关系基于**时间顺序**（API调用的顺序）

**提示词特点**：
- 强调任务链接（task_links）反映时间依赖
- 格式化为"Step x: Call xxx tool with xxx: 'xxx'"
- 每个步骤依赖前一步骤

**示例**：
```json
{
  "subtasks": [
    {
      "id": "s1",
      "name": "Step 1: Call read_file",
      "description": "Step 1: Call read_file with file: 'data.txt'",
      "tool": "read_file",
      "arguments": [{"name": "file", "value": "data.txt"}],
      "depends_on": []
    },
    {
      "id": "s2",
      "name": "Step 2: Call process_text",
      "description": "Step 2: Call process_text with text: '...'",
      "tool": "process_text",
      "arguments": [{"name": "text", "value": "<node-0>"}],
      "depends_on": ["s1"]  // 时间依赖
    }
  ]
}
```

**代码位置**：`taskbench_task_decomposer.py` → `_build_resource_prompt()` / `_build_temporal_prompt()`

---

## 二、图结构构建机制

### 2.1 基础图结构（SubtaskGraph）

**数据结构**：使用**NetworkX的DiGraph（有向图）**

**节点（Node）**：
- 每个子任务（Subtask）对应一个节点
- 节点ID：`subtask.subtask_id`
- 节点属性：
  ```python
  {
      "subtask": <Subtask对象>,
      "name": "子任务名称",
      "status": "pending" | "completed" | "failed"
  }
  ```

**边（Edge）**：
- 表示依赖关系：`A → B` 表示B依赖于A（A必须在B之前执行）
- 边的方向：从依赖项指向被依赖项
- 边属性：无额外属性（纯依赖关系）

**构建过程**（`subtask_graph.py` → `build_from_subtasks()`）：

```python
def build_from_subtasks(self, subtasks: List[Subtask]):
    # 步骤1: 添加所有节点
    for subtask in subtasks:
        self.add_subtask(subtask)
    
    # 步骤2: 创建名称到ID的映射
    name_to_id = {
        self.graph.nodes[node_id]["name"]: node_id 
        for node_id in self.graph.nodes()
    }
    
    # 步骤3: 添加依赖关系（dependencies存储的是名称，需要转换为ID）
    for subtask in subtasks:
        for dep_name in subtask.dependencies:
            dep_id = name_to_id.get(dep_name)
            if dep_id:
                self.add_dependency(dep_id, subtask.subtask_id)
```

**关键点**：
1. **依赖关系来源**：从`subtask.dependencies`字段读取
2. **名称映射**：依赖关系可能使用名称，需要转换为ID
3. **循环检测**：构建后使用`nx.is_directed_acyclic_graph()`检测循环依赖

### 2.2 AOE网结构（Activity On Edge Network）

**数据结构**：**AOE网（Activity On Edge Network）**

**特点**：
- **节点 = 事件（Event）**：活动的开始或结束时刻
- **边 = 活动（Activity）**：子任务本身，有权重（执行时间）
- **用途**：计算关键路径、时间参数、优化执行顺序

**转换规则**（`aoe_network.py` → `build_from_subtasks()`）：

```python
# 步骤1: 为每个子任务创建开始和结束事件节点
for subtask in subtasks:
    start_event = f"E{event_counter}"
    end_event = f"E{event_counter + 1}"
    event_counter += 2
    
    # 添加事件节点
    self.graph.add_node(start_event, event_type="start", subtask_id=subtask.subtask_id)
    self.graph.add_node(end_event, event_type="end", subtask_id=subtask.subtask_id)

# 步骤2: 创建活动边（子任务）
for subtask in subtasks:
    start_event, end_event = subtask_events[subtask.subtask_id]
    duration = self._calculate_activity_duration(subtask)  # 计算权重
    
    # 添加活动边
    self.graph.add_edge(
        start_event, 
        end_event,
        weight=duration,  # 权重 = 执行时间
        subtask_id=subtask.subtask_id,
        subtask_name=subtask.name,
        duration=duration
    )

# 步骤3: 处理依赖关系
# 如果子任务A依赖子任务B，则A的开始事件必须在B的结束事件之后
for subtask in subtasks:
    for dep_name in subtask.dependencies:
        dep_id = name_to_id.get(dep_name)
        if dep_id and dep_id in subtask_events:
            dep_end_event, _ = subtask_events[dep_id]
            curr_start_event, _ = subtask_events[subtask.subtask_id]
            
            # 添加依赖边（权重为0）
            self.graph.add_edge(
                dep_end_event,
                curr_start_event,
                weight=0,
                dependency=True
            )
```

**权重计算**（`_calculate_activity_duration()`）：

```python
def _calculate_activity_duration(self, subtask: Subtask) -> float:
    base_time = 1.0
    
    # 复杂度影响（0-1，越高时间越长）
    complexity = getattr(subtask, 'complexity_score', 0.5)
    complexity_factor = 1.0 + complexity * 2.0  # 1.0 - 3.0倍
    
    # 隐私风险影响
    privacy_risk = getattr(subtask, 'privacy_risk_score', 0.3)
    privacy_factor = 1.0 + privacy_risk * 0.5  # 1.0 - 1.5倍
    
    # 执行模式影响
    execution_mode = getattr(subtask, 'execution_mode', None)
    mode_factors = {
        'local': 1.0,
        'cloud': 0.8,  # 云端可能更快
        'sanitized_cloud': 0.9,
        'secure_container': 1.2  # 安全容器可能更慢
    }
    mode_factor = mode_factors.get(execution_mode.value, 1.0)
    
    duration = base_time * complexity_factor * privacy_factor * mode_factor
    return round(duration, 2)
```

**关键路径计算**（`calculate_critical_path()`）：

```python
def calculate_critical_path(self) -> List[str]:
    # 计算从起始节点到结束节点的最长路径
    longest_paths = nx.dag_longest_path(
        self.graph, 
        weight='weight',
        default_weight=0
    )
    
    # 提取关键路径上的活动（边）
    critical_activities = []
    for i in range(len(longest_paths) - 1):
        u, v = longest_paths[i], longest_paths[i + 1]
        edge_data = self.graph.get_edge_data(u, v)
        
        # 跳过虚拟边和依赖边
        if edge_data and not edge_data.get('virtual', False) and not edge_data.get('dependency', False):
            subtask_id = edge_data.get('subtask_id')
            if subtask_id:
                critical_activities.append(subtask_id)
    
    return critical_activities
```

---

## 三、图结构如何工作

### 3.1 拓扑排序（Topological Sort）

**目的**：确定子任务的执行顺序，将DAG转换为执行层级

**算法**：使用**分层拓扑排序**

**实现**（`subtask_graph.py` → `get_execution_order()`）：

```python
def get_execution_order(self) -> List[List[Subtask]]:
    # 检查是否为DAG
    if not nx.is_directed_acyclic_graph(self.graph):
        raise ValueError("子任务图包含循环依赖")
    
    # 使用拓扑排序分层
    layers = []
    remaining_nodes = set(self.graph.nodes())
    
    while remaining_nodes:
        # 找到当前层：没有未处理的前置节点
        current_layer = []
        for node_id in list(remaining_nodes):
            predecessors = set(self.graph.predecessors(node_id))
            # 如果所有前置节点都已处理（不在remaining_nodes中）
            if not predecessors.intersection(remaining_nodes):
                current_layer.append(self.graph.nodes[node_id]["subtask"])
                remaining_nodes.remove(node_id)
        
        if current_layer:
            layers.append(current_layer)
        else:
            break  # 防止死循环
    
    return layers
```

**执行层级示例**：

```
原始依赖图：
A → B → D
A → C → D

拓扑排序结果：
Layer 0: [A]           # 无依赖，可立即执行
Layer 1: [B, C]        # 依赖A，A完成后可并行执行
Layer 2: [D]           # 依赖B和C，B和C完成后执行
```

**关键点**：
- **同一层的子任务可以并行执行**
- **下一层必须等待上一层完成**
- **自动处理复杂依赖关系**

### 3.2 依赖检查机制

**目的**：在执行前检查子任务的所有依赖是否已完成

**实现**（`subtask_graph.py` → `get_executable_subtasks()`）：

```python
def get_executable_subtasks(self) -> List[Subtask]:
    executable = []
    
    for node_id in self.graph.nodes():
        node_data = self.graph.nodes[node_id]
        
        # 跳过已执行的任务
        if node_data["status"] != "pending":
            continue
        
        # 检查所有依赖是否已完成
        predecessors = list(self.graph.predecessors(node_id))
        all_deps_completed = all(
            self.graph.nodes[pred]["status"] == "completed"
            for pred in predecessors
        )
        
        if all_deps_completed:
            executable.append(node_data["subtask"])
    
    return executable
```

**工作流程**：

```
初始状态：
A: pending, B: pending, C: pending, D: pending

依赖关系：
A → B, A → C, B → D, C → D

第1轮检查：
- A: 无依赖 → 可执行
- B: 依赖A（pending） → 不可执行
- C: 依赖A（pending） → 不可执行
- D: 依赖B和C（pending） → 不可执行
可执行列表：[A]

执行A后：
A: completed, B: pending, C: pending, D: pending

第2轮检查：
- A: completed → 跳过
- B: 依赖A（completed） → 可执行
- C: 依赖A（completed） → 可执行
- D: 依赖B和C（pending） → 不可执行
可执行列表：[B, C]  # 可以并行执行

执行B和C后：
A: completed, B: completed, C: completed, D: pending

第3轮检查：
- D: 依赖B和C（completed） → 可执行
可执行列表：[D]
```

### 3.3 关键路径优化

**目的**：识别关键路径上的任务，优先执行以缩短总执行时间

**关键路径定义**：
- **关键路径**：从起始节点到结束节点的**最长路径**
- **关键活动**：关键路径上的活动，时间余量为0
- **非关键活动**：不在关键路径上的活动，有时间余量

**优化策略**（`aoe_network.py` → `optimize_execution_order()`）：

```python
def optimize_execution_order(self, subtasks: List[Subtask]) -> List[Subtask]:
    # 计算关键路径和时间参数
    self.calculate_critical_path()
    time_params = self.calculate_time_parameters()
    
    # 分离关键任务和非关键任务
    critical_activities = set(self.get_critical_activities())
    critical_subtasks = []
    non_critical_subtasks = []
    
    for subtask in subtasks:
        if subtask.subtask_id in critical_activities:
            critical_subtasks.append(subtask)
        else:
            non_critical_subtasks.append(subtask)
    
    # 按最早开始时间排序
    critical_subtasks.sort(key=lambda s: self.earliest_times.get(...))
    non_critical_subtasks.sort(key=lambda s: self.earliest_times.get(...))
    
    # 合并：关键任务在前，非关键任务在后
    optimized_order = critical_subtasks + non_critical_subtasks
    
    return optimized_order
```

**优化效果**：

```
原始顺序（按依赖关系）：
A → B → D
A → C → E

关键路径：A → B → D（总时长：10）
非关键路径：A → C → E（总时长：8）

优化后顺序：
1. 优先执行关键路径：A → B → D
2. 并行执行非关键路径：C → E（在B执行时并行执行C）

总执行时间：10（而不是18）
```

---

## 四、LLM与图结构的交互

### 4.1 LLM如何理解图结构

**重要发现**：**LLM并不直接"看到"图结构**，而是通过以下方式间接理解：

#### 方式1：通过提示词描述依赖关系

在LLM模式中，提示词要求LLM生成包含`depends_on`字段的JSON：

```python
prompt = f"""
要求：
- depends_on 是 id 列表，用于表示依赖关系，可以为空列表。
- 如果子任务A依赖子任务B，则在A的depends_on中添加B的id。

任务描述：
{task.description}
"""
```

**LLM理解过程**：
1. LLM读取任务描述
2. LLM理解任务语义，识别子任务之间的逻辑依赖
3. LLM生成JSON，包含`depends_on`字段
4. 框架解析JSON，构建图结构

#### 方式2：通过执行顺序提示

在执行阶段，框架会将图结构转换为**执行顺序描述**，传递给LLM：

```python
# 在子任务执行时，LLM会看到：
execution_context = f"""
当前需要执行的子任务：
- 子任务1: {subtask1.name}
- 子任务2: {subtask2.name}  # 依赖子任务1

已完成的任务：
- {completed_subtask.name}
"""
```

### 4.2 LLM如何根据图结构执行任务

**执行流程**：

```
步骤1: 任务拆解（LLM生成依赖关系）
  ↓
步骤2: 构建依赖图（框架处理）
  ↓
步骤3: 拓扑排序（确定执行顺序）
  ↓
步骤4: 逐层执行（LLM执行每层任务）
  ↓
步骤5: 依赖检查（确保依赖完成）
  ↓
步骤6: 继续下一层
```

**关键代码**（`task_manager.py` → `_execute_parallel()`）：

```python
def _execute_parallel(self, subtasks: List[Subtask]) -> Dict[str, Any]:
    # 步骤1: 构建任务依赖图
    graph = SubtaskGraph()
    graph.build_from_subtasks(subtasks)
    
    # 步骤2: 获取执行顺序（拓扑排序）
    layers = graph.get_execution_order()
    
    # 步骤3: 逐层执行
    for layer_idx, layer_subtasks in enumerate(layers):
        logger.info(f"执行第 {layer_idx + 1} 层: {len(layer_subtasks)} 个子任务")
        
        # 同一层的子任务可以并行执行
        for subtask in layer_subtasks:
            # 检查依赖是否完成
            if self._check_dependencies(subtask, graph):
                # 执行子任务（调用LLM）
                self._execute_subtask(subtask)
                # 标记为已完成
                graph.mark_completed(subtask.subtask_id)
            else:
                logger.warning(f"子任务 {subtask.name} 的依赖未完成，跳过")
```

**LLM执行子任务时的上下文**：

```python
def _execute_subtask(self, subtask: Subtask):
    # 构建执行上下文
    context = {
        "subtask_name": subtask.name,
        "subtask_description": subtask.description,
        "completed_dependencies": self._get_completed_dependencies(subtask),
        "current_state": self._get_current_state()
    }
    
    # 调用LLM执行子任务
    if subtask.execution_mode == ExecutionMode.CLOUD:
        result = self.cloud_executor.execute(subtask, context=context)
    else:
        result = self.local_executor.execute(subtask, context=context)
    
    return result
```

### 4.3 图结构对LLM决策的影响

**影响方式**：

1. **执行顺序约束**：LLM必须按照图结构确定的顺序执行
2. **依赖信息提示**：LLM可以看到已完成任务的输出，作为当前任务的输入
3. **并行执行提示**：LLM知道哪些任务可以并行执行

**示例**：

```
任务："打开台灯"

依赖图：
确认台灯位置 → 接近台灯 → 打开台灯

LLM执行过程：

第1步：执行"确认台灯位置"
  - LLM输入：任务描述 + 当前观察
  - LLM输出：台灯位置 = [5, 10]
  - 框架：标记"确认台灯位置"为completed

第2步：执行"接近台灯"
  - LLM输入：任务描述 + 当前观察 + 已完成任务输出（台灯位置=[5, 10]）
  - LLM输出：导航路径 = [move(1,0), move(2,0), ..., move(5,10)]
  - 框架：标记"接近台灯"为completed

第3步：执行"打开台灯"
  - LLM输入：任务描述 + 当前观察 + 已完成任务输出（已接近台灯）
  - LLM输出：动作 = interact(台灯)
  - 框架：标记"打开台灯"为completed
```

---

## 五、实际执行流程

### 5.1 完整执行流程

```
用户提交任务："打开台灯"
    ↓
【阶段1：任务拆解】
TaskManager.process_task()
    ↓
选择拆解模式：
  - 规则模式：使用预定义规则
  - LLM模式：调用LLM生成子任务链
    ↓
生成子任务列表：
  [
    Subtask(name="确认台灯位置", dependencies=[]),
    Subtask(name="接近台灯", dependencies=["确认台灯位置"]),
    Subtask(name="打开台灯", dependencies=["接近台灯"])
  ]
    ↓
【阶段2：构建依赖图】
SubtaskGraph.build_from_subtasks(subtasks)
    ↓
创建节点：
  - Node("确认台灯位置")
  - Node("接近台灯")
  - Node("打开台灯")
    ↓
创建边：
  - Edge("确认台灯位置" → "接近台灯")
  - Edge("接近台灯" → "打开台灯")
    ↓
拓扑排序：
  Layer 0: ["确认台灯位置"]
  Layer 1: ["接近台灯"]
  Layer 2: ["打开台灯"]
    ↓
【阶段3：执行子任务】
逐层执行：
    ↓
Layer 0: 执行"确认台灯位置"
  - 调用LLM（CloudExecutor）
  - LLM返回：台灯位置 = [5, 10]
  - 标记为completed
    ↓
Layer 1: 执行"接近台灯"
  - 检查依赖：依赖"确认台灯位置"（completed）✓
  - 调用LLM，传入已完成任务的输出
  - LLM返回：导航路径
  - 标记为completed
    ↓
Layer 2: 执行"打开台灯"
  - 检查依赖：依赖"接近台灯"（completed）✓
  - 调用LLM，传入已完成任务的输出
  - LLM返回：交互动作
  - 标记为completed
    ↓
【阶段4：聚合结果】
ResultAggregator.aggregate(subtasks)
    ↓
返回最终结果
```

### 5.2 并行执行示例

```
任务："同时清理两个房间的垃圾"

依赖图：
识别垃圾位置 → 清理房间A
            → 清理房间B
            ↓
        验证清理结果

拓扑排序：
Layer 0: ["识别垃圾位置"]
Layer 1: ["清理房间A", "清理房间B"]  # 可以并行
Layer 2: ["验证清理结果"]

执行过程：
    ↓
Layer 0: 执行"识别垃圾位置"
  - LLM返回：房间A垃圾位置=[10,5], 房间B垃圾位置=[20,15]
  - 标记为completed
    ↓
Layer 1: 并行执行"清理房间A"和"清理房间B"
  - 线程1: 执行"清理房间A"（使用房间A的位置）
  - 线程2: 执行"清理房间B"（使用房间B的位置）
  - 等待两个线程都完成
  - 标记为completed
    ↓
Layer 2: 执行"验证清理结果"
  - 检查依赖：依赖"清理房间A"和"清理房间B"（completed）✓
  - 调用LLM验证
  - 标记为completed
```

---

## 六、代码实现细节

### 6.1 关键类和方法

#### SubtaskGraph类

**文件位置**：`privacy_framework/core/subtask_graph.py`

**核心方法**：

1. **`build_from_subtasks()`**：从子任务列表构建图
   ```python
   def build_from_subtasks(self, subtasks: List[Subtask]):
       # 添加节点
       for subtask in subtasks:
           self.add_subtask(subtask)
       
       # 添加依赖关系
       for subtask in subtasks:
           for dep_name in subtask.dependencies:
               dep_id = name_to_id.get(dep_name)
               if dep_id:
                   self.add_dependency(dep_id, subtask.subtask_id)
   ```

2. **`get_execution_order()`**：获取执行顺序（拓扑排序）
   ```python
   def get_execution_order(self) -> List[List[Subtask]]:
       layers = []
       remaining_nodes = set(self.graph.nodes())
       
       while remaining_nodes:
           current_layer = []
           for node_id in list(remaining_nodes):
               predecessors = set(self.graph.predecessors(node_id))
               if not predecessors.intersection(remaining_nodes):
                   current_layer.append(self.graph.nodes[node_id]["subtask"])
                   remaining_nodes.remove(node_id)
           
           if current_layer:
               layers.append(current_layer)
       
       return layers
   ```

3. **`get_executable_subtasks()`**：获取当前可执行的子任务
   ```python
   def get_executable_subtasks(self) -> List[Subtask]:
       executable = []
       for node_id in self.graph.nodes():
           node_data = self.graph.nodes[node_id]
           if node_data["status"] != "pending":
               continue
           
           predecessors = list(self.graph.predecessors(node_id))
           all_deps_completed = all(
               self.graph.nodes[pred]["status"] == "completed"
               for pred in predecessors
           )
           
           if all_deps_completed:
               executable.append(node_data["subtask"])
       
       return executable
   ```

#### TaskDecomposer类

**文件位置**：`privacy_framework/core/task_decomposer.py`

**核心方法**：

1. **`_decompose_with_llm()`**：使用LLM拆解任务
   ```python
   def _decompose_with_llm(self, task: Task) -> List[Subtask]:
       # 构造提示词
       prompt = f"""
       你现在是一个任务规划专家。请阅读下面的任务描述，并将其拆解为一条有序的子任务链。
       
       要求：
       - depends_on 是 id 列表，用于表示依赖关系，可以为空列表。
       
       任务描述：
       {task.description}
       """
       
       # 调用LLM
       temp_subtask = Subtask(name="Task Decomposition", description=prompt)
       cloud = CloudExecutor(config=self.config, model=self.model)
       cloud.execute(temp_subtask)
       
       # 解析JSON
       data = json.loads(raw_result)
       
       # 转换为Subtask列表
       subtasks = []
       for item in data["subtasks"]:
           st = Subtask(
               name=item["name"],
               description=item["description"],
               metadata={"depends_on": item.get("depends_on", [])}
           )
           subtasks.append(st)
       
       return subtasks
   ```

2. **`_rule_based_decompose()`**：基于规则拆解
   ```python
   def _rule_based_decompose(self, task: Task) -> List[Subtask]:
       subtasks = []
       rules = self.decomposition_rules.get(task.task_type, [])
       
       for i, rule in enumerate(rules):
           subtask = Subtask(
               name=rule["name"],
               description=f"{rule['name']}: {task.description}",
               metadata={"rule_dependencies": rule["dependencies"]}
           )
           
           # 设置依赖关系
           if rule["dependencies"]:
               subtask.dependencies = [
                   subtasks[dep_idx].subtask_id 
                   for dep_idx in rule["dependencies"]
               ]
           
           subtasks.append(subtask)
       
       return subtasks
   ```

#### AOENetwork类

**文件位置**：`privacy_framework/core/aoe_network.py`

**核心方法**：

1. **`build_from_subtasks()`**：构建AOE网
2. **`calculate_critical_path()`**：计算关键路径
3. **`calculate_time_parameters()`**：计算时间参数
4. **`optimize_execution_order()`**：优化执行顺序

### 6.2 数据流

```
Subtask对象
    ↓
dependencies字段（List[str]）
    ↓
SubtaskGraph.build_from_subtasks()
    ↓
NetworkX DiGraph
    ↓
拓扑排序 → 执行层级
    ↓
逐层执行 → LLM调用
    ↓
结果聚合 → 最终输出
```

### 6.3 可视化

框架支持将依赖图可视化保存为PNG图片：

```python
# 在task_manager.py中
graph.visualize(str(graph_path))
graph.visualize_aoe_network(str(aoe_path))
```

**可视化内容**：
- 节点：子任务，颜色表示状态（pending/completed/failed）
- 边：依赖关系，箭头表示方向
- 关键路径：金色高亮显示
- 执行层级：分层布局

---

## 📊 总结

### 核心要点

1. **依赖图生成方式**：
   - **规则模式**：预定义规则，不调用LLM，速度快但灵活性低
   - **LLM模式**：通过提示词调用LLM，灵活但需要API调用

2. **图结构构建**：
   - 使用**NetworkX DiGraph**构建有向无环图（DAG）
   - 节点=子任务，边=依赖关系
   - 支持**AOE网**进行关键路径分析

3. **图结构如何工作**：
   - **拓扑排序**确定执行顺序，分为多个层级
   - **同一层可并行执行**，下一层必须等待上一层完成
   - **依赖检查**确保依赖完成后再执行

4. **LLM与图结构的交互**：
   - LLM**不直接看到图结构**，而是通过提示词理解依赖关系
   - 框架将图结构转换为**执行顺序和上下文信息**传递给LLM
   - LLM根据依赖信息和已完成任务的输出执行当前任务

### 优势

- ✅ **自动化依赖管理**：框架自动处理依赖关系，无需手动管理
- ✅ **并行执行优化**：自动识别可并行执行的任务
- ✅ **关键路径优化**：优先执行关键任务，缩短总执行时间
- ✅ **灵活生成方式**：支持规则和LLM两种模式，适应不同场景

### 适用场景

- ✅ **复杂任务拆解**：需要多个步骤且有依赖关系的任务
- ✅ **并行执行优化**：有多个可并行执行子任务的任务
- ✅ **关键路径优化**：需要优化执行顺序的任务
- ✅ **可解释性要求**：需要可视化依赖关系的任务

---

## 🔗 相关文档

- `SUBTASK_CHAIN_EXPLAINED.md` - 子任务链生成模式说明
- `FRAMEWORK_EXECUTION_FLOW_AND_ALGORITHMS.md` - 框架执行流程与算法
- `SEMANTIC_TOPOLOGY_EXPLAINED.md` - 语义拓扑图工作原理
- `AOE_NETWORK_OPTIMIZATION.md` - AOE网优化说明

