# PF 框架实现方案（面向 ACM MM 投稿的工程-方法对齐稿）

## 1. 研究问题与背景（Problem Setting）

本文关注的核心问题是：在具身/开放世界环境中，如何使基于大语言模型（LLM）的智能体在长时序、多步骤任务中保持稳定的规划与执行能力，并在有限步数与计算预算（Token/延迟/成本）约束下实现更高成功率与更优效率。

具身任务规划通常同时具备：

- **部分可观测与环境扰动**：目标物体可见性变化、交互失败、路径受阻等使开环计划易失效。
- **动作分支巨大**：每步候选动作随状态变化，LLM 容易出现“语义漂移”“反复导航/探索”“局部最优空转”。
- **缺乏结构约束与经验复用**：纯文本式逐步推理难以显式表达依赖关系与中间状态，导致复盘困难且跨 episode 重复犯错。

相关路线主要包括：

- **推理-行动闭环**（如 ReAct / Reflexion）：通过反馈纠错提升鲁棒性，但大多停留在动作级修正，缺乏任务级结构化调度。
- **模块化认知架构**（如 CoELA）：将规划与执行解耦，提升可落地性，但多依赖串行推理，长时序效率受限。
- **搜索增强规划**（如 ToT/MCTS 系列）：通过搜索提升质量，但 token/计算开销显著，难以在具身实时性约束下稳定部署。

本文提出的 PF 框架将规划建模为“结构化任务图上的闭环调度与执行”问题，强调可解释结构、跨 episode 复用以及在成本约束下的可控优化。

## 2. 提出的方法：PF（Decompose–Schedule–Execute–Feedback）

PF 框架核心是一个统一流水线：

1. **Decompose（任务拆解）**：将自然语言目标分解为类型化子任务（状态分析/目标识别/策略规划/动作生成等），并显式标注中间状态与约束。
2. **Schedule（图结构调度）**：构建子任务依赖图（DAG）并执行拓扑分层调度；可选引入 AOE/关键路径分析以指导优先级与并行机会。
3. **Execute（子任务执行）**：通过统一 LLM 执行接口完成子任务推理（支持合并调用、prompt 压缩、缓存复用等系统优化）。
4. **Feedback（反馈纠偏）**：基于进度信号检测停滞/卡住等异常，触发计划级调整（PlanAdjuster）或局部重规划，形成闭环控制。

该设计目标是：以确定性的结构约束与调度先验，约束并利用 LLM 的概率推理能力，使长链任务更稳定、可分析且可复用。

## 3. 端到端执行链路（从 run_pf.py 到动作输出）

以 TDW（CoELA/TDW-MAT）为例，一次 step 级决策回合可概括为：

- **执行器驱动**：`privacy_framework.executors.tdw_executor.TDWExecutor` 启动环境并在 step 循环中请求智能体决策。
- **决策入口**：`privacy_framework.integration.tdw_pf_agent.PFDecisionMaker.run` 收集观测（房间、探索状态、手持物体、目标满足、动作历史等），构造任务描述与候选动作集合。
- **候选增强**：对导航类动作补充路径候选（可选可视化），并生成可供 LLM 选择的选项列表。
- **规划管线编排**：`privacy_framework.integration.tdw_task_manager.TdwTaskManager.process_task` 负责：
  - 任务拆解（`tdw_task_decomposer`）
  - 依赖图/语义拓扑等结构构建
  - 调用执行器（Cloud / MergedCloud）完成子任务推理
  - 聚合子任务结果形成本轮建议
- **反馈与调整**：`privacy_framework.core.feedback_loop.FeedbackLoop` 比较进度并生成反馈；`PlanAdjuster` 对候选动作顺序/策略做计划级调整。
- **QD 在线注入**：`PFDecisionMaker._apply_qd_action_priority` 在候选动作列表构建完成后、送入 LLM 之前进行重排，使 LLM 更倾向选择 QD 推荐的动作类型。
- **动作解析与执行**：从聚合结果解析最终动作字符串（如 `go grasp ...` / `put ...` / `go to ...`），交由环境执行并进入下一步。

## 4. QD 在框架中“怎么发挥作用”（离线 repertoire → 在线先验）

### 4.1 定位

QD（Quality–Diversity）在 PF 中被设计为：**离线学习的策略库 + 在线先验注入机制**。

- QD 不直接替代 LLM 生成动作。
- QD 提供“在类似任务/预算约束下更可能有效”的**行为先验**，通过候选重排/选择偏置降低在线搜索难度。

### 4.2 离线阶段：MAP-Elites 精英库（repertoire）

QD 采用 MAP-Elites：将计划视为个体 `x`，在行为空间上进行“覆盖式优化”。每个个体包含：

- **plan**：子任务 ID 序列（例如 TDW food：`f1..f5`）。
- **quality**：综合质量分数（成功/完成率与效率项的组合）。
- **behavior**：行为特征向量（连续），用于映射到行为网格。
- **bin**：离散网格索引，标识该计划所在行为区域。
- **info**：评估统计（steps/tokens/time/success/efficiency 等），用于可解释复盘。

该设计的关键价值是：不仅保留“最优解”，还保留**不同行为风格**下的高质量解，便于在线阶段在扰动/失败时切换 Plan-B 风格策略。

### 4.3 在线阶段：先验注入与反馈耦合

在线运行时，框架读取 `qd_repertoire.json`（或 `best_qd_plan.json`），选取 best 条目，并将其映射为“动作类型优先级”（例如 `navigate → grasp → navigate → put`）。

随后在每个 step：

- 对候选动作列表按动作类型优先级进行稳定重排。
- 该重排会改变 LLM 看到的选项顺序与字母编号，从而影响其选择分布。
- 与反馈闭环耦合：当检测到进度停滞时，可临时提升交互类动作（grasp/put/transport）优先级，避免长期导航空转。

## 5. 各模块对性能的贡献（Why it works）

- **结构化拆解**：把高熵的长序列生成问题拆为低熵子问题，降低语义漂移概率。
- **依赖图/拓扑调度**：显式保证先后约束，可并行的地方并行，减少无效等待。
- **语义拓扑**：将空间推理从像素/坐标中解耦到语义节点，提高跨布局泛化与可解释性。
- **反馈闭环**：以进度为信号进行计划级纠偏，跳出局部循环。
- **QD 先验**：用离线策略库减少在线试错，提升对扰动与失败模式的鲁棒性。
- **系统优化（合并执行/压缩/缓存）**：在保证成功率的同时控制 token 与延迟。

## 6. 理论支撑（可用于论文叙事）

- **信息论视角：结构化熵减**
  - 依赖图与类型化子任务将搜索空间从长链 $O(|A|^N)$ 压缩为受约束的组合，降低推理漂移。
- **控制论视角：闭环纠偏**
  - FeedbackLoop + PlanAdjuster 将开环执行改为闭环控制，停滞触发切换/调整，相当于事件触发控制。
- **进化计算视角：QD 的覆盖式优化**
  - MAP-Elites 在行为空间维持多样性精英库，提高对环境扰动、感知误差与失败模式的鲁棒性。
- **系统优化视角：多目标权衡**
  - 合并执行/压缩/缓存可视为在成本-延迟-质量之间的工程化 Pareto 权衡。

## 7. 为什么“用完框架后结果可能比别人更好”（可用于实验解读）

- 相较纯 LLM 或串行模块化系统，PF 在结构约束、闭环纠偏、经验复用与先验引导方面提供了系统级增益。
- 在具身任务中，失败往往源于“反复导航/无效探索/停滞空转”，PF 通过反馈纠偏与 QD 先验显式压制此类模式。
- 当环境扰动导致单一路径失效时，QD repertoire 提供行为风格不同的 Plan-B，提高成功率稳定性。

## 8. 写作与投稿建议（面向 ACM MM）

- **定位**：不要写成“更好的 prompt 工程”，而是“面向多模态具身环境的过程化规划与持续学习执行引擎”。
- **强调多模态落地**：语义拓扑与里程碑状态抽象可以被解释为对多模态观测的结构化压缩与对齐。
- **建议的消融**：
  - w/o QD
  - w/o feedback
  - w/o semantic topology
  - w/o merged execution
  - w/o state cache

## 9. 代码与文档对照（便于复现）

- **执行器**：`privacy_framework.executors.tdw_executor.TDWExecutor`
- **决策入口**：`privacy_framework.integration.tdw_pf_agent.PFDecisionMaker.run`
- **任务编排**：`privacy_framework.integration.tdw_task_manager.TdwTaskManager.process_task`
- **反馈与调整**：`privacy_framework.core.feedback_loop.FeedbackLoop` / `PlanAdjuster`
- **QD 在线注入**：`privacy_framework.integration.tdw_pf_agent.PFDecisionMaker._load_qd_best_plan` / `_apply_qd_action_priority`

