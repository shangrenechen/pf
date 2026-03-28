# TaskBench 日志查看指南

## 📍 当前日志输出位置

### 默认情况：**控制台输出**

运行 `taskbench_adapter.py` 时，日志会**直接输出到命令行终端**（控制台）。

**日志格式**：
```
2025-12-29 11:30:11 | INFO     | taskbench_adapter:main - 📖 读取用户请求: ...
2025-12-29 11:30:11 | INFO     | taskbench_adapter:main - ✅ 读取到 5584 个请求
2025-12-29 11:30:12 | INFO     | taskbench_adapter:process_user_request - 处理请求 #16097613
...
```

### 如何查看日志

#### 方法1：直接在终端查看（实时）

运行命令时，日志会实时显示在终端：

```bash
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource
```

**优点**：
- ✅ 实时查看进度
- ✅ 可以看到彩色输出（loguru 支持颜色）

**缺点**：
- ❌ 关闭终端后日志丢失
- ❌ 无法搜索历史日志

#### 方法2：重定向到文件（推荐）

使用 PowerShell 或 CMD 将输出保存到文件：

**PowerShell**：
```powershell
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource *> taskbench.log
```

**CMD**：
```cmd
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource > taskbench.log 2>&1
```

**说明**：
- `*>` (PowerShell) 或 `> ... 2>&1` (CMD)：同时保存标准输出和错误输出
- 日志文件会保存在**当前工作目录**

#### 方法3：使用 `tee`（同时显示和保存）

**PowerShell**（需要安装 `tee` 或使用内置命令）：
```powershell
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource | Tee-Object -FilePath taskbench.log
```

---

## 🔧 配置日志文件输出（代码修改）

如果需要自动保存日志到文件，可以修改 `taskbench_adapter.py`：

### 方案1：在脚本中配置日志文件

在 `taskbench_adapter.py` 的 `main()` 函数开头添加：

```python
from privacy_framework.utils.logger import setup_logger
from pathlib import Path
import datetime

# 在 main() 函数开头添加
def main(data_dir, llm, decomposer_mode, dependency_type, multiworker, max_samples):
    # 配置日志文件
    log_dir = Path(data_dir) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"taskbench_{llm}_{timestamp}.log"
    
    # 重新配置 logger 以包含文件输出
    from privacy_framework.utils.logger import logger as default_logger
    default_logger.add(
        str(log_file),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
        level="INFO",
        rotation="50 MB",  # 当日志文件超过 50MB 时自动轮转
        retention="30 days",  # 保留 30 天的日志
        encoding="utf-8"
    )
    
    logger.info(f"📝 日志文件: {log_file}")
    
    # ... 其余代码 ...
```

### 方案2：添加命令行参数

在 `taskbench_adapter.py` 中添加 `--log_file` 参数：

```python
@click.option("--log_file", default=None, help="日志文件路径（可选）")
def main(data_dir, llm, decomposer_mode, dependency_type, multiworker, max_samples, log_file):
    # 如果指定了日志文件，配置 logger
    if log_file:
        from privacy_framework.utils.logger import logger as default_logger
        default_logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
            level="INFO",
            rotation="50 MB",
            retention="30 days",
            encoding="utf-8"
        )
        logger.info(f"📝 日志文件: {log_file}")
    
    # ... 其余代码 ...
```

然后运行：
```bash
python taskbench_adapter.py --data_dir ... --llm gpt-4 --log_file logs/taskbench.log
```

---

## 📂 推荐的日志文件位置

### 选项1：保存在数据目录下

```
C:\TaskBench\JARVIS\taskbench\data_multimedia\logs\
  ├── taskbench_gpt-4_20251229_113011.log
  ├── taskbench_gpt-4_20251229_120000.log
  └── ...
```

### 选项2：保存在项目目录下

```
C:\cursor测试\privacy_framework_project\logs\
  ├── taskbench_gpt-4_20251229_113011.log
  └── ...
```

---

## 🔍 日志内容说明

### 关键日志信息

1. **初始化信息**：
   ```
   ✅ TaskBench 适配器初始化完成
      工具数量: 123
      依赖类型: resource
      拆解模式: llm
   ```

2. **处理进度**：
   ```
   处理进度: 1/5584
   ================================================================================
   处理请求 #16097613
   用户请求: Extract audio from video...
   ```

3. **处理结果**：
   ```
   ✅ 请求 #16097613 处理完成
      任务步骤数: 3
      任务节点数: 3
   ```

4. **错误信息**：
   ```
   ❌ 处理请求 #xxx 失败: ...
   ```

5. **最终统计**：
   ```
   ✅ 处理完成！
      成功: 5555
      失败: 29
      预测文件: C:\TaskBench\JARVIS\taskbench\data_multimedia\predictions\gpt-4.json
   ```

---

## 💡 快速查看日志的技巧

### 使用 PowerShell 过滤日志

```powershell
# 查看错误日志
Get-Content taskbench.log | Select-String "ERROR|❌"

# 查看处理进度
Get-Content taskbench.log | Select-String "处理进度|处理完成"

# 查看特定请求的日志
Get-Content taskbench.log | Select-String "#16097613"
```

### 使用文本编辑器

- **VS Code**：打开日志文件，使用搜索功能（Ctrl+F）
- **Notepad++**：支持大文件，搜索功能强大
- **PowerShell ISE**：内置搜索和过滤功能

---

## 📝 总结

### 当前状态
- ✅ 日志输出到**控制台**（终端）
- ❌ **没有自动保存到文件**

### 推荐做法
1. **短期测试**：使用重定向 `*> taskbench.log`
2. **长期运行**：修改代码添加日志文件配置
3. **生产环境**：使用日志轮转和保留策略

### 快速命令（复制即用）

```powershell
# 保存日志到文件（PowerShell）
cd C:\cursor测试\privacy_framework_project
python taskbench_adapter.py --data_dir C:\TaskBench\JARVIS\taskbench\data_multimedia --llm gpt-4 --decomposer_mode llm --dependency_type resource *> taskbench_$(Get-Date -Format "yyyyMMdd_HHmmss").log
```

---

**最后更新**: 2025-12-29

