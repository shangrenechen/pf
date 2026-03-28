## TDW 场景下的任务拆解模式对比实验说明

本说明文档介绍如何在 TDW Multi-Agent Transport 环境中，使用**同一个任务混合拆解反馈框架（PF）**，切换两种不同的任务拆解模式：

- **规则+启发式拆解（rule 模式）**
- **LLM 拆解（llm 模式）**

并对比两种模式在 **Token 消耗、任务成功率和步数** 等指标上的差异。

---

## 1. 调用链概览

- 入口脚本：`run_pf.py`
- 执行器：`TdwExecutor.execute(subtask)`
- TDW 模式：
  - `mode="baseline"` → 使用原始 `lm_agent`（不走 PF）
  - `mode="pf"` → 使用 `TdwPFAgent` + `PFDecisionMaker` + `TdwTaskManager`
- 任务拆解：
  - `TaskManager(decomposer_mode=...)` 内部使用 `TaskDecomposer(mode=...)`
  - TDW 专用：`TdwTaskManager` + `TdwTaskDecomposer`

在 TDW + PF 模式下，`decomposer_mode` 决定：

- **"rule"**：使用规则+启发式拆解（原有的规则/RL 逻辑为主）
- **"llm"**：使用 LLM 按 JSON Schema 规划子任务链（LLM 作为 planner）

---

## 2. 配置入口：`decomposer_mode` 传递链路

### 2.1 元数据配置（`run_pf.py`）

在 `run_pf.py` 中，通过 `metadata` 控制拆解模式：

```python
metadata = {
    "mode": "pf",
    "lm_id": "gpt-4",
    "decomposer_mode": "llm",   # 或 "rule"
    "eval_episodes": [18],
    "port": 10011,
    "screen_size": 768,
    "max_frames": 2000,
    "output_dir": "results_pf_debug",
    "data_path": "test_env.json",
}
```

关键字段：

- **`mode`**: `"pf"` → 使用任务混合拆解反馈框架决策
- **`lm_id`**: 使用的 LLM 模型（例如 `gpt-4`）
- **`decomposer_mode`**: `"rule"` 或 `"llm"`

### 2.2 执行器层：`TdwExecutor` → `TdwExperimentConfig`

`TdwExecutor._parse_config()` 会将 `decomposer_mode` 写入实验配置：

```python
TdwExperimentConfig(
    mode=metadata.get("mode", "baseline"),
    lm_id=metadata.get("lm_id", "gpt-4"),
    decomposer_mode=metadata.get("decomposer_mode", "llm"),
    ...
)
```

在构建 TDW 环境参数时，`_build_args()` 会把该信息打包到 `args.pf_config` 中，传给 `TdwPFAgent` / `PFDecisionMaker`：

```python
pf_config = {
    "lm_id": config.lm_id,
    "decomposer_mode": config.decomposer_mode,
    "disable_privacy_evaluation": True,
    "output_dir": config.output_dir + "_pf",
}
args = argparse.Namespace(..., pf_config=pf_config)
```

### 2.3 决策层：`PFDecisionMaker` → `TdwTaskManager` / `TdwTaskDecomposer`

在 `PFDecisionMaker.__init__` 中：

- 从 `config`（即 `pf_config`）中读取 `decomposer_mode`：
  - 若未指定，则默认 `"llm"`。
- 使用同一个模式初始化：
  - `TdwTaskManager(..., decomposer_mode=decomposer_mode)`
  - 并用 `TdwTaskDecomposer(mode=decomposer_mode)` 替换默认拆解器。

这样，**TDW 决策链中的所有拆解逻辑都统一使用同一个 `decomposer_mode` 开关**。

---

## 3. 两种实验命令（规则 vs LLM 拆解）

下面给出两种推荐的运行方式，只需在 `run_pf.py` 中切换 `decomposer_mode` 和 `output_dir` 即可完成对比。

### 3.1 规则+启发式拆解（`decomposer_mode="rule"`）

在 `run_pf.py` 中配置：

```python
metadata = {
    "mode": "pf",
    "lm_id": "gpt-4",
    "decomposer_mode": "rule",          # ✅ 使用规则+启发式拆解
    "eval_episodes": [18],
    "port": 10011,
    "screen_size": 768,
    "max_frames": 2000,
    "output_dir": "results_pf_rule",    # ✅ 规则模式输出目录
    "data_path": "test_env.json",
}
```

运行命令（Anaconda Prompt）：

```bash
conda activate tdw_mat
cd C:\cursor测试\privacy_framework_project
python run_pf.py
```

这一模式下：

- 任务拆解：由 `TaskDecomposer(mode="rule")`+TDW 专用规则完成
- 决策执行：仍然使用 PF 的 `TaskManager` + `CloudExecutor`（仍会调用 LLM）
- **对比点**：子任务结构由规则生成，LLM 主要用于执行各子任务

### 3.2 LLM 拆解（`decomposer_mode="llm"`）

在 `run_pf.py` 中配置：

```python
metadata = {
    "mode": "pf",
    "lm_id": "gpt-4",
    "decomposer_mode": "llm",           # ✅ 使用 LLM 拆解
    "eval_episodes": [18],
    "port": 10011,
    "screen_size": 768,
    "max_frames": 2000,
    "output_dir": "results_pf_llm",     # ✅ LLM 模式输出目录
    "data_path": "test_env.json",
}
```

运行命令：

```bash
conda activate tdw_mat
cd C:\cursor测试\privacy_framework_project
python run_pf.py
```

这一模式下：

- 任务拆解：由 LLM 按 JSON Schema 生成 `状态分析 / 目标识别 / 策略规划 / 动作序列生成` 等子任务链
- 决策执行：保留同样的 PF 执行/调度/反馈逻辑
- **对比点**：子任务结构由 LLM 规划，PF 负责执行和监控

---

## 4. 实验结果与 Token 对比

每次运行结束后，`TdwExecutor` 会在对应输出目录中生成：

- 规则拆解：`results_pf_rule_pf/metrics.json`
- LLM 拆解：`results_pf_llm_pf/metrics.json`

关键字段：

- **`total_tokens`**：
  - 累计 LLM 调用的 token 数，包括：
    - 子任务拆解（LLM 模式时）
    - 各个子任务执行的 LLM 调用
- **`task_success_rate` / `movement_distance` / `inference_time_s`**：
  - 任务成功率、移动距离（步数 proxy）、推理时间

对比建议：

- 在**相同 episode 列表**（如 `eval_episodes: [18]`）下，分别运行 rule / llm 两种模式
- 比较：
  - `metrics.json` 里的 `total_tokens`（Token 成本）
  - `TR`（任务成功率）
  - `MD`（移动距离、步数）
  - `IT`（推理时间）

---

## 5. 总结

- `decomposer_mode` 是 TDW + PF 场景下控制“任务拆解方式”的统一开关。
- 通过 `run_pf.py` 中配置 `decomposer_mode="rule"` 或 `"llm"`，可以在**不改动 TDW 原框架**的前提下，对比：
  - 规则+启发式拆解 vs LLM 拆解
  - 在 Token 消耗、成功率、步数上的差异。
- 所有结果均通过 PF 框架的指标收集器统一输出到 `metrics.json`，便于后续绘图和论文分析。


