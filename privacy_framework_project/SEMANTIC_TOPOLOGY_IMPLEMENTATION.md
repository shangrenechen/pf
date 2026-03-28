# 语义拓扑图实施说明

> **实施日期**: 2025-11-21  
> **基于**: DeepPlanner 论文的语义拓扑图规划思想  
> **状态**: ✅ 已完成核心实现

---

## 📋 概述

语义拓扑图是 DeepPlanner 的核心贡献之一，它实现了**高层语义规划与低层技能执行**的解耦。本实施将该思想引入 Privacy Framework，使任务规划从"依赖具体地图像素"升级为"基于语义区域的拓扑规划"。

### 核心价值

1. **跨任务统一规划**：所有任务统一映射到语义拓扑图，规划逻辑可复用
2. **环境无关性**：拓扑规划不依赖具体地图，便于跨环境迁移
3. **高层抽象**：High-level: semantic graph planning → Low-level: skill executor

---

## 🔄 实施前后对比

### 之前的实现方式（实施前）

#### 规划层次结构

```
任务描述
    ↓
LLM/规则拆解 → 子任务列表 (Subtask[])
    ↓
SubtaskGraph (DAG依赖图)
    ├─ 子任务节点（Subtask）
    ├─ 依赖边（dependencies）
    └─ AOE网（关键路径分析）
    ↓
PathPlanner (多路径候选)
    ├─ 基于具体坐标 [x, y]
    ├─ A* / Manhattan 算法
    └─ 生成 K 条候选路径
    ↓
GameActionExecutor
    └─ 执行具体的 skill_calls
```

#### 特点

- ✅ **优点**：
  - 子任务依赖关系清晰（DAG 拓扑排序）
  - 支持并行执行（同层任务）
  - 多路径候选提供灵活性
  - AOE 网优化关键路径

- ❌ **局限**：
  - **规划依赖具体坐标**：需要知道精确的 [x, y] 位置
  - **环境耦合度高**：不同地图需要重新规划
  - **缺少语义抽象**：无法理解"去农场区域"这样的高层语义
  - **跨任务复用困难**：每个任务都要重新生成路径规划
  - **规划粒度混合**：高层任务规划与低层路径规划混在一起

#### 示例：清理任务（实施前）

```python
# 1. 子任务拆解
subtasks = [
    Subtask(name="导航到位置 [5, 10]", metadata={"target_position": [5, 10]}),
    Subtask(name="清理杂草", metadata={"target_position": [5, 10]}),
    Subtask(name="导航到位置 [6, 11]", metadata={"target_position": [6, 11]}),
    Subtask(name="清理杂草", metadata={"target_position": [6, 11]}),
]

# 2. 路径规划（基于具体坐标）
path1 = path_planner.generate_candidates(
    start=[0, 0],
    goals=[[5, 10]],  # 硬编码坐标
    k=3
)

path2 = path_planner.generate_candidates(
    start=[5, 10],
    goals=[[6, 11]],  # 硬编码坐标
    k=3
)

# 3. 执行（直接使用路径）
execute_path(path1.best_path)
execute_action("use", position=[5, 10])
execute_path(path2.best_path)
execute_action("use", position=[6, 11])
```

**问题**：
- 如果地图改变，坐标 `[5, 10]` 可能不再有效
- 无法理解"清理农场区域的所有杂草"这样的高层语义
- 每个任务都需要精确坐标，难以泛化

---

### 现在的实现方式（实施后）

#### 规划层次结构

```
任务描述
    ↓
LLM/规则拆解 → 子任务列表 (Subtask[])
    ↓
EnhancedSubtaskGraph (语义拓扑图)
    ├─ 子任务图（继承 SubtaskGraph）
    ├─ 语义节点层（SemanticNode）
    │   ├─ location: "Farm", "House", "Shop"
    │   ├─ interaction_point: "weed_5_10", "crop_6_11"
    │   └─ area: "weeds_area", "crops_area"
    ├─ 拓扑图（语义节点间的连接）
    └─ 子任务 ↔ 语义节点映射
    ↓
TopologicalPlanner (语义路径规划)
    ├─ 在语义拓扑图上规划
    ├─ 输出：语义区域序列
    └─ 例如：["location_farm", "interaction_5_10", "interaction_6_11"]
    ↓
PathPlanner (低层路径规划)
    ├─ 为每个语义区域生成路径
    └─ 输入：语义节点的 position 属性
    ↓
GameActionExecutor
    └─ 执行具体的 skill_calls
```

#### 特点

- ✅ **优点**：
  - **语义抽象**：规划基于"农场区域"、"交互点"等语义概念
  - **环境无关**：拓扑规划不依赖具体地图布局
  - **跨任务复用**：相同的语义区域可以在不同任务间复用
  - **高低层解耦**：高层语义规划与低层路径规划分离
  - **可解释性强**：语义路径清晰易懂
  - **保留原有功能**：仍然支持 DAG、AOE 网、多路径等

- ⚠️ **新增复杂度**：
  - 需要语义区域提取逻辑（依赖观察数据质量）
  - 拓扑图构建需要额外的计算

#### 示例：清理任务（实施后）

```python
# 1. 子任务拆解（语义导向）
subtasks = [
    Subtask(name="导航到农场区域", metadata={"target_location": "Farm"}),
    Subtask(name="清理杂草区域", metadata={"target_area": "weeds_area"}),
    Subtask(name="验证清理结果", metadata={"action_type": "verification"}),
]

# 2. 语义拓扑图构建（自动从观察提取）
semantic_graph.build_semantic_topology(subtasks, obs)
# 自动提取：
# - location_farm: 当前位置
# - interaction_weed_1: 杂草交互点 [5, 10]
# - interaction_weed_2: 杂草交互点 [6, 11]

# 3. 语义路径规划（高层）
semantic_path = planner.plan_subgoal_sequence(semantic_graph)
# 结果: ["location_farm", "interaction_weed_1", "interaction_weed_2"]

# 4. 低层路径规划（自动转换）
for region_id in semantic_path:
    node = semantic_graph.semantic_nodes[region_id]
    # 自动获取语义节点的位置
    path = path_planner.generate_candidates(
        start=current_pos,
        goals=[node.position],  # 从语义节点获取坐标
        k=3
    )
    execute_path(path.best_path)
```

**优势**：
- 语义清晰："清理农场区域的杂草"而不是"去 [5,10] 和 [6,11]"
- 环境无关：如果地图改变，只需更新语义节点的 position，规划逻辑不变
- 可复用：`location_farm` 可以在多个任务中复用

---

### 关键差异对比表

| 维度 | 实施前 | 实施后 |
|------|--------|--------|
| **规划层次** | 单层（子任务 → 路径） | 双层（语义规划 → 路径规划） |
| **规划依据** | 具体坐标 [x, y] | 语义区域（location, interaction_point） |
| **环境依赖** | 高度依赖（坐标绑定地图） | 低度依赖（语义抽象） |
| **跨任务复用** | 困难（需重新规划） | 容易（语义区域可复用） |
| **可解释性** | 中等（路径序列） | 高（语义路径） |
| **泛化能力** | 低（地图变化需重规划） | 高（拓扑结构可迁移） |
| **规划粒度** | 混合（任务+路径） | 分离（语义+路径） |
| **核心数据结构** | SubtaskGraph (DAG) | EnhancedSubtaskGraph (DAG + 语义拓扑) |
| **路径规划输入** | 直接坐标 `[5, 10]` | 语义节点 `interaction_weed_1.position` |
| **任务适配** | 规则/启发式 | 规则/启发式 + 语义提取 |

---

### 兼容性说明

✅ **完全向后兼容**：
- `EnhancedSubtaskGraph` 继承自 `SubtaskGraph`，保留所有原有功能
- 原有的 DAG 依赖图、AOE 网、多路径规划等功能完全保留
- 如果没有启用语义拓扑（`enable_semantic_topology=False`），行为与之前完全一致

🔧 **渐进式升级**：
- 可以逐步启用语义拓扑功能
- 现有的任务管理器无需修改即可使用新功能
- 语义提取失败时自动降级到原有规划方式

---

## 📊 实际代码对比示例

### 场景：清理农场区域的杂草

#### 实施前（基于坐标的规划）

```python
# ❌ 实施前：直接使用坐标
manager = StardojoTaskManager()

# 任务拆解
subtasks = [
    Subtask(
        name="导航到 [5, 10]",
        metadata={"target_position": [5, 10]}  # 硬编码坐标
    ),
    Subtask(
        name="清理杂草",
        metadata={"target_position": [5, 10]}
    ),
    Subtask(
        name="导航到 [6, 11]",
        metadata={"target_position": [6, 11]}  # 硬编码坐标
    ),
    Subtask(
        name="清理杂草",
        metadata={"target_position": [6, 11]}
    ),
]

# 路径规划（每次都基于具体坐标）
for subtask in subtasks:
    if subtask.metadata.get("target_position"):
        path = path_planner.generate_candidates(
            start=current_pos,
            goals=[subtask.metadata["target_position"]],  # 直接使用坐标
            k=3
        )
        # 执行路径...
```

**问题**：
- 坐标硬编码，难以复用
- 地图变化需要修改所有坐标
- 无法表达"清理所有杂草"这样的语义

#### 实施后（基于语义的规划）

```python
# ✅ 实施后：基于语义区域
manager = EnhancedStardojoTaskManager(enable_semantic_topology=True)

# 任务拆解（语义导向）
subtasks = [
    Subtask(
        name="导航到农场区域",
        metadata={"target_location": "Farm"}  # 语义区域
    ),
    Subtask(
        name="清理杂草区域",
        metadata={"target_area": "weeds_area"}  # 语义区域
    ),
    Subtask(
        name="验证清理结果",
        metadata={"action_type": "verification"}
    ),
]

# 语义拓扑图自动构建
# - 从 obs 提取: location_farm, interaction_weed_1, interaction_weed_2
# - 自动推断连接关系
# - 自动映射子任务到语义节点

# 语义路径规划
semantic_path = ["location_farm", "interaction_weed_1", "interaction_weed_2"]

# 低层路径规划（自动从语义节点获取坐标）
for region_id in semantic_path:
    node = semantic_graph.semantic_nodes[region_id]
    path = path_planner.generate_candidates(
        start=current_pos,
        goals=[node.position],  # 从语义节点动态获取坐标
        k=3
    )
    # 执行路径...
```

**优势**：
- 语义清晰："清理农场区域的杂草"而不是"去 [5,10] 和 [6,11]"
- 环境无关：地图变化只需更新语义节点的 position
- 可复用：相同的语义区域可以在多个任务中复用

---

## 🏗️ 架构设计

### 1. 核心组件

#### SemanticNode（语义节点）
- **位置**: `privacy_framework/models/semantic_node.py`
- **功能**: 表示任务空间中的语义区域
- **类型**: `location`, `area`, `interaction_point`, `building`, `inventory_zone`

#### EnhancedSubtaskGraph（增强子任务图）
- **位置**: `privacy_framework/core/semantic_topology.py`
- **继承**: `SubtaskGraph`
- **扩展**:
  - 语义节点管理
  - 拓扑图构建
  - 子任务到语义节点的映射

#### TopologicalPlanner（拓扑规划器）
- **位置**: `privacy_framework/core/topological_planner.py`
- **功能**: 在语义拓扑图上规划子目标序列

### 2. 数据流

```
观察数据 (obs)
    ↓
提取语义区域 (_extract_semantic_regions)
    ↓
创建语义节点 (SemanticNode)
    ↓
构建拓扑图 (build_semantic_topology)
    ↓
规划语义路径 (plan_subgoal_sequence)
    ↓
转换为技能调用 (subgoal_to_skill_calls)
```

---

## 🔧 使用方法

### 基础使用

语义拓扑图已自动集成到 `EnhancedStardojoTaskManager`，默认启用：

```python
from privacy_framework.integration import EnhancedStardojoTaskManager

# 创建管理器（语义拓扑图默认启用）
manager = EnhancedStardojoTaskManager(
    enable_semantic_topology=True,  # 默认 True
    skill_executor=your_skill_executor
)

# 处理任务（会自动构建语义拓扑图）
result = manager.process_stardojo_task(
    stardojo_task=task,
    current_obs=observation  # 提供初始观察数据
)
```

### 手动使用语义拓扑图

```python
from privacy_framework.core.semantic_topology import EnhancedSubtaskGraph
from privacy_framework.core.topological_planner import TopologicalPlanner
from privacy_framework.models.subtask import Subtask

# 1. 创建增强的子任务图
semantic_graph = EnhancedSubtaskGraph(use_aoe=True)

# 2. 构建普通子任务图
semantic_graph.build_from_subtasks(subtasks)

# 3. 构建语义拓扑（需要观察数据）
semantic_graph.build_semantic_topology(subtasks, obs)

# 4. 使用拓扑规划器规划
planner = TopologicalPlanner()
semantic_path = planner.plan_subgoal_sequence(semantic_graph)

# 5. 查看语义路径
for region_id in semantic_path:
    node = semantic_graph.semantic_nodes[region_id]
    print(f"语义区域: {node.name} ({node.semantic_type})")
```

---

## 📊 语义区域提取

### 自动提取的语义区域类型

1. **Location（位置区域）**
   - 来源: `obs["current_location"]`
   - 示例: `"Farm"`, `"House"`, `"Shop"`

2. **Interaction Point（交互点）**
   - 来源: `obs["target_positions"]` 或 `metadata["target_position"]`
   - 示例: `interaction_5_10`

3. **Area（区域）**
   - 来源: `obs["surroundings"]` 中的对象类型分组
   - 示例: `"weeds_area"`, `"crops_area"`

4. **Building（建筑）**
   - 来源: `obs["buildings"]`
   - 示例: `"building_House"`, `"building_Shop"`

### 连接关系推断

- **位置区域 ↔ 交互点**：如果交互点在位置区域内，自动连接
- **交互点 ↔ 交互点**：如果两个交互点距离 ≤ 5 格，自动连接

---

## 🎯 规划流程

### 1. 语义路径规划

```python
# 在语义拓扑图上找到从起点到目标的路径
semantic_path = semantic_graph.get_semantic_path(
    start_region_id="location_farm",
    goal_region_ids=["interaction_5_10", "interaction_6_11"]
)

# 结果: ["location_farm", "interaction_5_10"]
```

### 2. 子目标到技能转换

```python
from privacy_framework.integration.path_planner import PathPlanner

path_planner = PathPlanner()
skill_calls = planner.subgoal_to_skill_calls(
    subgoal_region_id="interaction_5_10",
    semantic_graph=semantic_graph,
    path_planner=path_planner,
    current_position=(0, 0),
    grid=passable_map
)

# 结果: ["move(x=1,y=0)", "move(x=2,y=0)", ..., "move(x=5,y=10)"]
```

---

## 📝 集成到现有任务管理器

语义拓扑图已集成到 `EnhancedStardojoTaskManager` 的 `_after_subtasks_created` 方法中：

```python
def _after_subtasks_created(self, subtasks: List[Subtask]) -> None:
    super()._after_subtasks_created(subtasks)
    self._inject_path_planning_config(subtasks)
    
    # 🆕 构建语义拓扑图
    if self.enable_semantic_topology and self.topological_planner:
        self._build_semantic_topology(subtasks)
```

### 自动注入的元数据

构建完成后，子任务的 `metadata` 会自动注入：

```python
subtask.metadata = {
    "semantic_region_id": "interaction_5_10",
    "semantic_region_order": 0,  # 在语义路径中的顺序
    # ... 其他元数据
}
```

---

## 🔍 示例：清理任务

假设任务："清理农场区域的杂草"

### 步骤 1：任务拆解

```
子任务：
1. 导航到农场区域 [navigation]
2. 识别并清理杂草 [action]
3. 验证清理结果 [verification]
```

### 步骤 2：语义区域提取

从观察中提取：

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
        "name": "weed_interaction_1",
        "position": [5, 10]
    },
    {
        "type": "interaction_point",
        "id": "interaction_6_11",
        "name": "weed_interaction_2",
        "position": [6, 11]
    }
]
```

### 步骤 3：拓扑规划

```
语义路径: location_farm → interaction_5_10 → interaction_6_11
```

### 步骤 4：转换为技能调用

```python
# 从 location_farm 到 interaction_5_10
skill_calls_1 = ["move(x=1,y=0)", "move(x=2,y=0)", ..., "move(x=5,y=10)"]

# 从 interaction_5_10 到 interaction_6_11
skill_calls_2 = ["move(x=6,y=11)"]

# 执行清理动作
skill_calls_3 = ["use(direction='down')"]
```

---

## 🚀 与现有功能的协作

### 与多路径导航

语义拓扑图与现有的 `PathPlanner` 完美协作：

```python
# 1. 语义拓扑图规划高层路径（语义区域序列）
semantic_path = ["location_farm", "interaction_5_10"]

# 2. 每个语义区域内部使用 PathPlanner 生成多条候选路径
for region_id in semantic_path:
    candidates = path_planner.generate_candidates(
        start=current_pos,
        goals=[semantic_graph.semantic_nodes[region_id].position],
        k=3
    )
```

### 与经验学习

语义拓扑图信息会保存到经验库：

```python
experience = {
    "semantic_graph": {
        "nodes": [...],
        "edges": [...],
        "path": semantic_path
    },
    "skill_calls": [...],
    "success_score": 0.95
}
```

---

## 📈 性能与限制

### 优势

- ✅ **环境无关**：不依赖具体地图，可跨环境复用
- ✅ **可解释性强**：语义路径清晰，便于调试
- ✅ **规划高效**：拓扑规划比像素级规划快

### 当前限制

- ⚠️ **语义提取准确性**：依赖观察数据的质量和格式
- ⚠️ **连接推断简化**：目前使用启发式规则，未来可升级为学习型
- ⚠️ **区域类型有限**：当前支持 4 种类型，可根据需求扩展

---

## 🔮 未来扩展

1. **学习型区域连接**：使用 ML 模型预测区域连接关系
2. **动态区域更新**：根据执行反馈动态调整语义区域
3. **跨环境语义本体**：定义通用的语义区域类型库
4. **语义路径可视化**：生成语义拓扑图的可视化图表

---

## 📚 相关文档

- `DEEPPLANNER_FEASIBILITY_ANALYSIS.MD` - DeepPlanner 可行性分析
- `MULTI_PATH_NAVIGATION.md` - 多路径导航（低层路径规划）
- `FRAMEWORK_STATUS.md` - 框架能力现状

---

## 📝 实施前后核心差异总结

### 一句话总结

**之前**：基于具体坐标的单层规划（子任务 → 路径）  
**现在**：基于语义区域的双层规划（语义拓扑 → 路径规划）

### 关键改变

1. **抽象层次提升**：
   - 从 `[5, 10]` → `"interaction_weed_1"`（坐标 → 语义节点）

2. **规划方式变化**：
   - 从 `直接规划路径` → `先规划语义路径，再规划具体路径`

3. **环境耦合降低**：
   - 从 `依赖具体地图坐标` → `依赖语义拓扑结构`

4. **复用能力增强**：
   - 从 `每次任务重新规划` → `语义区域可跨任务复用`

### 何时使用语义拓扑图？

**适合场景**：
- ✅ 需要在多个相似地图上执行相同任务
- ✅ 希望规划逻辑可解释、可复用
- ✅ 任务具有明确的语义区域（如"去农场"、"清理区域"）

**不适合场景**：
- ❌ 一次性任务，不需要复用
- ❌ 观察数据质量差，无法提取语义区域
- ❌ 任务完全依赖精确坐标，无语义概念

### 迁移建议

**对于现有代码**：
- ✅ **无需修改**：现有代码完全兼容，语义拓扑图是可选的增强功能
- ✅ **渐进启用**：可以逐步在新任务中启用 `enable_semantic_topology=True`
- ✅ **向后兼容**：设置 `enable_semantic_topology=False` 即可回退到原有行为

**对于新代码**：
- ✅ **推荐使用**：新任务建议启用语义拓扑图以获得更好的泛化能力
- ✅ **观察数据**：确保提供完整的观察数据以支持语义区域提取

---

## ✅ 验证清单

- [x] SemanticNode 数据模型
- [x] EnhancedSubtaskGraph 核心实现
- [x] TopologicalPlanner 规划器
- [x] 集成到 EnhancedStardojoTaskManager
- [x] 语义区域自动提取
- [x] 实施前后对比文档
- [ ] 单元测试
- [ ] 集成测试
- [ ] 性能基准测试

