# TaskBench 集成指南

本指南说明如何使用 privacy_framework 框架运行 TaskBench 基准测试。

## 📋 目录

1. [概述](#概述)
2. [环境准备](#环境准备)
3. [快速开始](#快速开始)
4. [配置说明](#配置说明)
5. [结果格式](#结果格式)
6. [评估指标](#评估指标)
7. [常见问题](#常见问题)

## 概述

TaskBench 是 Microsoft JARVIS 项目的一部分，用于评估大语言模型在任务自动化方面的能力。本适配器将 privacy_framework 框架集成到 TaskBench，使其能够：

- ✅ 读取 TaskBench 数据集（user_requests.json）
- ✅ 使用 privacy_framework 进行任务拆解和执行
- ✅ 将结果转换为 TaskBench 格式（task_steps, task_nodes, task_links）
- ✅ 生成预测文件供评估使用

## 环境准备

### 1. 安装依赖

```cmd
REM 安装 privacy_framework 依赖
cd privacy_framework_project
pip install -r requirements.txt

REM 安装 TaskBench 依赖（如果需要运行评估）
cd ..\JARVIS\taskbench
pip install -r requirements.txt
```

### 2. 配置 LLM API

如果使用 LLM 模式（`decomposer_mode="llm"`），需要配置 API 密钥：

```cmd
REM 设置环境变量（CMD）
set OPENAI_API_KEY=your_api_key_here
set OPENAI_API_BASE=https://yunwu.ai/v1

REM 或者使用您的实际密钥
set OPENAI_API_KEY=sk-F04L3riwVyfeUJ0dwFEjRE4zNlZwYhI0BsFHsXUEhVwBoshw
set OPENAI_API_BASE=https://yunwu.ai/v1
```

### 3. 准备数据

确保 TaskBench 数据目录存在：

```
JARVIS/taskbench/
├── data_multimedia/
│   ├── user_requests.json
│   ├── tool_desc.json
│   ├── graph_desc.json
│   └── data.json
├── data_huggingface/
└── data_dailylifeapis/
```

## 快速开始

### 基本用法

```cmd
REM 在 privacy_framework_project 目录下运行（CMD 单行）
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10

REM 或者使用相对路径（CMD 单行）
python taskbench_adapter.py --data_dir ..\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10

REM CMD 多行格式（使用 ^ 作为行继续符）
python taskbench_adapter.py ^
    --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia ^
    --llm gpt-4 ^
    --decomposer_mode llm ^
    --dependency_type resource ^
    --max_samples 10
```
### 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--data_dir` | TaskBench 数据目录路径 | `data_multimedia` |
| `--llm` | LLM 模型名称 | `gpt-4` |
| `--decomposer_mode` | 拆解模式：`rule`（规则）或 `llm`（LLM） | `llm` |
| `--dependency_type` | 依赖类型：`resource` 或 `temporal` | `resource` |
| `--multiworker` | 并发数（暂未实现） | `1` |
| `--max_samples` | 最大处理样本数（用于测试） | `None`（处理全部） |

### 示例

#### 1. 使用 LLM 模式处理多媒体数据集

```cmd
REM CMD 单行
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10

REM CMD 多行
python taskbench_adapter.py ^
    --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia ^
    --llm gpt-4 ^
    --decomposer_mode llm ^
    --dependency_type resource ^
    --max_samples 10
```

#### 2. 使用规则模式（更快，但准确度较低）

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode rule --dependency_type resource
```

#### 3. 处理 HuggingFace 数据集

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_huggingface --llm gpt-4 --decomposer_mode llm --dependency_type resource
```

#### 4. 处理 Daily Life APIs 数据集（temporal 类型）

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_dailylifeapis --llm gpt-4 --decomposer_mode llm --dependency_type temporal
```

## 配置说明

### 拆解模式对比

| 模式 | 优点 | 缺点 | 适用场景 |
|------|------|------|----------|
| `rule` | 速度快，无需 API 调用 | 准确度较低，工具匹配可能不准确 | 快速测试、简单任务 |
| `llm` | 准确度高，能理解任务语义 | 速度慢，需要 API 调用 | 正式评估、复杂任务 |

### 依赖类型说明

- **resource**：资源依赖，工具之间通过输入/输出类型连接
  - 适用于：`data_multimedia`, `data_huggingface`
  - 输出格式：`task_steps`, `task_nodes`（arguments 为字符串列表）

- **temporal**：时间依赖，工具之间通过调用顺序连接
  - 适用于：`data_dailylifeapis`
  - 输出格式：`task_steps`, `task_nodes`（arguments 为字典列表）, `task_links`

## 结果格式

### 输出文件位置

预测结果保存在：
```
{data_dir}/predictions/{llm}.json
```

### 输出格式

每行一个 JSON 对象：

```json
{
  "id": "16097613",
  "result": {
    "task_steps": [
      "Step 1: Use Audio Extractor to extract audio",
      "Step 2: Use Noise Reducer to reduce noise",
      "Step 3: Use Reverb Adder to add reverb"
    ],
    "task_nodes": [
      {
        "task": "Audio Extractor",
        "arguments": ["example.mp4"]
      },
      {
        "task": "Noise Reducer",
        "arguments": ["<node-0>"]
      },
      {
        "task": "Reverb Adder",
        "arguments": ["<node-1>"]
      }
    ]
  }
}
```

对于 temporal 类型，还包含 `task_links`：

```json
{
  "result": {
    "task_steps": [...],
    "task_nodes": [...],
    "task_links": [
      {"source": "send_sms", "target": "check_status"}
    ]
  }
}
```

## 评估指标

生成预测文件后，使用 TaskBench 的评估脚本：

```cmd
cd C:\TaskBench\JARVIS\taskbench

REM CMD 单行
python evaluate.py --data_dir data_multimedia --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all

REM CMD 多行
python evaluate.py ^
    --data_dir data_multimedia ^
    --prediction_dir predictions ^
    --llm gpt-4 ^
    --splits all ^
    --n_tools all ^
    --mode add ^
    --dependency_type resource ^
    -m all
```

评估指标包括：

- **Task Decomposition**：Rouge-1, Rouge-2, BERTScore F1
- **Tool Invocation**：Node F1, Edge F1
- **Parameter Prediction**：Type F1, Value F1

## 常见问题

### 1. 工具名称匹配不准确

**问题**：生成的 `task_nodes` 中的工具名称不在 `tool_desc.json` 中。

**解决方案**：
- 使用 `decomposer_mode="llm"` 模式，让 LLM 理解任务并选择正确的工具
- 检查 `tool_desc.json` 中的工具名称格式
- 查看日志中的警告信息，了解哪些子任务无法匹配工具

### 2. 参数提取不完整

**问题**：`task_nodes` 中的 `arguments` 为空或不完整。

**解决方案**：
- 确保使用 LLM 模式，LLM 能够从任务描述中提取参数
- 检查子任务的结果中是否包含参数信息
- 手动调整 `_extract_arguments` 方法以适配您的数据格式

### 3. 依赖关系缺失

**问题**：`task_links` 为空或不正确。

**解决方案**：
- 确保 `decomposer_mode="llm"`，LLM 会生成依赖关系
- 检查子任务的 `metadata.depends_on` 字段
- 对于 resource 类型，依赖关系通过 `<node-j>` 格式的参数自动推断

### 4. API 调用失败

**问题**：LLM API 调用失败。

**解决方案**：
- 检查 API 密钥是否正确配置：`set OPENAI_API_KEY=your_key`
- 检查网络连接
- 查看日志中的错误信息
- 尝试使用 `decomposer_mode="rule"` 作为临时方案

### 5. 处理速度慢

**问题**：处理大量样本时速度很慢。

**解决方案**：
- 使用 `--max_samples` 参数先测试少量样本
- 考虑使用更快的模型（如 `gpt-3.5-turbo`）
- 使用 `decomposer_mode="rule"` 模式（但准确度会降低）
- 未来版本将支持 `--multiworker` 并发处理

### 6. Windows CMD 命令格式问题

**问题**：文档中的命令在 Windows CMD 中无法运行。

**解决方案**：
- 使用 CMD 单行格式：`python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 ...`
- 或使用 CMD 多行格式（`^` 作为行继续符）
- 或使用 PowerShell（`` ` `` 作为行继续符）
- 路径使用反斜杠 `\` 或正斜杠 `/`（Python 都支持）

## 技术细节

### 工具名称提取策略

适配器使用多策略方法提取工具名称：

1. **精确匹配**：直接匹配工具名称（忽略大小写和空格）
2. **关键词匹配**：匹配工具名称中的关键词
3. **描述匹配**：从工具描述中匹配关键词
4. **结果文本匹配**：从子任务执行结果中提取工具名称

### 参数提取策略

- **Resource 类型**：
  - 从子任务结果中提取文件名（`.jpg`, `.mp4` 等）
  - 从工具输入类型推断参数格式
  - 使用 `<node-j>` 表示依赖前一个节点的输出

- **Temporal 类型**：
  - 从工具描述中获取参数列表
  - 从子任务结果中提取参数值
  - 使用字典格式 `{"name": "...", "value": "..."}`

### 依赖关系构建

- **Resource 类型**：通过 `arguments` 中的 `<node-j>` 自动推断
- **Temporal 类型**：从子任务的 `depends_on` 元数据中提取

## 贡献

如果您发现问题或有改进建议，欢迎：

1. 提交 Issue
2. 提交 Pull Request
3. 更新文档

## 参考

- [TaskBench 论文](https://arxiv.org/abs/2311.18760)
- [JARVIS GitHub](https://github.com/microsoft/JARVIS)
- [privacy_framework 文档](../README.md)

