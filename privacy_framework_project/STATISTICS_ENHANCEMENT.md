# 任务统计增强功能

## 概述

本次更新为智能任务处理框架添加了全面的任务执行统计功能，包括步数追踪和基于难度的分类统计。

## 新增功能

### 1. 步数统计

追踪每个任务的执行步数，包括：
- **总执行步数**: 所有任务的步数总和
- **平均步数/任务**: 每个任务平均使用的步数
- **最大步数**: 单个任务使用的最多步数
- **最小步数**: 单个任务使用的最少步数

### 2. 任务难度分类

自动将任务分类为三个难度级别：
- **简单 (Easy)**: 子任务数 ≤ 3
- **中等 (Medium)**: 子任务数 4-6
- **困难 (Hard)**: 子任务数 > 6

如果任务对象自带难度标记，则优先使用任务的难度设置。

### 3. 按难度统计

为每个难度级别分别统计：
- **任务数**: 该难度的任务总数
- **完成数**: 该难度完成的任务数
- **成功率**: 该难度任务的完成率
- **平均步数**: 该难度任务的平均执行步数
- **总步数**: 该难度任务的步数总和
- **平均子任务数**: 该难度任务的平均子任务数

## 使用方法

### 基本使用

```python
from privacy_framework.integration import StardojoTaskManager

# 创建任务管理器
manager = StardojoTaskManager(
    enable_parallel=True,
    max_workers=4
)

# 处理任务（初始步数为0）
result = manager.process_stardojo_task(
    stardojo_task=task,
    use_custom_decomposition=True,
    step_count=0  # 初始步数
)

# 任务完成后，更新实际步数
manager.update_task_steps(actual_step_count)

# 打印统计信息
manager.print_statistics()
```

### 在StarDojo环境中使用

在 `llm_env.py` 中自动集成：

```python
# 运行任务
while not terminated:
    obs, reward, terminated, truncated, info = stardojo_env.step()
    step += 1
    
    if terminated:
        # 任务完成时自动更新步数
        if use_framework and stardojo_env.framework_manager:
            stardojo_env.framework_manager.update_task_steps(step)
        break

# 打印统计
if use_framework:
    stardojo_env.print_framework_statistics()
```

## 输出示例

```
======================================================================
📊 任务执行统计
======================================================================
总任务数: 6
完成任务数: 6
失败任务数: 0
成功率: 100.0%
总子任务数: 24
平均子任务数/任务: 4.0
平均执行时间: 0.01秒
总执行时间: 0.06秒
----------------------------------------------------------------------
总执行步数: 312
平均步数/任务: 52.0
最大步数: 120
最小步数: 15
----------------------------------------------------------------------
📈 按难度分类统计:

  简单任务 (EASY):
    任务数: 2
    完成数: 2
    成功率: 100.0%
    平均步数: 17.5
    总步数: 35
    平均子任务数: 3.0

  中等任务 (MEDIUM):
    任务数: 2
    完成数: 2
    成功率: 100.0%
    平均步数: 38.5
    总步数: 77
    平均子任务数: 4.5

  困难任务 (HARD):
    任务数: 2
    完成数: 2
    成功率: 100.0%
    平均步数: 100.0
    总步数: 200
    平均子任务数: 6.0

======================================================================
```

## 核心API

### StardojoTaskManager

#### `process_stardojo_task(stardojo_task, use_custom_decomposition=True, step_count=0)`
处理StarDojo任务并记录初始统计信息。

**参数:**
- `stardojo_task`: StarDojo任务对象
- `use_custom_decomposition`: 是否使用自定义拆解
- `step_count`: 初始步数（默认为0）

**返回:** Dict - 任务执行结果

#### `update_task_steps(step_count)`
更新最后一个任务的实际执行步数。

**参数:**
- `step_count`: int - 任务实际执行的步数

**说明:** 此方法应在任务完成后调用。

#### `get_statistics()`
获取完整的统计数据。

**返回:** Dict - 包含所有统计信息的字典

#### `print_statistics()`
打印格式化的统计报告。

#### `reset_statistics()`
重置所有统计信息。

## 实现细节

### 难度分类逻辑

```python
def _classify_task_difficulty(self, stardojo_task, subtask_count):
    # 优先使用任务自带的难度标记
    if hasattr(stardojo_task, 'difficulty'):
        difficulty_str = str(stardojo_task.difficulty).lower()
        if 'easy' in difficulty_str:
            return 'easy'
        elif 'hard' in difficulty_str:
            return 'hard'
        elif 'medium' in difficulty_str:
            return 'medium'
    
    # 根据子任务数量推断
    if subtask_count <= 3:
        return 'easy'
    elif subtask_count <= 6:
        return 'medium'
    else:
        return 'hard'
```

### 统计数据结构

```python
task_statistics = {
    "total_tasks": 0,
    "completed_tasks": 0,
    "failed_tasks": 0,
    "total_subtasks": 0,
    "average_subtasks_per_task": 0,
    "execution_times": [],
    
    # 步数统计
    "total_steps": 0,
    "task_steps": [],  # 每个任务的步数列表
    
    # 按难度分类
    "easy_tasks": {
        "count": 0,
        "completed": 0,
        "steps": [],
        "subtasks": []
    },
    "medium_tasks": {
        "count": 0,
        "completed": 0,
        "steps": [],
        "subtasks": []
    },
    "hard_tasks": {
        "count": 0,
        "completed": 0,
        "steps": [],
        "subtasks": []
    }
}
```

## 测试

运行测试脚本验证功能：

```bash
python examples/test_statistics_with_difficulty.py
```

测试涵盖：
- 不同难度任务的处理
- 步数记录和更新
- 统计数据的准确性
- 报告格式的正确性

## 与StarDojo集成

在 `llm_env.py` 中的集成点：

1. **任务完成时记录步数**（第542-548行）
```python
if terminated:
    stardojo_env.action_proxy.exit_to_title()
    print('Task completed, exiting.')
    # 更新框架步数统计
    if use_framework and stardojo_env.framework_manager:
        stardojo_env.framework_manager.update_task_steps(step)
    break
```

2. **达到最大步数时记录**（第556-558行）
```python
if step >= config.max_turn_count and use_framework and stardojo_env.framework_manager:
    stardojo_env.framework_manager.update_task_steps(step)
```

3. **打印统计报告**（第560-566行）
```python
if use_framework:
    print("\n" + "=" * 70)
    print("📊 智能任务处理框架统计")
    print("=" * 70)
    stardojo_env.print_framework_statistics()
    print("=" * 70 + "\n")
```

## 性能影响

统计功能的性能开销极小：
- 每个任务添加约 O(1) 的时间复杂度
- 内存使用仅增加少量列表存储
- 不影响任务执行的核心逻辑

## 未来改进

1. **更细粒度的难度级别**: 支持更多难度等级（如：非常简单、简单、中等偏简单等）
2. **实时统计更新**: 支持任务执行过程中的实时统计更新
3. **统计可视化**: 生成图表展示统计数据
4. **历史记录**: 持久化统计数据，支持跨会话分析
5. **性能分析**: 添加更详细的性能指标（CPU、内存使用等）

## 版本信息

- **版本**: 1.1.0
- **更新日期**: 2025-10-28
- **作者**: Privacy Framework Team
- **兼容性**: Python 3.8+

## 参考文档

- [STARDOJO_INTEGRATION_GUIDE.md](STARDOJO_INTEGRATION_GUIDE.md) - 完整集成指南
- [README.md](README.md) - 项目主文档
- [examples/test_statistics_with_difficulty.py](examples/test_statistics_with_difficulty.py) - 测试示例

