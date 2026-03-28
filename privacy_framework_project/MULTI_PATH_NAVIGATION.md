# 多路径导航规划（试点版本）

本文档说明了 `PathPlanner / PathVisualizer` 以及增强任务管理器中新增的多路径能力，用于后续的扩展与联调。

> **📌 术语说明**：日志中的"动态规划路径规划已启用"实际上指的是**多路径导航规划**功能（PathPlanner），用于在导航子任务中生成多条候选路径。这与框架中的另一个功能"动态规划路径优化"（用于优化子任务执行顺序）是不同的概念，详见下文说明。

---

## 1. 目标

1. 在导航子任务开始前一次性生成 K 条候选路径（默认 3 条），避免单路径失败就整任务停滞。
2. 为每条路径生成可视化（ASCII 兜底），方便调试和向 LLM 展示“你可以走这些路线”。
3. 将候选的 `skill_calls + cost + viz_file` 写回子任务 / 执行结果 / 经验库，为 `select_best` 或 `try_all_with_reload` 打下基础。

---

## 2. 核心算法与设计思想

### 2.1 算法原理

#### A* 路径搜索算法（有网格时）

当框架提供真实游戏网格（`grid`）时，使用 **A\* 算法**生成多条候选路径：

**算法流程**：
1. **启发式函数**：使用曼哈顿距离 `h(n) = |x₁ - x₂| + |y₁ - y₂|`
2. **代价函数**：`f(n) = g(n) + w × h(n)`
   - `g(n)`：从起点到当前节点的实际代价（步数）
   - `h(n)`：从当前节点到终点的启发式估计
   - `w`：启发式权重（默认 1.0，可调整）
3. **转弯惩罚**：如果移动方向改变，增加额外代价 `turn_penalty`
4. **多路径生成策略**：通过不同的 `(weight, turn_penalty)` 组合生成多条路径：
   - `(1.0, 0.0)`：标准 A*，最短路径优先
   - `(1.2, 0.0)`：更偏向启发式，可能更直接
   - `(1.0, 0.5)`：惩罚转弯，偏好直线移动
   - `(0.8, 0.0)`：更偏向实际代价，可能绕行

**关键实现**（`path_planner.py`）：
```python
def _astar_path(self, start, goal, passable_map, heuristic_weight=1.0, turn_penalty=0.0):
    # 使用优先队列（最小堆）维护开放集
    open_heap = []
    heapq.heappush(open_heap, (0.0, 0.0, start, None))
    
    # g_score: 从起点到各节点的实际代价
    g_score = {start: 0.0}
    came_from = {}  # 路径重建
    
    while open_heap:
        f_score, current_g, current, prev_move = heapq.heappop(open_heap)
        
        if current == goal:
            return self._reconstruct_path(came_from, current)
        
        # 探索四个方向
        for move in [(1,0), (-1,0), (0,1), (0,-1)]:
            neighbor = (current[0] + move[0], current[1] + move[1])
            
            # 检查是否可通行
            if not passable_map.get(neighbor, True):
                continue
            
            # 计算代价（含转弯惩罚）
            tentative_g = current_g + 1.0
            if prev_move and move != prev_move:
                tentative_g += turn_penalty
            
            # 更新最优路径
            if tentative_g < g_score.get(neighbor, math.inf):
                g_score[neighbor] = tentative_g
                heuristic = heuristic_weight * self._manhattan(neighbor, goal)
                heapq.heappush(open_heap, (tentative_g + heuristic, tentative_g, neighbor, move))
                came_from[neighbor] = current
```

#### 曼哈顿回退策略（无网格时）

当没有真实网格数据时，回退到**简单的曼哈顿距离路径**，生成 3 种变体：

1. **X 轴优先**（`axis_first`）：先沿 X 轴移动，再沿 Y 轴
   ```
   起点 (0,0) → 终点 (3,2)
   路径: → → → ↑ ↑
   ```

2. **Y 轴优先**（`axis_second`）：先沿 Y 轴移动，再沿 X 轴
   ```
   起点 (0,0) → 终点 (3,2)
   路径: ↑ ↑ → → →
   ```

3. **交替移动**（`alternating`）：X 和 Y 交替移动
   ```
   起点 (0,0) → 终点 (3,2)
   路径: → ↑ → ↑ →
   ```

**优势**：
- 无需网格数据，快速生成
- 提供路径多样性
- 适合无障碍物的简单导航

### 2.2 设计思想

#### 1. 多路径冗余策略

**问题**：单一路径可能因动态障碍、游戏状态变化而失败

**解决方案**：一次性生成 K 条候选路径（默认 3 条），提供备选方案

**优势**：
- 提高任务成功率
- 为未来 `try_all_with_reload` 模式打下基础
- 允许 LLM 或框架选择最优路径

#### 2. 分层回退机制

```
真实网格 A* → 失败 → 曼哈顿回退 → 失败 → 占位动作
```

**设计考虑**：
- **优先使用真实数据**：网格 A* 能避开障碍物，路径更可靠
- **优雅降级**：网格不可用时自动回退，不中断任务
- **性能优化**：曼哈顿策略计算量小，适合快速响应

#### 3. 预计算执行模式

**核心思想**：将路径规划从“运行时 LLM 推理”提前到“框架规划阶段”

**传统流程**：
```
LLM 观察 → LLM 规划移动 → 执行 → 观察 → 规划 → ...
（每次规划 5-7 秒，可能误判）
```

**新流程**：
```
框架预生成路径 → 写入 auto_skill_calls → llm_env 直接执行
（无需 LLM 规划，立即执行）
```

**优势**：
- **减少延迟**：跳过 LLM 调用，节省 5-7 秒/次
- **提高可靠性**：算法路径比 LLM 推理更准确
- **降低成本**：减少 API 调用次数

#### 4. 可视化调试支持

**目的**：帮助开发者和 LLM 理解路径选择

**实现**：
- ASCII 地图：无需依赖，快速生成
- 标注关键点：起点 `S`、终点 `G`、路径顺序数字
- 文件持久化：保存到 `path_visualizations/`，便于事后分析

### 2.3 关键模块

#### PathPlanner

- **入口**：`generate_candidates(start, goals, k=3, grid=...)`
- **算法选择**：
  - 有网格：A* 多启发式组合
  - 无网格：曼哈顿变体（X 优先、Y 优先、交替）
- **输出**：`List[PathCandidate]`

**PathCandidate 结构**：
```python
PathCandidate(
    path_index=0,                    # 路径索引
    moves=[(1,0), (1,0), (0,1)],     # 相对移动序列
    absolute_positions=[(1,0), (2,0), (2,1)],  # 绝对坐标序列
    skill_calls=["move(x=1, y=0)", "move(x=2, y=0)", "move(x=2, y=1)"],  # 可执行指令
    cost={"steps": 3, "turns": 1},   # 代价指标
    meta={"strategy": "grid_astar", "heuristic_weight": 1.0},  # 元数据
    viz_file="path_visualizations/nav_path_0_xxx.txt"  # 可视化文件
)
```

#### PathVisualizer

- **输出格式**：ASCII 文本（无依赖，快速落地）
- **内容标注**：
  - `S`：起点（Start）
  - `G`：终点（Goal）
  - `0-9`：路径行进顺序
  - `.`：可走区域
  - `#`：障碍物（未来扩展）

**示例输出**：
```
# Path 0 steps=5
....G
.432.
S01..
```

---

## 3. 在框架中的执行实现

### 3.1 完整执行流程

```
┌─────────────────────────────────────────────────────────────┐
│ 阶段 1: 任务拆解与配置注入                                    │
│ EnhancedStardojoTaskManager._inject_path_planning_config()   │
└─────────────────────────────────────────────────────────────┘
                        ↓
    ┌───────────────────────────────────────────┐
    │ 1. 从 initial_obs 提取玩家位置             │
    │ 2. 构建可通行网格（从 surroundings 数据）  │
    │ 3. 推断目标位置（含邻接点）                 │
    │ 4. 注入配置到 subtask.metadata:            │
    │    - path_planning_config: {k, mode, metric}│
    │    - start_position: [x, y]                │
    │    - target_positions: [[x1,y1], ...]     │
    │    - grid: {passable_map}                  │
    └───────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 阶段 2: 路径生成与可视化                                       │
│ GameActionExecutor._build_navigation_plan()                  │
└─────────────────────────────────────────────────────────────┘
                        ↓
    ┌───────────────────────────────────────────┐
    │ 1. 读取配置：k=3, grid, start, goals      │
    │ 2. PathPlanner.generate_candidates():     │
    │    - 有 grid → A* 多启发式                 │
    │    - 无 grid → 曼哈顿变体                 │
    │ 3. PathVisualizer.render_ascii():          │
    │    - 生成 ASCII 地图                       │
    │    - 保存到 path_visualizations/           │
    │ 4. 选择最优路径（按 metric: steps/turns） │
    │ 5. 写入 metadata:                         │
    │    - path_candidates: [候选列表]           │
    │    - path_visualizations: [文件路径]       │
    │    - auto_skill_calls: [预生成指令]        │
    │    - selected_path_index: 0                │
    └───────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 阶段 3: 路径自动执行                                           │
│ llm_env.step() → 检查 auto_skill_calls                        │
└─────────────────────────────────────────────────────────────┘
                        ↓
    ┌───────────────────────────────────────────┐
    │ if auto_skill_calls 非空:                  │
    │   skill_steps = list(auto_skill_calls)    │
    │   metadata["auto_skill_calls"] = []       │
    │   # 跳过 LLM 规划，直接执行                 │
    │ else:                                      │
    │   # 回退到 LLM 规划                        │
    │   skill_steps = agent.run_planning(...)    │
    └───────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 阶段 4: 技能执行                                               │
│ GameManager.execute_actions(skill_steps)                     │
└─────────────────────────────────────────────────────────────┘
                        ↓
    ┌───────────────────────────────────────────┐
    │ for skill in skill_steps:                 │
    │   # "move(x=5, y=10)" → move(5, 10)       │
    │   skill_registry.execute_skill(...)       │
    │   → ActionProxy.move(5, 10)               │
    │   → TCP Socket → 游戏 Mod                 │
    └───────────────────────────────────────────┘
```

### 3.2 关键代码实现

#### 3.2.1 配置注入（EnhancedStardojoTaskManager）

**位置**：`enhanced_stardojo_task_manager.py`

```python
def _inject_path_planning_config(self, subtasks: List[Subtask]) -> None:
    """为导航子任务注入多路径规划的默认配置。"""
    obs = getattr(self, "initial_obs", None)
    player_position = self._extract_player_position(obs) if obs else None
    
    # 从游戏观察构建可通行网格
    grid_payload, passable_map = self._build_grid_payload(obs)
    
    for subtask in subtasks:
        metadata = subtask.metadata or {}
        if metadata.get("action_type") != "navigation":
            continue
        
        # 注入配置参数
        cfg = metadata.setdefault("path_planning_config", {})
        cfg.setdefault("k", self.multi_path_k)  # 默认 3
        cfg.setdefault("mode", self.multi_path_mode)  # select_best
        cfg.setdefault("metric", self.path_metric)  # steps
        
        # 注入起点和网格
        if player_position:
            metadata["start_position"] = list(player_position)
        if grid_payload:
            cfg["grid"] = grid_payload
        
        # 推断目标位置（含邻接点）
        inferred_targets = self._infer_target_positions(metadata, obs, passable_map)
        if inferred_targets:
            metadata["target_positions"] = inferred_targets
```

**关键点**：
- 在子任务创建后立即注入，确保执行器能获取完整信息
- 从 `initial_obs` 提取网格数据，构建真实障碍物地图
- 支持多目标点（如交互任务的邻接位置）

#### 3.2.2 路径生成（GameActionExecutor）

**位置**：`game_action_executor.py`

```python
def _build_navigation_plan(self, subtask: Subtask) -> Optional[Dict[str, Any]]:
    """生成多路径计划，包含可视化与候选信息。"""
    metadata = subtask.metadata or {}
    config = metadata.get("path_planning_config", self.path_planning_config)
    
    # 提取起点和目标
    start = self._extract_coordinate(metadata.get("start_position"))
    goals = self._extract_goal_coordinates(metadata)
    if start is None or not goals:
        return None
    
    # 反序列化网格
    grid_payload = config.get("grid")
    grid_map = self._deserialize_grid(grid_payload) if grid_payload else None
    
    # 生成候选路径
    candidates = self.path_planner.generate_candidates(
        start, goals, k=config.get("k", 3),
        strategy="grid_astar" if grid_map else "axis_combo",
        grid=grid_map,
    )
    
    # 生成可视化
    viz_files = self.path_visualizer.render_ascii(
        start, goals[0], candidates, task_tag=metadata.get("task_tag")
    )
    metadata["path_visualizations"] = viz_files
    
    # 选择最优路径
    candidate = self._select_candidate(candidates, selected_index, metric)
    
    # 🔑 关键：写入 auto_skill_calls
    metadata["auto_skill_calls"] = list(candidate.skill_calls)
    metadata["path_candidates"] = [cand.to_dict() for cand in candidates]
    metadata["selected_path_index"] = candidate.path_index
    
    return {"candidates": candidates, "selected_candidate": candidate}
```

**关键点**：
- 在 `_execute_navigation()` 中调用，导航子任务执行前生成
- 自动选择最优路径（按 `steps` 或 `turns` 指标）
- 将 `skill_calls` 写入 `metadata["auto_skill_calls"]`，供 `llm_env` 直接使用

#### 3.2.3 自动执行（llm_env）

**位置**：`stardojo/env/llm_env.py`

```python
def step(self, action):
    # ... 获取当前子任务 ...
    current_subtask = self.framework_subtasks[self.current_subtask_index]
    
    # 🔑 关键检查：优先使用预生成路径
    auto_skill_calls = current_subtask.metadata.get("auto_skill_calls") or []
    if auto_skill_calls:
        skill_steps = list(auto_skill_calls)
        current_subtask.metadata["auto_skill_calls"] = []  # 清空，避免重复
        viz_files = current_subtask.metadata.get("path_visualizations", [])
        if viz_files:
            logging.info("🗺️ 当前导航路径可视化: %s", ", ".join(viz_files))
        print(f"   🛣️ 检测到预生成路径，直接执行 {len(skill_steps)} 个移动动作")
    else:
        # 回退：没有预生成路径，调用 LLM 规划
        skill_steps = agent.run_planning(obs, step_num)
    
    # 执行技能序列
    for skill in skill_steps:
        # "move(x=5, y=10)" → 解析并执行
        game_manager.execute_actions([skill], skill_executer)
```

**关键点**：
- **优先级最高**：`auto_skill_calls` 存在时直接使用，跳过 LLM
- **一次性消耗**：执行后立即清空，避免重复执行
- **优雅回退**：无预生成路径时回退到 LLM 规划

### 3.3 模块职责总结

| 模块 | 职责 | 关键方法/属性 |
| --- | --- | --- |
| **EnhancedStardojoTaskManager** | 配置注入、网格构建、目标推断 | `_inject_path_planning_config()`, `_build_grid_payload()`, `_infer_target_positions()` |
| **GameActionExecutor** | 路径生成、可视化、路径选择 | `_build_navigation_plan()`, `_select_candidate()`, `path_planner`, `path_visualizer` |
| **PathPlanner** | 多路径算法实现 | `generate_candidates()`, `_astar_path()`, `_generate_simple_candidates()` |
| **PathVisualizer** | ASCII 可视化生成 | `render_ascii()`, `_render_single()` |
| **llm_env** | 路径自动执行、LLM 回退 | `step()` 中的 `auto_skill_calls` 检查逻辑 |

---

## 4. 与"动态规划路径优化"的区别

### 4.1 概念澄清

框架中存在两个容易混淆的概念：

#### 1. **多路径导航规划**（本文档主题）

- **日志标识**：`✅ 动态规划路径规划已启用`
- **实际功能**：在**单个导航子任务**内部，生成多条从起点到终点的候选路径
- **作用范围**：**子任务级别**（navigation subtask）
- **算法**：A* 路径搜索 + 曼哈顿回退
- **输出**：`List[PathCandidate]`，每条路径包含 `skill_calls` 序列
- **目的**：为导航动作提供多条备选路径，提高导航成功率

**示例**：
```
导航子任务：前往农场区域
→ 生成 3 条路径：
  路径0: move(x=5,y=10) → move(x=6,y=10) → move(x=7,y=10)
  路径1: move(x=5,y=10) → move(x=5,y=11) → move(x=6,y=11) → move(x=7,y=11)
  路径2: move(x=5,y=10) → move(x=6,y=10) → move(x=6,y=11) → move(x=7,y=11)
→ 选择最优路径（按 steps 或 turns）
→ 写入 auto_skill_calls，直接执行
```

#### 2. **动态规划路径优化**（子任务顺序优化）

- **日志标识**：`🚀 应用动态规划路径优化...`
- **实际功能**：在**整个任务**层面，优化多个子任务的执行顺序
- **作用范围**：**任务级别**（task-level）
- **算法**：动态规划（DP）+ 拓扑排序（DAG）
- **输出**：重新排序的 `List[Subtask]`
- **目的**：找到最优的子任务执行顺序，最小化总执行成本

**示例**：
```
原始子任务顺序：
  1. 导航到农场 [navigation]
  2. 识别杂草 [perception]
  3. 清理杂草 [action]
  4. 验证结果 [verification]

动态规划优化后：
  → 分析依赖关系（DAG）
  → 计算每个子任务的成本（复杂度 + 隐私风险）
  → 使用 DP 找到最优执行顺序
  → 可能调整顺序以最小化总成本
```

### 4.2 两者的关系

```
┌─────────────────────────────────────────────────────────────┐
│ 任务级别：动态规划路径优化（子任务顺序优化）                  │
│ EnhancedStardojoTaskManager._optimize_subtask_order()       │
│                                                              │
│ 输入：多个子任务 [导航, 识别, 清理, 验证]                     │
│ 输出：优化后的子任务执行顺序                                 │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 子任务级别：多路径导航规划（本文档主题）                      │
│ GameActionExecutor._build_navigation_plan()                 │
│                                                              │
│ 输入：单个导航子任务（起点、终点、网格）                     │
│ 输出：多条候选路径 → auto_skill_calls                       │
└─────────────────────────────────────────────────────────────┘
```

**关系总结**：
- **不同层面**：动态规划路径优化在**任务层面**，多路径导航规划在**子任务层面**
- **不同目标**：前者优化子任务顺序，后者优化导航路径
- **协作关系**：先优化子任务顺序，然后在执行导航子任务时生成多条路径
- **命名混淆**：日志中的"动态规划路径规划"实际指多路径导航规划，与"动态规划路径优化"是不同功能

### 4.3 为什么会有命名混淆？

在代码中（`enhanced_stardojo_task_manager.py` 第105-112行），日志输出使用了"动态规划路径规划"这个名称：

```python
# 🆕 动态规划路径规划器
self.enable_path_planning = True
logger.info(
    "✅ 动态规划路径规划已启用 (mode=%s, k=%s, metric=%s)",
    self.multi_path_mode,
    self.multi_path_k,
    self.path_metric,
)
```

**原因**：这个命名不够准确，实际上这里启用的是**多路径导航规划**（PathPlanner），而不是动态规划算法。真正的动态规划算法用于另一个功能（`_optimize_subtask_order`）。

**建议**：未来可以统一命名，将日志改为"多路径导航规划已启用"，避免与"动态规划路径优化"混淆。

---

## 5. 配置参数

| 配置 | 作用 | 默认值 |
| --- | --- | --- |
| `multi_path_k` | 候选路径数量 | 3 |
| `multi_path_mode` | 规划/执行模式，占位支持 `select_best` / `try_all_with_reload` | `select_best` |
| `path_metric` | 选优指标，当前支持 `steps` / `turns` | `steps` |

在增强管理器初始化时（`EnhancedStardojoTaskManager`）即可调整上述参数，同时通过 `GameActionExecutor.configure_path_planning()` 将设置传给执行器。

---

## 6. 未来扩展路线

1. **更丰富的多路径算法**：在 A\* 基础上引入 Yen's K 短路 / RRT / “贴墙”策略，提升多样性。
2. **模式完善**：
   - `select_best`：把候选摘要与可视化注入框架提示，让 LLM 解释其选择。
   - `try_all_with_reload`：在同一存档下逐条回放路径，记录成功与步数，再选择最优。
3. **经验闭环增强**：在网格路径上记录更多指标（碰撞、停顿），供经验库筛选，同时利用自动执行的真实耗时反馈更新 cost。
4. **可视化升级**：PNG/矢量图，标出障碍 & 路径顺序，便于直接嵌入报告。

---

## 7. 验证方式

1. 运行任意需要导航的任务（如 `Farming` 类任务），日志中可看到：
   - “🧭 导航动作: …”
   - “导航计划（3 条路径）已生成，默认选择第 0 条”
   - “🗺️ 路径可视化输出: …” 并在 `path_visualizations/` 目录生成 ASCII 文件
2. 查看 `subtask.metadata['path_candidates'] / ['auto_skill_calls']` 可得到每条路径的完整信息；`llm_env` 会直接按这些 `skill_calls` 执行，经验学习模块也会在执行结果中读取这些字段。

---

该说明文档伴随首批代码提交，后续迭代（真实网格、PNG 可视化、经验复用等）可在此基础上继续补充。
