# TaskBench ALFRED 警告信息修复说明

## 🔴 问题描述

运行 TaskBench 适配器时，会出现以下警告信息：
```
WARNING | ALFRED graph模块未导入，导航图路径规划功能将不可用
WARNING | ThorEnv 未导入，ALFRED环境不可用: No module named 'env'
INFO | 提示：这不会影响任务规划功能，但无法实际执行动作
WARNING | ALFRED环境模块未导入，执行器功能受限
```

## 🔍 问题原因

1. **自动导入问题**：`privacy_framework/__init__.py` 中自动导入了 `integration` 模块
2. **模块级警告**：`integration/__init__.py` 在导入时尝试加载 ALFRED 模块
3. **导入即警告**：ALFRED 相关模块在导入时就输出警告，即使不使用也会显示

## ✅ 修复方案

### 修复1：静默 ALFRED 模块导入失败

修改了以下文件，让导入失败时静默处理，不输出警告：

1. **`privacy_framework/integration/alfred_agent.py`**：
   - 移除了模块级的警告信息
   - 只在真正使用 ALFRED 功能时才输出警告

2. **`privacy_framework/integration/alfred_executor.py`**：
   - 移除了模块级的警告信息
   - 静默处理导入失败

3. **`privacy_framework/integration/__init__.py`**：
   - 移除了 ALFRED 模块的自动导入
   - 改为延迟导入（只在真正需要时才导入）

### 修复2：降低日志级别

将一些信息性日志从 `INFO` 改为 `DEBUG`，避免在正常使用时输出。

## 📝 修复后的行为

### 之前（有警告）：
```python
# 导入 privacy_framework 时
from privacy_framework.core.task_manager import TaskManager
# 输出：
# WARNING | ALFRED graph模块未导入...
# WARNING | ThorEnv 未导入...
```

### 之后（无警告）：
```python
# 导入 privacy_framework 时
from privacy_framework.core.task_manager import TaskManager
# 无输出（静默）
```

### 真正使用 ALFRED 时：
```python
# 只有在真正使用 ALFRED 功能时才会输出相关信息
from privacy_framework.integration.alfred_agent import ALFREDAgent
agent = ALFREDAgent()  # 这时才会输出相关信息
```

## 🎯 影响范围

### 不受影响的功能：
- ✅ TaskBench 适配器正常运行
- ✅ 框架核心功能正常
- ✅ 其他集成模块（如 StarDojo）正常

### 需要 ALFRED 功能时：
如果需要使用 ALFRED 功能，需要显式导入：
```python
from privacy_framework.integration.alfred_agent import ALFREDAgent
from privacy_framework.integration.alfred_executor import ALFREDExecutor
```

## ✅ 验证修复

运行 TaskBench 适配器，应该不再看到 ALFRED 相关的警告：

```cmd
python taskbench_adapter.py --data_dir ..\JARVIS\taskbench\data_multimedia --llm privacy_framework --decomposer_mode llm --max_samples 1
```

应该只看到 TaskBench 相关的日志，没有 ALFRED 警告。

## 🔄 如果需要恢复警告

如果需要在开发时看到这些警告（用于调试），可以：

1. **设置环境变量**：
   ```cmd
   set PRIVACY_FRAMEWORK_DEBUG=1
   ```

2. **或者在代码中启用**：
   ```python
   import logging
   logging.getLogger('privacy_framework.integration').setLevel(logging.WARNING)
   ```

## 📚 相关文件

- `privacy_framework/integration/alfred_agent.py` - ALFRED Agent 模块
- `privacy_framework/integration/alfred_executor.py` - ALFRED Executor 模块
- `privacy_framework/integration/__init__.py` - Integration 模块初始化
- `privacy_framework/__init__.py` - 框架主初始化文件

