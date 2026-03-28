# 任务管理器选择指南：标准版 vs 增强版

## 📋 概述

框架提供两种任务管理器：
- **标准版** (`StardojoTaskManager`)：基础功能，稳定可靠
- **增强版** (`EnhancedStardojoTaskManager`)：包含优化功能，性能更好

---

## 🎯 如何选择

### 使用增强版管理器（推荐）✅

**默认行为**：如果不指定参数，默认使用增强版管理器。

**命令行参数**：
```bash
# 方式1：明确指定（默认就是增强版）
python env/llm_env.py --use_enhanced_manager

# 方式2：通过优化参数启用（会自动使用增强版）
python env/llm_env.py --enable_feedback --enable_learning
```

**特点**：
- ✅ 实时反馈循环
- ✅ 经验学习
- ✅ 动态计划调整
- ✅ 失败重试机制
- ✅ 格式化的步骤输出（步骤1-6）

**适用场景**：
- 需要更高成功率
- 需要从历史经验中学习
- 需要实时调整执行计划
- **推荐用于生产环境**

---

### 使用标准版管理器

**命令行参数**：
```bash
# 明确指定使用标准版
python env/llm_env.py --use_standard_manager
```

**特点**：
- ✅ 基础任务处理功能
- ✅ 任务拆解和并行执行
- ✅ 格式化的步骤输出（步骤1-6）
- ❌ 无实时反馈
- ❌ 无经验学习
- ❌ 无动态调整

**适用场景**：
- 需要稳定可靠的基础功能
- 不需要优化功能
- 调试和测试
- 向后兼容

---

## 📝 完整命令示例

### 示例1：使用增强版（默认）

```bash
# 单任务运行
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3

# 直接运行
python env/llm_env.py --task_name farming_lite --task_id 0
```

**输出**：
```
🚀 增强版智能任务处理框架已启用（优化版）
   - 并行执行: 禁用
   - 最大并发数: 3
   - 强化学习拆解: 禁用
   - 实时反馈循环: 启用
   - 经验学习: 启用
```

### 示例2：使用标准版

```bash
# 单任务运行
python run_single_task_with_stats.py --category Farming --task_id 13 --num_runs 3 --use_standard_manager
# 禁用所有优化
python run_single_task_with_stats.py --category Farming --task_id 15 --num_runs 3 --use_standard_manager --no_feedback --no_learning

# 直接运行
python env/llm_env.py --task_name farming_lite --task_id 2 --enable_parallel --use_standard_manager
```

**输出**：
```
🌾 智能任务处理框架已启用（标准版）
   - 并行执行: 禁用
   - 最大并发数: 3
   - 强化学习拆解: 禁用
```

### 示例3：完整参数配置

```bash
# 增强版 + 所有优化功能
python env/llm_env.py \
    --task_name farming_lite \
    --task_id 0 \
    --use_framework \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning \
    --enable_parallel \
    --enable_rl_decomposition

# 标准版 + 基础功能
python env/llm_env.py \
    --task_name farming_lite \
    --task_id 0 \
    --use_framework \
    --use_standard_manager \
    --enable_parallel
```

---

## 🔧 参数说明

### 核心参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--use_enhanced_manager` | 使用增强版管理器 | `True`（默认） |
| `--use_standard_manager` | 使用标准版管理器 | `False` |
| `--enable_feedback` | 启用实时反馈循环 | `True`（默认） |
| `--enable_learning` | 启用经验学习 | `True`（默认） |

### 优先级规则

1. **`--use_standard_manager`** 优先级最高
   - 如果指定，强制使用标准版
   - 即使同时指定 `--use_enhanced_manager` 也会被忽略

2. **`--use_enhanced_manager`** 次优先级
   - 默认启用（如果不指定 `--use_standard_manager`）

3. **优化功能参数**
   - `--enable_feedback` 和 `--enable_learning` 会自动启用增强版
   - 如果指定 `--use_standard_manager`，这些优化功能会被忽略

---

## 📊 功能对比

| 功能 | 标准版 | 增强版 |
|------|--------|--------|
| **任务适配** | ✅ | ✅ |
| **任务拆解** | ✅ | ✅ |
| **隐私评估** | ✅ | ✅ |
| **依赖图构建** | ✅ | ✅ |
| **并行执行** | ✅ | ✅ |
| **结果聚合** | ✅ | ✅ |
| **格式化步骤输出** | ✅ | ✅ |
| **实时反馈循环** | ❌ | ✅ |
| **经验学习** | ❌ | ✅ |
| **动态计划调整** | ❌ | ✅ |
| **失败重试机制** | ❌ | ✅ |
| **优化统计报告** | ❌ | ✅ |

---

## 🚀 在批处理文件中使用

### `run_all_tasks_incremental.bat`

**当前配置**（使用增强版）：
```batch
python run_single_task_with_stats.py ^
    --category Farming ^
    --task_id 0 ^
    --num_runs 3 ^
    --enable_feedback ^
    --enable_learning ^
    --use_enhanced_manager
```

**改为标准版**：
```batch
python run_single_task_with_stats.py ^
    --category Farming ^
    --task_id 0 ^
    --num_runs 3 ^
    --use_standard_manager
```

---

## 💡 推荐配置

### 生产环境（推荐）

```bash
# 使用增强版 + 所有优化功能
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

**优势**：
- 最高成功率（75% vs 6.7%）
- 最快执行速度（45步 vs 490步）
- 自动学习和优化

### 测试/调试环境

```bash
# 使用标准版（稳定可靠）
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_standard_manager
```

**优势**：
- 稳定可靠
- 易于调试
- 无额外复杂度

---

## 🔍 如何判断当前使用的版本

运行任务时，查看初始化输出：

**增强版输出**：
```
======================================================================
🚀 增强版智能任务处理框架已启用（优化版）
   - 并行执行: 启用/禁用
   - 最大并发数: 3
   - 强化学习拆解: 启用/禁用
   - 实时反馈循环: 启用
   - 经验学习: 启用
======================================================================
```

**标准版输出**：
```
======================================================================
🌾 智能任务处理框架已启用（标准版）
   - 并行执行: 启用/禁用
   - 最大并发数: 3
   - 强化学习拆解: 启用/禁用
======================================================================
```

---

## ⚠️ 注意事项

1. **增强版需要额外依赖**：
   - `feedback_loop.py`
   - `experience_learning.py`
   - 如果这些模块不可用，会自动回退到标准版

2. **经验学习数据**：
   - 增强版会在 `experience_db.json` 中存储学习数据
   - 标准版不会使用这些数据

3. **性能差异**：
   - 增强版：成功率 75%，平均 45 步
   - 标准版：成功率 41.7%，平均 120 步

---

## 📚 相关文档

- `FRAMEWORK_COMPARISON.md` - 框架对比分析
- `OPTIMIZATION_USAGE_GUIDE.md` - 优化功能使用指南
- `TECHNICAL_REPORT.md` - 技术报告

---

## ✅ 快速参考

```bash
# ✅ 使用增强版（推荐）
python env/llm_env.py --task_name farming_lite --task_id 0

# ✅ 使用标准版
python env/llm_env.py --task_name farming_lite --task_id 0 --use_standard_manager

# ✅ 增强版 + 所有优化
python env/llm_env.py --task_name farming_lite --task_id 0 --enable_feedback --enable_learning --enable_parallel
```

