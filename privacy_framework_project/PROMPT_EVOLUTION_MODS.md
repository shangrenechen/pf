# 提示词优化与 QD 作用说明

## 1. 提示词怎么优化的

- 在 LLM 的 `task_description` 里**追加一段结构化 guidance**：当前里程碑状态 `state` 下，**执行步骤建议**（由所选模板渲染为自然语言步骤；prompt 内不暴露 `f*/s*` ID 序列）。
- 这段文字由 **QD 离线产物**（`qd_repertoire.json` 中的 elite plan）经 **状态条件切片** 派生而来，不是手写固定话术。

## 2. 用什么方法优化的

- **离线**：**QD / MAP-Elites** 在历史计划空间上搜索，保留**质量高且行为多样**的 elite 计划，写入 `qd_repertoire.json`。
- **在线**：**不跑 QD**；只做 **检索 + 派生**：
  - 从 repertoire 中取 **top-N 条 elite plan** 作为 **prompt 模板池**（默认 N=3，`qd_prompt_template_top_n`）。
  - 推断当前 **`policy_state_label`**，用 **`canonical_remaining_subtask_ids(state, flavor)`**（`qd_policy.py`）得到「规范剩余子任务 ID 序列」`ref`。
  - 对每个候选模板计算 **`derive_state_conditioned_suffix_plan` → suffix**，与 `ref` 算 **LCS 长度 / len(ref)** 作为 **overlap 分数**（并加微量 `quality` 断平手），**默认取分数最大的模板**（`qd_prompt_template_selection`: **`max_overlap`**）。
  - **实时反馈联动**：`FeedbackLoop.progress_stall_counter`（及 `last_feedback.metrics` 中的同名字段）≥ **`qd_prompt_stall_switch_threshold`**（默认 2）时，若开启 **`qd_prompt_switch_on_stall`**（默认 True），则从候选池中 **排除上一时刻选用的模板**，再取 max overlap，实现 **「策略受阻 → 快速换模板」**。
  - 消融对照可将 `qd_prompt_template_selection` 设为 **`hash`**（旧版确定性槽位）。

**已废弃**：演化神经网络、top-k 解码。

## 3. QD 怎么用作「优化提示词」的

- **离线**：产出 **多样 elite plan** → 「模板候选库」来源（**plan 序列**，不是一句固定自然语言）。
- **在线**：把 elite plan 当作**模板选择候选**——先选/切换模板 ID，再按 state 渲染为**自然语言执行步骤建议**喂给 LLM（prompt 内不暴露 ID 列表）。

**要点**：QD **不直接改 tokenizer、不训练 LLM**；它决定的是「**注入到 prompt 里的结构化建议**」从哪来、在相似状态下对齐哪套历史优秀计划。

## 4. 改完后的策略（与旧版对比）

- **模板来源**：旧 — 仅用 **best.plan**；现 — **top-N elite** 模板池。
- **在线选择**：旧 — 单一模板或 **hash 槽位**；现 — **max overlap（默认）**，停滞时 **排除上一模板** 再选。
- **注入内容**：用于渲染的 state-conditioned suffix 来自 **当前步选中的 elite**；prompt 输出的是执行步骤建议，而非 ID 列表。

实现：`privacy_framework/integration/tdw_pf_agent.py`、`privacy_framework/core/qd_policy.py`（`canonical_remaining_subtask_ids`）。日志含 `select=max_overlap(...)` 或 `select=hash(...)`。

## 5. QD 算法发挥的作用

- **离线**：在计划空间中做 **质量–多样性** 搜索，得到 `qd_repertoire.json`；这是「**提示词可切换模板**」的数据源。
- **在线**：QD **不参与搜索**；其作用是把离线 elites **转写**为「当前 state 下的执行步骤建议」，通过 prompt **偏置 LLM** 的决策（与动作列表排序等机制并存时，**prompt 层面的偏置**即本文所述「提示词优化」）。

## 6. 流程（单次决策）

1. 观测与候选动作就绪 → 推断 **`policy_state_label`**。
2. 读 **`progress_stall_counter`**（`FeedbackLoop` / 上轮反馈 `metrics`）→ 决定是否 **排除上一模板**。
3. 计算 **`ref = canonical_remaining_subtask_ids(state, flavor)`**；对池中每个（允许的）模板算 suffix 与 ref 的 **overlap**，选 **`chosen_template`**。
4. **`derive_state_conditioned_suffix_plan(...)`** → **`suffix_ids`**（仅内部）；再把后缀渲染为**自然语言执行步骤建议**写入 prompt。
5. LLM 决策；记录 **`_qd_prompt_last_template_idx`** 供下一步切换使用。

## 7. 下一阶段实验步骤（按顺序）

1. **（若 repertoire 已过期或训练数据改过）离线 QD**  
   在项目根目录执行，指向你的历史结果目录：
   `python experiments/qd_offline_eval.py --results-dir <历史实验结果目录> --output-dir experiments/qd_results --split-by-flavor`  
   确认生成：  
   `experiments/qd_results/food/qd_repertoire.json`、`experiments/qd_results/stuff/qd_repertoire.json`。

2. **检查 `run_pf.py` 中 QD 路径**  
   `qd_repertoire_path` / `qd_repertoire_path_stuff` 与上一步输出一致；`enable_qd_online: True`。

3. **指定本轮 TDW 结果目录（新文件夹）**  
   在 `run_pf.py` 的 `metadata["output_dir"]` 设为本轮专用名（当前默认：`results_pf_prompt_evolution_v1`）。  
   **实际落盘路径**：TDW 在 `tdw_mat` 下运行，目录名为 **`{output_dir}_pf`**，例如：  
   `C:\COELA\CoELA-master\CoELA-master\tdw_mat\results_pf_prompt_evolution_v1_pf`  
   与旧实验（如 `results_pf_merged_pf_round3_pf`）互不覆盖。

4. **配置 episode 与模型**  
   按需改 `eval_episodes`、`lm_id`、`max_frames` 等。

5. **运行**  
   `conda activate tdw_mat` → `cd` 到 `privacy_framework_project` → `python run_pf.py`。

6. **验收**：控制台/日志：出现 `QD提示词模板注入`，且 prompt 内含**执行步骤建议**；新目录下：`eval_result.json`、`metrics.json`、各 episode 的 `result_episode.json` 等。

7. **消融（写论文时）**  
   同一 `output_dir` 命名规则下各跑一组：关 QD / 开 QD；或改 `enable_qd_online` 对比。

## 8. 配置项摘要（`metadata` / `run_pf.py` 可透传）

- `qd_prompt_template_selection`: `max_overlap`（默认）或 `hash`
- `qd_prompt_switch_on_stall`: 默认 `True`
- `qd_prompt_stall_switch_threshold`: 默认 `2`

## 9. 可选后续

- 用 **TaskManager 当前子任务链**（若可同步到 Agent）替代纯规范 `ref`，overlap 会更贴真实进度；需额外接线。
