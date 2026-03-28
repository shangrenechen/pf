# Agent 执行任务流程详解

## 概述

Agent 执行任务的核心流程分为三个层次：
1. **规划层**：LLM 根据观察和框架指导生成技能调用
2. **执行层**：GameManager 将技能调用转换为底层游戏操作
3. **驱动层**：ActionProxy 通过 TCP Socket 与游戏 Mod 通信，真正驱动游戏

---

## 完整执行链路

```
┌─────────────────────────────────────────────────────────────┐
│ 1. 框架规划阶段 (llm_env.py)                                │
│    - 任务拆解为子任务 (framework_subtasks)                   │
│    - 导航子任务触发 PathPlanner，生成多条路径 + ASCII 可视化 │
│    - 选中路径写入 metadata.auto_skill_calls / path_candidates│
│    - 非导航子任务提供框架指导 (framework_guidance)           │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. LLM /路径执行阶段 (stardojo_react_agent.py)              │
│    agent.run_planning(obs, step_num)                        │
│    ├─ 若 metadata.auto_skill_calls 不为空 → 直接使用预生成路径│
│    └─ 否则：构建提示词 → 调用 LLM → 解析响应                 │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. 技能执行阶段 (game_manager.py)                            │
│    gm.execute_actions(skill_steps, skill_executer)          │
│    ├─ skill_steps 可能来自 LLM 或 PathPlanner                │
│    ├─ 遍历每个技能调用                                       │
│    ├─ skill_registry.convert_expression_to_skill()           │
│    │  将 "use(direction='up')" → (skill_name, params)       │
│    └─ skill_registry.execute_skill(skill_name, params)      │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. 技能注册层 (basic_skills.py)                              │
│    @register_skill("use")                                    │
│    def use(direction):                                       │
│        direction_int = 0 if direction == "up" else ...      │
│        actionproxy.use(direction_int)  ← 调用 ActionProxy    │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. 游戏通信层 (actions.py)                                    │
│    ActionProxy.use(direction_int)                            │
│    ├─ 构建消息: "use%{direction_int}"                        │
│    ├─ _post_message(message)                                │
│    │   ├─ socket.connect(('127.0.0.1', port))               │
│    │   ├─ socket.sendall(message.encode())                   │
│    │   └─ 等待响应（或通过 mmap 读取）                       │
│    └─ 游戏 Mod 接收消息并执行操作                            │
└─────────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────────┐
│ 6. 游戏执行                                                 │
│    游戏内角色实际移动/使用工具/交互                           │
└─────────────────────────────────────────────────────────────┘
```

---

## 关键组件详解

### 1. LLM 规划 (`stardojo_react_agent.py`)

**函数**: `run_planning(obs, step_num, image_obs=True)`

**流程**:
```python
# 1. 准备观察数据
self.memory.update_info_history({
    "image": obs["image_paths"],      # 游戏截图（如果 image_obs=True）
    "inventory": obs["inventory"],    # 背包信息
    "framework_guidance": obs.get("framework_guidance", ""),  # 框架指导
    "surroundings": obs["surroundings"],  # 周围环境（包含坐标信息）
    "player": obs["player"],         # 玩家信息（包含绝对坐标）
    ...
})

# 2. 调用 LLM API
params = self.memory.working_area
response = self.planner.action_planning(input=params)

# 3. 解析响应
skill_steps = response['actions']  # 例如: ["use(direction='up')"]
```

**LLM 输出格式**:
```json
{
  "actions": ["use(direction='up')"],
  "reasoning": "我需要清理上方的杂草，使用镰刀向上挥动..."
}
```

#### 🔍 LLM 如何确定移动点位？

**LLM 同时使用两种信息来源**：

1. **截图（视觉信息）**：
   - 如果 `image_obs=True`，LLM 会看到游戏截图
   - 可以识别画面中的物体、位置关系
   - 但截图不包含精确坐标

2. **文本观察数据（结构化信息）**：
   - **玩家绝对坐标**：`obs['player']['position'] = [x, y]`（例如：`[-3, 0]`）
   - **周围物体相对坐标**：`obs['surroundings']` 中每个 tile 的 `position = [dx, dy]`（相对于玩家）
   - **物体类型**：每个 tile 包含 `object` 列表（如 `['Weeds']`）

**示例观察数据**：
```python
{
    "player": {
        "position": [-3, 0]  # 玩家在 (-3, 0)
    },
    "surroundings": [
        {
            "position": [0, 1],      # 相对玩家位置：上方 1 格
            "object": ["Weeds"]      # 有杂草
        },
        {
            "position": [1, 0],      # 相对玩家位置：右侧 1 格
            "object": ["Weeds"]      # 有杂草
        }
    ]
}
```

**LLM 的推理过程**（从日志可见）：
```
"I am currently at (-3, 0), with Weeds at (-3,1), (-3,2), and (-3,3) 
(to my left and slightly upwards). To use the scythe on weeds, I need 
to be adjacent (one tile away from the weed)."
```

**移动决策的两种方式**：

1. **方向性移动**（更常用）：
   ```python
   # LLM 输出
   skill_steps = ["use(direction='up')"]
   # 基于相对坐标判断方向，不需要精确坐标
   ```

2. **绝对坐标移动**（较少使用）：
   ```python
   # LLM 输出
   skill_steps = ["move(x=5, y=10)"]
   # 基于绝对坐标，需要计算目标位置
   ```

**实际执行中的问题**：
- LLM 能看到坐标，但可能**误判目标状态**（已清理 vs 未清理）
- LLM 可能**混淆相对坐标和绝对坐标**
- LLM 可能**过度依赖截图**，忽略文本坐标信息
- LLM 可能**误以为已在目标旁边**，直接 `use` 而不先 `move`

**从日志可见的问题**：
```
LLM 推理: "I am at (-3, 0), Weeds at (-3,1), so I should use(up)"
实际状态: (-3,1) 的杂草可能已被清理，或需要先移动到相邻位置
LLM 输出: ["use(direction='up')"]  # 缺少 move 动作
结果: 进度不增加，重复执行 33 次
```

---

### 2. 技能执行 (`game_manager.py`)

**函数**: `execute_actions(actions, executer)`

**流程**:
```python
for skill in actions:  # skill = "use(direction='up')"
    # 1. 解析技能表达式
    skill_name, skill_params = self.skill_registry.convert_expression_to_skill(skill)
    # → skill_name = "use", skill_params = {"direction": "up"}
    
    # 2. 执行技能
    skill_response = self.skill_registry.execute_skill(
        skill_name=skill_name, 
        skill_params=skill_params, 
        executer=executer  # SkillExecutor 实例
    )
    
    # 3. 等待后处理
    self.post_action_wait()  # 等待 3 秒
```

---

### 3. 技能注册 (`basic_skills.py`)

**注册的技能**:
- `move(x, y)` - 移动到绝对坐标
- `use(direction)` - 使用工具（方向：up/right/down/left）
- `interact(direction)` - 交互（收获、开门等）
- `choose_item(slot_index)` - 选择背包物品
- `choose_option(option_index, quantity, direction)` - 选择菜单选项

**示例**:
```python
@register_skill("use")
def use(direction):
    """使用工具"""
    direction_int = 0 if direction == "up" else ...
    actionproxy.use(direction_int)  # 调用 ActionProxy
```

---

### 4. 游戏通信 (`actions.py`)

**类**: `ActionProxy`

**关键方法**:
```python
def use(self, direction_int: int):
    """发送 use 命令到游戏"""
    message = f"use%{direction_int}"
    self._post_message(message)

def move(self, x: int, y: int):
    """发送 move 命令到游戏"""
    message = f"move%{x}%{y}"
    self._post_message(message)

def _post_message(self, message: str):
    """通过 TCP Socket 发送消息到游戏 Mod"""
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client_socket.connect(('127.0.0.1', self.port))  # 默认 10783
    client_socket.sendall(message.encode('utf-8'))
    # 等待响应或通过 mmap 读取游戏状态
```

**通信协议**:
- 消息格式: `"技能名%参数1%参数2"`
- 示例: `"use%0"` (use up), `"move%5%10"` (移动到 (5,10))

---

## 移动机制详解

### 移动的两种方式

#### 1. 绝对坐标移动 (`move(x, y)`)
```python
# LLM 输出
skill_steps = ["move(x=5, y=10)"]

# 执行流程
actionproxy.move(5, 10)  # 游戏 Mod 自动寻路到 (5, 10)
```

**特点**:
- 游戏 Mod 使用 A* 自动寻路
- 异步执行，等待角色到达目标才返回
- 超时时间：20 秒（给自动寻路足够时间）

#### 2. 相对移动 (`move_relative(dx, dy)`)
```python
# LLM 输出（较少使用）
skill_steps = ["move_relative(dx=1, dy=0)"]  # 向右移动 1 格
```

**特点**:
- 直接移动，不寻路
- 可能被障碍物阻挡

---

## 任务完成机制

### 1. 任务评估 (`evaluation_bridge.py`)

**函数**: `evaluate_with_stardojo(stardojo_task, obs, task_proxy)`

**流程**:
```python
# 调用 StarDojo 的任务评估器
evaluation = stardojo_task.evaluate(obs, task_proxy)

# 返回结果
{
    "completed": False,
    "current_quantity": 22,  # 已清理 22 个
    "target_quantity": 30,   # 目标 30 个
    "completion_rate": 73.3%
}
```

### 2. 进度监控 (`feedback_loop.py`)

**函数**: `_detect_progress_stall(evaluation_result)`

**检测逻辑**:
```python
# 如果连续多次评估，进度未增加
if current_quantity == last_quantity:
    self.progress_stall_counter += 1
    if self.progress_stall_counter >= threshold:
        return True  # 检测到停滞
```

### 3. 子任务完成判断 (`llm_env.py`)

**逻辑**:
```python
# 对于循环型子任务（loop_until_complete=True）
if needs_loop and target_quantity > 0:
    if current_quantity >= target_quantity:
        subtask_completed = True  # 子任务完成
        self.current_subtask_index += 1  # 移动到下一个子任务
```

---

## 为什么 Agent 以前“半天才动一下”？现在呢？

### 问题根源

从日志分析：
```
进度: 22/30 (73.3%)
进度停滞检测: 当前进度 22/30 与上次相同（停滞次数: 33）
```

**历史原因**:
1. **LLM 误判位置**：LLM 认为"我在 (-3,0)，杂草在 (-3,1)，直接 use(up) 即可"
2. **实际状态**：(-3,1) 的杂草可能已被清理，或需要先移动到相邻位置
3. **重复执行**：连续 33 次都只输出 `use(up)`，没有 `move` 动作

### 新机制如何缓解

- ✅ 导航子任务在框架层预先调用 PathPlanner，生成多条路径与 ASCII 可视化
- ✅ 选定路径后，将 `auto_skill_calls` 写入子任务，`llm_env` 直接按路径执行
- ✅ 日志输出 “🗺️ 路径可视化...” ，方便人工确认
- ✅ 经验库保存真实 `skill_calls / cost`，下次可直接回放
- ⚠️ 只有在没有预生成路径时，才会回退到 LLM 自行规划移动

### 仍需配合的措施

1. **自动路径执行**：保持 PathPlanner 注入，减少 LLM 误判
2. **经验回放**：将成功案例的路径 / 动作写入经验库
3. **强化提示**：在框架指导中继续要求“先 move 再 use”，防止非导航场景卡住

---

## 总结

Agent 执行任务的完整链路：

```
框架规划（含多路径生成） → LLM/路径执行 → 技能解析 → 技能执行 → TCP 通信 → 游戏执行
```

**关键依赖**:
- **框架**：提供任务拆解、多路径规划、进度监控、反馈循环
- **PathPlanner**：生成可视化路线并写入 `auto_skill_calls`
- **LLM**：在无预设路径或执行动作阶段生成技能（瓶颈被缩小）
- **技能系统**：将技能调用转换为游戏操作
- **ActionProxy**：与游戏 Mod 通信，真正驱动游戏

**当前重点**：尽量让导航动作依赖自动路径，减少 LLM 自行寻路的次数；并继续积累成功经验以覆盖更多任务场景。

