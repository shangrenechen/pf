# 标准框架路径规划支持

## 答案

**是的，标准框架也能使用路径规划功能！**

路径规划功能主要在 `GameActionExecutor` 中实现，不依赖增强版管理器。但标准框架需要手动配置或确保子任务包含必要的坐标信息。

---

## 功能对比

### 增强版管理器（EnhancedStardojoTaskManager）

**自动配置**：
- ✅ 自动为导航子任务注入路径规划配置
- ✅ 自动从游戏观察中提取网格数据
- ✅ 自动推断起点和目标位置
- ✅ 自动配置路径规划参数（k, mode, metric）

**代码位置**：
```python
def _inject_path_planning_config(self, subtasks: List[Subtask]) -> None:
    # 自动为导航子任务注入配置
    for subtask in subtasks:
        if metadata.get("action_type") == "navigation":
            # 注入起点、目标、网格等配置
            ...
```

### 标准框架（StardojoTaskManager）

**手动配置**：
- ⚠️ 需要手动在子任务 metadata 中设置路径规划配置
- ⚠️ 需要手动提供起点和目标坐标
- ⚠️ 可以使用默认配置（k=3, mode="select_best", metric="steps"）

**代码位置**：
```python
# GameActionExecutor 会检查 metadata 中的配置
config = metadata.get("path_planning_config", self.path_planning_config)
# 如果没有配置，使用默认值
```

---

## 标准框架如何使用路径规划

### 方法1：在子任务 metadata 中手动配置

```python
from privacy_framework.models.subtask import Subtask

# 创建导航子任务
navigation_subtask = Subtask(
    name="导航到目标区域",
    description="移动到农场区域",
    metadata={
        "action_type": "navigation",  # ✅ 必须设置为 "navigation"
        "target": "农场",
        # 路径规划配置（可选，有默认值）
        "path_planning_config": {
            "k": 3,                    # 生成3条路径
            "mode": "select_best",     # 选择最优路径
            "metric": "steps"          # 按步数选择
        },
        # 起点坐标（必需）
        "start_position": [5, 10],
        # 目标坐标（必需）
        "target_position": [15, 20],
        # 或使用多个目标
        "target_positions": [[15, 20], [16, 20], [15, 21]],
        # 网格数据（可选，有网格时路径更准确）
        "grid": {
            "passable": [[5, 10], [6, 10], ...],
            "blocked": [[7, 10], [8, 10], ...]
        }
    }
)
```

### 方法2：使用默认配置（最简单）

```python
# 只需要设置 action_type 和坐标信息
navigation_subtask = Subtask(
    name="导航到目标区域",
    description="移动到农场区域",
    metadata={
        "action_type": "navigation",  # ✅ 必须
        "start_position": [5, 10],   # ✅ 必需
        "target_position": [15, 20], # ✅ 必需
        # 其他配置使用默认值
    }
)
```

### 方法3：在任务拆解时自动添加

如果使用 `StardojoTaskAdapter.decompose_to_subtasks()`，导航子任务会自动包含必要的配置：

```python
# StardojoTaskAdapter 会自动创建导航子任务
subtasks = task_adapter.decompose_to_subtasks(stardojo_task, task)
# 导航子任务已经包含 action_type="navigation"
```

---

## 路径规划执行流程

无论是标准框架还是增强版，路径规划的执行流程都是一样的：

```
1. GameActionExecutor.execute(subtask)
   ↓
2. 检查 action_type == "navigation"
   ↓
3. 调用 _execute_navigation(subtask)
   ↓
4. 调用 _build_navigation_plan(subtask)
   ↓
5. 读取配置（从 metadata 或使用默认值）
   ↓
6. PathPlanner.generate_candidates() 生成多条路径
   ↓
7. 选择最优路径，写入 auto_skill_calls
   ↓
8. llm_env 直接执行预生成路径
```

---

## 标准框架的限制

### 1. 需要手动配置坐标

**增强版**：自动从游戏观察中提取
```python
player_position = self._extract_player_position(obs)
grid_payload, passable_map = self._build_grid_payload(obs)
```

**标准版**：需要手动提供
```python
metadata["start_position"] = [5, 10]  # 手动设置
metadata["target_position"] = [15, 20]  # 手动设置
```

### 2. 没有自动网格提取

**增强版**：自动从 `obs['surroundings']` 提取网格数据
**标准版**：需要手动构建网格数据，或使用曼哈顿距离回退

### 3. 没有自动目标推断

**增强版**：自动从任务描述和观察数据推断目标位置
**标准版**：需要手动指定目标坐标

---

## 推荐使用方式

### 场景1：使用游戏特定拆解（推荐）

```python
# 使用 StardojoTaskAdapter，会自动创建导航子任务
task_adapter = StardojoTaskAdapter()
subtasks = task_adapter.decompose_to_subtasks(stardojo_task, task)

# 导航子任务已经包含 action_type="navigation"
# 但可能缺少坐标信息，需要手动补充
for subtask in subtasks:
    if subtask.metadata.get("action_type") == "navigation":
        # 手动添加坐标信息（从游戏观察中获取）
        subtask.metadata["start_position"] = get_player_position(obs)
        subtask.metadata["target_position"] = infer_target_position(task, obs)
```

### 场景2：使用增强版管理器（最简单）

```python
# 增强版管理器自动处理所有配置
manager = EnhancedStardojoTaskManager(...)
result = manager.process_stardojo_task(stardojo_task, current_obs=obs)
# 路径规划配置已自动注入
```

---

## 总结

| 功能 | 标准框架 | 增强版框架 |
|------|---------|-----------|
| **路径规划算法** | ✅ 支持 | ✅ 支持 |
| **自动配置注入** | ❌ 需手动 | ✅ 自动 |
| **网格数据提取** | ❌ 需手动 | ✅ 自动 |
| **目标位置推断** | ❌ 需手动 | ✅ 自动 |
| **默认配置** | ✅ 支持 | ✅ 支持 |

**结论**：
- ✅ 标准框架**可以使用**路径规划功能
- ⚠️ 但需要**手动配置**坐标和网格数据
- 💡 **推荐**：使用增强版管理器，或使用 `StardojoTaskAdapter` 创建导航子任务

---

## 示例代码

### 标准框架使用路径规划

```python
from privacy_framework.integration import StardojoTaskManager
from privacy_framework.models.subtask import Subtask

# 创建标准管理器
manager = StardojoTaskManager(enable_parallel=True)

# 创建导航子任务（手动配置）
navigation_subtask = Subtask(
    name="导航到农场",
    description="移动到农场区域",
    metadata={
        "action_type": "navigation",
        "start_position": [5, 10],      # 从游戏观察获取
        "target_position": [15, 20],    # 从任务或观察推断
        "path_planning_config": {
            "k": 3,
            "mode": "select_best",
            "metric": "steps"
        }
    }
)

# 执行子任务
result = manager.game_executor.execute(navigation_subtask)
# 路径规划会自动执行，生成多条路径并选择最优路径
```

### 增强版框架使用路径规划

```python
from privacy_framework.integration import EnhancedStardojoTaskManager

# 创建增强版管理器
manager = EnhancedStardojoTaskManager(
    enable_parallel=True,
    enable_feedback=True,
    enable_learning=True
)

# 处理任务（自动配置路径规划）
result = manager.process_stardojo_task(
    stardojo_task,
    use_custom_decomposition=True,
    current_obs=obs  # 传入游戏观察，自动提取网格和坐标
)
# 所有导航子任务的路径规划配置已自动注入
```

