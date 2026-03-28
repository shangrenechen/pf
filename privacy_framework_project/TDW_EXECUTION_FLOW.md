# TDW 环境任务执行流程分析

## 📋 概述

本文档详细分析任务混合拆解反馈框架如何执行 TDW（ThreeDWorld）环境任务的完整流程。

---

## 🔄 完整执行链路

```
┌─────────────────────────────────────────────────────────────────┐
│ 1. 入口：run_pf.py                                              │
│    - 创建 TdwExecutor                                           │
│    - 创建 Subtask（包含任务配置）                                │
│    - 调用 executor.execute(subtask)                            │
└─────────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ 2. TdwExecutor.execute()                                       │
│    - 解析配置（mode, lm_id, episodes, port等）                  │
│    - 根据 mode 选择执行路径：                                    │
│      • baseline: 使用原始 lm_agent                              │
│      • pf: 使用任务混合拆解反馈框架的 TdwPFAgent                            │
└─────────────────────────────────────────────────────────────────┘
                            ↓ (mode == "pf")
┌─────────────────────────────────────────────────────────────────┐
│ 3. TdwExecutor._run_pf_mode()                                  │
│    - 切换到 tdw_mat 工作目录                                    │
│    - 导入 Challenge 和 TdwPFAgent                               │
│    - 创建 TdwPFAgent 实例                                       │
│    - 创建 Challenge 实例（TDW 环境管理器）                      │
│    - 调用 challenge.submit(agents, logger, eval_episodes)       │
└─────────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ 4. Challenge.submit() - Episode 循环                            │
│    for episode in eval_episodes:                                │
│      a. 环境重置：env.reset()                                    │
│      b. Agent 重置：agent.reset()                                │
│      c. 执行循环：                                               │
│         while not done:                                         │
│           - agent.act(obs) → 获取动作                            │
│           - env.step(actions) → 执行动作                        │
│           - 检查完成状态                                         │
│      d. 保存结果到 result_episode.json                          │
└─────────────────────────────────────────────────────────────────┘
                            ↓ (每次 agent.act() 调用)
┌─────────────────────────────────────────────────────────────────┐
│ 5. TdwPFAgent.act() - 动作生成                                  │
│    - 更新观察状态（obs, position, room等）                       │
│    - 检测可见物体（detect()）                                    │
│    - 更新对象列表（get_new_object_list()）                      │
│    - 如果 plan 为 None，调用 LLM_plan() 生成新计划              │
│    - 根据 plan 类型执行对应动作：                                │
│      • "go to <room>" → gotoroom()                              │
│      • "go grasp <object>" → gograsp()                          │
│      • "put <obj> into <container>" → putin()                   │
│      • "transport to bed" → goput()                            │
│      • "explore current room" → goexplore()                     │
│    - 返回动作字典                                                │
└─────────────────────────────────────────────────────────────────┘
                            ↓ (当 plan 为 None 时)
┌─────────────────────────────────────────────────────────────────┐
│ 6. TdwPFAgent.LLM_plan()                                       │
│    - 调用 self.LLM.run(...)                                     │
│    - self.LLM 是 PFDecisionMaker 实例                           │
│    - 返回 (plan, info) 元组                                     │
└─────────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ 7. PFDecisionMaker.run() - 任务混合拆解反馈框架决策                         │
│    a. 构建可用动作列表：                                         │
│       - 根据当前状态（holding_objects, object_list等）          │
│       - 生成动作选项（A, B, C...）                               │
│    b. 构建任务描述：                                             │
│       - 目标描述（goal_desc）                                    │
│       - 当前状态描述                                             │
│       - 动作历史                                                 │
│       - 可用动作列表                                             │
│    c. 调用 TaskManager.process_task()                           │
│    d. 从结果中提取动作：_extract_action_from_result()           │
│    e. 验证 plan 格式并返回                                       │
└─────────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ 8. TaskManager.process_task() - 框架核心                        │
│    a. 任务拆解（TaskDecomposer）：                               │
│       - 将决策任务拆分为子任务                                   │
│    b. 隐私评估（PrivacyEvaluator）：                             │
│       - 评估每个子任务的隐私风险                                 │
│    c. 模型选择（ModelSelector）：                                │
│       - 根据隐私风险和复杂度选择执行模式                          │
│       - 模式：LOCAL / CLOUD / SANITIZED_CLOUD                   │
│    d. 执行子任务（并行或顺序）：                                 │
│       - LocalExecutor：本地执行                                  │
│       - CloudExecutor：调用 LLM API                              │
│    e. 结果聚合（ResultAggregator）：                             │
│       - 收集所有子任务结果                                       │
│       - 生成最终决策                                             │
└─────────────────────────────────────────────────────────────────┘
                            ↓ (如果选择 CLOUD 模式)
┌─────────────────────────────────────────────────────────────────┐
│ 9. CloudExecutor.execute() - LLM API 调用                       │
│    - 构建提示词（包含任务描述、状态、动作选项）                   │
│    - 调用 OpenAI API（gpt-4）                                   │
│    - 解析响应，提取决策结果                                      │
│    - 返回结果和 token 消耗                                       │
└─────────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────────┐
│ 10. 动作执行 - TDW 环境                                          │
│     - env.step(actions) 执行动作                                 │
│     - 更新环境状态                                               │
│     - 检查任务完成状态                                            │
│     - 返回新的观察和奖励                                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔍 关键组件详解

### 1. TdwExecutor（执行器）

**职责**：
- 封装 TDW 环境的执行逻辑
- 支持 baseline 和 pf 两种模式
- 管理实验配置和结果解析

**关键方法**：
- `execute(subtask)`: 主入口
- `_run_pf_mode()`: PF 模式执行
- `_parse_results()`: 结果解析

### 2. TdwPFAgent（PF 智能体）

**职责**：
- 继承自 `BaseLMAgent`（原始 lm_agent）
- 复用原始的动作执行逻辑（导航、抓取、放置等）
- 替换 LLM 决策部分为 `PFDecisionMaker`

**关键方法**：
- `act(obs)`: 生成动作（复用原始逻辑）
- `LLM_plan()`: 调用 PFDecisionMaker 生成计划
- `reset()`: 重置智能体状态

### 3. PFDecisionMaker（决策器）

**职责**：
- 替代原始 `LLM` 类
- 使用 `TaskManager` 进行决策
- 将 TDW 状态转换为框架任务描述

**关键方法**：
- `run(...)`: 主决策方法
- `_get_available_actions()`: 生成可用动作列表
- `_extract_action_from_result()`: 从框架结果中提取动作

### 4. TaskManager（任务管理器 + LLM 任务拆解）

**职责**：
- 任务拆解（支持 **规则模式 / LLM 模式 / 混合模式**）
- 隐私评估、模型选择
- 管理子任务执行（并行/顺序）
- 结果聚合

**关键流程**：
```
process_task()
  → TaskDecomposer.decompose()          # 拆解任务
      - mode="rule": 规则 / RL 拆解
      - mode="llm": 调用 LLM 返回 JSON 子任务链
  → PrivacyEvaluator.evaluate()         # 隐私评估
  → ModelSelector.select_execution_mode()  # 模型选择
  → Executor.execute()                  # 执行子任务
  → ResultAggregator.aggregate()        # 结果聚合
```

在 TDW 场景下：

- `TdwTaskManager` / `TdwTaskDecomposer` 默认使用 `mode="llm"`
- LLM 会根据 PFDecisionMaker 构造的 TDW 状态描述与可选动作，返回一条结构化子任务链
- 框架负责调度这些子任务（包括：状态分析 → 动作选择），并将最终动作解析回 TDW 的 `go to / go grasp / put` 等指令

### 5. Challenge（TDW 环境管理器）

**职责**：
- 管理 TDW Unity 环境
- 执行 Episode 循环
- 收集实验结果

**关键流程**：
```
submit()
  → for episode in episodes:
      → env.reset()           # 重置环境
      → agent.reset()         # 重置智能体
      → while not done:
          → agent.act()       # 获取动作
          → env.step()        # 执行动作
      → 保存结果
```

---

## 📊 数据流

### 状态传递

```
TDW 环境
  → obs (观察)
    → TdwPFAgent.act()
      → 更新内部状态
        → LLM_plan()
          → PFDecisionMaker.run()
            → 构建任务描述
              → TaskManager.process_task()
                → CloudExecutor.execute()
                  → OpenAI API
                    → 返回决策
                      → _extract_action_from_result()
                        → 返回 plan
                          → 执行动作（gotoroom/gograsp等）
                            → 返回 action 字典
                              → env.step(action)
                                → 更新环境状态
```

### Token 消耗追踪

```
CloudExecutor.execute()
  → OpenAI API 调用
    → 记录 usage.total_tokens
      → 返回给 TaskManager
        → ResultAggregator 聚合
          → PFDecisionMaker 累计
            → TdwPFAgent.total_tokens
              → Challenge 收集
                → 写入 result_episode.json
```

---

## ⚙️ 执行模式对比

### Baseline 模式

```
lm_agent
  → LLM.run() (直接调用 OpenAI)
    → 返回 plan
      → 执行动作
```

**特点**：
- 直接调用 OpenAI API
- 无任务混合拆解反馈框架介入
- 简单直接

### PF 模式

```
TdwPFAgent
  → PFDecisionMaker.run()
    → TaskManager.process_task()
      → TaskDecomposer（任务拆解）
      → PrivacyEvaluator（隐私评估）
      → ModelSelector（模型选择）
      → CloudExecutor（LLM 调用）
        → 返回决策
      → ResultAggregator（结果聚合）
    → 提取动作
      → 执行动作
```

**特点**：
- 通过任务混合拆解反馈框架决策
- 支持任务拆解和并行执行
- 支持隐私评估和模型选择
- 可扩展性强

---

## 🐛 常见问题分析

### 1. 终端卡住，一直输出 `{0: [], 1: [], 2: []}`

**原因**：
- `while action is None:` 循环无法生成有效动作
- `LLM_plan()` 返回的 plan 无法被解析
- `TaskManager.process_task()` 卡住或返回格式不正确

**解决**：
- 检查日志中的 `🔄 LLM_plan() 调用` 和 `✅ LLM_plan() 返回`
- 检查 `PFDecisionMaker.run()` 的日志
- 检查 `TaskManager.process_task()` 是否完成

### 2. Token 消耗为 0

**原因**：
- `CloudExecutor` 未被调用（选择了 LOCAL 模式）
- API 调用失败但未抛出异常
- Token 统计未正确传递

**解决**：
- 检查 `ModelSelector` 的选择结果
- 检查 `CloudExecutor.execute()` 是否被调用
- 检查 API 密钥配置

### 3. 动作无法执行

**原因**：
- Plan 格式不正确（不匹配任何动作类型）
- `_extract_action_from_result()` 无法解析结果
- 动作执行方法返回 None

**解决**：
- 检查 plan 格式验证日志
- 检查动作匹配日志（`✅ 匹配到选项`）
- 检查动作执行方法的返回值

---

## 📝 调试建议

### 1. 启用详细日志

在关键位置添加日志：
- `PFDecisionMaker.run()` 的输入输出
- `TaskManager.process_task()` 的各个阶段
- `_extract_action_from_result()` 的匹配过程

### 2. 检查中间结果

- 查看 `TaskManager` 返回的完整结果
- 检查 `action_list` 和 `selected_action`
- 验证 plan 格式是否符合要求

### 3. 验证 API 调用

- 检查 OpenAI API 是否正常响应
- 验证 API 密钥和 base_url 配置
- 检查网络连接

---

## 🎯 优化建议

### 1. 减少 LLM 调用频率

- 缓存决策结果
- 复用已有的 plan（如果状态未变化）
- 批量处理多个决策

### 2. 改进动作解析

- 使用更智能的匹配算法
- 支持模糊匹配
- 提供降级策略

### 3. 增强错误处理

- 添加超时机制
- 提供更详细的错误信息
- 实现自动重试

---

## 📚 相关文件

- `run_pf.py`: 入口脚本
- `tdw_executor.py`: TDW 执行器
- `tdw_pf_agent.py`: PF 智能体
- `task_manager.py`: 任务管理器
- `challenge.py`: TDW 环境管理器

---

## 🔗 执行流程图（简化版）

```
run_pf.py
  ↓
TdwExecutor.execute()
  ↓
TdwExecutor._run_pf_mode()
  ↓
Challenge.submit()
  ↓ (循环)
  agent.act(obs)
    ↓
  TdwPFAgent.LLM_plan()
    ↓
  PFDecisionMaker.run()
    ↓
  TaskManager.process_task()
    ↓
  CloudExecutor.execute()
    ↓
  OpenAI API
    ↓
  返回决策
    ↓
  提取动作
    ↓
  执行动作
    ↓
  env.step()
```

---

**最后更新**: 2025-11-28
