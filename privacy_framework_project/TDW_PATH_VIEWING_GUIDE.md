# TDW 路径查看指南

## 在哪里可以看到生成的路径？

生成的路径信息可以在以下几个地方查看：

### 1. 📋 控制台日志输出（最直接）

运行 `run_pf.py` 时，路径信息会直接输出到控制台：

```
🧭 生成路径: Livingroom (0, 0) -> Kitchen (10, 0)
✅ 成功生成 3 条路径候选
📊 路径详情 (Livingroom -> Kitchen):
   路径1: 10步, 0次转弯, 总代价=10.00, 策略=axis_combo, 起始方向=向右
   路径2: 10步, 0次转弯, 总代价=10.00, 策略=axis_combo, 起始方向=向上
   路径3: 10步, 9次转弯, 总代价=19.00, 策略=axis_combo, 起始方向=向右
✅ 为动作 'go to Kitchen' 生成了 3 条路径候选
🗺️ 路径可视化文件已保存: path_visualizations/tdw_Livingroom_Kitchen_path_0_xxx.txt, ...
```

**日志级别**：
- `INFO` 级别：显示路径摘要（步数、转弯次数、代价）
- `DEBUG` 级别：显示详细移动序列

**如何查看**：
- 直接运行脚本，路径信息会自动输出
- 如果使用日志文件，检查日志文件中的 `INFO` 级别日志

### 2. 🗺️ 路径可视化文件（ASCII文本）

路径可视化文件保存在 `path_visualizations/` 目录下：

**文件命名格式**：
```
path_visualizations/tdw_{start_room}_{goal_room}_path_{index}_{timestamp}.txt
```

**示例文件名**：
```
path_visualizations/tdw_Livingroom_Kitchen_path_0_1703123456789.txt
path_visualizations/tdw_Livingroom_Kitchen_path_1_1703123456790.txt
path_visualizations/tdw_Livingroom_Kitchen_path_2_1703123456791.txt
```

**文件内容示例**：
```
# Path 0 steps=10
..........G
...........
...........
...........
S..........
```

**符号说明**：
- `S`：起点（Start）
- `G`：终点（Goal）
- `0-9`：路径行进顺序
- `.`：可走区域

**如何查看**：
```bash
# 查看所有路径文件
ls path_visualizations/

# 查看特定路径
cat path_visualizations/tdw_Livingroom_Kitchen_path_0_*.txt
```

### 3. 📝 LLM Prompt 中的路径信息

路径信息也会包含在发送给LLM的prompt中，LLM可以看到并选择：

```
📊 路径规划信息（部分动作包含多条路径候选）:

动作: go to Kitchen
  共有 3 条路径候选:
  路径1:
    - 步数: 10
    - 转弯次数: 0
    - 总代价: 10.00
    - 起始方向: 向右
    - 可视化文件: path_visualizations/tdw_Livingroom_Kitchen_path_0_xxx.txt
  路径2:
    - 步数: 10
    - 转弯次数: 0
    - 总代价: 10.00
    - 起始方向: 向上
  路径3:
    - 步数: 10
    - 转弯次数: 9
    - 总代价: 19.00
    - 起始方向: 向右
  请选择最优路径（推荐：步数少、转弯少的路径）
```

**注意**：这部分信息是给LLM看的，用于路径选择决策。

### 4. 🔍 代码中的路径数据

路径候选数据存储在 `PFDecisionMaker.current_path_candidates` 中：

```python
# 在代码中访问路径数据
decision_maker = agent.decision_maker
for action, candidates in decision_maker.current_path_candidates.items():
    print(f"动作: {action}")
    for i, cand in enumerate(candidates):
        print(f"  路径{i+1}: {len(cand.moves)}步, 代价={cand.cost}")
```

## 查看路径的完整示例

### 运行脚本
```bash
python run_pf.py
```

### 控制台输出示例
```
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates - 🧭 生成路径: Livingroom (0, 0) -> Kitchen (10, 0)
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates - ✅ 成功生成 3 条路径候选
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates - 📊 路径详情 (Livingroom -> Kitchen):
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates -    路径1: 10步, 0次转弯, 总代价=10.00, 策略=axis_combo, 起始方向=向右
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates -    路径2: 10步, 0次转弯, 总代价=10.00, 策略=axis_combo, 起始方向=向上
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates -    路径3: 10步, 9次转弯, 总代价=19.00, 策略=axis_combo, 起始方向=向右
2025-01-28 10:00:00 | INFO | PFDecisionMaker._generate_path_candidates - 🗺️ 路径可视化文件已保存: path_visualizations/tdw_Livingroom_Kitchen_path_0_1703123456789.txt, path_visualizations/tdw_Livingroom_Kitchen_path_1_1703123456790.txt, path_visualizations/tdw_Livingroom_Kitchen_path_2_1703123456791.txt
```

### 查看可视化文件
```bash
# 进入路径可视化目录
cd path_visualizations

# 列出所有文件
ls -la

# 查看第一条路径
cat tdw_Livingroom_Kitchen_path_0_*.txt
```

## 路径信息说明

每条路径包含以下信息：

1. **步数**：路径包含的移动步数
2. **转弯次数**：路径中方向改变的次数（转弯越多，代价越高）
3. **总代价**：路径的综合代价（步数 + 转弯惩罚）
4. **策略**：生成路径使用的策略（如 `axis_combo`）
5. **起始方向**：路径的第一步移动方向
6. **可视化文件**：ASCII文本可视化文件路径

## 常见问题

### Q: 为什么看不到路径信息？
A: 检查以下几点：
1. 确保日志级别设置为 `INFO` 或更低
2. 确保有导航动作（"go to {room}"）被触发
3. 检查 `path_visualizations/` 目录是否存在

### Q: 可视化文件在哪里？
A: 默认保存在 `path_visualizations/` 目录（相对于运行脚本的目录）

### Q: 如何修改可视化文件保存位置？
A: 在 `PFDecisionMaker.__init__()` 中修改：
```python
self.path_visualizer = PathVisualizer(output_dir=Path("your_custom_path"))
```

### Q: 如何查看更详细的路径信息？
A: 设置日志级别为 `DEBUG`：
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 总结

**最方便的查看方式**：
1. ✅ **控制台日志**：直接运行脚本即可看到
2. ✅ **可视化文件**：查看 `path_visualizations/` 目录下的 `.txt` 文件

**推荐工作流程**：
1. 运行脚本，观察控制台输出
2. 如果路径选择有问题，查看可视化文件了解路径细节
3. 根据路径信息调整房间布局或路径生成策略

