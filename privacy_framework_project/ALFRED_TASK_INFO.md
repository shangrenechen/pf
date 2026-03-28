# ALFRED 任务信息说明

本文档详细说明 ALFRED 基准测试环境中的任务目录、数量、类型和具体内容。

---

## 📂 任务目录结构

### 数据根目录

ALFRED 的任务数据位于：

```
c:\ALFRED\alfred\data\json_2.1.0\
```

### 数据集分割目录

数据按以下目录组织：

```
json_2.1.0/
├── train/          # 训练集
├── valid_seen/     # 验证集（seen场景）
├── valid_unseen/   # 验证集（unseen场景）
├── tests_seen/     # 测试集（seen场景）
└── tests_unseen/   # 测试集（unseen场景）
```

### 运行任务的工作目录

使用框架运行任务时，**推荐在工作目录下运行**：

```bash
# 推荐：在项目根目录运行
cd C:\cursor测试\privacy_framework_project
python run_alfred_pf.py --eval_split valid_seen --data_path data/json_2.1.0
```

**注意**：代码会自动处理路径转换，如果 `ALFRED_ROOT` 环境变量已设置，会使用该路径。

---

## 📊 任务数量统计

根据数据目录统计，ALFRED 数据集包含以下任务数量：

| 数据集分割 | 任务数量 | 说明 |
|-----------|---------|------|
| **train** | **6,574** | 训练集，用于模型训练 |
| **valid_seen** | **251** | 验证集（seen场景），用于验证在已见过的场景上的表现 |
| **valid_unseen** | **255** | 验证集（unseen场景），用于验证在未见过的场景上的泛化能力 |
| **tests_seen** | **483** | 测试集（seen场景），用于最终评估 |
| **tests_unseen** | **488** | 测试集（unseen场景），用于评估泛化能力 |
| **总计** | **约 8,051** | 所有数据集的总任务数 |

### 任务文件结构

每个任务是一个 JSON 文件，位于类似以下路径：

```
json_2.1.0/valid_seen/task_type-object-receptacle-sceneNum/trial_ID/traj_data.json
```

例如：
```
json_2.1.0/valid_seen/pick_two_obj_and_place-Watch-None-Dresser-205/trial_T20190907_182211_592010/traj_data.json
```

---

## 🎯 任务类型（7种）

ALFRED 包含 7 种不同的任务类型，涵盖家庭日常任务：

### 1. `pick_and_place_simple`
**简单抓取和放置**
- **描述**：抓取一个物体并放置到目标容器中
- **示例**："Put the apple in the basket"
- **难度**：⭐ 简单

### 2. `pick_clean_then_place_in_recep`
**清洁后放置**
- **描述**：先清洁物体，然后放置到目标容器中
- **示例**："Clean the mug and put it in the cupboard"
- **难度**：⭐⭐⭐ 中等（需要多步骤）

### 3. `pick_heat_then_place_in_recep`
**加热后放置**
- **描述**：先加热物体（如使用微波炉），然后放置到目标容器中
- **示例**："Heat the hot dog in the microwave and put it in the refrigerator"
- **难度**：⭐⭐⭐ 中等（需要操作电器）

### 4. `pick_cool_then_place_in_recep`
**冷却后放置**
- **描述**：先冷却物体（如使用冰箱），然后放置到目标容器中
- **示例**："Cool the apple in the refrigerator and put it on the table"
- **难度**：⭐⭐⭐ 中等（需要操作电器）

### 5. `pick_two_obj_and_place`
**抓取两个物体并放置**
- **描述**：抓取两个相同的物体，然后放置到目标位置
- **示例**："Put two watches on the tv stand"、"Put two toilet papers on the toilet"
- **难度**：⭐⭐⭐ 中等（需要多次抓取）

### 6. `look_at_obj_in_light`
**在光照下观察物体**
- **描述**：打开光源（如台灯），然后在光照下观察物体
- **示例**："Examine a clock using the light of a lamp"
- **难度**：⭐⭐ 中等（需要操作开关）

### 7. `pick_and_place_with_movable_recep`
**使用可移动容器放置**
- **描述**：使用可移动的容器（如盘子）来放置物体
- **示例**："Put the apple on a plate and move the plate to the table"
- **难度**：⭐⭐⭐⭐ 较难（需要操作可移动容器）

---

## 📝 任务具体内容示例

### 示例任务 1：简单抓取放置

```json
{
  "task_id": "trial_xxxxx",
  "task_type": "pick_and_place_simple",
  "turk_annotations": {
    "anns": [{
      "task_desc": "Put the hot dog from the microwave into the refrigerator.",
      "high_descs": [
        "Go to the microwave",
        "Open the microwave",
        "Pick up the hot dog",
        "Go to the refrigerator",
        "Open the refrigerator",
        "Put the hot dog in the refrigerator"
      ]
    }]
  },
  "pddl_params": {
    "object_target": "HotDog",
    "parent_target": "Refrigerator",
    "mrecep_target": "",
    "toggle_target": ""
  }
}
```

### 示例任务 2：两个物体放置

```json
{
  "task_id": "trial_xxxxx",
  "task_type": "pick_two_obj_and_place",
  "turk_annotations": {
    "anns": [{
      "task_desc": "Put two watches on the tv stand.",
      "high_descs": [
        "Go to the table",
        "Pick up the first watch",
        "Go to the TV stand",
        "Put the watch on the TV stand",
        "Go back to the table",
        "Pick up the second watch",
        "Go to the TV stand",
        "Put the second watch on the TV stand"
      ]
    }]
  }
}
```

### 示例任务 3：加热后放置

```json
{
  "task_id": "trial_xxxxx",
  "task_type": "pick_heat_then_place_in_recep",
  "turk_annotations": {
    "anns": [{
      "task_desc": "Heat the bread in the microwave and put it in the refrigerator.",
      "high_descs": [
        "Go to the counter",
        "Pick up the bread",
        "Go to the microwave",
        "Open the microwave",
        "Put the bread in the microwave",
        "Close the microwave",
        "Turn on the microwave",
        "Wait for the bread to heat",
        "Open the microwave",
        "Pick up the hot bread",
        "Go to the refrigerator",
        "Open the refrigerator",
        "Put the bread in the refrigerator"
      ]
    }]
  }
}
```

---

## 🔍 任务特点

### 1. 多步骤组合任务
- 每个任务通常包含 3-15 个步骤
- 需要按顺序执行多个动作

### 2. 状态变化
- 涉及不可逆的状态变化（如加热、清洁）
- 需要理解物体的状态变化

### 3. 部分可观察性
- Agent 只能看到第一人称视角
- 需要探索环境来找到目标物体

### 4. 长序列执行
- 最长可达 1000 步
- 需要长期规划和执行

### 5. 多样的场景
- **Seen 场景**：训练时见过的场景
- **Unseen 场景**：未见过的场景（测试泛化能力）

---

## 🚀 使用框架运行任务

### 运行特定数据集

```bash
# 运行验证集（seen场景）- 251个任务
python run_alfred_pf.py --eval_split valid_seen --data_path data/json_2.1.0

# 运行验证集（unseen场景）- 255个任务
python run_alfred_pf.py --eval_split valid_unseen --data_path data/json_2.1.0

# 运行测试集（seen场景）- 483个任务
python run_alfred_pf.py --eval_split tests_seen --data_path data/json_2.1.0
```

### 限制任务数量（用于测试）

默认代码会限制只运行前 10 个任务，可以在 `alfred_executor.py` 中修改：

```python
# 在 _load_tasks 方法中
max_tasks = 10  # 修改为你想要的数量
json_files = json_files[:max_tasks]
```

### 运行单个任务（用于调试）

```python
from privacy_framework.integration.alfred_agent import ALFREDAgent
import json

# 加载单个任务文件
task_file = "c:/ALFRED/alfred/data/json_2.1.0/valid_seen/.../traj_data.json"
with open(task_file, "r") as f:
    task_data = json.load(f)

# 创建Agent并运行
agent = ALFREDAgent({"model": "gpt-4", "decomposer_mode": "llm"})
agent.set_task(task_data)
# ... 执行循环
```

---

## 📈 评估指标

ALFRED 使用以下标准指标评估任务完成情况：

1. **Success Rate (SR)**: 任务完成率
   - 任务目标是否完全满足

2. **Goal Condition Success Rate (GC)**: 目标条件满足率
   - 部分目标条件的完成情况

3. **SPL (Success Weighted by Path Length)**: 路径加权成功率
   - 考虑路径长度的成功率

4. **Path Length**: 路径长度
   - 实际执行步数 vs 专家演示步数

---

## 📚 参考资源

- **ALFRED 论文**: [Action Learning From Realistic Environments and Directives](https://arxiv.org/abs/1912.01734)
- **ALFRED 官网**: [askforalfred.com](https://askforalfred.com)
- **ALFRED GitHub**: [github.com/askforalfred/alfred](https://github.com/askforalfred/alfred)
- **数据集文档**: `c:\ALFRED\alfred\data\README.md`

---

**文档版本**: v1.0  
**创建日期**: 2025-12-23

