# 提示词优化与 QD 作用 — 说明汇总

本文汇总：**提示词如何优化、所用方法、QD 如何参与、当前策略、QD 职责、流程**，以及 **优化前 / 优化后** 提示词模板差异。实现主要位于 `privacy_framework/integration/tdw_pf_agent.py`、`privacy_framework/core/qd_policy.py`。

---

## 1. 提示词怎么优化的

在每次调用 LLM 前，由 `PFDecisionMaker.run()` 组装的 **`task_description`（用户消息 / 任务描述）** 中：

- **不改变** TDW 原有骨架：目标、当前状态、可用动作、路径说明、导航优先级提示、PlanAdjuster 产生的计划引导等。
- **新增**（在 `enable_qd_online` 且成功加载模板池时）一段 **QD 引导块**：根据当前推断的里程碑状态 `policy_state_label`，写入 **“执行步骤建议”**（根据所选模板渲染为自然语言步骤；prompt 内不再直接暴露子任务 ID 序列）。

即：**在固定决策提示框架上，动态插入与状态、任务类型（food/stuff）对齐的结构化策略建议**，从而偏置 LLM 对「下一步做什么」的理解。

---

## 2. 用什么方法优化的

- **离线**：**QD / MAP-Elites** — 在历史结果转化的计划空间上搜索，保留 **质量高 + 行为多样** 的 elite 子任务序列，写入 `qd_repertoire.json`（可按 food/stuff **分 flavor** 各一份）。
- **在线**：**不运行 QD**；只做 **模板池检索 + 状态条件切片 +（可选）与规范链的 overlap 打分 + 停滞时换模板**。

在线具体步骤（默认配置）：

1. 从 `qd_repertoire.json` 取 **top-N** 条 elite plan 作为 **提示词模板池**（`qd_prompt_template_top_n`，默认 3）。
2. 用观测与候选动作推断 **`policy_state_label`**（如 `navigate_to_object`、`grasp_object` 等）。
3. 用 **`canonical_remaining_subtask_ids(state, flavor)`** 得到规范 **剩余子任务 ID 序列** `ref`（仅用于模板选择与切换逻辑）。
4. 对每个候选模板：先 **`derive_state_conditioned_suffix_plan`** 得到 **suffix**，再算 suffix 与 `ref` 的 **LCS 归一化 overlap**，取 **最大者**（`qd_prompt_template_selection=max_overlap`）；平手时用 elite 的 **quality** 微调。
5. 将所选模板对应的后缀 **渲染为自然语言执行步骤建议**（prompt 内不再直接输出 `f*/s*` 子任务 ID）。
6. **实时反馈**：`FeedbackLoop.progress_stall_counter`（及 `last_feedback.metrics` 中同名项）≥ **`qd_prompt_stall_switch_threshold`**（默认 2）时，若 **`qd_prompt_switch_on_stall=True`**，则 **排除上一时刻选用的模板**，在剩余模板中再算 max overlap，体现 **「策略受阻 → 从池里换一条模板」**。

消融可设 **`qd_prompt_template_selection=hash`**：仅按 `hash(flavor::state)` 选池中下标，不做 overlap（旧式对照）。

---

## 3. QD 是怎么用作「优化提示词」的

- **QD 不训练 LLM、不改词表**；它优化的是 **写入 prompt 的那一段「策略文本」从哪来**。
- **离线**：QD 输出的是 **多条 elite plan**（子任务 ID 序列），构成 **多样化策略库**。
- **在线**：每条 elite plan 被当作 **一条「提示词背后的策略模板」**——先 **选模板**（max overlap + 停滞切换），再对该模板做 **状态条件后缀切片**，并把结果 **渲染为自然语言执行步骤建议**插入 `task_description`（不暴露 ID 列表）。

因此论文/答辩可表述为：**QD 演化的是「状态条件下的子任务策略模板池」；在线通过选择与切换模板，把策略注入为 prompt guidance。**

---

## 4. 改完后的策略是什么（相对早期版本）

- **Prompt 里 QD 文本块**：更早 — 无，或仅有动作层 QD 排序；当前 — **有** 独立 `qd_prompt_guidance_text`。
- **模板来源**：更早 — 无或 **单条 best plan**；当前 — **top-N elite** 模板池。
- **模板选择**：更早 — 无或 **hash(state)**；当前 — **默认 max overlap**，停滞时 **排除上一模板** 再选。
- **与实时反馈**：当前 — **同一套停滞信号** 可驱动 **换模板**（不仅动作排序）。
- **food/stuff**：当前 — 按 episode 切换 **`qd_task_flavor` + repertoire 路径**（executor 配置）。

---

## 5. QD 算法发挥的作用

- **离线（MAP-Elites）**：在 **计划（子任务 ID 序列）空间** 里同时追 **质量指标** 与 **行为/多样性（2D：交互性、计划性）**，得到 `qd_repertoire.json` —— 这是 **提示词模板池的数据源**。
- **在线**：不再搜索；将选中的模板（模板 ID）在当前状态下渲染为**执行步骤建议**写入 prompt，并与 **QD 动作类型优先级排序**、PlanAdjuster 等 **并行存在** —— 本文所述「提示词优化」专指 **prompt 文本中的 QD 引导块**。

---

## 6. 流程是什么

### 6.1 离线（准备模板池）

1. （可选）`prepare_qd_training_data.py` 将 TDW 实验结果转为 `experiments/qd_training_data/`，**`task_flavor` 与 `test_env.json` 对齐**。
2. `experiments/qd_offline_eval.py`（建议 `--split-by-flavor`）读取上述数据，运行 MAP-Elites，输出例如：  
   `experiments/qd_results/food/qd_repertoire.json`、`experiments/qd_results/stuff/qd_repertoire.json`。

### 6.2 在线（单次 PF 决策）

1. 构建候选动作列表 → **PlanAdjuster / QD 动作排序**（与 prompt 块独立但同源 QD 配置）。
2. 推断 **`policy_state_label`**，读取 **停滞计数**。
3. 在模板池中 **选下标**（max overlap + 可选排除上一模板）。
4. **`derive_state_conditioned_suffix_plan(chosen_template, state, flavor)`** → **`suffix_ids`**。
5. 将 `suffix_ids` **渲染为自然语言执行步骤建议**（prompt 内不再输出 `f*/s*` ID）→ 拼接 `task_description`（含 QD 块）→ 调用 **`TaskManager.process_task`** → LLM 输出动作。

---

## 7. 原先提示词模板 vs 优化后的模板

### 7.1 原先（无 QD 提示词块 / 或未开启 `enable_qd_online`）

`task_description` 由 **固定结构** 组成，**中间没有**「QD 提示词模板」段落，例如：

```text
TDW 搬运任务决策:

目标: {goal_desc}

当前状态:
{状态描述多行}

最近动作历史: ...

可用动作:
{plans_text}

{path_info_text}

{navigation_priority_hint}

{plan_guidance_text}

请分析当前状态，选择最优的下一步动作。如果动作包含多条路径候选，请选择最优路径（考虑步数、转弯次数等因素）。
```

说明：`navigation_priority_hint`、`plan_guidance_text` 仍可能存在（导航提示、PlanAdjuster 文本），但 **没有** 与 QD repertoire 绑定的 **执行步骤建议**。

### 7.2 优化后（开启 QD 在线且成功注入）

在 **`navigation_priority_hint` 与 `plan_guidance_text` 之间** 插入 **`qd_prompt_guidance_text`**，例如（示意，`suffix` 随状态与所选模板变化）：

```text
...

{navigation_priority_hint}

🧬 QD提示词模板（id=idx, state=navigate_to_object, template_quality=0.812）：
- 模板执行步骤建议：
- 再导航到食物位置
- 接着抓取食物
- 然后导航到放置目标位置
- 最后放置食物

{plan_guidance_text}

请分析当前状态，选择最优的下一步动作。...
```

- **`state=`**：当前推断的里程碑标签。  
- **`template_quality=`**（若有）：当前选中 elite 的离线质量，便于日志与消融。  
- **执行步骤建议**：来自选中模板经 **`derive_state_conditioned_suffix_plan`** 得到的后缀，并渲染为自然语言步骤（prompt 内不直接输出 `f*/s*`）。

### 7.3 对照小结

- **QD 是否进入文本 prompt**：原先 — 否；优化后 — **是**（固定槽位插入）。
- **策略来源**：原先 — LLM + 规则提示；优化后 — **+ QD elite 模板池派生的后缀建议**。
- **是否随状态变**：原先 — 无 QD 块则不变；优化后 — **随 state 与所选模板变**。
- **是否随失败切换模板**：原先 — 无；优化后 — **停滞超阈值可排除上一模板再选**。

---

## 8. 相关配置（`run_pf.py` metadata 可透传）

- `enable_qd_online`：是否启用 QD（含动作排序与 **prompt 块**）。
- `qd_repertoire_path` / `qd_repertoire_path_stuff`：分 flavor 的 repertoire。
- `qd_task_flavor`：由 executor 按 episode 常自动设置。
- `qd_prompt_template_top_n`：模板池大小（默认 3）。
- `qd_prompt_template_selection`：`max_overlap`（默认）或 `hash`。
- `qd_prompt_switch_on_stall`、`qd_prompt_stall_switch_threshold`：停滞换模板开关与阈值。

---

## 9. 日志中如何确认生效

- 出现 **`QD提示词模板注入`**，且含 **`select=max_overlap(...)`** 或 **`select=hash(...)`**。
- 上述日志与 prompt 内 **「执行步骤建议」** 一致即表示 **提示词层 QD 已接入**。

---

## 10. 延伸阅读

- 机制与实验步骤细节：`PROMPT_EVOLUTION_MODS.md`
- State cache / QD 使用说明：`STATE_CACHE_QD_GUIDE.md`
