# PathVisualizer PNG 渲染与框架优化

## 📋 更新概述

本次更新解决了三个关键问题：
1. **PathVisualizer 新增 PNG 渲染功能**
2. **路径生成失败诊断增强**
3. **依赖图生成优化（避免重复）**

---

## 1. ✅ PathVisualizer PNG 渲染功能

### 新增功能

`PathVisualizer` 现在支持两种渲染模式：
- **PNG 渲染**（默认，如果 matplotlib 可用）
- **ASCII 渲染**（回退方案）

### 使用方法

```python
from privacy_framework.integration.path_planner import PathVisualizer

# 默认使用 PNG（如果 matplotlib 可用）
visualizer = PathVisualizer(prefer_png=True)

# 渲染路径（自动选择 PNG 或 ASCII）
viz_files = visualizer.render(start, goal, candidates, task_tag="nav", grid=grid_map)

# 或明确指定格式
png_files = visualizer.render_png(start, goal, candidates, task_tag="nav", grid=grid_map)
ascii_files = visualizer.render_ascii(start, goal, candidates, task_tag="nav")
```

### PNG 渲染特性

- **网格可视化**：如果提供网格数据，会显示障碍物（灰色）和可通行区域（浅灰色）
- **路径标注**：
  - 🟢 绿色圆圈 + "S"：起点
  - 🔴 红色圆圈 + "G"：终点
  - 🔵 蓝色圆圈 + 数字：路径中间点（按顺序编号）
  - 蓝色箭头：路径方向
- **路径信息**：标题显示路径索引、步数、转弯次数
- **坐标系统**：自动匹配游戏坐标系（Y 轴向下）

### 输出文件

- **PNG 格式**：`{tag}_path_{index}_{timestamp}.png`
- **ASCII 格式**：`{tag}_path_{index}_{timestamp}.txt`（回退时使用）

### 依赖要求

```bash
pip install matplotlib  # 已在 requirements.txt 中
```

如果 matplotlib 不可用，会自动回退到 ASCII 渲染。

---

## 2. ✅ 路径生成失败诊断增强

### 问题诊断

现在当路径生成失败时，会输出详细的诊断信息：

```
❌ 路径生成失败：缺少起点坐标 (subtask: 进入动物建筑)
   📍 起点原始值: None
   📍 metadata.start_position: None
   📍 metadata.player_position: None
   💡 可能原因: 1) 观察数据未包含玩家位置 2) 坐标格式错误 3) 配置注入失败
```

### 诊断信息包括

1. **起点缺失诊断**：
   - 原始值
   - `start_position` 和 `player_position` 的值
   - 可能原因提示

2. **目标缺失诊断**：
   - `target_position` 和 `target_positions` 的值
   - 可能原因提示

3. **PathPlanner 失败诊断**：
   - 起点、目标、策略、网格状态
   - 可能原因提示

### 日志级别

- **ERROR**：路径生成失败（关键问题）
- **WARNING**：回退策略或部分失败
- **INFO**：成功生成路径
- **DEBUG**：详细诊断信息

---

## 3. ✅ 依赖图生成优化

### 问题

之前每次任务执行都会生成新的依赖图，导致 `dependency_graphs/` 文件夹中积累大量文件。

### 解决方案

添加了环境变量控制，避免重复生成：

#### 环境变量

1. **`SAVE_SUBTASK_GRAPH`**（默认：`false`）
   - 控制是否保存依赖图
   - 值：`true`/`1`/`yes` 启用，其他值禁用

2. **`GRAPH_OUTPUT_DIR`**（默认：`./dependency_graphs`）
   - 控制依赖图保存路径

3. **`GRAPH_OVERWRITE`**（默认：`false`）
   - 控制是否覆盖旧文件
   - `true`：相同任务ID只保留一个文件（覆盖模式）
   - `false`：每次生成新文件（时间戳模式）

### 使用示例

#### 禁用依赖图保存（默认）

```bash
# 不设置环境变量，或设置为 false
# 依赖图不会保存，避免重复生成
```

#### 启用依赖图保存（覆盖模式）

```powershell
# PowerShell
$env:SAVE_SUBTASK_GRAPH = "true"
$env:GRAPH_OVERWRITE = "true"
$env:GRAPH_OUTPUT_DIR = "C:\path\to\graphs"
```

```bash
# Linux/Mac
export SAVE_SUBTASK_GRAPH=true
export GRAPH_OVERWRITE=true
export GRAPH_OUTPUT_DIR=/path/to/graphs
```

#### 启用依赖图保存（时间戳模式）

```powershell
# PowerShell
$env:SAVE_SUBTASK_GRAPH = "true"
$env:GRAPH_OVERWRITE = "false"  # 或省略
```

### 文件命名

- **覆盖模式**：`aoe_network_{task_id}.png`
- **时间戳模式**：`aoe_network_{task_id}_{timestamp}.png`

---

## 📊 更新总结

| 功能 | 状态 | 说明 |
|------|------|------|
| PNG 渲染 | ✅ 完成 | 支持 matplotlib 渲染，自动回退到 ASCII |
| 路径诊断 | ✅ 完成 | 详细的错误信息和可能原因提示 |
| 依赖图控制 | ✅ 完成 | 环境变量控制，避免重复生成 |

---

## 🔧 代码变更

### 修改的文件

1. **`privacy_framework/integration/path_planner.py`**
   - 新增 `render_png()` 方法
   - 新增 `render()` 方法（自动选择格式）
   - 保留 `render_ascii()` 方法（向后兼容）

2. **`privacy_framework/integration/game_action_executor.py`**
   - 更新 `PathVisualizer` 初始化（默认 `prefer_png=True`）
   - 更新 `_build_navigation_plan()` 使用 `render()` 方法
   - 增强路径生成失败的诊断日志

3. **`privacy_framework/integration/stardojo_task_manager.py`**
   - 添加环境变量检查（`SAVE_SUBTASK_GRAPH`）
   - 添加覆盖模式控制（`GRAPH_OVERWRITE`）
   - 优化文件命名逻辑

---

## 🚀 使用建议

### 路径可视化

1. **确保 matplotlib 已安装**：
   ```bash
   pip install matplotlib
   ```

2. **路径会自动渲染为 PNG**（如果 matplotlib 可用）

3. **查看路径可视化文件**：
   - 位置：`path_visualizations/` 文件夹
   - 格式：PNG 图片（或 ASCII 文本，如果 matplotlib 不可用）

### 依赖图管理

1. **默认不保存**（避免重复生成）
2. **需要时启用**：设置 `SAVE_SUBTASK_GRAPH=true`
3. **推荐使用覆盖模式**：设置 `GRAPH_OVERWRITE=true`，避免积累过多文件

---

## 📝 注意事项

1. **PNG 渲染需要 matplotlib**：如果未安装，会自动回退到 ASCII
2. **依赖图默认不保存**：需要显式启用 `SAVE_SUBTASK_GRAPH=true`
3. **路径诊断信息**：在 DEBUG 级别会显示更详细的信息

---

## ✅ 测试建议

1. **测试 PNG 渲染**：
   ```python
   # 运行任务，检查 path_visualizations/ 文件夹
   # 应该看到 .png 文件（如果 matplotlib 可用）
   ```

2. **测试路径诊断**：
   ```python
   # 运行任务，查看日志中的路径生成信息
   # 如果失败，应该看到详细的诊断信息
   ```

3. **测试依赖图控制**：
   ```bash
   # 不设置环境变量：应该不保存依赖图
   # 设置 SAVE_SUBTASK_GRAPH=true：应该保存依赖图
   # 设置 GRAPH_OVERWRITE=true：应该覆盖旧文件
   ```

