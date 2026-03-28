# 🔍 QD 训练机制详解

## 📊 问题解答

### 1. 为什么 12 个 episode 只生成 3 个种子计划？

**原因分析：**

查看 `generate_seed_plans()` 函数的逻辑：

```python
def generate_seed_plans(historical_results, num_seeds=10):
    seed_plans = []
    
    # 步骤1: 尝试从成功的实验结果中提取
    successful_results = [r for r in historical_results if r.success and r.subtask_sequence]
    # ⚠️ 问题：当前所有 episode 的 success=False，所以这里为空！
    
    # 步骤2: 如果没有成功案例，生成基础计划
    if len(seed_plans) < num_seeds:
        basic_plans = [
            ["f1", "f2", "f3", "f4", "f5"],  # 标准食物任务序列
            ["f1", "f2", "f3", "f4"],        # 简化的序列
            ["f1", "f3", "f4", "f5"],        # 跳过导航
        ]
        seed_plans.extend(basic_plans[:num_seeds - len(seed_plans)])
```

**关键问题：**
- 所有 12 个 episode 的 `success=False`（因为完成率都 < 100%）
- 所以 `successful_results` 为空
- 只能使用预设的 3 个基础计划作为种子

**解决方案：**
修改种子生成逻辑，使用**高完成率**的 episode（如 completion_rate > 0.6）：

```python
# 使用高完成率的计划作为种子
high_success_results = [r for r in historical_results 
                       if r.completion_rate >= 0.6 and r.subtask_sequence]
```

### 2. 最佳计划序列是怎么计算的？

**计算流程：**

#### 步骤 1: 评估每个计划的质量

```python
def evaluate_plan(plan):
    # 1. 计算计划特征
    plan_length = len(plan)  # 计划长度
    unique_tasks = len(set(plan))  # 唯一任务数
    diversity_score = unique_tasks / plan_length  # 多样性分数
    
    # 2. 模拟执行结果（基于启发式）
    simulated_steps = 50 * plan_length + 200
    simulated_tokens = 1000 * plan_length + 5000
    simulated_time = 2.0 * plan_length + 5.0
    simulated_success = diversity_score > 0.6 and plan_length >= 3
    
    # 3. 标准化（相对于历史基准）
    steps_norm = simulated_steps / baseline_stats["avg_steps"]
    tokens_norm = simulated_tokens / baseline_stats["avg_tokens"]
    time_norm = simulated_time / baseline_stats["avg_time"]
    
    # 4. 计算综合质量分数
    success_score = 1.0 if simulated_success else 0.0
    efficiency_score = 1.0 / (steps_norm + tokens_norm + time_norm)
    quality = 0.7 * success_score + 0.3 * efficiency_score  # 70%成功率 + 30%效率
    
    # 5. 行为特征向量（用于 MAP-Elites 分箱）
    behavior = (steps_norm, tokens_norm, time_norm, diversity_score)
    
    return quality, behavior, info
```

#### 步骤 2: MAP-Elites 搜索

```python
# 初始化：评估所有种子计划
for seed_plan in seed_plans:
    quality, behavior, info = evaluator(seed_plan)
    map_elites.add(QDIndividual(plan=seed_plan, quality=quality, behavior=behavior, info=info))

# 迭代搜索：200 次迭代
for iteration in range(200):
    # 1. 从 repertoire 中随机选择一个父代
    parent = map_elites.sample_parent()
    
    # 2. 变异生成子代
    child_plan = mutate_plan(parent.plan)  # 交换/删除/插入操作
    
    # 3. 评估子代
    quality, behavior, info = evaluator(child_plan)
    
    # 4. 添加到 repertoire（如果质量更高）
    map_elites.add(QDIndividual(plan=child_plan, quality=quality, behavior=behavior, info=info))
```

#### 步骤 3: 选择最佳计划

```python
def best(self):
    """返回 quality 最高的个体"""
    return max(self.repertoire.values(), key=lambda x: x.quality)
```

**当前最佳计划：`['f2', 'f3', 'f4']`**

- **质量分数**: 0.936
- **计算过程**:
  - `plan_length = 3`
  - `diversity_score = 3/3 = 1.0` (所有任务都不同)
  - `simulated_success = True` (diversity > 0.6 且 length >= 3)
  - `success_score = 1.0`
  - `efficiency_score = 0.786` (相对高效)
  - `quality = 0.7 * 1.0 + 0.3 * 0.786 = 0.936`

### 3. 怎么判断最佳计划？

**判断标准：**

1. **质量分数最高** (`quality` 值最大)
   - 质量 = 0.7 × 成功率分数 + 0.3 × 效率分数
   - 成功率分数：计划是否满足成功条件（多样性 > 0.6 且长度 >= 3）
   - 效率分数：相对于基准的步数、token、时间的综合效率

2. **在 repertoire 中比较**
   - MAP-Elites 维护一个 repertoire（计划库）
   - 每个行为空间格子中保存质量最高的计划
   - `best()` 方法遍历所有格子，找到全局质量最高的计划

3. **当前结果**
   ```
   最佳计划: ['f2', 'f3', 'f4']
   质量: 0.936
   行为特征: (0.858, 0.106, 0.308, 1.0)
   - steps_norm: 0.858 (步数相对较少)
   - tokens_norm: 0.106 (token消耗相对较少)
   - time_norm: 0.308 (时间相对较短)
   - diversity_score: 1.0 (完全多样性)
   ```

## 🔧 改进建议

### 1. 改进种子计划生成

```python
def generate_seed_plans(historical_results, num_seeds=10):
    seed_plans = []
    
    # ✅ 改进：使用高完成率的计划（不仅仅是 success=True）
    high_success_results = [
        r for r in historical_results 
        if r.completion_rate >= 0.6 and r.subtask_sequence
    ]
    
    # 按完成率排序，优先使用高完成率的
    high_success_results.sort(key=lambda x: x.completion_rate, reverse=True)
    
    for result in high_success_results[:min(num_seeds//2, len(high_success_results))]:
        seed_plans.append(result.subtask_sequence)
    
    # 生成变异种子
    if high_success_results:
        base_plan = high_success_results[0].subtask_sequence
        for i in range(min(num_seeds - len(seed_plans), 5)):
            mutated = mutate_plan(base_plan)
            seed_plans.append(mutated)
    
    # 补充基础计划
    if len(seed_plans) < num_seeds:
        basic_plans = [
            ["f1", "f2", "f3", "f4", "f5"],
            ["f1", "f2", "f3", "f4"],
            ["f1", "f3", "f4", "f5"],
        ]
        seed_plans.extend(basic_plans[:num_seeds - len(seed_plans)])
    
    return seed_plans
```

### 2. 改进评估函数

当前评估函数使用**启发式模拟**，可以改进为：

```python
def evaluate_plan(plan):
    # ✅ 改进：基于真实历史数据评估
    # 查找历史数据中相似的计划
    similar_results = find_similar_plans(plan, historical_results)
    
    if similar_results:
        # 使用历史数据的真实指标
        avg_steps = mean([r.total_steps for r in similar_results])
        avg_tokens = mean([r.total_tokens for r in similar_results])
        avg_time = mean([r.total_time for r in similar_results])
        success_rate = mean([r.completion_rate for r in similar_results])
    else:
        # 回退到启发式
        ...
    
    # 计算质量分数
    quality = calculate_quality(avg_steps, avg_tokens, avg_time, success_rate)
    return quality, behavior, info
```

## 📈 总结

1. **种子计划数量少**：因为所有 episode 的 `success=False`，只能使用预设的 3 个基础计划
2. **最佳计划计算**：通过 MAP-Elites 算法搜索，评估函数计算质量分数
3. **最佳计划判断**：选择 repertoire 中 `quality` 值最高的计划

**下一步改进**：
- 修改种子生成逻辑，使用高完成率的计划
- 改进评估函数，基于真实历史数据而非启发式
- 增加迭代次数和种子数量，获得更丰富的计划库

