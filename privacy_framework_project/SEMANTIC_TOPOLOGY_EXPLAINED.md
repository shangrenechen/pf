# 语义拓扑图工作原理详解

> **目的**：详细解释语义拓扑图（Semantic Topology Graph）是如何工作的，以及它在任务规划中发挥的具体作用。

---

## 📖 一、核心概念

### 1.1 什么是语义拓扑图？

**语义拓扑图**是一个**双层规划架构**中的高层抽象层：

```
┌─────────────────────────────────────────┐
│  高层：语义拓扑图（Semantic Topology）    │
│  - 节点 = 语义区域（房间、交互点、区域）  │
│  - 边 = 可通行连接关系                    │
│  - 规划单位：语义概念（如"去农场"）       │
└─────────────────────────────────────────┘
                    ↓
┌─────────────────────────────────────────┐
│  低层：路径规划（Path Planning）          │
│  - 节点 = 具体坐标 [x, y]                │
│  - 边 = 移动步骤                         │
│  - 规划单位：具体动作（如"move(5,10)"）  │
└─────────────────────────────────────────┘
```

### 1.2 为什么需要语义拓扑图？

**问题**：传统规划方式依赖具体坐标，导致：
- ❌ **环境耦合**：地图改变需要重新规划
- ❌ **难以复用**：每个任务都要重新计算路径
- ❌ **语义缺失**：无法理解"去农场"这样的高层概念

**解决方案**：语义拓扑图提供：
- ✅ **环境无关**：规划基于语义概念，不依赖具体坐标
- ✅ **可复用**：相同的语义区域可以在不同任务间复用
- ✅ **语义清晰**：规划逻辑可解释、易理解

---

## 🔄 二、工作流程

### 2.1 完整流程概览

```
任务描述："清理农场区域的杂草"
    ↓
【步骤1：任务拆解】
子任务列表：
  - 导航到农场区域
  - 识别并清理杂草
  - 验证清理结果
    ↓
【步骤2：语义区域提取】
从观察数据（obs）中提取：
  - location_farm: 农场位置区域
  - interaction_5_10: 杂草交互点1 [5, 10]
  - interaction_6_11: 杂草交互点2 [6, 11]
    ↓
【步骤3：构建语义拓扑图】
创建语义节点：
  - location_farm (type: location)
  - interaction_5_10 (type: interaction_point, position: [5, 10])
  - interaction_6_11 (type: interaction_point, position: [6, 11])
  
构建拓扑连接：
  - location_farm → interaction_5_10
  - interaction_5_10 → interaction_6_11
    ↓
【步骤4：语义路径规划】
在语义拓扑图上规划：
  语义路径 = ["location_farm", "interaction_5_10", "interaction_6_11"]
    ↓
【步骤5：子任务映射】
将子任务映射到语义区域：
  - "导航到农场区域" → location_farm
  - "识别并清理杂草" → interaction_5_10, interaction_6_11
    ↓
【步骤6：低层路径规划】
为每个语义区域生成具体路径：
  - location_farm → interaction_5_10: 
    路径 = [move(1,0), move(2,0), ..., move(5,10)]
  - interaction_5_10 → interaction_6_11:
    路径 = [move(6,11)]
    ↓
【步骤7：执行】
按顺序执行技能调用序列
```

---

## 🏗️ 三、具体工作机制

### 3.1 语义区域提取（`_extract_semantic_regions`）

**输入**：观察数据 `obs`
```python
obs = {
    "current_location": "Farm",           # 当前位置
    "target_positions": [[5, 10], [6, 11]],  # 目标位置
    "surroundings": {...},                # 周围环境
    "obj_per_room": {...}                 # 每个房间的物体
}
```

**处理**：
1. **提取位置区域**：从 `current_location` 创建 `location_farm`
2. **提取交互点**：从 `target_positions` 创建 `interaction_5_10`, `interaction_6_11`
3. **提取区域**：从 `surroundings` 推断区域（如"杂草区域"）
4. **提取建筑**：从 `buildings` 提取建筑区域

**输出**：语义区域列表
```python
semantic_regions = [
    {
        "type": "location",
        "id": "location_farm",
        "name": "Farm",
        "position": None  # 位置区域没有具体坐标
    },
    {
        "type": "interaction_point",
        "id": "interaction_5_10",
        "name": "interaction_point_weed_0",
        "position": [5, 10]
    },
    {
        "type": "interaction_point",
        "id": "interaction_6_11",
        "name": "interaction_point_weed_1",
        "position": [6, 11]
    }
]
```

### 3.2 拓扑连接推断（`_infer_connected_regions`）

**规则**：
1. **位置区域 ↔ 交互点**：如果交互点在位置区域内，自动连接
2. **交互点 ↔ 交互点**：如果两个交互点距离 ≤ 5 格，自动连接

**示例**：
```python
# location_farm 连接到所有在农场内的交互点
location_farm.connected_regions = ["interaction_5_10", "interaction_6_11"]

# interaction_5_10 和 interaction_6_11 距离很近，相互连接
interaction_5_10.connected_regions = ["interaction_6_11"]
interaction_6_11.connected_regions = ["interaction_5_10"]
```

### 3.3 子任务映射（`_infer_target_semantic_region`）

**策略**：
1. **从 metadata 直接获取**：如果子任务有 `target_semantic_region`
2. **从目标位置推断**：匹配子任务的 `target_position` 与语义节点的 `position`
3. **从描述关键词推断**：匹配"农场"、"房屋"等关键词
4. **默认映射**：映射到当前位置区域

**示例**：
```python
# 子任务："导航到农场区域"
subtask.metadata = {"target_location": "Farm"}
→ 映射到 location_farm

# 子任务："清理杂草"（位置 [5, 10]）
subtask.metadata = {"target_position": [5, 10]}
→ 映射到 interaction_5_10
```

### 3.4 语义路径规划（`plan_subgoal_sequence`）

**算法**：在语义拓扑图上使用**最短路径算法**（NetworkX）

**步骤**：
1. **推断起点**：查找 `type="location"` 的节点（当前位置）
2. **推断目标**：查找所有映射了子任务的语义区域
3. **计算路径**：使用 `nx.shortest_path()` 找到最短语义路径

**示例**：
```python
# 起点：location_farm
# 目标：interaction_5_10, interaction_6_11

# 在拓扑图上计算最短路径
semantic_path = nx.shortest_path(
    topological_graph,
    "location_farm",
    "interaction_5_10"  # 选择最近的目标
)
# 结果：["location_farm", "interaction_5_10"]

# 然后继续规划到下一个目标
semantic_path = ["location_farm", "interaction_5_10", "interaction_6_11"]
```

### 3.5 语义到技能的转换（`subgoal_to_skill_calls`）

**过程**：
1. **获取语义节点位置**：从 `semantic_node.position` 获取坐标
2. **调用路径规划器**：使用 `PathPlanner.generate_candidates()` 生成多条路径
3. **选择最优路径**：按步数最少选择
4. **转换为技能调用**：将路径转换为 `skill_calls` 序列

**示例**：
```python
# 语义节点：interaction_5_10 (position: [5, 10])
# 当前位置：[0, 0]

# 生成路径候选
candidates = path_planner.generate_candidates(
    start=[0, 0],
    goals=[[5, 10]],
    k=3
)

# 选择最优路径（步数最少）
best_path = min(candidates, key=lambda c: c.cost["steps"])

# 转换为技能调用
skill_calls = best_path.skill_calls
# 结果：["move_relative(dx=1, dy=0)", "move_relative(dx=2, dy=0)", ..., "move_relative(dx=5, dy=10)"]
```

---

## 💡 四、实际作用示例

### 4.1 场景：TDW 搬运任务

**任务**："将苹果从厨房运到卧室"

#### 传统方式（无语义拓扑图）

```python
# 1. 任务拆解
subtasks = [
    Subtask(name="导航到 [10, 5]", metadata={"target_position": [10, 5]}),  # 厨房
    Subtask(name="抓取苹果", metadata={"target_position": [10, 5]}),
    Subtask(name="导航到 [20, 15]", metadata={"target_position": [20, 15]}),  # 卧室
    Subtask(name="放置苹果", metadata={"target_position": [20, 15]})
]

# 2. 路径规划（每次都基于具体坐标）
for subtask in subtasks:
    if "target_position" in subtask.metadata:
        path = path_planner.generate_candidates(
            start=current_pos,
            goals=[subtask.metadata["target_position"]],  # 硬编码坐标
            k=3
        )
```

**问题**：
- ❌ 如果地图改变，坐标 `[10, 5]` 可能不再有效
- ❌ 无法理解"去厨房"这样的语义概念
- ❌ 每个任务都要重新规划，无法复用

#### 语义拓扑图方式

```python
# 1. 任务拆解（语义导向）
subtasks = [
    Subtask(name="导航到厨房", metadata={"target_location": "Kitchen"}),
    Subtask(name="抓取苹果", metadata={"target_object": "apple"}),
    Subtask(name="导航到卧室", metadata={"target_location": "Bedroom"}),
    Subtask(name="放置苹果", metadata={"target_location": "Bedroom"})
]

# 2. 语义区域提取（从观察自动提取）
semantic_regions = [
    {"type": "location", "id": "location_kitchen", "name": "Kitchen", "position": None},
    {"type": "location", "id": "location_bedroom", "name": "Bedroom", "position": None},
    {"type": "interaction_point", "id": "interaction_10_5", "name": "apple_interaction", "position": [10, 5]},
    {"type": "interaction_point", "id": "interaction_20_15", "name": "bed_interaction", "position": [20, 15]}
]

# 3. 构建语义拓扑图
semantic_graph.build_semantic_topology(subtasks, obs)
# 自动创建语义节点和拓扑连接

# 4. 语义路径规划
semantic_path = ["location_kitchen", "interaction_10_5", "location_bedroom", "interaction_20_15"]

# 5. 低层路径规划（自动从语义节点获取坐标）
for region_id in semantic_path:
    node = semantic_graph.semantic_nodes[region_id]
    if node.position:  # 如果有具体位置
        path = path_planner.generate_candidates(
            start=current_pos,
            goals=[node.position],  # 从语义节点动态获取坐标
            k=3
        )
```

**优势**：
- ✅ **语义清晰**："去厨房"而不是"去 [10, 5]"
- ✅ **环境无关**：如果地图改变，只需更新语义节点的 `position`，规划逻辑不变
- ✅ **可复用**：`location_kitchen` 可以在多个任务中复用

---

## 🎯 五、关键优势总结

### 5.1 规划层次分离

```
高层规划（语义拓扑图）：
  - 输入：任务描述（"清理农场"）
  - 输出：语义路径（["location_farm", "interaction_5_10"]）
  - 特点：环境无关、可复用、可解释

低层规划（路径规划）：
  - 输入：语义节点位置（[5, 10]）
  - 输出：技能调用序列（["move(1,0)", "move(2,0)", ...]）
  - 特点：精确、高效、可执行
```

### 5.2 环境泛化能力

**场景1**：相同任务，不同地图

```
地图A：农场在 [10, 20]，杂草在 [12, 22]
地图B：农场在 [50, 60]，杂草在 [52, 62]

传统方式：
  - 地图A：规划路径 [10,20] → [12,22]
  - 地图B：需要重新规划 [50,60] → [52,62]
  - ❌ 无法复用

语义拓扑图方式：
  - 地图A：语义路径 ["location_farm", "interaction_weed_1"]
  - 地图B：语义路径 ["location_farm", "interaction_weed_1"]（相同！）
  - ✅ 只需更新语义节点的 position，规划逻辑完全复用
```

### 5.3 可解释性

**传统方式**：
```
规划结果：[move(1,0), move(2,0), ..., move(5,10)]
→ 难以理解：为什么要这样移动？
```

**语义拓扑图方式**：
```
规划结果：
  语义路径：location_farm → interaction_5_10
  具体路径：[move(1,0), move(2,0), ..., move(5,10)]
→ 清晰理解：先到农场区域，再到杂草交互点
```

---

## 📊 六、在代码中的实际应用

### 6.1 TDW 环境中的使用

```python
# 在 TdwTaskManager.process_task() 中
def process_task(self, description: str, **kwargs):
    # 1. 任务拆解
    subtasks = self.decomposer.decompose(task)
    
    # 2. 构建语义拓扑图（如果启用）
    if self.enable_semantic_topology:
        current_state = kwargs.get("current_state", {})
        self._build_semantic_topology(subtasks, current_state)
        # 内部会：
        #   - 提取语义区域
        #   - 构建拓扑图
        #   - 规划语义路径
        #   - 将语义信息注入到子任务 metadata
    
    # 3. 执行子任务（子任务已包含语义路径信息）
    for subtask in subtasks:
        # subtask.metadata 中已包含：
        #   - semantic_region_id: "interaction_5_10"
        #   - semantic_region_order: 0
        #   - semantic_region_name: "interaction_point_weed_0"
        self._execute_subtask(subtask)
```

### 6.2 语义信息在子任务中的体现

```python
# 子任务执行时，可以从 metadata 获取语义信息
subtask.metadata = {
    "semantic_region_id": "interaction_5_10",
    "semantic_region_order": 0,  # 在语义路径中的顺序
    "semantic_region_name": "interaction_point_weed_0",
    # ... 其他元数据
}

# 决策器可以根据语义信息做更智能的决策
if subtask.metadata.get("semantic_region_id"):
    # 知道这个子任务对应哪个语义区域
    # 可以优先选择继续导航到该区域，而不是中断
    pass
```

---

## 🔍 七、调试和验证

### 7.1 查看语义拓扑图构建日志

运行实验时，应该看到类似日志：

```
✅ 语义拓扑图规划已启用（TDW）
🔨 开始构建语义拓扑图...
提取到 3 个语义区域
✅ 语义拓扑图构建完成: 3 个语义节点, 2 条拓扑边
✅ 语义拓扑规划完成（TDW）: Farm -> interaction_5_10 -> interaction_6_11
📊 语义拓扑统计（TDW）: 3 个语义节点, 2 条拓扑边
```

### 7.2 检查子任务 metadata

子任务的 `metadata` 中应该包含语义信息：

```python
# 查看子任务链文件（subtask_chain_*.json）
{
  "subtasks": [
    {
      "name": "导航到农场区域",
      "metadata": {
        "semantic_region_id": "location_farm",
        "semantic_region_order": 0,
        "semantic_region_name": "Farm"
      }
    },
    {
      "name": "清理杂草",
      "metadata": {
        "semantic_region_id": "interaction_5_10",
        "semantic_region_order": 1,
        "semantic_region_name": "interaction_point_weed_0"
      }
    }
  ]
}
```

---

## 📝 八、总结

### 8.1 核心价值

1. **环境无关规划**：规划基于语义概念，不依赖具体坐标
2. **跨任务复用**：相同的语义区域可以在不同任务间复用
3. **高低层解耦**：高层语义规划与低层路径规划分离
4. **可解释性强**：语义路径清晰易懂，便于调试

### 8.2 适用场景

**适合**：
- ✅ 需要在多个相似地图上执行相同任务
- ✅ 希望规划逻辑可解释、可复用
- ✅ 任务具有明确的语义区域（如"去农场"、"清理区域"）

**不适合**：
- ❌ 一次性任务，不需要复用
- ❌ 观察数据质量差，无法提取语义区域
- ❌ 任务完全依赖精确坐标，无语义概念

### 8.3 与原有功能的协作

语义拓扑图**完全兼容**现有功能：
- ✅ 保留 `SubtaskGraph` 的 DAG 依赖图
- ✅ 保留 `AOENetwork` 的关键路径分析
- ✅ 保留 `PathPlanner` 的多路径候选
- ✅ 保留 `ExperienceLearning` 的经验回放

**只是增加了一层语义抽象**，让规划更加智能和可复用。

---

## 🔗 相关文档

- `SEMANTIC_TOPOLOGY_IMPLEMENTATION.md` - 实施说明
- `DEEPPLANNER_FEASIBILITY_ANALYSIS.MD` - DeepPlanner 可行性分析
- `MULTI_PATH_NAVIGATION.md` - 多路径导航（低层路径规划）

