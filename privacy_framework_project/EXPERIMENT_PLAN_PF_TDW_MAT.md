# PF × TDW-MAT 实验方案（框架模块作用、环境配置、复现实验与最新结果）

> 面向目录：`c:\cursor测试\privacy_framework_project` 与 `c:\COELA\CoELA-master\CoELA-master\tdw_mat`
>
> 目标：把 **PF（任务混合拆解反馈框架）** 接入 **TDW-MAT（CoELA/TDW Multi-Agent Transport）**，验证“状态缓存 / QD 规划 / 状态转移图 / 合并执行”等机制对 **Transport Rate (TR)**、步数、Token 与耗时的影响，并给出可复现的实验设置与最新结果。

---

## 1. 要解决的问题 & 提出的新东西

### 1.1 主要问题（Why）

- **规划不稳定**：纯 LLM 规划容易在相似状态下反复试错、陷入局部最优或对环境扰动不鲁棒。
- **跨 Episode 经验无法复用**：同一类任务多次运行时，重复规划导致额外 token/延迟消耗。
- **规划与执行缺乏系统化评测闭环**：缺少统一的模块化管线去做消融、统计与回归对比。

### 1.2 核心贡献（What’s new）

PF 在 TDW-MAT 上引入了一个“可插拔的决策中间层”，在不破坏原 CoELA/`lm_agent` 动作执行逻辑的前提下，新增/系统化了：

- **状态缓存（State Cache）**：命中相似状态时直接复用成功经验，减少重复规划与重试。
- **QD（Quality-Diversity / MAP-Elites）规划库**：维护“高质量且多样化”的计划集合，用多候选替代单一路径，提升鲁棒性与成功率上限。
- **状态转移图（State Transition Graph）**：把“固定 DAG 执行序列”扩展为“可跳转的状态网络”，允许动态回退/切换路线。
- **反馈闭环（Feedback Loop）**：持续记录、统计、更新策略（含 QD 库与缓存），形成可回放、可对比的实验体系。
- **合并执行与提示压缩（Merged Execution / Prompt Compression）**：减少多轮 LLM 调用开销，面向高频决策环境降低成本与时延。

---

## 2. 框架模块总览：在实验中各自做什么

本节按“PF 框架侧模块”和“TDW-MAT/CoELA 侧模块”分别说明其在实验中发挥的作用，并给出关键落点文件（便于读代码或复现实验）。

### 2.1 PF 框架侧（`privacy_framework_project/privacy_framework/`）

- **`TaskManager`（任务总控）**
  - **作用**：统一编排“拆解 → 选择策略/模式 → 执行 → 聚合 → 反馈记录”。
  - **实验价值**：让不同实验开关（baseline/state_cache/qd_* / full_integration）以配置方式组合，支持消融与对比统计。

- **`TaskDecomposer`（任务拆解器）**
  - **作用**：把一次决策/规划请求拆成结构化子任务链；可使用规则/启发式/（可选）RL 策略。
  - **实验价值**：把 LLM 输出约束为可验证的结构（子任务 + 依赖），并为并行/聚合提供基础。

- **`SubtaskGraph`（依赖图 / DAG 管理）**
  - **作用**：将子任务组织成 DAG，做拓扑排序与分层调度。
  - **实验价值**：让“可并行部分”并发执行（或在逻辑上并发），并提供可解释的依赖结构用于诊断。

- **`ModelSelector`（多目标选择器）**
  - **作用**：基于复杂度/成本/延迟（以及隐私维度）做模式选择（LOCAL/CLOUD/…）。
  - **实验价值**：把资源与性能约束显式化，便于后续扩展到多模型、多预算设置。
  - **TDW 特别说明**：在 TDW 场景中 **隐私评估通常被禁用**（`disable_privacy_evaluation=True`），重点是效率与稳定性。

- **Executors（执行器族：`LocalExecutor`/`CloudExecutor`/`MergedCloudExecutor` 等）**
  - **作用**：实际执行子任务（包含调用云端 LLM）。
  - **实验价值**：把“LLM 调用开销”与“策略逻辑”解耦，支持合并调用（减少 token/延迟）与不同执行模式对比。

- **`StateCache`（状态缓存）**
  - **作用**：缓存成功轨迹/计划片段，给相似状态提供快速决策路径。
  - **实验价值**：验证“跨 episode 复用”是否能显著降低重复规划、提升稳定性。

- **`QDPlanner` / QD 结果（`experiments/qd_results/*`）**
  - **作用**：离线训练 MAP-Elites，维护 `qd_repertoire.json`（精英计划库）；在线从候选中选取最合适计划。
  - **实验价值**：验证“多样性计划库”能否提升 TR、减少失败重试并提高收敛稳定性。

- **`StateTransitionGraph`（状态转移图）**
  - **作用**：以“语义状态”为节点，以“子任务算子序列”为边，支持动态跳转与回退。
  - **实验价值**：当环境扰动/执行失败时，不必从零规划，允许在状态图上快速切换策略。

- **`FeedbackLoop`（反馈/监测闭环）**
  - **作用**：记录性能指标（TR、steps、tokens、time 等），并驱动缓存/QD/权重调整。
  - **实验价值**：将实验产物标准化，便于批量统计、回归与对比报告生成。

### 2.2 TDW-MAT / CoELA 侧（`tdw_mat`）

- **`Challenge`（评测与环境循环）**
  - **作用**：负责 episode 循环、`reset/step`、终止条件与结果落盘。
  - **指标**：Transport Rate (TR) 是核心指标之一（目标物体成功运输比例）。

- **`lm_agent`（CoELA 原始 LLM 智能体）**
  - **作用**：感知/记忆/规划/执行在实现中多融合于 `act()`；当 `plan is None` 时调用 `LLM.run()` 获取计划。
  - **在本实验中的位置**：作为 **baseline** 或作为 PF 接入时的动作执行底座（尽量复用原动作与解析链路）。

- **PF 接入点（PF 对 CoELA 的“替换/增强”）**
  - **方式**：用 `TdwPFAgent` 继承/包装 `lm_agent`，将“原始 `LLM.run()`”替换为“PF 决策中间层（`PFDecisionMaker` → `TaskManager`）”。
  - **收益**：保持动作接口不变，但让规划从“单次黑盒 LLM”升级为“可配置可消融的模块化管线”。

---

## 3. 实验环境介绍

### 3.1 软件与运行环境

- **Windows**：本机 Windows 10（你当前环境）
- **Python / Conda**
  - TDW-MAT 官方建议：`conda create -n tdw_mat python=3.9`
  - PF 项目自身 README 标注：Python 3.11+（但 TDW-MAT 工程以 3.9 为主；实验以 `tdw_mat` 环境为准）
- **LLM API**
  - 需要可用的 OpenAI 兼容 API key（PF 的云端执行会用到）
- **磁盘空间**
  - 至少 2GB（日志、结果、QD 训练产物与缓存）

### 3.2 TDW-MAT 任务与数据集（来自 `tdw_mat/README.md`）

- **任务**：Multi-Agent Transport（运送目标物体到目标位置，容器可提升搬运效率）
- **评测指标**
  - **TR (Transport Rate)**：目标物体成功运输比例
- **官方测试集规模**：由 6 个场景采样构成，合计约 24 episodes（README 描述）

> 备注：你当前最新一次 PF 运行记录显示 `episodes_count = 1`，因此“最新结果”是一次单 episode 评测的产物，后续建议扩展到多 episode 做均值与方差统计。

---

## 4. 如何设置与运行实验（可复现步骤）

### 4.1 代码与目录

- PF 工程根目录：`c:\cursor测试\privacy_framework_project`
- TDW-MAT 工程根目录：`c:\COELA\CoELA-master\CoELA-master\tdw_mat`

### 4.2 环境安装（TDW-MAT）

在 Anaconda Prompt / PowerShell 中执行（以 TDW-MAT README 为准）：

```bash
conda create -n tdw_mat python=3.9
conda activate tdw_mat
cd c:\COELA\CoELA-master\CoELA-master\tdw_mat
pip install -e .
```

验证 TDW-MAT 环境可运行（可选）：

```bash
python demo/demo_scene.py
```

### 4.3 配置 LLM API（PF 侧）

在系统环境变量或 `.env` 中配置（示例字段名以 PF README 为准）：

```bash
OPENAI_API_KEY=...
```

### 4.4 运行 PF × TDW 对比实验

在 `c:\cursor测试\privacy_framework_project` 下：

```bash
# 运行 PF（带框架决策中间层）
python run_pf.py

# 对比分析（若项目中已有对比脚本）
python compare_qd_effect.py
```

> 如果你使用项目提供的一键脚本（README 中提到），可以直接运行 `run_tdw_comparison.bat`（若该脚本存在于当前目录）。

### 4.5 运行“高级功能实验套件”（消融/分组）

PF 工程内的实验入口文档建议：

```bash
# baseline
python experiments/run_experiments.py --experiments baseline

# 状态缓存
python experiments/run_experiments.py --experiments state_cache

# QD 离线训练（生成 repertoire）
python experiments/run_experiments.py --experiments qd_offline

# QD 在线使用（需要先有 repertoire）
python experiments/run_experiments.py --experiments qd_online

# 全量集成（state_cache + qd + state_transition_graph + merged execution）
python experiments/run_experiments.py --experiments full_integration
```

---

## 5. 实验最新结果（以目录中的产物为准）

### 5.1 TDW-MAT：PF（无 QD）结果

来源：`c:\cursor测试\privacy_framework_project\results_pf_merged_pf\metrics.json`

- **TR**：30.0
- **Steps（MD/total_steps）**：409
- **Tokens（TC_K/total_tokens）**：53.166K / 53,166
- **IT_s**：478.666 s
- **episodes_count**：1（episode=8，finish=3/10）

### 5.2 TDW-MAT：PF + QD（合并执行配置）结果

来源：`c:\cursor测试\privacy_framework_project\results_pf_merged_qd_pf\metrics.json`
（并与 `tdw_mat/results_pf_merged_qd_pf/eval_result.json` 对齐）

- **TR**：50.0
- **Steps（MD/total_steps）**：411
- **Tokens（TC_K/total_tokens）**：83.887K / 83,887
- **IT_s**：462.553 s
- **episodes_count**：1（episode=2，finish=5/10）

### 5.3 QD 训练产物概况（离线）

来源：`c:\cursor测试\privacy_framework_project\experiments\qd_results\qd_stats.json`

- **iterations**：500
- **seed_plans_count**：8
- **total_repertoire_size**：7
- **行为空间分箱**：`[5,5,5,3]`

补充说明（避免口径混淆）：

- `experiments/qd_results/qd_repertoire.json` 中的 `info.simulated_*` 字段是 **离线评估/模拟打分** 用来做 MAP-Elites 的“质量”与“行为特征”归档，**不等同于** TDW-MAT 真机跑出的 `metrics.json`（真实 steps/tokens/time）。

### 5.4 结果解读（当前“最新一次”口径）

- **TR 提升**：从 30% → 50%（+20 个百分点），说明 QD 计划库在该次 episode 上带来更高完成率。
- **Steps 基本持平**：409 vs 411（差异很小）。
- **Token 上升**：53K → 84K（在该次对比中成本变高），提示当前配置可能存在：
  - QD 在线选择/验证阶段额外 LLM 调用；
  - 或“合并执行”与提示压缩未对齐/未完全启用；
  - 或不同 episode 难度差异导致调用次数上升。

因此，后续建议把 **同一组 episode 列表**（例如固定 10/24 episodes）上跑 3 次取均值与方差，避免“单 episode 差异”误导结论。

时间字段口径提示：

- `metrics.json` 同时包含 `IT_s` 与 `episode_time/total_time`。其中 `IT_s` 是更接近“决策/推理侧”的统计（单位为秒），而 `episode_time/total_time` 在你当前结果里数值非常大，可能包含了环境运行等待、日志统计口径差异或单位换算差异。写论文/报告时建议优先以 **TR/steps/tokens** 为主，并在需要展示时延时明确说明采用哪个字段及其单位定义。

---

## 6. 与 CoELA 基线的对齐点（实验中如何保证公平）

为保证 PF 与 CoELA baseline 可比，实验设计应尽量做到：

- **相同的 TDW-MAT 版本与数据集/episode 列表**
- **相同的 LLM（模型名/温度/最大 token/重试策略）**
- **相同的状态描述函数**：PF 侧尽量复用 `LLM.progress2text()` 生成状态文本（项目已有对齐策略说明）
- **相同的动作空间与动作解析策略**：PF 只替换“决策生成层”，不改动动作执行器的语义

---

## 7. 实验输出物与检查清单

### 7.1 关键产物位置

- **TDW 评测结果（PF）**
  - `privacy_framework_project/results_pf_merged_pf/metrics.json`
  - `privacy_framework_project/results_pf_merged_qd_pf/metrics.json`
  - `tdw_mat/results_pf_merged_qd_pf/eval_result.json`
- **QD 训练产物**
  - `privacy_framework_project/experiments/qd_results/qd_repertoire.json`
  - `privacy_framework_project/experiments/qd_results/best_qd_plan.json`
  - `privacy_framework_project/experiments/qd_results/qd_stats.json`

### 7.2 复现实验前的快速自检

- **环境**
  - `conda activate tdw_mat` 能成功
  - `pip install -e .` 已在 `tdw_mat` 安装
- **LLM**
  - `OPENAI_API_KEY` 可用
- **路径**
  - PF 能找到 `tdw_mat`（PF 集成通常会在运行时切换工作目录/导入 TDW-MAT）
- **QD**
  - 运行 `qd_online` 前确认 `qd_repertoire.json` 存在（先跑 `qd_offline`）

---

## 8. 推荐的下一步实验（用于形成“可写进论文”的结果）

- **固定 episodes 列表**：例如选定 10 个 episode（或全 24）作为 test set。
- **重复运行**：每个配置跑 3 次（不同随机种子），报告均值±方差。
- **消融表**：baseline / +state_cache / +qd_online / +state_transition_graph / full_integration。
- **成本-效果曲线**：TR vs tokens、TR vs time（展示 trade-off，而不只给单点提升）。

---

## 参考（来自工程内文档）

- PF 框架总体与模块说明：`privacy_framework_project/README.md`
- TDW 高级功能实验指南：`privacy_framework_project/EXPERIMENT_GUIDE.md`
- QD 作用分析：`privacy_framework_project/QD_OPTIMIZATION_ANALYSIS.md`
- 执行流程与算法：`privacy_framework_project/FRAMEWORK_EXECUTION_FLOW_AND_ALGORITHMS.md`
- CoELA vs PF 对齐对比：`privacy_framework_project/COELA_VS_PF_COMPARISON.md`
- TDW-MAT 环境定义：`tdw_mat/README.md`

