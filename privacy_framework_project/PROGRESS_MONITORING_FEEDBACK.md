# 进度监控反馈功能实现

## 📋 功能概述

在反馈循环中添加了**进度监控反馈**功能，能够实时检测任务进度是否停滞，并在检测到停滞时提供针对性的调整建议。

---

## ✅ 已实施的改进

### 1. 新增反馈类型：`PROGRESS_STALLED`

**修改文件**：`privacy_framework/core/feedback_loop.py`

**新增内容**：
```python
class FeedbackType(Enum):
    # ... 其他类型 ...
    PROGRESS_STALLED = "progress_stalled"  # 🆕 进度停滞
```

### 2. 进度监控数据结构

**新增属性**：
```python
class FeedbackLoop:
    def __init__(self, ...):
        # ... 现有属性 ...
        
        # 🆕 进度监控相关
        self.task_progress_history = deque(maxlen=10)  # 任务进度历史（如 3/5）
        self.progress_stall_counter = 0  # 进度停滞计数器
        self.last_task_progress = None  # 上次的任务进度
        self.last_evaluation_result = None  # 上次的评估结果
```

### 3. 进度停滞检测方法

**新增方法**：`_detect_progress_stall()`

```python
def _detect_progress_stall(self, evaluation_result: Optional[Dict[str, Any]] = None) -> bool:
    """
    🆕 检测进度是否停滞
    
    通过比较当前进度和上次进度，判断是否停滞
    """
    if not evaluation_result:
        return False
    
    current_qty = evaluation_result.get('current_quantity', 0)
    target_qty = evaluation_result.get('target_quantity', 0)
    
    if target_qty <= 0:
        return False
    
    # 检查进度是否与上次相同
    if self.last_task_progress:
        last_qty, last_target = self.last_task_progress
        
        # 如果数量没有增加，说明进度停滞
        if current_qty == last_qty and target_qty == last_target:
            self.progress_stall_counter += 1
            logger.warning(
                f"⚠️  进度停滞检测: 当前进度 {current_qty}/{target_qty} "
                f"与上次相同（停滞次数: {self.progress_stall_counter}）"
            )
            return True
    
    # 进度有增加，重置计数器
    if current_qty > (self.last_task_progress[0] if self.last_task_progress else 0):
        self.progress_stall_counter = 0
    
    return False
```

### 4. 增强的反馈分析

**修改方法**：`analyze()`

**改进点**：
- ✅ 接收 `evaluation_result` 参数（包含任务进度信息）
- ✅ 优先检测进度停滞
- ✅ 根据任务类型提供针对性建议

**针对性建议示例**（浇水任务）：
```python
if task_type == 'water' or 'water' in subtask_name.lower():
    recommendation = (
        "进度没有增加，可能重复浇水了已浇过的作物。\n"
        "建议：\n"
        "1. 重新识别未浇水的作物（检查state=0或unwatered=true）\n"
        "2. 避免重复浇水已浇过的作物\n"
        "3. 寻找其他未浇水的作物位置"
    )
```

### 5. 计划调整器增强

**新增方法**：`_handle_progress_stall()`

```python
def _handle_progress_stall(self, plan: List[Any], feedback: Feedback,
                           obs: Dict[str, Any]) -> List[Any]:
    """
    🆕 处理进度停滞情况
    
    当检测到进度停滞时，调整计划以避免重复执行已完成的动作
    """
    # 策略1: 跳过可能导致重复的动作
    # 策略2: 添加重新识别的步骤
    # 策略3: 记录调整建议
```

### 6. 集成到执行环境

**修改文件**：`env/llm_env.py`

**改进点**：
- ✅ 在评估后调用反馈循环
- ✅ 传入评估结果到反馈循环
- ✅ 检测到进度停滞时记录警告

**代码示例**：
```python
# 在 step() 方法中，评估后
if (self.use_enhanced_manager and 
    hasattr(self, 'framework_manager') and 
    self.framework_manager is not None and
    hasattr(self.framework_manager, 'feedback_loop')):
    
    # 构建子任务结果
    subtask_result = {
        'status': 'success' if evaluation.get('completed', False) else 'partial_success',
        'subtask_name': f"Step {self.step_num}",
        'task_type': getattr(self.task, 'evaluator', 'unknown'),
        'progress': evaluation.get('completion_rate', 0) / 100.0
    }
    
    # 调用反馈循环分析（传入评估结果）
    feedback = self.framework_manager.feedback_loop.analyze(
        subtask_result, obs, getattr(self, '_last_obs', {}), evaluation
    )
    
    # 如果检测到进度停滞，记录警告
    if feedback.type.value == 'progress_stalled':
        logging.warning(f"⚠️  {feedback.message}")
        if feedback.recommendation:
            logging.warning(f"   💡 建议: {feedback.recommendation}")
```

---

## 🔍 工作原理

### 1. 进度跟踪流程

```
执行动作 → 评估任务 → 获取进度 (current_qty/target_qty)
    ↓
比较当前进度和上次进度
    ↓
如果相同 → 检测到停滞 → 生成反馈 → 提供建议
如果增加 → 重置计数器 → 继续执行
```

### 2. 停滞检测逻辑

**检测条件**：
- 当前 `current_quantity` == 上次 `current_quantity`
- 当前 `target_quantity` == 上次 `target_quantity`
- 评估结果有效

**检测结果**：
- `True`：进度停滞，生成 `PROGRESS_STALLED` 反馈
- `False`：进度正常，继续执行

### 3. 针对性建议生成

**根据任务类型提供不同建议**：

| 任务类型 | 建议内容 |
|---------|---------|
| **浇水任务** | 重新识别未浇水的作物，避免重复浇水 |
| **收获任务** | 重新识别成熟的、未收获的作物 |
| **其他任务** | 检查目标状态，寻找其他未完成的目标 |

---

## 📊 使用示例

### 终端输出示例

**正常情况**：
```
执行: use(direction="up")
评估: 进度 3/5 (60.0%)
反馈: ✅ 子任务执行成功
```

**进度停滞情况**：
```
执行: use(direction="right")
评估: 进度 3/5 (60.0%)  # 与上次相同
⚠️  进度停滞检测: 当前进度 3/5 与上次相同（停滞次数: 1）
📊 反馈分析: ⚠️  进度停滞：Step 45 执行后进度未增加
   💡 建议: 进度没有增加，可能重复浇水了已浇过的作物。
           建议：
           1. 重新识别未浇水的作物（检查state=0或unwatered=true）
           2. 避免重复浇水已浇过的作物
           3. 寻找其他未浇水的作物位置
```

---

## 🎯 预期效果

### 1. 实时检测进度停滞

- ✅ 每次评估后自动检测
- ✅ 记录停滞次数
- ✅ 提供清晰的警告信息

### 2. 针对性建议

- ✅ 根据任务类型提供不同建议
- ✅ 明确说明问题原因
- ✅ 提供具体的解决步骤

### 3. 计划调整

- ✅ 检测到停滞时自动调整计划
- ✅ 跳过可能导致重复的动作
- ✅ 记录调整历史

---

## 🔧 配置选项

### 调整停滞检测阈值

**当前实现**：
- 检测到一次停滞即触发反馈
- 停滞计数器用于统计连续停滞次数

**未来可扩展**：
```python
def __init__(self, ..., progress_stall_threshold: int = 2):
    """
    progress_stall_threshold: 连续停滞多少次才触发调整（默认2次）
    """
    self.progress_stall_threshold = progress_stall_threshold
```

---

## 📝 代码修改位置总结

### 已修改的文件

1. ✅ `privacy_framework/core/feedback_loop.py`
   - 添加 `PROGRESS_STALLED` 反馈类型
   - 添加进度监控数据结构
   - 实现 `_detect_progress_stall()` 方法
   - 增强 `analyze()` 方法
   - 添加 `_handle_progress_stall()` 方法

2. ✅ `env/llm_env.py`
   - 在评估后调用反馈循环
   - 传入评估结果
   - 记录进度停滞警告

---

## 🔍 诊断方法

### 1. 查看反馈日志

**检查是否检测到停滞**：
```
⚠️  进度停滞检测: 当前进度 3/5 与上次相同（停滞次数: 1）
📊 反馈分析: ⚠️  进度停滞：Step 45 执行后进度未增加
```

### 2. 检查评估结果

**验证评估结果是否正确传递**：
```python
# 在 llm_env.py 中
evaluation = self.eval_bridge.evaluate_with_stardojo(...)
print(f"评估结果: {evaluation}")  # 应该包含 current_quantity 和 target_quantity
```

### 3. 监控进度变化

**检查进度历史**：
```python
# 在反馈循环中
print(f"进度历史: {self.task_progress_history}")
print(f"上次进度: {self.last_task_progress}")
```

---

## ⚠️ 注意事项

1. **评估结果必须包含进度信息**：
   - `current_quantity`：当前完成数量
   - `target_quantity`：目标数量

2. **反馈循环需要评估结果**：
   - 如果没有评估结果，无法检测进度停滞
   - 确保 `evaluation_result` 参数正确传递

3. **计划调整的限制**：
   - 当前实现主要是跳过可能导致重复的动作
   - 更复杂的调整需要根据实际情况扩展

---

## 📚 相关文档

- `WATER_TASK_IDENTIFICATION_SOLUTION.md` - 浇水任务识别问题解决方案
- `EVALUATION_TIMEOUT_SOLUTION.md` - 评估超时解决方案
- `NAVIGATION_ISSUE_ANALYSIS.md` - 导航问题分析

---

## ✅ 总结

**已实现的功能**：
- ✅ 进度停滞检测
- ✅ 针对性建议生成
- ✅ 计划自动调整
- ✅ 集成到执行环境

**预期效果**：
- 实时检测进度停滞
- 提供清晰的警告和建议
- 自动调整执行计划
- 提高任务成功率

**下一步优化**：
- 🔧 根据建议自动调整Agent的prompt
- 🔧 记录已完成的动作，避免重复
- 🔧 更智能的计划调整策略

