# TaskBench 快速开始指南

## 🚀 5分钟快速开始

### 步骤1: 准备环境

```cmd
REM 1. 进入项目目录
cd C:\cursor测试\privacy_framework_project

REM 2. 安装依赖
pip install -r requirements.txt

REM 3. 配置 API 密钥（如果使用 LLM 模式）
set OPENAI_API_KEY=your_api_key_here
set OPENAI_API_BASE=https://yunwu.ai/v1
```

### 步骤2: 运行适配器

```cmd
REM 基本用法（处理前10个样本进行测试）- CMD 单行
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10
```

### 步骤3: 查看结果

预测结果保存在：
```
C:\TaskBench\JARVIS\taskbench\data_multimedia\predictions\gpt-4.json
```

### 步骤4: 运行评估（可选）

```cmd
cd C:\TaskBench\JARVIS\taskbench

python evaluate.py --data_dir data_multimedia --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all
```

## 📝 完整示例

### 示例1: 处理多媒体数据集

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource
```

### 示例2: 处理 HuggingFace 数据集

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_huggingface --llm gpt-4 --decomposer_mode llm --dependency_type resource
```

### 示例3: 处理 Daily Life APIs 数据集（temporal 类型）

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_dailylifeapis --llm gpt-4 --decomposer_mode llm --dependency_type temporal
```

## 🔧 常见问题

### Q: 如何只处理部分样本进行测试？

使用 `--max_samples` 参数：

```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --max_samples 5
```

### Q: 如何继续处理未完成的请求？

适配器会自动跳过已处理的请求。只需重新运行相同的命令即可。

### Q: 工具名称匹配不准确怎么办？

1. 确保使用 `--decomposer_mode llm`（LLM 模式更准确）
2. 检查日志中的警告信息
3. 查看 `taskbench_task_decomposer.py` 中的工具提取逻辑

### Q: 如何加快处理速度？

1. 使用 `--decomposer_mode rule`（但准确度会降低）
2. 使用更快的模型（如 `gpt-3.5-turbo`）
3. 限制处理样本数进行测试

## 📊 输出格式说明

### Resource 类型输出

```json
{
  "id": "16097613",
  "result": {
    "task_steps": [
      "Step 1: Use Audio Extractor to extract audio",
      "Step 2: Use Noise Reducer to reduce noise"
    ],
    "task_nodes": [
      {
        "task": "Audio Extractor",
        "arguments": ["example.mp4"]
      },
      {
        "task": "Noise Reducer",
        "arguments": ["<node-0>"]
      }
    ]
  }
}
```

### Temporal 类型输出

```json
{
  "id": "12345",
  "result": {
    "task_steps": [
      "Step 1: Call send_sms tool with phone_number: '13800138000' and content: 'Hello'"
    ],
    "task_nodes": [
      {
        "task": "send_sms",
        "arguments": [
          {"name": "phone_number", "value": "13800138000"},
          {"name": "content", "value": "Hello"}
        ]
      }
    ],
    "task_links": [
      {"source": "send_sms", "target": "check_status"}
    ]
  }
}
```

## 🎯 下一步

- 查看 [完整集成指南](TASKBENCH_INTEGRATION_GUIDE.md) 了解更多细节
- 查看 [privacy_framework 文档](../README.md) 了解框架功能
- 查看 [TaskBench 论文](https://arxiv.org/abs/2311.18760) 了解评估指标

