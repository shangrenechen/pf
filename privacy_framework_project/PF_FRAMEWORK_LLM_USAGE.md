# PF 框架 LLM 使用说明

## 📋 概述

PF 框架**需要调用 LLM**，但调用与否取决于 `ModelSelector` 选择的执行模式。

---

## 🔄 LLM 调用流程

### 执行模式选择

```
TaskManager.process_task()
  ↓
ModelSelector.select_execution_mode()
  ↓
选择执行模式：
  - LOCAL: 不使用 LLM（本地执行）
  - CLOUD: 使用 LLM（调用 OpenAI API）✅
  - SANITIZED_CLOUD: 使用 LLM（脱敏后调用）
  - SECURE_CONTAINER: 使用 LLM（安全容器）
```

### 调用条件

**会调用 LLM 的情况**：
- ✅ 选择了 `CLOUD` 模式（最常见）
- ✅ 选择了 `SANITIZED_CLOUD` 模式
- ✅ 选择了 `SECURE_CONTAINER` 模式

**不会调用 LLM 的情况**：
- ❌ 选择了 `LOCAL` 模式（使用本地模型，如 spaCy）
- ❌ 未配置 `OPENAI_API_KEY`（降级到模拟模式）
- ❌ API 调用失败（降级到模拟模式）

---

## 🤖 使用的模型

### 默认模型

**CloudExecutor 模型优先级（已实现）**：

```python
# privacy_framework/executors/cloud_executor.py
self.model = model or config.get("lm_id") if isinstance(config, dict) else None
if not self.model:
    self.model = getattr(self.config, 'openai_model', 'gpt-3.5-turbo')
```

优先顺序：

1. 调用方显式传入的 `model`（例如 TDW 场景的 `lm_id`）
2. `config["lm_id"]`（当 config 是 dict 时）
3. `default_config.openai_model`
4. 默认 `gpt-3.5-turbo`

### 模型配置方式

#### 方式 1: 环境变量（推荐）

```bash
# Windows PowerShell
$env:OPENAI_MODEL="gpt-4"

# Linux/Mac
export OPENAI_MODEL="gpt-4"
```

#### 方式 2: 配置文件

编辑 `config/default_config.yaml`：

```yaml
cloud_models:
  default: "gpt-4"  # 修改这里
```

#### 方式 3: 代码中配置（当前未实现）

**问题**：`run_pf.py` 中配置的 `lm_id: "gpt-4"` **没有传递到 CloudExecutor**！

**当前状态**：
- `run_pf.py` 中配置了 `lm_id: "gpt-4"`
- 但 `TaskManager` 创建 `CloudExecutor` 时只传了 `config`，没有传 `model` 参数
- `CloudExecutor` 使用默认的 `gpt-3.5-turbo`

---

## 🔧 修复建议

### 方案 1: 通过环境变量配置（最简单）

在运行前设置环境变量：

```python
# 在 run_pf.py 开头添加
import os
os.environ["OPENAI_MODEL"] = "gpt-4"  # 或从 metadata 中读取
```

### 方案 2: 通过 TaskManager / config 传递模型（已实现，推荐）

当前代码已经按推荐方式实现模型传递：

```python
# TaskManager.__init__
self.decomposer = TaskDecomposer(
    mode=decomposer_mode,
    config=self.config,
    model=model,
)
self.cloud_executor = CloudExecutor(self.config, model=model)

# TDW 专用管理器
class TdwTaskManager(TaskManager):
    def __init__(..., model: str = None):
        super().__init__(..., model=model, decomposer_mode="llm")

# PFDecisionMaker 中，从 config 拿 lm_id 并向下传递
model = config.get("lm_id") if config else None
self.task_manager = TdwTaskManager(config=config, model=model, ...)
```

---

## 📊 当前配置状态

### run_pf.py 中的配置

```python
metadata = {
    "mode": "pf",
    "lm_id": "gpt-4",  # ✅ 现在会被 PF 决策链完整使用
    ...
}
```

### 实际使用的模型（2025-12 后）

- **优先**：`metadata["lm_id"]` / config 中的 `lm_id`
- 其次：`default_config.openai_model`
- 最后：`gpt-3.5-turbo`

### TDW 场景的特殊处理

- ✅ 强制所有子任务使用 `CLOUD` 模式（保证 LLM 参与）
- ✅ `TdwTaskManager` / `TaskDecomposer(mode="llm")` 会在 **任务拆解 + 决策子任务** 中统一使用同一个模型

---

## ✅ 验证方法

### 1. 检查日志

运行任务后，查看日志中是否有：

```
调用 OpenAI API: ...
OpenAI API 调用成功，使用 X tokens (prompt: Y, completion: Z)
```

### 2. 检查模型

在日志中查找：

```
OpenAI 客户端初始化成功 (base_url: ...)
```

但**不会显示使用的模型**，需要查看 API 调用日志。

### 3. 检查 token 统计

如果 `tokens > 0`，说明调用了 LLM（但不确定是哪个模型）。

---

## 🎯 总结

### 回答你的问题

1. **是否需要调用 LLM？**
   - ✅ **需要**，PF 框架的核心功能就是通过 LLM 进行决策
   - 但 `ModelSelector` 可能选择 `LOCAL` 模式（不使用 LLM）
   - **修复后**：TDW 场景强制使用 `CLOUD` 模式，确保调用 LLM

2. **使用什么模型？**
   - **默认**：`gpt-3.5-turbo`
   - **配置方式**：通过 `OPENAI_MODEL` 环境变量
   - **问题**：`run_pf.py` 中的 `lm_id: "gpt-4"` **目前没有被使用**
   - **建议**：设置环境变量 `OPENAI_MODEL=gpt-4`，或修改代码传递模型参数

### 下一步

1. **立即修复**：在 `run_pf.py` 开头添加 `os.environ["OPENAI_MODEL"] = "gpt-4"`
2. **长期优化**：修改代码，让 `lm_id` 配置能够传递到 `CloudExecutor`

