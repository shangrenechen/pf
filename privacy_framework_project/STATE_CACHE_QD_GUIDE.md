# 状态缓存 + QD 搜索使用指南

## 概述

本框架新增了两个高级优化功能：

1. **状态缓存 (StateCache)**：跨episode复用里程碑状态的后续计划
2. **QD搜索 (Quality-Diversity)**：基于历史数据进行质量多样性搜索

## 状态缓存功能

### 核心概念

- **里程碑状态**：任务执行过程中的关键状态节点（如 `identify_target`, `navigate_to_object` 等）
- **状态标签**：每个子任务都有 `pre_state_label` 和 `post_state_label`
- **缓存键值**：`(task_signature, current_state_label) -> CachedPlanInfo`

### 支持的任务类型

目前支持两种任务类型的状态标签：

1. **Stuff任务**：已有完整的状态标签（`identify_target` → `navigate_to_object` → `grasp_object` → ...）
2. **Food任务**：新增了专门的状态标签和拆解规则

### 使用方法

状态缓存会自动启用，无需额外配置。系统会在以下时机使用缓存：

1. **读取缓存**：任务开始时，根据当前状态查找历史成功的计划
2. **写入缓存**：任务完成后，记录执行统计数据到缓存

### 缓存文件位置

```
experiments/state_cache/state_cache.json
```

### 配置参数

在 `run_pf.py` 中可以通过以下参数调整缓存行为：

```python
metadata = {
    # 缓存门控参数
    "cache_min_success_rate": 0.6,    # 缓存命中最小成功率
    "cache_max_avg_steps": None,      # 缓存命中最大平均步数
    "cache_max_avg_tokens": None,     # 缓存命中最大平均token数
}
```

## QD 搜索功能

### 核心概念

- **质量 (Quality)**：任务执行的综合评分（成功率 + 效率）
- **多样性 (Diversity)**：行为空间中的分布情况
- **行为特征**：`(interactivity, planning)`（2D 行为空间；均由计划结构推断）

### 使用方法

1. **收集历史数据**：运行 TDW 实验生成历史结果

2. **运行 QD 搜索**：
```bash
python experiments/qd_offline_eval.py \
    --results-dir results_pf_merged_pf \
    --output-dir experiments/qd_results \
    --iterations 200
```

3. **查看结果**：
```bash
# QD repertoire（行为空间中的精英解）
cat experiments/qd_results/qd_repertoire.json

# 最佳计划
cat experiments/qd_results/best_qd_plan.json

# 统计信息
cat experiments/qd_results/qd_stats.json
```

### 行为空间定义

```python
# behavior = (interactivity, planning)
behavior_bins = [10, 10]  # 2D 分箱：交互性、计划性
behavior_ranges = [
    (0.0, 1.0),   # interactivity
    (0.0, 1.0),   # planning
]
```

## 预期效果

### 状态缓存效果

- **TR (任务成功率)**：轻微提升（缓存复用成功经验）
- **Token消耗**：小幅减少（避免重复规划）
- **决策延迟**：显著减少（缓存命中时直接使用历史计划）

### QD 搜索效果

- **计划质量**：发现更优的子任务序列组合
- **行为多样性**：探索不同的执行策略
- **长期优化**：为后续实验提供更好的种子计划

## 调试与监控

### 日志监控

状态缓存相关的日志：

```
🧠 StateCache 命中: state='identify_target', plan_len=5
🧠 StateCache 命中但未通过门控(success_rate=0.5<0.6): 不使用
```

QD 搜索相关的日志：

```
MAP-Elites 迭代 50/200, repertoire=23
🎯 QD 搜索完成! 最佳计划质量: 0.85
```

### 可视化

1. **状态转移图**：自动保存到 `dependency_graphs/semantic_topology_*.png`
2. **依赖图**：自动保存到 `dependency_graphs/dependency_graph_*.png`
3. **AOE图**：自动保存到 `dependency_graphs/aoe_network_*.png`

## 注意事项

1. **状态标签重要性**：只有正确设置了 `pre_state_label` 和 `post_state_label` 的子任务才能被缓存系统识别

2. **缓存质量**：缓存的效果取决于历史数据的质量，新任务可能需要多次执行来建立有效的缓存

3. **QD搜索耗时**：离线QD搜索可能需要几分钟到几十分钟，取决于迭代次数和评估函数复杂度

4. **行为空间设计**：QD搜索的效果很大程度上取决于行为空间的设计，需要根据具体任务调整

## 扩展开发

### 添加新任务类型的状态标签

在 `TdwTaskDecomposer` 中添加新的任务类型处理：

```python
def _decompose_new_task_type(self, task: Task) -> List[Subtask]:
    # 创建子任务
    subtasks = [...]

    # 为每个子任务添加状态标签
    for i, subtask in enumerate(subtasks):
        pre_idx = min(i, len(state_phases) - 2)
        post_idx = min(i + 1, len(state_phases) - 1)
        subtask.pre_state_label = state_phases[pre_idx]
        subtask.post_state_label = state_phases[post_idx]

    return subtasks
```

### 自定义行为空间

修改 `qd_offline_eval.py` 中的 `behavior_bins` 和 `behavior_ranges` 来适应新的任务特征。

### 集成到在线学习

可以将 QD 搜索的结果集成到在线任务执行中，作为规划的参考或种子。
