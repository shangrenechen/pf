# TaskBench 对比实验指南

## 📊 TaskBench 基准测试概述

### 什么是 TaskBench？

TaskBench 是 Microsoft JARVIS 项目的一部分，用于**评估大语言模型在任务自动化方面的能力**。

**核心评估维度**：
1. **任务拆解（Task Decomposition）**：将复杂任务拆解为子任务步骤
2. **工具调用（Tool Invocation）**：正确选择和调用工具
3. **参数预测（Parameter Prediction）**：为工具调用生成正确的参数

**数据集规模**：
- **HuggingFace Tools**: 12,217 个样本
- **Multimedia Tools**: 8,904 个样本  
- **Daily Life APIs**: 7,150 个样本
- **总计**: 28,271 个样本

### 评估指标

| 阶段 | 指标 | 说明 |
|------|------|------|
| **任务拆解** | R1 (Rouge-1) | 任务步骤的 Rouge-1 分数 |
| | R2 (Rouge-2) | 任务步骤的 Rouge-2 分数 |
| | BsF (BERTScore F1) | 任务步骤的 BERTScore F1 |
| **工具调用** | n-F1 (Node F1) | 工具节点预测的 F1 分数 |
| | e-F1 (Edge F1) | 工具依赖关系预测的 F1 分数 |
| **参数预测** | t-F1 (Type F1) | 参数类型/名称预测的 F1 分数 |
| | v-F1 (Value F1) | 参数值预测的 F1 分数 |

## 🏆 基线模型结果

### Multimedia Tools 域（Top 5）

| 模型 | R1 | R2 | BsF | n-F1 | e-F1 | t-F1 | v-F1 |
|------|----|----|-----|------|------|------|------|
| **GPT-4** | 60.84 | 40.08 | 91.19 | **90.90** | **69.27** | **87.06** | **72.31** |
| Claude-2 | 48.85 | 23.59 | 89.22 | 80.94 | 53.01 | 71.63 | 51.58 |
| GPT-3.5-turbo | 49.66 | 28.51 | 89.54 | 72.83 | 44.02 | 65.91 | 40.80 |
| text-davinci-003 | 49.23 | 27.97 | 89.21 | 73.97 | 45.81 | 68.48 | 40.70 |
| CodeLlama-13b | 44.46 | 23.30 | 88.66 | 62.78 | 24.61 | 48.19 | 29.13 |

### HuggingFace Tools 域（Top 5）

| 模型 | R1 | R2 | BsF | n-F1 | e-F1 | t-F1 | v-F1 |
|------|----|----|-----|------|------|------|------|
| **GPT-4** | 52.42 | 30.38 | 90.12 | **81.54** | **54.70** | **77.31** | **60.86** |
| Claude-2 | 44.21 | 21.12 | 88.71 | 79.00 | 43.51 | 63.00 | 43.08 |
| GPT-3.5-turbo | 42.99 | 21.58 | 88.47 | 69.49 | 33.36 | 55.88 | 36.32 |
| text-davinci-003 | 36.68 | 17.61 | 87.03 | 59.38 | 29.37 | 52.53 | 36.04 |
| CodeLlama-13b | 38.75 | 18.37 | 88.32 | 53.16 | 14.64 | 32.06 | 18.87 |

### Daily Life APIs 域（Top 5）

| 模型 | R1 | R2 | BsF | n-F1 | e-F1 | t-F1 | v-F1 |
|------|----|----|-----|------|------|------|------|
| **GPT-4** | 85.07 | 72.36 | 96.91 | **96.91** | **80.53** | **97.02** | **71.14** |
| Claude-2 | 82.26 | 69.88 | 96.64 | 93.52 | 75.31 | 92.71 | 64.72 |
| CodeLlama-13b | **89.86** | **83.27** | **97.90** | 87.73 | 63.16 | 84.26 | 62.38 |
| GPT-3.5-turbo | 58.53 | 39.90 | 91.29 | 85.37 | 60.67 | 81.97 | 55.66 |
| text-davinci-003 | 68.27 | 50.30 | 93.59 | 80.42 | 54.90 | 78.37 | 53.40 |

**关键发现**：
- GPT-4 在大多数指标上表现最好
- 工具调用（n-F1, e-F1）是最大的挑战
- 参数预测（v-F1）比类型预测（t-F1）更困难

## 🔬 使用您的框架进行对比实验

### 步骤1: 准备环境

```cmd
REM 1. 确保已安装依赖
cd C:\cursor测试\privacy_framework_project
pip install -r requirements.txt

REM 2. 配置 API 密钥（如果使用 LLM 模式）
set OPENAI_API_KEY=your_api_key_here
set OPENAI_API_BASE=https://yunwu.ai/v1
```

### 步骤2: 运行适配器生成预测

#### 2.1 测试运行（小样本）

```cmd
REM 处理前10个样本进行测试（CMD 单行）
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10
```

#### 2.2 完整数据集运行

```cmd
REM Multimedia Tools 域
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource

REM HuggingFace Tools 域
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_huggingface --llm gpt-4 --decomposer_mode llm --dependency_type resource

REM Daily Life APIs 域
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_dailylifeapis --llm gpt-4 --decomposer_mode llm --dependency_type temporal
```

### 步骤3: 运行评估

```cmd
cd C:\TaskBench\JARVIS\taskbench

REM 评估 Multimedia Tools
python evaluate.py --data_dir data_multimedia --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all

REM 评估 HuggingFace Tools
python evaluate.py --data_dir data_huggingface --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all

REM 评估 Daily Life APIs
python evaluate.py --data_dir data_dailylifeapis --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type temporal -m all
```

### 步骤4: 对比分析

评估结果会保存在 `{data_dir}/metrics/{llm}.json`，包含所有指标。

**对比维度**：
1. **与 GPT-4 对比**：您的框架 vs GPT-4（最强基线）
2. **与 GPT-3.5-turbo 对比**：您的框架 vs GPT-3.5-turbo（常用基线）
3. **分域对比**：在不同数据集上的表现差异
4. **分任务类型对比**：single/chain/DAG 任务的表现

## 🔧 框架优化建议

### 1. 隐私评估功能

**当前状态**：您的框架已禁用隐私评估功能（`disable_privacy=True`），这是正确的，因为：
- TaskBench 不涉及隐私敏感数据
- 禁用隐私评估可以加快处理速度
- 专注于任务自动化能力评估

**确认检查**：
```python
# 在 taskbench_adapter.py 中已设置
disable_privacy: bool = True  # TaskBench不需要隐私评估
```

### 2. 需要优化的方面

#### 2.1 工具名称匹配准确度

**问题**：工具名称提取可能不准确，影响 n-F1 分数。

**优化方案**：
- ✅ 已创建 `TaskBenchTaskDecomposer`，在 LLM 提示中包含工具列表
- ✅ 多策略工具名称匹配（精确匹配、关键词匹配、描述匹配）
- 🔄 **可进一步优化**：使用工具描述进行语义匹配

#### 2.2 参数提取准确度

**问题**：参数提取可能不完整，影响 t-F1 和 v-F1 分数。

**优化方案**：
- ✅ 从子任务元数据中提取参数（如果 LLM 提供了）
- ✅ 从结果文本中提取文件名等参数
- 🔄 **可进一步优化**：使用正则表达式或 NER 模型提取参数

#### 2.3 依赖关系构建

**问题**：task_links 可能不准确，影响 e-F1 分数。

**优化方案**：
- ✅ 从子任务的 `depends_on` 元数据中提取
- ✅ 对于 resource 类型，通过 `<node-j>` 参数自动推断
- 🔄 **可进一步优化**：使用图算法优化依赖关系

#### 2.4 任务步骤生成质量

**问题**：task_steps 的质量影响 R1、R2、BsF 分数。

**优化方案**：
- ✅ 从子任务名称和描述生成步骤
- 🔄 **可进一步优化**：使用模板化方法生成更规范的步骤描述

### 3. 性能优化

#### 3.1 并发处理

**当前状态**：适配器支持断点续传，但未实现并发。

**优化方案**：
```python
# 未来可以添加并发支持
--multiworker 5  # 并发处理5个请求
```

#### 3.2 缓存机制

**优化方案**：
- 缓存工具列表解析结果
- 缓存 LLM 响应（如果相同请求重复出现）

## 📈 预期结果分析

### 优势领域

您的框架可能在以下方面有优势：

1. **任务拆解结构化**：
   - 框架的规则拆解模式可能在某些简单任务上表现稳定
   - LLM 拆解模式结合工具列表，可能生成更准确的工具调用

2. **依赖关系管理**：
   - 框架的 SubtaskGraph 可以更好地管理依赖关系
   - 可能提高 e-F1 分数

3. **并行执行**：
   - 框架支持并行执行，虽然不影响评估指标，但可以提高处理速度

### 挑战领域

可能面临的挑战：

1. **工具名称匹配**：
   - 如果工具名称提取不准确，n-F1 会较低
   - **建议**：优先使用 LLM 模式，在提示中明确要求输出工具名称

2. **参数提取**：
   - 参数提取是难点，v-F1 可能较低
   - **建议**：增强参数提取逻辑，使用 NER 或正则表达式

3. **任务步骤质量**：
   - 如果步骤描述不够详细，R1、R2 可能较低
   - **建议**：使用模板化方法生成步骤描述

## 🎯 实验建议

### 实验1: 对比不同拆解模式

```cmd
REM 规则模式
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --decomposer_mode rule --llm gpt-4_rule --max_samples 10

REM LLM 模式
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --decomposer_mode llm --llm gpt-4_llm --max_samples 10
```

### 实验2: 对比不同 LLM 模型

```cmd
REM 使用 GPT-4
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --max_samples 10

REM 使用 GPT-3.5-turbo
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-3.5-turbo --decomposer_mode llm --max_samples 10
```

### 实验3: 分任务类型分析

评估脚本支持按任务类型分组：
- `--splits single`：单工具任务
- `--splits chain`：链式任务
- `--splits dag`：DAG 任务

## 📝 结果报告模板

完成实验后，可以生成对比报告：

```markdown
# Privacy Framework vs TaskBench Baselines

## 实验设置
- 数据集：Multimedia Tools (8,904 samples)
- 模型：privacy_framework (LLM mode)
- 基线：GPT-4, GPT-3.5-turbo, Claude-2

## 结果对比

| 模型 | n-F1 | e-F1 | t-F1 | v-F1 |
|------|------|------|------|------|
| GPT-4 | 90.90 | 69.27 | 87.06 | 72.31 |
| privacy_framework | XX.XX | XX.XX | XX.XX | XX.XX |
| 差距 | -X.XX | -X.XX | -X.XX | -X.XX |

## 分析
- 优势：...
- 劣势：...
- 改进方向：...
```

## 🔗 参考资源

- [TaskBench 论文](https://arxiv.org/abs/2311.18760)
- [JARVIS GitHub](https://github.com/microsoft/JARVIS)
- [TaskBench README](../JARVIS/taskbench/README.md)

