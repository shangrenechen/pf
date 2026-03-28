# 框架中的机器学习算法详解

本文档详细说明智能任务处理框架中使用的三种机器学习算法：**Q-Learning 强化学习拆解**、**基于案例的经验学习**、**实时反馈驱动的动态调整**。

---

## 1. Q-Learning 强化学习拆解（RL Decomposition）

### 1.1 算法原理

**Q-Learning** 是一种**无模型（Model-Free）的时序差分（Temporal Difference）强化学习算法**，属于**值函数方法（Value-Based）**。

#### 核心思想

将"任务拆解策略选择"建模为一个**马尔可夫决策过程（MDP）**：
- **状态空间 S**：任务的特征向量
- **动作空间 A**：可选的拆解策略
- **奖励函数 R**：基于执行结果的反馈
- **Q函数 Q(s,a)**：在状态 s 下执行动作 a 的期望累积奖励

#### 数学公式

**Q-Learning 更新公式**：
```
Q(s,a) ← Q(s,a) + α · [r + γ · max_{a'} Q(s',a') - Q(s,a)]
```

其中：
- **α (learning_rate) = 0.1**：学习率，控制新经验的影响权重
- **γ (discount_factor) = 0.9**：折扣因子，平衡即时奖励和长期收益
- **r**：即时奖励
- **s'**：下一状态
- **max_{a'} Q(s',a')**：下一状态的最大Q值（最优动作的Q值）

**展开形式**：
```
Q(s,a) ← (1-α) · Q(s,a) + α · (r + γ · max_{a'} Q(s',a'))
```

这表示新Q值是**旧Q值的加权平均**（权重 1-α）和**目标值**（权重 α）的组合。

#### 动作选择策略：ε-贪心（ε-Greedy）

```python
if random() < ε:
    action = random_action()  # 探索：随机选择
else:
    action = argmax_a Q(s,a)  # 利用：选择Q值最高的动作
```

- **ε (epsilon) = 0.2**：探索率，20% 时间随机探索，80% 时间利用最优策略
- **ε 衰减**：`ε ← max(0.05, ε × 0.995)`，随着学习进行逐渐减少探索

### 1.2 状态表示

**状态构建**（`_build_state`）：
```python
state = (
    task_type,              # 任务类型（如 "clear", "water", "harvest"）
    str(len(task_description)),  # 任务描述长度（字符串化）
    str(len(plan))         # 计划长度（字符串化）
)
```

**示例**：
```python
state = ("clear", "45", "4")  # clear任务，描述45字符，4个子任务
```

**状态空间大小**：
- 任务类型：~20 种（clear, water, harvest, fertilize等）
- 描述长度：离散化为字符串（如 "30", "45", "60"）
- 计划长度：离散化为字符串（如 "3", "4", "5"）
- **总状态数**：约 20 × 10 × 10 = 2000 个状态

### 1.3 动作空间

**可选动作**：
```python
actions = [
    'decompose_fine',    # 细粒度拆解（更多子任务，更详细）
    'decompose_coarse',  # 粗粒度拆解（更少子任务，更抽象）
    'decompose_medium'   # 中等粒度拆解（平衡）
]
```

**动作含义**：
- **decompose_fine**：生成 5-8 个子任务，每个子任务更具体
- **decompose_coarse**：生成 2-3 个子任务，每个子任务更抽象
- **decompose_medium**：生成 3-5 个子任务，平衡详细度和复杂度

### 1.4 奖励函数

**奖励计算**（`calculate_reward`）：
```python
def calculate_reward(success: bool, steps: int, expected_steps: int) -> float:
    if success:
        # 成功：奖励基于效率
        efficiency = max(0, 1.0 - (steps / expected_steps))
        return 10.0 * efficiency
    else:
        # 失败：惩罚
        return -5.0
```

**奖励范围**：
- **成功且高效**（steps << expected_steps）：接近 +10.0
- **成功但低效**（steps ≈ expected_steps）：接近 +0.0
- **失败**：-5.0

**示例**：
```python
# 预期100步，实际50步完成 → efficiency = 0.5 → reward = 5.0
# 预期100步，实际100步完成 → efficiency = 0.0 → reward = 0.0
# 任务失败 → reward = -5.0
```

### 1.5 代码实现

**Q表结构**：
```python
q_table: Dict[tuple, float] = {
    ("clear", "45", "4", "decompose_fine"): 2.5,
    ("clear", "45", "4", "decompose_coarse"): 1.8,
    ("clear", "45", "4", "decompose_medium"): 3.2,  # 最优
    ...
}
```

**Q值更新**（`update`）：
```python
def update(self, state: tuple, action: str, reward: float, next_state: tuple):
    key = state + (action,)  # ("clear", "45", "4", "decompose_medium")
    current_q = self.q_table.get(key, 0.0)  # 当前Q值
    
    # 下一状态的最大Q值
    next_max_q = max([
        self.q_table.get(next_state + (a,), 0.0)
        for a in ['decompose_fine', 'decompose_coarse', 'decompose_medium']
    ])
    
    # Q-Learning更新
    new_q = current_q + self.learning_rate * (
        reward + self.discount_factor * next_max_q - current_q
    )
    
    self.q_table[key] = new_q
```

**示例更新过程**：
```python
# 初始状态
state = ("clear", "45", "4")
action = "decompose_medium"
current_q = 0.0

# 执行任务，获得奖励
reward = 5.0  # 成功且高效
next_state = ("clear", "45", "5")
next_max_q = 2.0  # 下一状态的最优Q值

# 更新Q值
new_q = 0.0 + 0.1 * (5.0 + 0.9 * 2.0 - 0.0)
      = 0.0 + 0.1 * (5.0 + 1.8)
      = 0.0 + 0.1 * 6.8
      = 0.68
```

### 1.6 收敛性分析

**收敛条件**（理论）：
- 所有状态-动作对需要被**无限次访问**
- 学习率需要满足：`Σ α_t = ∞` 且 `Σ α_t² < ∞`
- 实际中，使用固定学习率 α=0.1 也能收敛（虽然不满足理论条件）

**实际收敛表现**：
- 通常需要 **50-100 个任务** 才能看到明显改善
- Q值会逐渐收敛到稳定值
- ε 衰减帮助从探索转向利用

---

## 2. 经验学习复用（Experience Learning）

### 2.1 算法原理

**基于案例的学习（Case-Based Learning, CBL）**，也称为**实例学习（Instance-Based Learning）**或**最近邻学习（Nearest Neighbor Learning）**。

#### 核心思想

1. **存储成功经验**：将每次成功执行的计划作为案例存入数据库
2. **相似度匹配**：新任务到来时，查找最相似的历史案例
3. **直接复用**：如果相似度足够高，直接复用历史计划

#### 算法流程

```
新任务 T 到来
    ↓
计算任务特征向量 f(T)
    ↓
在经验库中搜索相似任务
    ↓
找到最相似任务 T'（相似度 > 阈值）
    ↓
复用 T' 的执行计划
    ↓
执行并记录结果
    ↓
更新经验库（成功/失败）
```

### 2.2 任务匹配策略

#### 精确匹配（当前实现）

**匹配键**：
```python
key = hash(f"{task_type}:{task_id}")
```

**匹配逻辑**：
```python
def find_similar_tasks(self, task_id: str, task_type: str):
    key_str = f"{task_type}:{task_id}"
    key = hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    # 查找成功的相似任务
    similar = self.success_patterns.get(key, [])
    
    # 按成功率排序
    similar.sort(key=lambda x: (
        1.0 if x.success else 0.0,  # 成功优先
        -x.execution_time            # 时间越短越好
    ), reverse=True)
    
    return similar[:5]  # 返回前5个最相似的
```

**优点**：
- 匹配速度快（O(1) 哈希查找）
- 精确匹配，避免误用

**缺点**：
- 只能匹配完全相同的任务
- 无法处理相似但不相同的任务

#### 相似度匹配（未来扩展）

**基于嵌入向量（Embedding）的相似度**：
```python
# 伪代码
task_embedding = embed_model.encode(task_description)
similar_tasks = []
for exp in self.experiences:
    exp_embedding = exp.embedding
    similarity = cosine_similarity(task_embedding, exp_embedding)
    if similarity > threshold:
        similar_tasks.append((exp, similarity))

# 按相似度排序
similar_tasks.sort(key=lambda x: x[1], reverse=True)
```

**相似度计算**：
```
similarity = cosine_similarity(v1, v2) = (v1 · v2) / (||v1|| × ||v2||)
```

### 2.3 经验数据结构

**ExecutionExperience**：
```python
@dataclass
class ExecutionExperience:
    task_id: str                    # 任务ID
    task_type: str                  # 任务类型（evaluator）
    task_description: str           # 任务描述
    plan: List[Dict[str, Any]]      # 执行计划（包含skill_calls）
    result: Dict[str, Any]         # 执行结果
    execution_time: float          # 执行时间（秒）
    steps: int                     # 执行步数
    success: bool                  # 是否成功
    timestamp: float               # 时间戳
```

**经验计划格式**（规范化后）：
```json
{
  "name": "执行清理动作",
  "description": "使用Scythe清理30个Debris",
  "action_type": "action",
  "metadata": {
    "tool": "Scythe",
    "quantity": 30,
    "loop_until_complete": true
  },
  "action_sequence": [
    {"skill": "move", "params": {"x": 5, "y": 10}},
    {"skill": "use", "params": {"direction": "up"}},
    ...
  ],
  "skill_calls": [
    "move(x=5, y=10)",
    "use(direction='up')",
    ...
  ]
}
```

### 2.4 经验检索与复用

**检索流程**：
```python
def get_optimal_plan(self, task_id: str, task_type: str):
    # 1. 精确匹配
    plan = self.db.get_best_plan(task_id, task_type)
    
    if plan:
        # 2. 规范化计划（确保格式一致）
        normalized_plan = self._normalize_plan(plan)
        return normalized_plan
    
    return None
```

**复用流程**：
```python
# 在 enhanced_stardojo_task_manager.py 中
optimal_plan = self.experience_learning.get_optimal_plan(task_id, task_type)

if optimal_plan:
    # 转换为子任务
    optimal_subtasks = self._convert_actions_to_subtasks(optimal_plan, ...)
    
    # 直接执行（跳过LLM规划）
    result = self._execute_subtasks_with_optimal_plan(
        stardojo_task, optimal_subtasks, current_obs
    )
```

### 2.5 经验更新机制

**学习流程**：
```python
def learn_from_execution(self, task_id, task_type, task_description, 
                        plan, result, execution_time, steps):
    success = result.get('status') == 'success'
    
    # 规范化计划（确保格式一致）
    normalized_plan = self._normalize_plan(plan)
    
    # 创建经验对象
    experience = ExecutionExperience(
        task_id=task_id,
        task_type=task_type,
        task_description=task_description,
        plan=normalized_plan,  # 包含skill_calls的计划
        result=result,
        execution_time=execution_time,
        steps=steps,
        success=success,
        timestamp=time.time()
    )
    
    # 保存到数据库
    self.db.save_experience(experience)
```

**经验索引**：
```python
def _index_patterns(self):
    """索引成功和失败模式"""
    for exp in self.experiences:
        key = self._get_task_key(exp)  # 基于task_type:task_id
        if exp.success:
            self.success_patterns[key].append(exp)
        else:
            self.failure_patterns[key].append(exp)
```

### 2.6 经验质量评估

**置信度计算**（未来扩展）：
```python
def calculate_confidence(self, experience: ExecutionExperience) -> float:
    """计算经验的置信度"""
    # 基于多个因素
    factors = {
        'success_rate': experience.success_count / experience.total_runs,
        'consistency': 1.0 - std(experience.execution_times) / mean(experience.execution_times),
        'recency': 1.0 / (1.0 + days_since_last_use),
        'sample_size': min(experience.total_runs / 10, 1.0)
    }
    
    confidence = weighted_sum(factors, weights=[0.4, 0.2, 0.2, 0.2])
    return confidence
```

---

## 3. 实时反馈循环（Feedback Loop）

### 3.1 算法原理

**在线监控 + 规则判定**，属于**异常检测（Anomaly Detection）**和**自适应控制（Adaptive Control）**的混合方法。

#### 核心思想

1. **实时监控**：持续跟踪执行指标（进度、步数、时间等）
2. **异常检测**：使用阈值和统计方法检测异常状态
3. **动态调整**：根据检测结果调整执行策略

### 3.2 监控指标

**进度监控**：
```python
self.task_progress_history = deque(maxlen=10)  # 最近10次进度
# 格式: [(current_quantity, target_quantity), ...]
# 示例: [(22, 30), (22, 30), (23, 30), ...]
```

**动作历史**：
```python
self.action_history = deque(maxlen=50)  # 最近50个动作
# 格式: [{'action_type': 'use', 'subtask_name': '...', 'status': 'success'}, ...]
```

**进度历史**：
```python
self.progress_history = deque(maxlen=20)  # 最近20步的进度
# 格式: [0.5, 0.5, 0.6, 0.6, 0.6, ...]  # 0.0-1.0的进度值
```

### 3.3 异常检测算法

#### 3.3.1 进度停滞检测

**算法**：
```python
def _detect_progress_stall(self, evaluation_result) -> bool:
    current_qty = evaluation_result.get('current_quantity', 0)
    target_qty = evaluation_result.get('target_quantity', 0)
    
    # 检查进度是否与上次相同
    if self.last_task_progress:
        last_qty, last_target = self.last_task_progress
        
        if current_qty == last_qty and target_qty == last_target:
            self.progress_stall_counter += 1
            return True  # 检测到停滞
    
    # 进度有增加，重置计数器
    if current_qty > (self.last_task_progress[0] if self.last_task_progress else 0):
        self.progress_stall_counter = 0
    
    return False
```

**检测逻辑**：
- **输入**：当前评估结果 `(current_quantity, target_quantity)`
- **比较**：与上次评估结果比较
- **判定**：如果数量未增加 → 停滞计数器 +1
- **阈值**：连续 N 次停滞 → 触发调整（N 由 `progress_stall_counter` 累计）

#### 3.3.2 卡住检测

**算法**：
```python
def _detect_stuck(self) -> bool:
    if len(self.progress_history) < self.stuck_threshold:  # 默认10
        return False
    
    # 检查最近N步是否有进展
    recent_progress = list(self.progress_history)[-self.stuck_threshold:]
    if len(set(recent_progress)) == 1:  # 所有值相同
        self.stuck_counter += 1
        return True
    
    self.stuck_counter = 0
    return False
```

**检测逻辑**：
- **滑动窗口**：检查最近 N 步（默认 10 步）
- **方差检测**：如果所有进度值相同 → 卡住
- **示例**：
  ```python
  recent_progress = [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]
  len(set(recent_progress)) == 1  # True → 卡住
  ```

#### 3.3.3 低效检测

**算法**：
```python
def _detect_inefficiency(self, current_progress: float) -> bool:
    if len(self.progress_history) < 5:
        return False
    
    # 计算平均进度变化率
    recent = list(self.progress_history)[-5:]
    progress_rate = (recent[-1] - recent[0]) / len(recent)
    
    return progress_rate < self.efficiency_threshold  # 默认0.3
```

**检测逻辑**：
- **进度变化率**：`rate = (progress_end - progress_start) / steps`
- **阈值判定**：如果 `rate < 0.3` → 低效
- **示例**：
  ```python
  recent = [0.5, 0.52, 0.53, 0.54, 0.55]
  rate = (0.55 - 0.5) / 5 = 0.01  # 每步只增加0.01
  rate < 0.3  # True → 低效
  ```

### 3.4 反馈类型

**FeedbackType 枚举**：
```python
class FeedbackType(Enum):
    SUCCESS = "success"                    # 成功
    PARTIAL_SUCCESS = "partial_success"    # 部分成功
    FAILURE = "failure"                    # 失败
    STUCK = "stuck"                        # 卡住
    INEFFICIENT = "inefficient"           # 低效
    PREREQUISITE_MISSING = "prerequisite_missing"  # 缺少前置条件
    PROGRESS_STALLED = "progress_stalled"  # 进度停滞
```

### 3.5 动态调整策略

**PlanAdjuster 调整逻辑**：
```python
def adjust(self, plan: List[Any], feedback: Feedback, current_obs: Dict) -> List[Any]:
    if feedback.type == FeedbackType.PROGRESS_STALLED:
        # 进度停滞：提供针对性调整
        return self._handle_progress_stall(plan, feedback, current_obs)
    
    elif feedback.type == FeedbackType.STUCK:
        # 卡住：跳过当前步骤或重新规划
        return self._handle_stuck(plan, feedback, current_obs)
    
    elif feedback.type == FeedbackType.INEFFICIENT:
        # 低效：优化动作序列
        return self._handle_inefficiency(plan, feedback, current_obs)
    
    # ...
```

**调整策略示例**：
```python
def _handle_progress_stall(self, plan, feedback, current_obs):
    """处理进度停滞"""
    # 1. 移除当前子任务（可能无效）
    if len(plan) > 0:
        plan.pop(0)
    
    # 2. 添加"重新识别目标"子任务
    new_subtask = Subtask(
        name="重新识别未完成目标",
        description=feedback.recommendation,
        ...
    )
    plan.insert(0, new_subtask)
    
    return plan
```

### 3.6 反馈与RL的协同

**负奖励注入**：
```python
# 在 feedback_loop.py 中检测到停滞
if feedback.type == FeedbackType.PROGRESS_STALLED:
    # 通知RL模块施加负奖励
    if self.rl_optimizer:
        state = self._build_state(current_task)
        action = current_decomposition_action
        reward = -2.0  # 负奖励
        self.rl_optimizer.update(state, action, reward, next_state)
```

**再规划触发**：
```python
if feedback.needs_adjustment:
    # 触发重新规划
    new_plan = self.plan_adjuster.adjust(current_plan, feedback, current_obs)
    
    # 如果调整失败，从经验库选择备用计划
    if not new_plan:
        backup_plan = self.experience_learning.get_backup_plan(task_id, task_type)
        new_plan = backup_plan or current_plan
```

---

## 4. 算法协同工作流程

### 4.1 完整执行流程

```
新任务 T 到来
    ↓
[经验学习] 查询经验库
    ├─ 找到匹配经验 → 直接复用计划 → 执行 → 更新经验库
    └─ 未找到 → 继续
    ↓
[RL拆解] 构建状态向量 → Q-Learning选择动作 → 生成子任务序列
    ↓
[执行] 逐步执行子任务
    ↓
[反馈循环] 每步监控
    ├─ 检测到异常 → 触发调整
    │   ├─ 通知RL施加负奖励
    │   ├─ 触发再规划
    │   └─ 从经验库选择备用计划
    └─ 正常 → 继续执行
    ↓
[任务完成] 计算奖励 → 更新Q值 → 保存经验
```

### 4.2 算法互补性

**Q-Learning**：
- ✅ 擅长：学习拆解策略，适应新任务类型
- ❌ 局限：需要大量样本，收敛慢

**经验学习**：
- ✅ 擅长：快速复用已知成功计划，0 Token 成本
- ❌ 局限：只能处理见过的任务

**反馈循环**：
- ✅ 擅长：实时监控和异常检测，保障稳定性
- ❌ 局限：只能调整，不能生成新策略

**协同效果**：
- RL 学习到的优质策略 → 沉淀到经验库
- 经验库的成功案例 → 为RL提供正样本
- 反馈循环的异常检测 → 为RL提供负样本
- 三者形成"学习 → 复用 → 监控 → 再学习"的闭环

---

## 5. 性能分析

### 5.1 时间复杂度

**Q-Learning**：
- 动作选择：O(|A|) = O(3) = O(1)
- Q值更新：O(1)
- **总体**：O(1) 每次决策

**经验学习**：
- 精确匹配：O(1) 哈希查找
- 相似度匹配（未来）：O(n) n为经验库大小
- **总体**：O(1) 当前实现，O(n) 未来扩展

**反馈循环**：
- 进度检测：O(1)
- 卡住检测：O(k) k为窗口大小（默认10）
- 低效检测：O(k) k为窗口大小（默认5）
- **总体**：O(k) ≈ O(1)

### 5.2 空间复杂度

**Q-Learning**：
- Q表：O(|S| × |A|) ≈ O(2000 × 3) = O(6000) 个浮点数
- **约 24KB**（假设每个浮点数4字节）

**经验学习**：
- 经验库：O(n) n为经验条数
- 每条经验：~1-5KB（包含计划、结果等）
- **1000条经验 ≈ 1-5MB**

**反馈循环**：
- 历史记录：O(k) k为窗口大小（最多50）
- **约 1-2KB**

### 5.3 收敛速度

**Q-Learning**：
- **理论收敛**：需要无限次访问所有状态-动作对
- **实际收敛**：50-100个任务后开始看到改善
- **完全收敛**：可能需要数百个任务

**经验学习**：
- **即时生效**：一旦有成功经验，下次相同任务立即复用
- **无收敛过程**：基于精确匹配，不需要学习

**反馈循环**：
- **即时生效**：检测到异常立即触发调整
- **无收敛过程**：基于规则判定，不需要学习

---

## 6. 算法改进方向

### 6.1 Q-Learning 改进

1. **深度Q网络（DQN）**：
   - 使用神经网络近似Q函数，处理更大状态空间
   - 引入经验回放（Experience Replay）提高样本效率

2. **状态表示优化**：
   - 使用任务描述的嵌入向量（Embedding）
   - 引入更多任务特征（季节、天气、资源库存等）

3. **奖励塑形（Reward Shaping）**：
   - 引入中间奖励，加速学习
   - 考虑执行时间、资源消耗等因素

### 6.2 经验学习改进

1. **相似度匹配**：
   - 引入嵌入向量（Embedding）计算任务相似度
   - 支持部分匹配和模糊匹配

2. **经验融合**：
   - 多个相似经验的计划融合
   - 基于置信度的加权融合

3. **经验清理**：
   - 定期清理低质量经验
   - 保留高置信度的成功经验

### 6.3 反馈循环改进

1. **预测性检测**：
   - 使用时间序列预测（如ARIMA）预测未来进度
   - 提前检测潜在问题

2. **自适应阈值**：
   - 根据任务类型和历史数据动态调整阈值
   - 减少误报和漏报

3. **多指标融合**：
   - 结合多个指标（进度、时间、资源等）综合判定
   - 使用机器学习模型（如决策树）进行异常检测

---

## 7. 总结

框架中的三种机器学习算法各有侧重：

| 算法 | 类型 | 主要作用 | 学习方式 | 成本 |
|------|------|----------|----------|------|
| Q-Learning | 强化学习 | 学习拆解策略 | 在线学习 | 本地计算，0 Token |
| 经验学习 | 基于案例 | 复用成功计划 | 无学习（精确匹配） | 0 Token，0 规划时间 |
| 反馈循环 | 异常检测 | 实时监控调整 | 无学习（规则判定） | 本地计算，0 Token |

**协同优势**：
- 三者互补，形成完整的"学习-复用-监控"闭环
- 所有算法都是**本地计算**，不增加LLM调用成本
- 随着使用时间增长，系统会"越用越聪明"

