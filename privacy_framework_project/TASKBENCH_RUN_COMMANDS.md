# TaskBench 运行命令指南

## ⚠️ 重要：命令格式说明

### Windows CMD vs PowerShell

**CMD（命令提示符）**：
- 使用 `^` 作为行继续符
- 或者直接写在一行

**PowerShell**：
- 使用反引号 `` ` `` 作为行继续符

## ✅ 正确的运行命令

### 方法1：CMD（命令提示符）- 单行命令

```cmd
python taskbench_adapter.py --data_dir ..\JARVIS\taskbench\data_multimedia --llm privacy_framework --decomposer_mode llm --dependency_type resource --max_samples 10
```

### 方法2：CMD（命令提示符）- 多行命令

```cmd
python taskbench_adapter.py ^
    --data_dir ..\JARVIS\taskbench\data_multimedia ^
    --llm privacy_framework ^
    --decomposer_mode llm ^
    --dependency_type resource ^
    --max_samples 10
```

### 方法3：PowerShell - 多行命令（推荐）

```powershell
python taskbench_adapter.py `
    --data_dir ..\JARVIS\taskbench\data_multimedia `
    --llm privacy_framework `
    --decomposer_mode llm `
    --dependency_type resource `
    --max_samples 10
```

### 方法4：PowerShell - 单行命令

```powershell
python taskbench_adapter.py --data_dir ..\JARVIS\taskbench\data_multimedia --llm privacy_framework --decomposer_mode llm --dependency_type resource --max_samples 10
```

## 🔧 修复后的完整命令

### 1. 运行适配器（生成预测）

**CMD 单行**：
```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10
```

**PowerShell 多行**：
```powershell
python taskbench_adapter.py `
    --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia `
    --llm gpt-4 `
    --decomposer_mode llm `
    --dependency_type resource `
    --max_samples 10
```

### 2. 运行评估

**切换到 TaskBench 目录**：
```cmd
cd ..\JARVIS\taskbench
```

**CMD 单行**：
```cmd
python evaluate.py --data_dir data_multimedia --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all
```

**PowerShell 多行**：
```powershell
python evaluate.py `
    --data_dir data_multimedia `
    --prediction_dir predictions `
    --llm gpt-4 `
    --splits all `
    --n_tools all `
    --mode add `
    --dependency_type resource `
    -m all
```

## 📝 快速参考

### 常用参数

| 参数 | 说明 | 示例 |
|------|------|------|
| `--data_dir` | 数据目录路径 | `..\JARVIS\taskbench\data_multimedia` |
| `--llm` | LLM 模型名称 | `gpt-4` 或 `gpt-3.5-turbo` |
| `--decomposer_mode` | 拆解模式 | `llm` 或 `rule` |
| `--dependency_type` | 依赖类型 | `resource` 或 `temporal` |
| `--max_samples` | 最大样本数 | `10`（测试用） |

### 数据集路径

- **Multimedia Tools**: `..\JARVIS\taskbench\data_multimedia`
- **HuggingFace Tools**: `..\JARVIS\taskbench\data_huggingface`
- **Daily Life APIs**: `..\JARVIS\taskbench\data_dailylifeapis`

## 🎯 完整示例流程

### 步骤1：测试运行（10个样本）

**CMD**：
```cmd
cd C:\cursor测试\privacy_framework_project
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource --max_samples 10
```

**PowerShell**：
```powershell
cd C:\cursor测试\privacy_framework_project
python taskbench_adapter.py `
    --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia `
    --llm gpt-4 `
    --decomposer_mode llm `
    --dependency_type resource `
    --max_samples 10
```

### 步骤2：运行评估

**CMD**：
```cmd
cd C:\TaskBench\JARVIS\taskbench
python evaluate.py --data_dir data_multimedia --prediction_dir predictions --llm gpt-4 --splits all --n_tools all --mode add --dependency_type resource -m all
```

**PowerShell**：
```powershell
cd C:\TaskBench\JARVIS\taskbench
python evaluate.py `
    --data_dir data_multimedia `
    --prediction_dir predictions `
    --llm gpt-4 `
    --splits all `
    --n_tools all `
    --mode add `
    --dependency_type resource `
    -m all
```

## ⚠️ 常见错误

### 错误1：`'--data_dir' 不是内部或外部命令`

**原因**：在 CMD 中使用了 PowerShell 的反引号 `` ` ``

**解决**：
- CMD：使用 `^` 或写在一行
- PowerShell：使用反引号 `` ` ``

### 错误2：`AttributeError: 'Logger' object has no attribute 'setLevel'`

**原因**：loguru 的 Logger 对象没有 `setLevel` 方法

**解决**：已修复，移除了 `logger.setLevel()` 调用

### 错误3：路径找不到

**原因**：相对路径不正确

**解决**：使用绝对路径或确保在正确的目录下运行

## 💡 提示

1. **推荐使用 PowerShell**：功能更强大，语法更清晰
2. **单行命令最简单**：避免行继续符问题
3. **检查当前目录**：使用 `cd` 命令确保在正确目录
4. **使用 Tab 补全**：PowerShell 支持 Tab 键补全路径和参数

