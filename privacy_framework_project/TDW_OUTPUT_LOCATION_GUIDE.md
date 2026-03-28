# TDW 输出文件位置指南

## 📁 文件保存位置

### 1. TDW 实验结果（JSON、日志等）

**保存位置**：`C:\COELA\CoELA-master\CoELA-master\tdw_mat\{output_dir}_pf\`

**配置说明**：
- 在 `run_pf.py` 中设置：`"output_dir": "results_pf_debug"`
- 实际输出目录：`results_pf_debug_pf`（自动添加 `_pf` 后缀）
- **完整路径**：`C:\COELA\CoELA-master\CoELA-master\tdw_mat\results_pf_debug_pf\`

**包含的文件**：
- `result_episode_pf.json`：实验结果JSON（包含完成率、步数、时间、token等）
- `action_log.json`：动作日志
- 其他TDW环境生成的文件

### 2. 路径可视化文件

**保存位置**：`C:\cursor测试\privacy_framework_project\path_visualizations\`

**文件命名**：`tdw_{start_room}_{goal_room}_path_{index}_{timestamp}.txt`

**示例**：
```
path_visualizations/
  ├── tdw_Livingroom_Kitchen_path_0_1703123456789.txt
  ├── tdw_Livingroom_Kitchen_path_1_1703123456790.txt
  └── tdw_Livingroom_Kitchen_path_2_1703123456791.txt
```

### 3. 任务依赖图（AOE网图）

**保存位置**：`C:\cursor测试\privacy_framework_project\dependency_graphs\`

**文件命名**：
- `dependency_graph_{timestamp}.png`：任务依赖图
- `aoe_network_{timestamp}.png`：AOE网络图

**示例**：
```
dependency_graphs/
  ├── dependency_graph_1764296560.png
  ├── aoe_network_1764296560.png
  ├── dependency_graph_1764297589.png
  └── aoe_network_1764297589.png
```

## 🔍 如何查找文件

### 方法1：根据配置查找

```python
# run_pf.py 中的配置
"output_dir": "results_pf_debug"

# 实际输出目录
tdw_mat/results_pf_debug_pf/
```

### 方法2：查看日志

日志中会显示文件保存位置：
```
📊 任务依赖图已保存到: C:\cursor测试\privacy_framework_project\dependency_graphs\dependency_graph_1764296560.png
🗺️ 路径可视化文件已保存: path_visualizations/tdw_Livingroom_Kitchen_path_0_xxx.txt
```

### 方法3：检查目录结构

```bash
# TDW 结果目录（在 tdw_mat 下）
cd C:\COELA\CoELA-master\CoELA-master\tdw_mat
ls results_pf_debug_pf/

# 路径可视化（在项目根目录）
cd C:\cursor测试\privacy_framework_project
ls path_visualizations/

# 依赖图（在项目根目录）
ls dependency_graphs/
```

## ⚠️ 常见问题

### Q: 为什么输出目录是 `results_pf_debug_pf` 而不是 `results_pf_debug`？

A: 代码中自动添加了 `_pf` 后缀以区分PF模式和baseline模式：
```python
output_dir=config.output_dir + "_pf"  # results_pf_debug + "_pf"
```

### Q: 路径可视化文件在哪里？

A: 保存在项目根目录的 `path_visualizations/` 文件夹中。如果看不到，说明路径规划功能没有被触发（见性能优化部分）。

### Q: 为什么有些文件找不到？

A: 可能的原因：
1. 路径规划没有被触发（房间名称格式问题）
2. 任务执行失败，文件未生成
3. 文件保存在不同的工作目录

## 🚀 性能优化建议

从日志看，任务执行很慢的原因：

1. **每次决策都要完整走框架流程**（拆解→评估→执行→聚合）
2. **路径规划没有被触发**（房间名称格式不匹配）
3. **所有子任务都是local模式**，但仍然要走完整流程

**优化方向**：
- 修复房间名称格式匹配问题，启用路径规划
- 考虑缓存任务拆解结果
- 优化子任务执行流程

