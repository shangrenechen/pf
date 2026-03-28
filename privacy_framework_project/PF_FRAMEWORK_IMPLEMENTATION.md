# PF 框架实现方案（TDW 任务规划 + QD 在线先验）

> 本文档总结 `privacy_framework_project` 中 PF（任务混合拆解-反馈闭环）框架在 TDW(Multi-Agent Transport Challenge) 上的**模块划分**、**运行流程**与**实验设置**，并解释 QD（Quality-Diversity）训练产物如何在在线推理中发挥作用。

---

## 1. 框架目标与设计要点

### 1.1 目标

- 将 TDW 任务（如 food 搬运）从“端到端一句话决策”改为 **可控、可解释、可复现** 的规划执行管道。
- 通过**任务拆解 + 结构化约束（图/关键路径/语义拓扑）+ 反馈纠偏**提升成功率与稳定性。
- 在不改动 TDW 环境的前提下，通过 **QD 训练得到的先验偏好**降低在线探索成本（减少无效动作、降低 token/时间）。

### 1.2 关键思想

- **分而治之（Task Decomposition）**：将“搬运任务决策”拆成若干可执行子任务（识别→导航→抓取→导航→放置）。
- **结构化调度（Graph/Topology）**：用子任务图、AOE 网络（关键路径）和语义拓扑将“顺序/约束/目标区域”显式化。
- **反馈闭环（Feedback Loop）**：用“进度是否增长”作为信号检测停滞并触发计划调整/重规划。
- **先验引导（QD Online Prior）**：使用离线 QD repertoire 推断动作类型偏好，对候选动作列表排序，引导 LLM 更容易选到有效动作。

---

## 2. 模块划分与功能说明（做什么、为何有用）

下表以“任务规划”视角描述主要模块职责与作用链路（文件名以工程实际为准，可能略有差异）。

### 2.1 执行与评测层

- **`privacy_framework.executors.tdw_executor.TdwExecutor`**
  - **功能**：启动 TDW challenge，驱动 episode/step 循环；将环境 state 交给 agent 决策；最终汇总并导出指标。
  - **作用**：提供可复现实验入口（统一配置、统一输出目录与指标格式）。

- **`privacy_framework.integration.tdw_metrics_collector`**
  - **功能**：收集并计算 TR/MD/TC/IT 等指标，导出 `metrics.json`。
  - **作用**：为对比实验提供一致的评价标准与结果落盘。

### 2.2 决策与规划层（PF 核心）

- **`privacy_framework.integration.tdw_pf_agent`（PF Agent / DecisionMaker）**
  - **功能**：每个 step 执行一次 `LLM_plan()`，组织状态、候选动作、路径信息，调用 TaskManager 得到本轮“最优下一步动作”。
  - **作用**：将 TDW 的“可选动作集合”转为结构化输入，并把 TaskManager 的聚合结果映射回环境动作。

- **`privacy_framework.integration.tdw_task_manager.TDWTaskManager`**
  - **功能**：PF 管道编排：
    - 任务拆解（decomposer）
    - 构图与分析（子任务图/AOE/语义拓扑）
    - 子任务执行（cloud/local/merged executor）
    - 结果聚合（result_aggregator）
  - **作用**：把“规划”变成可控流水线，而不是一次性 prompt 生成。

- **`privacy_framework.integration.tdw_task_decomposer`**
  - **功能**：识别任务类型（如 food），按规则生成子任务链（例如 5 个：识别目标→导航→抓取→导航→放置），并附带状态标签。
  - **作用**：降低每次推理的复杂度，使 LLM 在明确子目标上更稳定、更少跑偏。

### 2.3 结构化约束与优化层

- **`privacy_framework.core.subtask_graph`**
  - **功能**：根据子任务链构建依赖图（节点=子任务，边=依赖），可选 AOE 分析。
  - **作用**：显式约束执行顺序，减少“跳步/遗漏/重复”。

- **`privacy_framework.core.aoe_network`（AOE 网）**
  - **功能**：计算关键路径、最早/最晚开始时间等调度参数（项目总工期、关键活动数）。
  - **作用**：为“优先做哪些关键子任务”提供结构化依据（尤其在多目标/多步骤任务中更重要）。

- **`privacy_framework.core.semantic_topology` + `privacy_framework.core.topological_planner`**
  - **功能**：从任务/状态中抽取语义区域，构建语义拓扑并规划语义路径（目标区域序列）。
  - **作用**：把“去哪找/去哪放”的搜索空间从动作级降到区域级，减少纯探索成本。

### 2.4 执行器层（LLM 调用与成本控制）

- **`privacy_framework.executors.cloud_executor.CloudExecutor`**
  - **功能**：逐子任务调用 LLM（OpenAI compatible API），带重试/降级（例如 429/connection error 时降级 mock）。
  - **作用**：为 PF 提供可替换的推理后端，并记录 token 用量。

- **`privacy_framework.executors.merged_cloud_executor.MergedCloudExecutor`**
  - **功能**：将多个子任务合并为一次 LLM 调用（减少往返次数），并进行 prompt 压缩。
  - **作用**：降低请求次数与延迟，整体 token 有可能下降（但也可能因 prompt 更大而上升，需以实验为准）。

### 2.5 反馈与纠偏层

- **`privacy_framework.core.feedback_loop`**
  - **功能**：比较执行前后进度；检测停滞（stall）；输出反馈与调整建议；维护 `progress_stall_counter` 等指标。
  - **作用**：当 agent 因策略偏差（如反复导航）导致进度不增长时，提供在线纠偏信号，避免长期空转。

### 2.6 QD 在线先验层（训练数据如何影响在线决策）

- **QD repertoire 文件（例如 `experiments/qd_results/qd_repertoire.json`）**
  - **功能**：存储 QD 离线训练得到的行为库（多样且高质量的候选方案），包含质量分数与行为编码/标签等。
  - **作用**：为在线运行提供“在相似任务上更有效的动作类型偏好/模板”。

- **`tdw_pf_agent._load_qd_best_plan()` / `_apply_qd_action_priority()`**
  - **功能**：
    - 在线加载 repertoire 中的 best（或匹配）方案；
    - 将其映射为动作类型优先级（如 `['navigate','grasp']`）；
    - 对候选动作列表排序，从而影响 LLM 在选项 A/B/C… 中更容易选择哪个。
  - **作用**：把离线训练得到的“先验”注入到在线决策入口，减少无效探索。

> 重要说明：QD 在当前实现中**不直接输出最终动作**，而是通过“候选动作排序”影响 LLM 决策分布。

---

## 3. 框架在一次实验/一次 episode 中的运行流程（端到端）

以下流程对应 PF 模式典型日志：

### 3.1 启动与初始化

1. 运行脚本 `python run_pf.py`，构造 `Subtask(metadata=...)`。
2. `TdwExecutor.execute()` 启动 TDW challenge，创建 PF agent。
3. PF agent 初始化 TaskManager、Decomposer、Executor、FeedbackLoop、拓扑规划等组件。
4. 若启用 QD：加载 `qd_repertoire.json`，解析得到动作类型优先级。

### 3.2 每一步（每个 environment step）的决策循环

对每个 step（直到达到 `max_frames` 或任务完成）：

1. **收集当前状态**（房间、持物、剩余目标、历史动作等）。
2. **生成候选动作列表**（TDW 环境给出 move/grasp/explore 等；框架可附带路径候选信息）。
3. **QD 在线先验排序（可选）**
   - 将候选动作按 QD 推断的动作类型优先级重排；
   - 这一步会改变选项字母对应的动作（A/B/C…），从而影响 LLM 的选择空间。
4. **TaskManager 处理任务（process_task）**
   - 任务拆解：生成子任务链（food 通常 5 个子任务）。
   - 构建子任务图/AOE/语义拓扑：分析关键路径、目标区域等。
   - 执行子任务：调用 CloudExecutor 或 MergedCloudExecutor。
   - 结果聚合：从子任务结果中抽取“建议的下一步动作”。
5. **动作解析与执行**：PF agent 从聚合结果文本中解析出具体动作（如 `go to <Kitchen>` 或 `go grasp target object <apple> (...)`），提交给环境执行。
6. **反馈分析**
   - 更新进度（例如已完成/总目标）；
   - 若进度不增长：`progress_stall_counter += 1`，输出停滞反馈与调整建议；
   - 下一轮决策会基于反馈进行 PlanAdjuster/候选排序等调整。

### 3.3 episode 结束与指标导出

1. TDW challenge 结束后，`tdw_metrics_collector` 计算并打印：
   - **TR** 任务成功率（或完成率）
   - **MD** 移动距离/步数相关指标
   - **TC** 计算成本（token）
   - **IT** 推理时间
2. 导出 `metrics.json` 到 output 目录（见实验设置）。

---

## 4. QD 为什么“训练后再跑更好”（在本框架中的机制解释）

### 4.1 离线 QD 训练得到什么

- repertoire：一组覆盖不同“行为特征/策略风格”的方案集合，并对每个方案给出质量评估。
- 在 TDW 类任务中，这些方案常对应：
  - 偏探索/偏交互/偏搬运等不同动作类型分布
  - 不同房间访问模式、抓取顺序模板等

### 4.2 在线运行怎么用它

QD 在在线阶段提供的是“先验引导”：

- **将候选动作列表排序**，让 LLM 更容易在早期就选择到有效动作（减少随机探索与摇摆）。
- 在状态空间复杂、候选动作多的 TDW 环境中，这种先验能显著减少“无效 move 循环”。

> 若先验设计不当（例如长期将 navigate 排在 grasp 之前），可能造成空转；因此需要与反馈机制配合，在停滞时提升交互动作优先级。

---

## 5. 实验设置（当前 `run_pf.py` 配置）

本节直接来源于 `run_pf.py` 中 `metadata` 字典（可复现实验）。

### 5.1 基本设置

- **mode**: `pf`
- **lm_id**: `gpt-4`（同时写入环境变量 `OPENAI_MODEL`）
- **decomposer_mode**: `llm`
- **eval_episodes**: `[0]`
- **port**: `10011`
- **screen_size**: `768`
- **max_frames**: `2000`
- **data_path**: `test_env.json`

### 5.2 输出目录

- `output_dir`: `results_pf_merged_pf_round2`
  - ⚠️ TDW 侧会自动加后缀 `_pf`，实际目录类似：`tdw_mat/results_pf_merged_pf_round2_pf`

### 5.3 路径与可视化

- `path_candidates`: `1`（每个导航动作最多 1 条候选路径）
- `max_navigation_actions_for_paths`: `2`（仅对前 2 个导航动作生成路径信息）
- `enable_path_visualization`: `False`
- `disable_graph_visualization`: `False`（启用依赖图/AOE 图/语义拓扑图等 PNG 输出）

### 5.4 停滞反馈阈值

- `progress_stall_threshold`: `10`（放宽停滞阈值，减少频繁重规划）

### 5.5 Token/成本优化开关

- `enable_merged_execution`: `True`（合并执行：多个子任务合并为 1 次 LLM 调用）
- `compress_prompt`: `True`（压缩状态与历史，降低 prompt 长度）

### 5.6 高级功能

- `enable_state_cache`: `True`
- `cache_min_success_rate`: `0.6`
- `cache_max_avg_steps`: `None`
- `cache_max_avg_tokens`: `None`
- `enable_state_transition_graph`: `True`

### 5.7 QD 在线

- `enable_qd_online`: `True`
- `qd_repertoire_path`: `C:\cursor测试\privacy_framework_project\experiments\qd_results\qd_repertoire.json`

---

## 6. 运行产物与结果文件（建议关注）

一次实验通常会产生：

- **指标文件**：`<output_dir>/metrics.json`
- **调试子任务链**：`results_pf_debug_pf/subtask_chain_*.json`（每轮拆解结果）
- **依赖/拓扑可视化**：`dependency_graphs/semantic_topology_*.png` 等
- **动作日志**：TDW challenge 的 `action_log.log`（可用于复盘 move/grasp 比例、重复动作等）

---

## 7. 常见现象与诊断提示

- **长期成功率 0 / 完成率 0**：
  - 常见原因：候选动作排序偏差（例如长期 navigate 优先）、反馈纠偏未能改变动作类型分布、或 API 失败导致 mock 执行。
- **Token 异常升高**：
  - merged execution 与 prompt 压缩策略可能“降低请求次数但单次 prompt 更大”，需对比 `total_tokens` 与每次调用 token。
- **出现 429 / Connection error**：
  - LLM 调用不稳定会触发降级 mock，导致结果不可用于评估算法效果，应优先保证 API 稳定性再对比 QD/PF 增益。

---

## 8. 总结（一句话版本）

PF 框架通过 **“候选动作构造 → 任务拆解 → 图结构约束 → LLM 子任务执行（可合并/压缩）→ 聚合动作 → 反馈纠偏”** 的闭环，在 TDW 中实现结构化任务规划；QD 训练数据以 **“在线先验排序”** 的方式注入决策入口，帮助在线运行更快进入有效动作子空间，从而在训练覆盖充分时带来更好的完成率与成本表现。

