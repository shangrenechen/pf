# TDW 路径规划集成说明

## 概述

已成功将路径规划功能集成到TDW环境中。现在框架可以为导航动作（"go to room"）生成多条路径候选，并让LLM选择最优路径。

## 实现的功能

### 1. TDW坐标映射器 (`tdw_coordinate_mapper.py`)

- **功能**：将TDW房间名称映射为2D坐标
- **默认布局**：
  - Livingroom: (0, 0) - 原点
  - Kitchen: (10, 0) - 右侧
  - Bedroom: (0, 10) - 上方
  - Office: (10, 10) - 右上
  - Bathroom: (-10, 0) - 左侧
  - Diningroom: (0, -10) - 下方
- **特性**：
  - 支持自定义房间布局
  - 自动推断未知房间坐标
  - 支持部分匹配和大小写不敏感匹配

### 2. 路径生成 (`PFDecisionMaker._generate_path_candidates`)

- **触发条件**：当检测到导航动作（"go to {room}"）时
- **生成策略**：使用 `PathPlanner.generate_candidates()` 生成3条路径候选
- **算法**：曼哈顿距离组合策略（因为TDW没有精确网格）
  - 路径1：X轴优先（先水平移动，再垂直移动）
  - 路径2：Y轴优先（先垂直移动，再水平移动）
  - 路径3：交替移动（X和Y交替）

### 3. LLM路径选择

- **路径信息展示**：在prompt中包含每条路径的详细信息
  - 步数
  - 转弯次数
  - 总代价
  - 起始方向
- **选择方式**：
  - 显式选择：LLM可以指定"路径1"、"路径2"等
  - 隐式选择：LLM可以描述"最短路径"、"最少转弯"等特征
- **自动优化**：如果LLM未明确选择，框架会自动选择最优路径（步数最少）

## 执行流程

```
1. PFDecisionMaker.run() 被调用
   ↓
2. _get_available_actions() 生成可用动作列表
   ↓
3. 检测到导航动作（"go to {room}"）
   ↓
4. _generate_path_candidates() 生成多条路径
   - 获取房间坐标（从TdwCoordinateMapper）
   - 调用PathPlanner.generate_candidates()
   - 存储路径候选到 self.current_path_candidates
   ↓
5. _build_path_info_text() 构建路径信息文本
   ↓
6. 将路径信息添加到task_description中
   ↓
7. TaskManager.process_task() 调用LLM
   ↓
8. LLM分析路径信息，选择最优路径
   ↓
9. _extract_action_from_result() 提取动作和路径选择
   ↓
10. 返回选中的动作
```

## 使用示例

### 场景：从Livingroom导航到Kitchen

1. **路径生成**：
   ```
   路径1: 10步 (X轴优先: → → → → → → → → → →)
   路径2: 10步 (Y轴优先: 无垂直移动，直接水平)
   路径3: 10步 (交替: → ↑ → ↑ → ↑ → ↑ → ↑ →)
   ```

2. **LLM选择**：
   ```
   LLM分析：
   - 路径1和路径2步数相同，但路径2更直接
   - 路径3转弯较多，不推荐
   - 选择：路径2（最少转弯）
   ```

3. **执行**：
   ```
   执行动作: "go to Kitchen"
   使用路径: 路径2（10步，0次转弯）
   ```

## 配置选项

### 修改路径数量

在 `PFDecisionMaker.__init__()` 中：
```python
self.path_planner = PathPlanner(default_k=3)  # 改为其他数字，如5
```

### 自定义房间布局

在 `PFDecisionMaker.__init__()` 中：
```python
custom_layout = {
    "Livingroom": (0, 0),
    "Kitchen": (15, 0),  # 自定义坐标
    # ...
}
self.coordinate_mapper = TdwCoordinateMapper(custom_layout=custom_layout)
```

## 日志输出

路径规划相关的日志：
- `🧭 生成路径: {start_room} ({start_coord}) -> {goal_room} ({goal_coord})`
- `✅ 成功生成 {n} 条路径候选`
- `✅ 为动作 '{action}' 生成了 {n} 条路径候选`
- `✅ LLM选择了路径: {path_index}`

## 注意事项

1. **坐标系统**：TDW环境没有精确的网格坐标，使用简化的坐标系统。如果实际房间布局与默认布局不同，建议自定义布局。

2. **路径策略**：当前使用曼哈顿距离策略（无网格回退）。如果未来TDW提供网格数据，可以切换到A*算法。

3. **路径选择**：如果LLM未明确选择路径，框架会自动选择步数最少的路径。

4. **性能**：路径生成是轻量级操作，不会显著影响决策时间。

## 未来改进

1. **网格数据支持**：如果TDW环境提供网格数据，可以切换到A*算法，生成更精确的路径。

2. **路径可视化**：可以添加路径可视化功能，帮助调试和理解路径选择。

3. **路径缓存**：对于相同的房间对，可以缓存路径候选，避免重复计算。

4. **动态调整**：根据实际执行结果，动态调整路径权重（如某些路径经常失败，降低其优先级）。

