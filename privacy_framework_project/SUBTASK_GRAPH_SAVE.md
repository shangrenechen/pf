# 子任务图保存说明

## 📊 子任务图保存位置

### 当前状态

**默认情况**：子任务图**不会自动保存**，只在内存中构建和使用。

**图的数据结构**：
- 存储在 `SubtaskGraph` 类的 `self.graph` 属性中（NetworkX DiGraph）
- 仅在日志中输出执行层次信息
- 不会自动生成图像文件

---

## 🆕 新增功能：自动保存子任务图

我已经添加了**可选的自动保存功能**，您可以通过环境变量控制是否保存子任务图。

### 启用方法

#### 方法1：设置环境变量

**Windows (PowerShell)**：
```powershell
$env:SAVE_SUBTASK_GRAPH = "true"
$env:GRAPH_OUTPUT_DIR = "./task_graphs"  # 可选，默认是 ./task_graphs
```

**Windows (CMD)**：
```cmd
set SAVE_SUBTASK_GRAPH=true
set GRAPH_OUTPUT_DIR=./task_graphs
```

**Linux/Mac**：
```bash
export SAVE_SUBTASK_GRAPH=true
export GRAPH_OUTPUT_DIR=./task_graphs
```

#### 方法2：在代码中设置

```python
import os
os.environ["SAVE_SUBTASK_GRAPH"] = "true"
os.environ["GRAPH_OUTPUT_DIR"] = "./task_graphs"
```

### 保存位置

**默认保存路径**：`./task_graphs/`

**文件命名格式**：`subtask_graph_{task_id}_{timestamp}.png`

**示例**：
```
./task_graphs/
  ├── subtask_graph_task_001_1709875200.png
  ├── subtask_graph_task_002_1709875300.png
  └── subtask_graph_task_003_1709875400.png
```

### 自定义保存路径

通过 `GRAPH_OUTPUT_DIR` 环境变量自定义：

```bash
# 保存到指定目录
export GRAPH_OUTPUT_DIR="/path/to/your/graphs"

# 保存到StarDojo目录
export GRAPH_OUTPUT_DIR="C:/Users/X/Desktop/StardewValley/stardojo/task_graphs"
```

---

## 📝 手动保存方法

如果您想手动保存子任务图，可以在代码中调用 `visualize()` 方法：

### 示例1：保存到指定路径

```python
from privacy_framework.core.subtask_graph import SubtaskGraph

# 构建图
graph = SubtaskGraph()
graph.build_from_subtasks(subtasks)

# 保存图
graph_path = "./my_task_graph.png"
graph.visualize(graph_path)
print(f"图已保存到: {graph_path}")
```

### 示例2：显示图（不保存）

```python
# 不传入路径，会在屏幕上显示
graph.visualize()  # 或 graph.visualize(None)
```

### 示例3：在任务管理器中保存

```python
# 在 stardojo_task_manager.py 中
graph = SubtaskGraph()
graph.build_from_subtasks(subtasks)
execution_layers = graph.get_execution_order()

# 手动保存
graph_path = f"./task_graphs/subtask_graph_{task.task_id}.png"
import os
os.makedirs("./task_graphs", exist_ok=True)
graph.visualize(graph_path)
```

---

## 🎨 图的可视化特性

保存的子任务图包含以下信息：

1. **节点（子任务）**：
   - 🔵 蓝色：待执行（pending）
   - 🟢 绿色：已完成（completed）
   - 🔴 红色：失败（failed）

2. **边（依赖关系）**：
   - 箭头表示依赖方向
   - A → B 表示 A 必须在 B 之前执行

3. **标签**：
   - 每个节点显示子任务名称
   - 字体大小：8pt
   - 节点大小：3000

---

## ⚙️ 依赖要求

保存子任务图需要安装 `matplotlib`：

```bash
pip install matplotlib
```

如果没有安装，会显示警告但不会影响任务执行：
```
⚠️  matplotlib 未安装，无法可视化
```

---

## 📋 完整使用示例

### 在StarDojo环境中启用自动保存

**步骤1**：设置环境变量

```powershell
# PowerShell
$env:SAVE_SUBTASK_GRAPH = "true"
$env:GRAPH_OUTPUT_DIR = "C:\Users\X\Desktop\StardewValley\stardojo\task_graphs"
```

**步骤2**：运行任务

```bash
python run_single_task_with_stats.py --task Farming_6
```

**步骤3**：查看保存的图

```
C:\Users\X\Desktop\StardewValley\stardojo\task_graphs\
  └── subtask_graph_xxx_1709875200.png
```

---

## 🔍 代码位置

### 核心实现

- **图构建**：`privacy_framework/core/subtask_graph.py`
  - `SubtaskGraph` 类
  - `visualize()` 方法（第121-162行）

- **自动保存逻辑**：`privacy_framework/integration/stardojo_task_manager.py`
  - `process_stardojo_task()` 方法（第208-220行）

### 关键代码片段

```python
# 自动保存子任务图（可选）
save_graph = os.getenv("SAVE_SUBTASK_GRAPH", "false").lower() == "true"
if save_graph:
    graph_output_dir = os.getenv("GRAPH_OUTPUT_DIR", "./task_graphs")
    os.makedirs(graph_output_dir, exist_ok=True)
    graph_path = os.path.join(
        graph_output_dir, 
        f"subtask_graph_{task.task_id}_{int(time.time())}.png"
    )
    try:
        graph.visualize(graph_path)
        logger.info(f"📊 子任务图已保存到: {graph_path}")
    except Exception as e:
        logger.warning(f"⚠️  子任务图保存失败: {e}")
```

---

## ✅ 总结

| 方式 | 是否自动 | 保存位置 | 启用方法 |
|------|---------|---------|---------|
| **默认** | ❌ 否 | 内存中 | - |
| **环境变量** | ✅ 是 | `./task_graphs/` | 设置 `SAVE_SUBTASK_GRAPH=true` |
| **手动调用** | ❌ 否 | 自定义 | 调用 `graph.visualize(path)` |

**推荐**：使用环境变量方式，简单方便，无需修改代码！

