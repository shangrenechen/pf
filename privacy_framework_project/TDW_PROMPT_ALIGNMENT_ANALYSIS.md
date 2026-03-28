# TDW Prompt对齐分析与优化建议

## 📋 问题分析

### 现状

**Baseline模式**使用 `LLM.py` 中的方法：
- `LLM.progress2text()` - 构建详细的状态描述
- `LLM.get_available_plans()` - 生成可用动作列表
- `LLM.run()` - 使用prompt_template组装完整prompt

**PF模式**使用自定义方法：
- `PFDecisionMaker._build_state_description()` - 简化版状态描述
- `PFDecisionMaker._get_available_actions()` - 简化版动作列表
- `PFDecisionMaker.run()` - 自定义prompt构建

### 问题

1. **Prompt不一致**：同样的环境状态下，baseline和PF喂给LLM的文本不完全可比
2. **对比不公平**：对"谁更强"的对比会混入prompt设计差异的影响
3. **维护成本**：需要维护两套prompt构建逻辑

## 🔍 详细对比

### 1. 状态描述对比

#### Baseline (`LLM.progress2text()`)

```python
# 包含的信息：
- 步数信息："I've taken {current_step}/3000 steps."
- 已运输物体："We've already transported <obj> to the bed."
- 持有物体（详细）：
  * 目标物体："I'm holding a target object <name> (id)."
  * 容器："a container <name> (id) with target objects <names> in it."
- 当前房间信息：
  * "I'm in the {room}, where I've explored {status} of it and found {objects}."
- 对手信息（多智能体）：
  * "I also see {opponent} here, {pronoun} is holding {objects}"
  * "Last time I saw {opponent} was in the {room}, {pronoun} was holding {objects}"
- 其他房间探索情况：
  * "I've explored {status} of the {room}, and I found {objects} there."
```

**特点**：
- ✅ 信息完整、结构化
- ✅ 自然语言描述
- ✅ 包含对手建模信息
- ✅ 包含其他房间的探索情况

#### PF (`PFDecisionMaker._build_state_description()`)

```python
# 包含的信息：
- 当前步数："- 当前步数: {current_step}/3000"
- 当前房间："- 当前房间: {current_room}"
- 持有物体："- 持有物体: <name> (id), ..."
- 已运输："- 已运输: <name>, ..."
- 发现的目标物体："- 发现的目标物体: <name> 在 {room}, ..."
- 房间探索："- 房间探索: {room}({status}), ..."
```

**特点**：
- ❌ 信息简化（缺少对手信息、其他房间详情）
- ❌ 格式不同（列表格式 vs 自然语言）
- ❌ 缺少容器内物体的详细描述

### 2. 动作列表对比

#### Baseline (`LLM.get_available_plans()`)

```python
# 生成逻辑：
1. 通信动作（如果启用）
2. 抓取目标物体（如果手空）
3. 抓取容器（如果手空且没有容器）
4. 放入容器（如果持有容器和目标物体）
5. 运输到床（如果持有物体且有床）
6. 导航到房间（排除当前房间）
7. 探索当前房间（如果未完全探索）

# 格式：
"A. go grasp target object <name> (id)\n"
"B. go to {room}\n"
"C. explore current room {room}\n"
```

**特点**：
- ✅ 逻辑完整
- ✅ 条件判断准确
- ✅ 格式统一（选项字母 + 动作描述）

#### PF (`PFDecisionMaker._get_available_actions()`)

```python
# 生成逻辑：
1. 抓取目标物体（如果手空）
2. 抓取容器（如果手空且没有容器）
3. 放入容器（如果持有容器和目标物体）
4. 运输到床（如果持有物体且有床）
5. 导航到房间（排除当前房间）
6. 探索当前房间（如果未完全探索）

# 格式：
"A. go grasp target object <name> (id)\n"
"B. go to {room}\n"
"C. explore current room {room}\n"
```

**特点**：
- ✅ 逻辑基本一致
- ❌ 缺少通信动作支持
- ✅ 格式一致

## ✅ 优化建议分析

### 建议1：重用 `LLM.get_available_plans()`

**可行性**：✅ **高**

**优势**：
1. **一致性**：确保动作列表完全一致
2. **维护性**：只需维护一套逻辑
3. **正确性**：利用已经测试过的逻辑

**实现方式**：
```python
# 在PFDecisionMaker中
from LLM import LLM

class PFDecisionMaker:
    def __init__(self, ...):
        # 创建LLM实例（仅用于生成prompt，不用于推理）
        self.llm_helper = LLM(
            source=source,
            lm_id=lm_id,
            prompt_template_path=prompt_template_path,
            communication=communication,
            cot=cot,
            sampling_parameters=sampling_parameters,
            agent_id=agent_id
        )
    
    def _get_available_actions(self, ...):
        # 更新LLM实例的状态
        self.llm_helper.current_room = current_room
        self.llm_helper.rooms_explored = rooms_explored
        self.llm_helper.holding_objects = holding_objects
        self.llm_helper.object_list = object_list
        self.llm_helper.obj_per_room = obj_per_room
        
        # 直接调用LLM的方法
        plans_text, num_actions, action_list = self.llm_helper.get_available_plans(message)
        return plans_text, num_actions, action_list
```

**潜在问题**：
- 需要初始化LLM实例（可能增加开销）
- 需要同步状态（current_room, rooms_explored等）

### 建议2：重用 `LLM.progress2text()`

**可行性**：✅ **高**

**优势**：
1. **完整性**：包含所有状态信息（对手、其他房间等）
2. **一致性**：与baseline完全一致
3. **自然语言**：更好的LLM理解

**实现方式**：
```python
def _build_state_description(self, ...):
    # 更新LLM实例的状态
    self.llm_helper.current_step = current_step
    self.llm_helper.satisfied = satisfied
    self.llm_helper.opponent_grabbed_objects = opponent_grabbed_objects
    self.llm_helper.opponent_last_room = opponent_last_room
    
    # 直接调用LLM的方法
    progress_desc = self.llm_helper.progress2text(
        current_step, satisfied, 
        opponent_grabbed_objects, opponent_last_room
    )
    return progress_desc
```

**潜在问题**：
- 需要同步更多状态变量
- 可能需要适配PF框架的数据结构

### 建议3：使用原始prompt_template

**可行性**：✅ **中**

**优势**：
1. **完全一致**：prompt结构完全相同
2. **测试验证**：使用已经验证过的prompt

**实现方式**：
```python
def run(self, ...):
    # 使用LLM的方法生成状态和动作
    progress_desc = self.llm_helper.progress2text(...)
    plans_text, num_actions, action_list = self.llm_helper.get_available_plans(...)
    
    # 使用原始prompt_template
    prompt = self.llm_helper.prompt_template.replace('$GOAL$', self.goal_desc)
    prompt = prompt.replace('$PROGRESS$', progress_desc)
    prompt = prompt.replace('$AVAILABLE_ACTIONS$', plans_text)
    prompt = prompt.replace('$ACTION_HISTORY$', action_history_desc)
    
    # 然后交给TaskManager处理
    result = self.task_manager.process_task(prompt, ...)
```

**潜在问题**：
- 需要将prompt传递给TaskManager
- TaskManager需要理解TDW特定的prompt格式

## 📊 优化效果预测

### 1. 对比公平性

| 指标 | 当前 | 优化后 |
|------|------|--------|
| Prompt一致性 | ❌ 不一致 | ✅ 完全一致 |
| 对比公平性 | ❌ 混入prompt差异 | ✅ 纯框架差异 |
| 可复现性 | ⚠️ 中等 | ✅ 高 |

### 2. 任务执行效果

**预期提升**：
- ✅ **信息完整性**：包含对手信息、其他房间详情，LLM能做出更好的决策
- ✅ **理解准确性**：使用自然语言描述，LLM更容易理解状态
- ✅ **动作正确性**：使用已验证的动作生成逻辑，减少错误

**潜在风险**：
- ⚠️ **性能开销**：需要初始化LLM实例（但可以复用）
- ⚠️ **状态同步**：需要确保状态变量正确同步

### 3. 维护成本

| 方面 | 当前 | 优化后 |
|------|------|--------|
| 代码维护 | 2套逻辑 | 1套逻辑 |
| Bug修复 | 需要修复2处 | 只需修复1处 |
| 功能扩展 | 需要同步更新 | 只需更新1处 |

## 🎯 实施建议

### 阶段1：重用动作生成（优先级：高）

**原因**：
- 动作生成逻辑相对独立
- 影响较小，风险低
- 可以快速验证效果

**实施步骤**：
1. 在PFDecisionMaker中创建LLM辅助实例
2. 替换`_get_available_actions()`为调用`LLM.get_available_plans()`
3. 测试验证动作列表一致性

### 阶段2：重用状态描述（优先级：高）

**原因**：
- 状态描述对LLM决策影响大
- 包含更多信息，可能提升性能
- 确保对比公平性

**实施步骤**：
1. 替换`_build_state_description()`为调用`LLM.progress2text()`
2. 确保状态变量正确同步
3. 测试验证状态描述一致性

### 阶段3：使用原始prompt_template（优先级：中）

**原因**：
- 需要较大改动
- 可能影响TaskManager的设计
- 可以分阶段实施

**实施步骤**：
1. 分析prompt_template的结构
2. 设计TaskManager与prompt_template的集成方案
3. 逐步迁移

## 📈 预期收益

### 短期收益

1. **对比公平性**：✅ 消除prompt差异，确保baseline和PF的对比公平
2. **信息完整性**：✅ 包含对手信息、其他房间详情，提升决策质量
3. **维护成本**：✅ 减少代码维护负担

### 长期收益

1. **可扩展性**：✅ 如果LLM.py更新，PF自动受益
2. **可复现性**：✅ 使用相同的prompt，结果更可复现
3. **研究价值**：✅ 可以更准确地评估框架本身的效果

## 🔍 风险评估

### 低风险

- ✅ 重用`get_available_plans()`：逻辑独立，影响范围小
- ✅ 重用`progress2text()`：主要是信息展示，不影响核心逻辑

### 中风险

- ⚠️ 状态同步：需要确保所有状态变量正确同步
- ⚠️ 性能开销：初始化LLM实例可能增加内存开销

### 缓解措施

1. **状态同步**：创建状态同步方法，统一管理
2. **性能优化**：LLM实例可以复用，不需要每次都创建
3. **渐进式迁移**：先实施低风险的部分，逐步验证

## 📝 总结

**建议的优化是可行的，且能带来显著收益**：

1. ✅ **可行性高**：LLM.py的方法可以直接重用
2. ✅ **收益明显**：提升对比公平性、信息完整性、维护性
3. ✅ **风险可控**：可以分阶段实施，逐步验证

**推荐实施顺序**：
1. 先实施动作生成重用（快速验证）
2. 再实施状态描述重用（提升效果）
3. 最后考虑prompt_template重用（完整对齐）

这样可以**确保baseline和PF的对比公平性，同时提升任务执行效果**！

