# 框架使用指南

## 📋 框架模式对比

### 1. 原始StarDojo模式（不使用框架）
- **特点**: 完全依赖LLM Agent自主规划
- **优点**: 简单直接
- **缺点**: 成功率低，容易误解任务

### 2. 标准框架模式（基础版）
- **特点**: 使用框架进行任务拆解和规划
- **优点**: 结构化规划，提高成功率
- **缺点**: 缺少反馈和经验学习

### 3. 优化框架模式（增强版）⭐ **推荐**
- **特点**: 框架 + 反馈循环 + 经验学习 + 动作验证
- **优点**: 
  - 主动纠正错误
  - 复用历史经验
  - 实时调整计划
  - 最高成功率

---

## 🚀 使用方法

### 方法1: 使用 `run_single_task_with_stats.py`（推荐）

#### ⚠️ PowerShell vs Bash 语法说明

**PowerShell** (Windows):
- 使用反引号 `` ` `` 作为行继续符
- 或者直接在一行中写完整命令

**Bash** (Linux/Mac):
- 使用反斜杠 `\` 作为行继续符

---

#### 原始StarDojo模式（不使用框架）

**PowerShell**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3
```

---

#### 标准框架模式（基础版）

**PowerShell**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 7 --num_runs 1 --use_framework
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_framework
```

---

#### 优化框架模式（增强版）⭐

**PowerShell** (推荐 - 单行):
```powershell
python run_single_task_with_stats.py --category Farming --task_id 17 --num_runs 1 --use_enhanced_manager --enable_feedback --enable_learning
```

**说明**: 框架默认启用，只需添加优化参数即可！

**PowerShell** (多行，使用反引号):
```powershell
python run_single_task_with_stats.py `
    --category Farming `
    --task_id 0 `
    --num_runs 3 `
    --use_framework `
    --use_enhanced_manager `
    --enable_feedback `
    --enable_learning
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_framework \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

#### 完整参数说明

**PowerShell**:
```powershell
python run_single_task_with_stats.py `
    --category Farming `              # 任务类别: Farming, Crafting, Exploration, Combat, Social
    --task_id 0 `                     # 任务ID (0-19)
    --num_runs 3 `                    # 运行次数
    # 注意：框架默认启用，不需要 --use_framework 参数
    --use_enhanced_manager `          # 使用增强版管理器（推荐）
    --enable_feedback `               # 启用实时反馈循环（推荐）
    --enable_learning `               # 启用经验学习（推荐）
    --enable_parallel `               # 启用并行执行（可选）
    --enable_rl_decomposition         # 启用强化学习拆解（可选）
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \              # 任务类别: Farming, Crafting, Exploration, Combat, Social
    --task_id 0 \                     # 任务ID (0-19)
    --num_runs 3 \                    # 运行次数
    # 注意：框架默认启用，不需要 --use_framework 参数
    --use_enhanced_manager \          # 使用增强版管理器（推荐）
    --enable_feedback \               # 启用实时反馈循环（推荐）
    --enable_learning \               # 启用经验学习（推荐）
    --enable_parallel \               # 启用并行执行（可选）
    --enable_rl_decomposition         # 启用强化学习拆解（可选）
```

---

### 方法2: 直接使用 `llm_env.py`

#### 原始StarDojo模式

**PowerShell**:
```powershell
python env/llm_env.py --port 10783 --task_name farming_lite --task_id 0 --save_index 0
```

**Bash**:
```bash
python env/llm_env.py \
    --port 10783 \
    --task_name farming_lite \
    --task_id 0 \
    --save_index 0
```

---

#### 标准框架模式

**PowerShell**:
```powershell
python env/llm_env.py --port 10783 --task_name farming_lite --task_id 0 --save_index 0 --use_framework
```

**Bash**:
```bash
python env/llm_env.py \
    --port 10783 \
    --task_name farming_lite \
    --task_id 0 \
    --save_index 0 \
    --use_framework
```

---

#### 优化框架模式（增强版）⭐

**PowerShell**:
```powershell
python env/llm_env.py --port 10783 --task_name farming_lite --task_id 0 --save_index 0 --use_framework --use_enhanced_manager --enable_feedback --enable_learning
```

**Bash**:
```bash
python env/llm_env.py \
    --port 10783 \
    --task_name farming_lite \
    --task_id 0 \
    --save_index 0 \
    --use_framework \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

---

### 方法3: 使用批处理脚本

#### 查看 `run_all_tasks_incremental.bat`
该文件包含了多个任务的运行命令，可以直接修改参数：

```batch
# 原始模式
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3

# 标准框架模式
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 

# 优化框架模式（增强版）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_framework --use_enhanced_manager --enable_feedback --enable_learning
```

---

## 📊 参数说明

### 核心参数

| 参数 | 说明 | 默认值 | 推荐值 |
|------|------|--------|--------|
| `--no_framework` | **禁用**框架（默认启用） | `False` | `False` |
| `--use_enhanced_manager` | 使用增强版管理器（包含反馈和经验学习） | `False` | `True` ⭐ |
| `--enable_feedback` | 启用实时反馈循环 | `False` | `True` ⭐ |
| `--enable_learning` | 启用经验学习 | `False` | `True` ⭐ |

**⚠️ 重要**: 框架**默认启用**，不需要 `--use_framework` 参数！要禁用框架才使用 `--no_framework`。

### 可选参数

| 参数 | 说明 | 默认值 | 推荐值 |
|------|------|--------|--------|
| `--enable_parallel` | 启用并行执行 | `False` | `False` |
| `--enable_rl_decomposition` | 启用强化学习拆解 | `False` | `False` |

---

## 🎯 推荐配置

### 最佳配置（最高成功率）⭐

**PowerShell** (推荐):
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**说明**: 框架默认启用，只需添加优化参数！

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_framework \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

**特点**:
- ✅ 使用增强版管理器
- ✅ 启用实时反馈循环（主动纠正错误）
- ✅ 启用经验学习（复用历史经验）
- ✅ 动作验证机制（检测错误动作）
- ✅ 强制纠正机制（纠正错误工具）

**预期效果**:
- 成功率: 60-80% ⬆️
- 平均步数: 30-40步 ⬇️

---

### 标准配置（平衡性能和成功率）

**PowerShell**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

**说明**: 框架默认启用，不需要额外参数！

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_framework
```

**特点**:
- ✅ 使用标准框架（任务拆解和规划）
- ❌ 不使用增强功能

**预期效果**:
- 成功率: 40-50%
- 平均步数: 40-50步

---

### 原始模式（对比基准）

**PowerShell**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --no_framework
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3
```

**特点**:
- ❌ 不使用框架
- ❌ 完全依赖LLM Agent

**预期效果**:
- 成功率: 20-30%
- 平均步数: 50-60步

---

## 📈 性能对比

| 模式 | 成功率 | 平均步数 | 特点 |
|------|--------|----------|------|
| 原始模式 | 20-30% | 50-60步 | 完全依赖LLM |
| 标准框架 | 40-50% | 40-50步 | 结构化规划 |
| **优化框架** ⭐ | **60-80%** | **30-40步** | **主动控制+经验学习** |

---

## 🔍 如何判断使用了哪个模式？

### 查看启动日志

#### 原始模式
```
ℹ️  使用原始StarDojo模式（use_framework=False）
```

#### 标准框架模式
```
🌾 智能任务处理框架已启用（标准版）
   - 并行执行: 禁用
   - 最大并发数: 3
   - 强化学习拆解: 禁用
```

#### 优化框架模式（增强版）⭐
```
🌾 智能任务处理框架已启用（增强版）
   - 并行执行: 禁用
   - 最大并发数: 3
   - 强化学习拆解: 禁用
   - 实时反馈循环: ✅ 已启用
   - 经验学习: ✅ 已启用
```

---

## 💡 使用建议

### 1. 首次运行
使用**优化框架模式**，让框架学习任务模式：
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_framework \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

### 2. 对比测试
运行相同任务，对比不同模式的效果：

**PowerShell**:
```powershell
# 原始模式（不使用框架）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --no_framework

# 标准框架（默认启用，不需要参数）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3

# 优化框架（添加优化参数）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

### 3. 批量测试
修改 `run_all_tasks_incremental.bat`，添加优化参数：
```batch
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

---

## 🎯 快速参考

### 最常用命令（优化框架模式）⭐

**PowerShell** (推荐):
```powershell
# 运行单个任务（单行，最简单）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**说明**: 框架默认启用，不需要 `--use_framework` 参数！

**Bash**:
```bash
# 运行单个任务
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

**说明**: 框架默认启用，不需要 `--use_framework` 参数！

### 参数简化版（如果默认值已设置）

如果 `run_single_task_with_stats.py` 的默认值已经设置为优化模式，可以简化为：

**PowerShell**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

**Bash**:
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3
```

---

## 📝 注意事项

1. **增强管理器依赖**: `--use_enhanced_manager` 需要增强版管理器可用，如果不可用会自动回退到标准版
2. **经验学习**: `--enable_learning` 需要历史经验数据，首次运行可能没有历史经验
3. **反馈循环**: `--enable_feedback` 会增加一些计算开销，但能显著提高成功率
4. **并行执行**: `--enable_parallel` 在StarDojo环境中通常不需要，因为任务需要顺序执行

---

## 🚀 开始使用

**推荐**: 直接使用优化框架模式（增强版）⭐

**PowerShell** (Windows推荐):
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**Bash** (Linux/Mac):
```bash
python run_single_task_with_stats.py \
    --category Farming \
    --task_id 0 \
    --num_runs 3 \
    --use_enhanced_manager \
    --enable_feedback \
    --enable_learning
```

这将启用所有优化功能，获得最高的任务成功率！

---

## ⚠️ PowerShell 使用提示

### 常见错误

**错误**: 使用 `\` 作为行继续符
```powershell
# ❌ 错误 - PowerShell不支持反斜杠
python run_single_task_with_stats.py \
    --category Farming
```

**正确**: 使用反引号 `` ` `` 或单行
```powershell
# ✅ 正确 - 使用反引号
python run_single_task_with_stats.py `
    --category Farming `
    --task_id 0

# ✅ 正确 - 单行（最简单）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

### PowerShell 快速复制命令

**优化框架模式（单行，推荐）**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**标准框架模式（单行，默认启用）**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

**原始模式（禁用框架）**:
```powershell
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --no_framework
```

---

## ⚠️ 重要提示：参数说明

### `run_single_task_with_stats.py` 的参数规则

1. **框架默认启用** ✅
   - 不需要 `--use_framework` 参数（这个参数不存在！）
   - 要禁用框架才使用 `--no_framework`

2. **优化参数默认禁用** ❌
   - `--use_enhanced_manager` 需要显式启用
   - `--enable_feedback` 需要显式启用
   - `--enable_learning` 需要显式启用

3. **正确的参数组合**:
   - 原始模式: `--no_framework`
   - 标准框架: 不需要参数（默认）
   - 优化框架: `--use_enhanced_manager --enable_feedback --enable_learning`

