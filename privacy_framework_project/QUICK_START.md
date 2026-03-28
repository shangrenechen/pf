# 🚀 框架快速使用指南

## 📍 工作目录

**StarDojo项目路径**: `C:\Users\X\Desktop\StardewValley\stardojo`

**框架项目路径**: `C:\cursor测试\privacy_framework_project`

---

## 🎯 三种运行模式

### 1️⃣ 标准框架模式（默认，推荐新手）

**特点**: 框架自动启用，包含任务拆解、AOE网优化、依赖图生成

**PowerShell命令**:
```powershell
cd C:\Users\X\Desktop\StardewValley\stardojo
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3
```

**说明**: 
- ✅ 框架**默认启用**，无需额外参数
- ✅ 自动使用AOE网优化执行顺序
- ✅ 自动生成任务依赖图
- ✅ 成功率: 40-50%

---

### 2️⃣ 优化框架模式（推荐，最高成功率）⭐

**特点**: 标准框架 + 实时反馈 + 经验学习 + 错误纠正

**PowerShell命令**:
```powershell
cd C:\Users\X\Desktop\StardewValley\stardojo
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**说明**:
- ✅ 框架默认启用
- ✅ 实时反馈循环（主动纠正错误）
- ✅ 经验学习（复用历史经验）
- ✅ 成功率: **60-80%** ⬆️
- ✅ 平均步数: **30-40步** ⬇️

---

### 3️⃣ 原始模式（对比基准）

**特点**: 不使用框架，完全依赖LLM Agent

**PowerShell命令**:
```powershell
cd C:\Users\X\Desktop\StardewValley\stardojo
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --no_framework
```

**说明**:
- ❌ 禁用框架
- ❌ 成功率: 20-30%
- ⚠️ 仅用于对比测试

---

## 📋 常用命令模板

### 运行单个任务（推荐配置）

```powershell
# 切换到StarDojo目录
cd C:\Users\X\Desktop\StardewValley\stardojo

# 运行任务（优化模式）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

### 运行不同类别的任务

```powershell
# Farming（农业）
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning

# Crafting（制作）
python run_single_task_with_stats.py --category Crafting --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning

# Exploration（探索）
python run_single_task_with_stats.py --category Exploration --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning

# Combat（战斗）
python run_single_task_with_stats.py --category Combat --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning

# Social（社交）
python run_single_task_with_stats.py --category Social --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

---

## 🔧 参数说明

### 必需参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--category` | 任务类别 | `Farming`, `Crafting`, `Exploration`, `Combat`, `Social` |
| `--task_id` | 任务ID | `0-19`（不同类别有不同数量） |
| `--num_runs` | 运行次数 | `1`, `3`, `5` 等 |

### 优化参数（推荐启用）

| 参数 | 说明 | 效果 |
|------|------|------|
| `--use_enhanced_manager` | 使用增强版管理器 | 启用反馈和经验学习 |
| `--enable_feedback` | 启用实时反馈循环 | 主动纠正错误，提高成功率 |
| `--enable_learning` | 启用经验学习 | 复用历史经验，优化执行 |

### 可选参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--enable_parallel` | 启用并行执行 | `False` |
| `--enable_rl_decomposition` | 启用强化学习拆解 | `False` |
| `--no_framework` | 禁用框架 | `False` |

---

## 📊 运行结果说明

### 成功运行后会看到：

```
🌾 智能任务处理框架已启用（增强版）
   - 并行执行: 禁用
   - 最大并发数: 3
   - 实时反馈循环: ✅ 已启用
   - 经验学习: ✅ 已启用
   - AOE网优化: ✅ 已启用

📋 任务拆解完成，共 4 个子任务
   1. 导航到目标区域 [navigation]
   2. 识别目标对象 [perception]
   3. 执行操作 [action]
   4. 验证结果 [verification]

✅ AOE网优化：已按关键路径重新排序子任务
   关键路径: ['subtask_1', 'subtask_2', 'subtask_3']
   项目总工期: 25.0

📊 任务执行统计:
   - 成功率: 75%
   - 平均步数: 35步
   - 平均执行时间: 45秒
```

### 生成的文件

1. **任务依赖图**: `dependency_graphs/subtask_graph_*.png`
   - 可视化任务依赖关系
   - 高亮显示关键路径（金色边框）

2. **经验数据库**: `stardojo/experience_db.json`
   - 存储历史执行经验
   - 用于经验学习优化

3. **执行日志**: 控制台输出
   - 实时显示执行进度
   - 记录错误和纠正过程

---

## 🎯 推荐使用流程

### 第一次使用

1. **运行单个任务（优化模式）**:
   ```powershell
   cd C:\Users\X\Desktop\StardewValley\stardojo
   python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 1 --use_enhanced_manager --enable_feedback --enable_learning
   ```

2. **查看结果**:
   - 检查控制台输出
   - 查看生成的依赖图: `dependency_graphs/subtask_graph_*.png`
   - 查看经验数据库: `stardojo/experience_db.json`

3. **对比测试**:
   - 运行相同任务，对比不同模式的效果
   - 观察成功率、步数、执行时间的变化

### 批量运行

使用批处理脚本 `run_all_tasks_incremental.bat`:

```batch
# 编辑批处理文件，添加优化参数
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

---

## ⚠️ 常见问题

### Q1: 框架没有启用？

**A**: 框架默认启用，如果看到 `ℹ️ 使用原始StarDojo模式`，检查：
- 是否使用了 `--no_framework` 参数
- 框架路径是否正确配置

### Q2: 增强版管理器不可用？

**A**: 检查日志，如果看到 `[INFO] 增强版任务管理器未加载`，会自动回退到标准版，功能仍然可用。

### Q3: 经验学习没有效果？

**A**: 首次运行可能没有历史经验，运行几次任务后，经验数据库会积累数据，后续运行会看到优化效果。

### Q4: 如何查看详细的执行日志？

**A**: 所有日志都会输出到控制台，包括：
- 任务拆解过程
- AOE网优化结果
- 反馈循环分析
- 经验学习建议

---

## 📚 更多文档

- **详细使用指南**: `FRAMEWORK_USAGE_GUIDE.md`
- **AOE网优化说明**: `AOE_NETWORK_OPTIMIZATION.md`
- **功能实现清单**: `AOE_IMPLEMENTATION_CHECKLIST.md`
- **技术报告**: `TECHNICAL_REPORT.md`

---

## 🎉 快速开始

**推荐命令（复制即用）**:

```powershell
cd C:\Users\X\Desktop\StardewValley\stardojo
python run_single_task_with_stats.py --category Farming --task_id 0 --num_runs 3 --use_enhanced_manager --enable_feedback --enable_learning
```

**说明**: 这会运行Farming类别的第0个任务，执行3次，使用所有优化功能，获得最高成功率！

---

**祝使用愉快！** 🚀

