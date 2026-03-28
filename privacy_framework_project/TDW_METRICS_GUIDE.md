# TDW 指标收集与输出指南

## 📊 指标说明

框架会自动收集和计算以下4个核心指标：

### 1. TR↑（任务成功率 - Task Success Rate）

**定义**：任务完成的成功率，越高越好

**计算公式**：
```
TR = (总完成数 / 总目标数) × 100%
```

**数据来源**：
- 从TDW环境的episode结果中提取 `finish` 和 `total`
- 多个episode的结果会累加计算

**示例**：
- 如果100次尝试中成功完成了87次任务，TR = 87%

### 2. MD↓（移动距离 - Movement Distance）

**定义**：代理在环境中移动的总距离，越低越好

**计算方法**：
- 使用步数（steps）作为移动距离的近似
- 每步 = 1单位距离
- 如果有精确的移动距离数据，会优先使用

**数据来源**：
- 从TDW环境的episode结果中提取 `steps`
- 每个episode的步数会累加

**示例**：
- 如果任务执行了150步，MD = 150

### 3. TC↓（计算成本 - Computation Cost）

**定义**：计算资源消耗，越低越好（以千为单位）

**计算方法**：
- **优先使用Token数**：`TC = total_tokens / 1000`（千单位）
- **备选使用CPU时间**：`TC = cpu_time_used / 1000`（如果token数不可用）

**数据来源**：
- **PF 模式**：
  - 从 `PFDecisionMaker.total_tokens` 获取（包含：LLM 拆解子任务 + 决策子任务的所有 Token）
  - 同时汇总 `ResultAggregator` 中每个子任务 `usage.total_tokens`
- **Baseline 模式**：从 episode 结果中的 `tokens` 字段获取
- 如果都没有，使用 CPU 时间作为近似

**示例**：
- 如果消耗了 5000 tokens（包括 LLM 拆解 + 决策），TC = 5.0K

### 4. IT↓（推理时间 - Inference Time）

**定义**：推理所需的时间，越低越好（以秒为单位）

**计算方法**：
- 累计所有LLM决策的推理时间
- **PF模式**：从 `PFDecisionMaker.inference_times` 获取每次决策时间
- **Baseline模式**：使用episode时间的30%作为近似

**数据来源**：
- 每次调用 `PFDecisionMaker.run()` 时记录时间
- 所有推理时间累加

**示例**：
- 如果总推理时间为45.3秒，IT = 45.3s

---

## 📁 输出位置

### 1. 控制台输出

任务执行完成后，会在控制台输出格式化的指标报告：

```
============================================================
📊 TDW 任务执行指标报告
============================================================
  TR↑ (任务成功率): 87.00%
  MD↓ (移动距离): 150.00
  TC↓ (计算成本): 5.23K
  IT↓ (推理时间): 45.30s
============================================================
  总步数: 150
  总Token: 5230
  总耗时: 120.50s
  Episode数: 11
============================================================
```

### 2. JSON文件输出

指标会保存到JSON文件中：

**文件路径**：`{output_dir}_pf/metrics.json`

**文件内容结构**（PF 模式与 Baseline 共享同一结构，字段含义略有差异）：
```json
{
  "metrics": {
    "TR": 87.0,            // 任务成功率（所有 episode 聚合）
    "MD": 150.0,           // 移动距离（近似为总步数）
    "TC_K": 5.23,          // 计算成本（K tokens）
    "IT_s": 45.3,          // 推理时间（秒）
    "total_steps": 150,    // 所有 episode 的步数总和
    "total_tokens": 5230,  // 全部 LLM 调用的 Token 总数（含 LLM 拆解）
    "total_time": 120.5,
    "episodes_count": 11
  },
  "episode_results": [
    {
      "episode": 0,
      "finish": 3,
      "total": 3,
      "completion_rate": 1.0,    // 🆕 每个 episode 的完成率
      "steps": 45,
      "episode_time": 12.3,
      "tokens": 1200             // 该 episode 中所有 LLM 调用的 Token 总数
    },
    ...
  ],
  "timestamp": 1701234567.89
}
```

### 3. 结果文件中的指标（TdwExecutor.execute 返回）

指标也会包含在 `TdwExecutor.execute()` 返回的结果中：

```python
result = {
    "mode": "pf",
    "episodes": [...],
    "avg_finish_rate": 0.87,
    "avg_steps": 13,
    "total_time": 120.5,
    "total_tokens": 5230,
    "success": True,
    "metrics": {  # 🆕 新增指标
        "TR": 87.0,
        "MD": 150.0,
        "TC_K": 5.23,
        "IT_s": 45.3,
        ...
    }
}
```

---

## 🔧 使用方式

### 自动收集（默认）

指标收集是**自动的**，无需额外配置。运行 `run_pf.py` 后会自动：

1. 开始收集指标
2. 记录每次推理和移动
3. 计算最终指标
4. 输出到控制台和JSON文件

### 手动访问指标

如果需要程序化访问指标：

```python
from privacy_framework.executors.tdw_executor import TdwExecutor

executor = TdwExecutor()
result = executor.execute(subtask)

# 访问指标
metrics = result.get("metrics", {})
tr = metrics.get("TR", 0.0)  # 任务成功率
md = metrics.get("MD", 0.0)  # 移动距离
tc = metrics.get("TC_K", 0.0)  # 计算成本
it = metrics.get("IT_s", 0.0)  # 推理时间
```

---

## 📈 指标优化建议

### 提升任务成功率（TR↑）

- ✅ 优化任务拆解策略
- ✅ 改进路径规划算法
- ✅ 增强错误处理和重试机制
- ✅ 使用经验学习复用成功计划

### 降低移动距离（MD↓）

- ✅ 优化路径规划，选择最短路径
- ✅ 减少无效移动和重复探索
- ✅ 使用路径缓存避免重复计算
- ✅ 改进导航策略，减少绕路

### 降低计算成本（TC↓）

- ✅ 减少LLM调用次数（使用规则基拆解）
- ✅ 复用历史计划（经验学习）
- ✅ 优化prompt长度
- ✅ 使用更便宜的模型（如GPT-3.5）

### 降低推理时间（IT↓）

- ✅ 启用快速模式（`fast_mode=True`）
- ✅ 简化任务拆解（减少子任务数量）
- ✅ 使用路径缓存
- ✅ 并行执行子任务

---

## 🔍 指标验证

### 检查指标是否正确收集

1. **查看控制台输出**：确认指标报告已输出
2. **检查JSON文件**：确认 `metrics.json` 已生成
3. **验证数据一致性**：
   - `TR` 应该在 0-100% 之间
   - `MD` 应该等于或接近总步数（有时会包含更精细的距离度量）
   - `TC_K` 应该等于 `total_tokens / 1000`
   - `IT_s` 应该小于等于 `total_time`

### 常见问题

**Q: 为什么 `IT_s` 为0？**

A: 可能是：
- Baseline模式下使用了估算值（episode_time的30%）
- PF模式下 `PFDecisionMaker.inference_times` 未正确记录
- 检查 `tdw_pf_agent.py` 中的时间记录逻辑

**Q: 为什么 `TC_K` / `total_tokens` 为 0？**

A: 可能是：
- 没有真正调用 LLM（全部是 LOCAL 模式或模拟模式）
- Token 数未正确累计（请检查：
  - `CloudExecutor` 是否使用真实 OpenAI 客户端
  - `ResultAggregator` 是否正确从 `usage.total_tokens` 提取
  - `PFDecisionMaker.total_tokens` 是否在每次决策中更新）
  
> 若怀疑统计问题，请参考 `TOKEN_STATISTICS_ISSUE_ANALYSIS.md` 中的调试步骤。

**Q: 为什么 `MD` 和总步数不一致？**

A: 正常情况，因为：
- `MD` 是累计的移动距离（可能包含精确距离计算）
- 总步数是从episode结果中提取的
- 如果使用步数作为近似，两者应该一致

---

## 📝 总结

框架现在会自动收集和输出以下指标：

| 指标 | 符号 | 方向 | 说明 |
|------|------|------|------|
| 任务成功率 | TR↑ | 越高越好 | 完成数/总数 × 100% |
| 移动距离 | MD↓ | 越低越好 | 累计移动步数或距离 |
| 计算成本 | TC↓ | 越低越好 | Token数/1000（千单位） |
| 推理时间 | IT↓ | 越低越好 | 累计推理时间（秒） |

所有指标会在任务执行完成后自动输出到控制台和JSON文件中！

