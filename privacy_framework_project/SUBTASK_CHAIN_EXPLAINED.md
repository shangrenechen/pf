# 子任务链生成模式说明

> **目的**：解释规则模式和LLM模式如何生成子任务链，以及两种模式的区别

---

## 📋 一、两种拆解模式

### 1.1 规则模式（`decomposer_mode="rule"`）

**生成方式**：使用**预定义的规则模板**，根据任务类型自动生成固定结构的子任务链。

**对于 `TaskType.PLANNING` 任务**，规则定义如下：

```python
TaskType.PLANNING: [
    {"name": "状态分析", "complexity": 0.4, "dependencies": []},
    {"name": "目标识别", "complexity": 0.5, "dependencies": [0]},
    {"name": "策略规划", "complexity": 0.7, "dependencies": [1]},
    {"name": "动作序列生成", "complexity": 0.6, "dependencies": [2]}
]
```

**特点**：
- ✅ **子任务名称固定**：总是生成这4个子任务（状态分析、目标识别、策略规划、动作序列生成）
- ✅ **依赖关系固定**：状态分析 → 目标识别 → 策略规划 → 动作序列生成
- ✅ **复杂度固定**：每个子任务的复杂度是预定义的
- ✅ **不调用LLM**：拆解过程不需要调用LLM，完全基于规则
- ✅ **速度快**：无需等待LLM响应，拆解几乎瞬间完成

**生成的子任务链示例**（从JSON文件）：
```json
{
  "decomposition_mode": "rule",
  "subtasks": [
    {"name": "状态分析", "dependencies": []},
    {"name": "目标识别", "dependencies": ["状态分析的ID"]},
    {"name": "策略规划", "dependencies": ["目标识别的ID"]},
    {"name": "动作序列生成", "dependencies": ["策略规划的ID"]}
  ]
}
```

### 1.2 LLM模式（`decomposer_mode="llm"`）

**生成方式**：调用**LLM（如GPT-4）**，让模型根据任务描述生成子任务链。

**工作流程**：
1. 构造提示词，要求LLM按JSON Schema生成子任务链
2. 调用LLM API
3. 解析LLM返回的JSON
4. 转换为Subtask对象列表

**特点**：
- ✅ **子任务名称灵活**：由LLM根据任务内容决定，可能生成不同的名称
- ✅ **依赖关系灵活**：LLM可以自由定义子任务之间的依赖关系
- ✅ **复杂度灵活**：LLM可以为每个子任务指定复杂度
- ⚠️ **需要调用LLM**：每次拆解都需要调用一次LLM API
- ⚠️ **速度较慢**：需要等待LLM响应（通常1-3秒）
- ⚠️ **Token消耗**：每次拆解消耗~500-1000 tokens

**LLM可能生成的子任务链示例**：
```json
{
  "decomposition_mode": "llm",
  "subtasks": [
    {"name": "分析当前环境状态", "dependencies": []},
    {"name": "识别需要运输的物体", "dependencies": ["分析当前环境状态的ID"]},
    {"name": "规划最优路径", "dependencies": ["识别需要运输的物体的ID"]},
    {"name": "生成执行动作", "dependencies": ["规划最优路径的ID"]}
  ]
}
```

**注意**：LLM可能生成与规则模式类似的名称（如"状态分析"），也可能生成完全不同的名称（如"分析当前环境状态"）。

---

## 🔄 二、两种模式都会保存子任务链

### 2.1 保存位置

无论使用哪种模式，子任务链都会保存到：
- **路径**：`results_pf_debug_pf/subtask_chain_{task_id}_{timestamp}.json`
- **格式**：JSON文件

### 2.2 保存时机

在 `TdwTaskManager.process_task()` 中，任务拆解完成后立即保存：

```python
# 步骤1: 任务拆解
subtasks = self.decomposer.decompose(task)  # 规则或LLM拆解
task.subtasks = subtasks

# 🆕 保存子任务链到文件（便于查看）
self._save_subtask_chain(subtasks, task)  # 两种模式都会调用
```

### 2.3 JSON文件结构

两种模式生成的JSON文件结构相同，但内容不同：

```json
{
  "task_id": "...",
  "task_description": "...",
  "decomposition_mode": "rule",  // 或 "llm"
  "decomposition_timestamp": 1764900089,
  "total_subtasks": 4,
  "subtasks": [
    {
      "index": 1,
      "id": "...",
      "name": "状态分析",  // 规则模式：固定名称；LLM模式：LLM生成
      "description": "...",
      "execution_mode": null,
      "dependencies": [],
      "metadata": {
        "complexity_hint": 0.4,  // 规则模式：固定值；LLM模式：LLM指定
        "parent_task_id": "..."
      }
    },
    // ... 其他子任务
  ]
}
```

---

## 📊 三、两种模式对比

| 维度 | 规则模式（rule） | LLM模式（llm） |
|------|----------------|---------------|
| **子任务名称** | 固定（状态分析、目标识别、策略规划、动作序列生成） | 灵活（由LLM生成，可能不同） |
| **依赖关系** | 固定（顺序依赖） | 灵活（LLM可自由定义） |
| **复杂度** | 固定（预定义值） | 灵活（LLM指定） |
| **LLM调用** | ❌ 不需要 | ✅ 需要（每次拆解1次） |
| **拆解速度** | ⚡ 极快（<0.1秒） | 🐌 较慢（1-3秒） |
| **Token消耗** | ✅ 0 tokens | ⚠️ ~500-1000 tokens/次 |
| **可解释性** | ✅ 高（规则明确） | ⚠️ 中（依赖LLM输出） |
| **灵活性** | ❌ 低（固定模板） | ✅ 高（适应不同任务） |
| **稳定性** | ✅ 高（结果一致） | ⚠️ 中（可能变化） |

---

## 🎯 四、如何识别使用的模式

### 4.1 从日志识别

**规则模式**：
```
INFO | task_decomposer:decompose - 任务复杂度评估: 0.70
INFO | task_decomposer:_adaptive_decompose - 复杂任务 - 完整拆解
INFO | task_decomposer:decompose - 任务拆解完成，生成 4 个子任务
```

**LLM模式**：
```
INFO | task_decomposer:decompose - 使用 LLM 模式进行任务拆解 (mode='llm')
INFO | task_decomposer:_decompose_with_llm - 🔍 使用 LLM 进行任务拆解
INFO | task_decomposer:_decompose_with_llm - ✅ LLM 拆解完成，生成 4 个子任务
```

### 4.2 从JSON文件识别

查看 `subtask_chain_*.json` 文件中的 `"decomposition_mode"` 字段：

```json
{
  "decomposition_mode": "rule",  // ← 这里显示使用的模式
  ...
}
```

### 4.3 从子任务名称识别

**规则模式**：子任务名称总是：
- "状态分析"
- "目标识别"
- "策略规划"
- "动作序列生成"

**LLM模式**：子任务名称可能不同，例如：
- "分析当前环境状态"
- "识别需要运输的物体"
- "规划最优路径"
- "生成执行动作"

---

## 💡 五、实际应用建议

### 5.1 何时使用规则模式

**适合场景**：
- ✅ 任务类型固定（如TDW搬运任务）
- ✅ 需要快速拆解（减少延迟）
- ✅ 需要节省Token（不调用LLM拆解）
- ✅ 需要结果一致（便于调试和对比）

**当前配置**（`run_pf.py`）：
```python
metadata = {
    "decomposer_mode": "rule",  # ✅ 使用规则模式
    ...
}
```

### 5.2 何时使用LLM模式

**适合场景**：
- ✅ 任务类型多样（需要灵活适应）
- ✅ 需要LLM的智能规划能力
- ✅ 可以接受额外的Token消耗
- ✅ 需要更细粒度的子任务拆解

**配置方式**：
```python
metadata = {
    "decomposer_mode": "llm",  # ✅ 使用LLM模式
    ...
}
```

---

## 📝 六、总结

### 6.1 关键点

1. **两种模式都会生成子任务链**：
   - 规则模式：使用固定模板
   - LLM模式：由LLM动态生成

2. **两种模式都会保存子任务链**：
   - 保存位置：`results_pf_debug_pf/subtask_chain_*.json`
   - JSON中包含 `"decomposition_mode"` 字段标识模式

3. **子任务名称的区别**：
   - 规则模式：固定名称（状态分析、目标识别、策略规划、动作序列生成）
   - LLM模式：灵活名称（由LLM决定，可能不同）

4. **性能差异**：
   - 规则模式：快速、无Token消耗
   - LLM模式：较慢、消耗Token

### 6.2 当前配置

从你的日志和JSON文件可以看到：
- **当前使用**：规则模式（`decomposer_mode="rule"`）
- **子任务名称**：状态分析、目标识别、策略规划、动作序列生成（固定模板）
- **子任务链已保存**：`results_pf_debug_pf/subtask_chain_*.json`

---

## 🔗 相关文档

- `TDW_DECOMPOSER_MODE_EXPERIMENTS.md` - 两种模式的对比实验说明
- `TDW_SUBTASK_RESULT_PARSING_ANALYSIS.md` - 子任务结果解析分析
- `FRAMEWORK_EXECUTION_FLOW_AND_ALGORITHMS.md` - 框架执行流程和算法

