# StarDojo-Lite 基准测试集成总结

## 📋 完成的工作

为智能任务处理框架创建了完整的基准测试系统，用于在StarDojo-Lite的100个任务上进行评估，并生成类似论文表格3的统计报告。

## 🎯 核心功能

### 1. 自动化基准测试
- ✅ 自动运行所有5个类别（Farming, Crafting, Exploration, Combat, Social）
- ✅ 支持每个任务运行多次（默认3次，与论文一致）
- ✅ 自动处理游戏启动、任务执行、结果收集
- ✅ 完整的错误处理和日志记录

### 2. 统计分析
- ✅ 按类别分类统计
- ✅ 按难度级别（Easy/Medium/Hard）分类统计
- ✅ 计算成功率（%）和标准差（±）
- ✅ 生成类似论文表格的格式化报告

### 3. 多种运行模式
- ✅ 快速测试模式（单类别）
- ✅ 完整测试模式（所有任务）
- ✅ 自定义类别选择
- ✅ 框架对比模式（有/无框架）

## 📁 创建的文件

### 核心脚本

#### 1. `run_benchmark_with_framework.py`
**位置**: `C:\Users\X\Desktop\StardewValley\stardojo\`

**功能**:
- 核心Python测试脚本
- 自动化任务运行和结果收集
- 统计计算和报告生成
- 支持命令行参数配置

**主要类**:
```python
class BenchmarkRunner:
    - load_tasks_from_yaml()     # 加载任务
    - run_single_task()          # 运行单个任务
    - run_category()             # 运行一个类别
    - run_all()                  # 运行所有测试
    - calculate_statistics()     # 计算统计数据
    - generate_report()          # 生成报告
```

#### 2. `run_benchmark.ps1`
**位置**: `C:\Users\X\Desktop\StardewValley\stardojo\`

**功能**:
- PowerShell包装脚本（推荐使用）
- 友好的命令行界面
- 支持多种测试模式

**使用示例**:
```powershell
# 快速测试
.\run_benchmark.ps1 -Quick

# 完整测试
.\run_benchmark.ps1 -Full

# 自定义
.\run_benchmark.ps1 -Categories Farming,Crafting -NumRuns 3
```

#### 3. `run_full_benchmark.bat` & `run_quick_benchmark.bat`
**位置**: `C:\Users\X\Desktop\StardewValley\stardojo\`

**功能**:
- Windows批处理文件
- 简化的一键运行
- 适合不熟悉PowerShell的用户

### 文档

#### 1. `BENCHMARK_GUIDE.md`
**位置**: `C:\Users\X\Desktop\StardewValley\stardojo\`

**内容**:
- 详细的使用指南（30页+）
- 所有命令行参数说明
- 测试策略建议
- 故障排除指南
- 结果解读方法

#### 2. `README_BENCHMARK.md`
**位置**: `C:\Users\X\Desktop\StardewValley\stardojo\`

**内容**:
- 快速开始指南
- 常用命令速查
- 一页纸总结

#### 3. `BENCHMARK_INTEGRATION_SUMMARY.md`
**位置**: `C:\cursor测试\privacy_framework_project\`

**内容**:
- 本文档
- 完整的集成说明

## 🚀 快速开始

### 最快速测试（1分钟设置）

```powershell
# 1. 打开PowerShell
cd C:\Users\X\Desktop\StardewValley\stardojo

# 2. 运行快速测试（约30分钟）
.\run_benchmark.ps1 -Quick
```

### 完整基准测试

```powershell
# 运行所有100个任务，每个任务3次（约8-12小时）
.\run_benchmark.ps1 -Full
```

## 📊 输出示例

### 报告格式

```
================================================================================
StarDojo-Lite 基准测试报告
框架模式: 启用
并行执行: 禁用
每个任务运行次数: 3
================================================================================

Difficulty   | Farming      | Crafting     | Exploration  | Combat       | Social       | Total       
-----------------------------------------------------------------------------------------------------------------
easy         | 31.0±14.1    | 52.4±8.3     | 15.6±13.9    | 11.1±19.3    | 7.8±6.8      | 21.6±12.8
medium       | 0.0±0.0      | 0.0±0.0      | 8.3±17.2     | 0.0±0.0      | 0.0±0.0      | 2.7±12.3
hard         | 0.0±0.0      | 0.0±0.0      | 0.0±0.0      | 0.0±0.0      | 0.0±0.0      | 0.0±0.0
Total        | 20.6±12.8    | 26.2±14.1    | 10.7±10.6    | 2.8±4.8      | 5.3±14.6     | 12.7±10.6

================================================================================

详细统计:
-----------------------------------------------------------------------------------------------------------------

Farming:
  easy: 31.0% ± 14.1% (任务数: 14, 总运行次数: 42)
  medium: 0.0% ± 0.0% (任务数: 3, 总运行次数: 9)
  hard: 0.0% ± 0.0% (任务数: 4, 总运行次数: 12)
  Total: 20.6% ± 12.8% (任务数: 21, 总运行次数: 63)

[... 其他类别统计 ...]
```

### 生成的文件

测试完成后，在 `./agent/runs/benchmark_logs/` 目录下生成：

```
benchmark_logs/
├── benchmark_report.txt              # 📈 格式化报告
├── benchmark_results_[timestamp].json # 📦 原始数据（JSON）
├── benchmark.log                     # 📝 运行日志
└── [Category]_[TaskID]_run[N].log   # 🔍 每个任务的详细日志
```

## 🔧 技术实现

### 测试流程

```mermaid
graph TD
    A[开始测试] --> B[加载任务配置]
    B --> C[遍历类别]
    C --> D[遍历任务]
    D --> E[运行N次]
    E --> F[收集结果]
    F --> G[保存日志]
    G --> H{更多任务?}
    H -->|是| D
    H -->|否| I{更多类别?}
    I -->|是| C
    I -->|否| J[计算统计]
    J --> K[生成报告]
    K --> L[保存结果]
    L --> M[结束]
```

### 关键功能

#### 1. 任务加载
```python
def load_tasks_from_yaml(task_type: str) -> List[Dict]:
    """从YAML文件加载所有任务"""
    yaml_path = f"./env/tasks/task_suite/{task_type}.yaml"
    # 解析YAML并返回任务列表
```

#### 2. 任务执行
```python
def run_single_task(category, task_type, task_id, run_num):
    """
    运行单个任务
    - 构建命令
    - 执行subprocess
    - 解析输出
    - 提取步数
    - 返回结果
    """
```

#### 3. 统计计算
```python
def calculate_statistics():
    """
    计算统计数据
    - 按任务分组
    - 计算每个任务的成功率
    - 计算平均值和标准差
    - 按类别和难度分类
    """
```

### 与框架集成

测试系统自动使用之前集成的功能：

```python
# 在llm_env.py中
if use_framework and stardojo_env.framework_manager:
    # 使用框架处理任务
    framework_result = stardojo_env.framework_manager.process_stardojo_task(
        self.task,
        use_custom_decomposition=True,
        step_count=0
    )
    
    # 任务完成后更新步数
    stardojo_env.framework_manager.update_task_steps(step)
    
    # 打印统计
    stardojo_env.print_framework_statistics()
```

## 📈 与论文对比

### 论文结果（表格3）

| Model | Easy | Medium | Hard | Total |
|-------|------|--------|------|-------|
| GPT-4o | 26.2±14.1 | 0.0±0.0 | 0.0±0.0 | 20.6±12.8 |
| Claude 3.7 | 16.1±14.7 | 5.3±12.3 | 0.0±0.0 | 10.3±12.5 |
| GPT-4o mini | 11.3±12.7 | 2.7±12.3 | 0.0±0.0 | 7.0±11.7 |

### 使用本测试系统

您可以：
1. 使用相同的100个任务
2. 运行相同的3次测试
3. 生成相同格式的报告
4. 直接对比结果

## 🎯 测试策略建议

### 分阶段测试

#### 阶段1: 验证（15分钟）
```powershell
.\run_benchmark.ps1 -Quick -NumRuns 1
```
**目的**: 确认环境配置正确

#### 阶段2: 单类别（1小时）
```powershell
.\run_benchmark.ps1 -Categories Farming -NumRuns 3
```
**目的**: 获得可靠的单类别数据

#### 阶段3: 完整测试（8-12小时）
```powershell
.\run_benchmark.ps1 -Full -NumRuns 3
```
**目的**: 获得完整基准数据

### 对比实验

```powershell
# 实验组：使用框架
.\run_benchmark.ps1 -Quick -NumRuns 3

# 对照组：不使用框架
.\run_benchmark.ps1 -Quick -NumRuns 3 -NoFramework

# 分析结果差异
```

## 📊 数据分析建议

### 1. 基础分析
- 总体成功率
- 各类别表现
- 难度分布

### 2. 对比分析
- 与论文基准对比
- 有框架 vs 无框架
- 不同配置对比

### 3. 深度分析
```python
# 读取原始数据
import json
with open('benchmark_results_*.json') as f:
    data = json.load(f)

# 自定义分析
# - 按任务分析
# - 步数分布
# - 失败模式
# - 时间分析
```

## 🔍 故障排除

### 常见问题

1. **游戏无法连接**
   - 确保SMAPI已安装
   - 使用 `--new_game` 参数
   - 检查端口6000是否可用

2. **任务超时**
   - 增加 `--max_steps` 参数
   - 检查LLM API响应速度
   - 查看任务日志了解卡点

3. **结果不稳定**
   - 增加运行次数（`-NumRuns 5`）
   - 检查网络稳定性
   - 确保系统资源充足

## 🚀 后续优化方向

### 1. 功能增强
- [ ] 添加可视化图表生成
- [ ] 支持并行测试（多端口）
- [ ] 增加实时进度监控
- [ ] 导出Excel格式报告

### 2. 分析深化
- [ ] 失败原因分析
- [ ] 步数效率分析
- [ ] LLM调用统计
- [ ] 错误模式识别

### 3. 性能优化
- [ ] 减少任务启动时间
- [ ] 优化日志处理
- [ ] 改进结果缓存
- [ ] 支持断点续测

## 📚 相关文档

### 项目文档
- [STARDOJO_INTEGRATION_GUIDE.md](STARDOJO_INTEGRATION_GUIDE.md) - 框架集成完整指南
- [STATISTICS_ENHANCEMENT.md](STATISTICS_ENHANCEMENT.md) - 统计功能说明
- [README.md](README.md) - 项目主文档

### StarDojo文档
- [BENCHMARK_GUIDE.md](../../StardewValley/stardojo/BENCHMARK_GUIDE.md) - 基准测试详细指南
- [README_BENCHMARK.md](../../StardewValley/stardojo/README_BENCHMARK.md) - 快速开始指南

### 论文参考
- 用LLM玩星露谷.pdf - 原始基准测试论文

## 🎓 使用示例

### 示例1: 快速验证
```powershell
# 目标：5分钟内验证环境
.\run_benchmark.ps1 -Categories Farming -NumRuns 1
```

### 示例2: 深度评估
```powershell
# 目标：评估单个类别的准确性能
.\run_benchmark.ps1 -Categories Farming -NumRuns 5
```

### 示例3: 完整基准
```powershell
# 目标：生成可发表的基准数据
.\run_benchmark.ps1 -Full -NumRuns 3
```

### 示例4: 对比实验
```bash
# 运行两组实验并对比
python run_benchmark_with_framework.py --use_framework --categories Farming
python run_benchmark_with_framework.py --no_framework --categories Farming
```

## ✅ 测试清单

使用前检查：

- [ ] SMAPI已安装并可运行
- [ ] StardojoMod已正确配置
- [ ] LLM API配置有效
- [ ] 端口6000可用
- [ ] 磁盘空间充足（日志文件）
- [ ] 网络连接稳定

## 📝 版本信息

- **版本**: 1.0.0
- **创建日期**: 2025-10-28
- **兼容性**: 
  - Python 3.8+
  - StarDojo-Lite基准
  - 智能任务处理框架 v1.1.0

## 🙏 致谢

- StarDojo团队 - 提供基准测试环境
- 论文作者 - 提供评估标准
- 社区贡献者 - 测试和反馈

---

**开始您的基准测试之旅！** 🚀

如有问题，请参考 [BENCHMARK_GUIDE.md](../../StardewValley/stardojo/BENCHMARK_GUIDE.md)

