# ALFRED Leaderboard 对比指南

本文档说明如何将你的框架测试结果与 ALFRED Leaderboard 上的顶级方法进行对比。

---

## 📊 Leaderboard 最新排名（参考数据）

根据 ALFRED Leaderboard（截至 2025年），Top 3 方法：

### Rank 1: GRL (Anonymous until acceptance)
- **Unseen Success Rate**: 0.6852 (68.52%)
- **Seen Success Rate**: 0.6771 (67.71%)
- **Unseen PLWSR**: 0.4547
- **Unseen GC**: 0.7576
- **Unseen PLW GC Success Rate**: 0.4866
- **状态**: 论文待发表（Anonymous until acceptance）
- **日期**: 07/10/2025

### Rank 2: EPO (Anonymous until acceptance)
- **Unseen Success Rate**: 0.6235 (62.35%)
- **Seen Success Rate**: 0.6479 (64.79%)
- **Unseen PLWSR**: 0.5199
- **Unseen GC**: 0.6752
- **Unseen PLW GC Success Rate**: 0.6415
- **日期**: 02/02/2024

### Rank 3: RoboGPT (Anonymous until paper submission)
- **Unseen Success Rate**: 0.6200 (62.00%)
- **Seen Success Rate**: 0.5992 (59.92%)
- **Unseen PLWSR**: 0.3361
- **Unseen GC**: 0.7209
- **Unseen PLW GC Success Rate**: 0.3866
- **日期**: 12/24/2023

### Human Performance（人类表现基准）
- **Unseen Success Rate**: 0.9100 (91.00%)
- **Unseen PLWSR**: 0.8580
- **Unseen GC**: 0.9450
- **Unseen PLW GC Success Rate**: 0.8760

---

## 🔍 查找顶级方法的信息

### 方法 1: 查看 ALFRED README

ALFRED 官方 README 中列出了 SOTA 模型：

访问：`c:\ALFRED\alfred\README.md` 或 [GitHub](https://github.com/askforalfred/alfred)

包含的方法（截至 README 更新时间）：
- **CAPEAM** (Context-Aware Planning and Environment-Aware Memory)
- **MCR** (Multi-Level Compositional Reasoning)
- **ABP** (Agent with the Big Picture)
- **FILM** (Following Instructions in Language with Modular Methods)
- **HLSM** (Persistent Spatial Semantic Representation)
- **HiTUT** (Hierarchical Task Learning from Language Instructions)
- **E.T.** (Episodic Transformer)
- **MOCA** (Modular Object-Centric Approach)
- **Embodied BERT**

### 方法 2: 查看 Leaderboard 网站

访问：https://askforalfred.com/leaderboard/

可以看到：
- 所有提交的结果
- 详细的性能指标
- 提交日期和作者信息（如果公开）

**注意**：如果显示 "Anonymous until acceptance"，说明论文还在审稿中，代码和论文暂时不公开。

### 方法 3: 搜索相关论文

使用以下关键词搜索：

1. **GRL**: 可能代表 "Graph Reinforcement Learning" 或其他缩写
   - 搜索: "GRL ALFRED benchmark" 或 "ALFRED graph reinforcement learning"
   
2. **EPO**: 
   - 搜索: "EPO ALFRED" 或 "ALFRED episodic planning optimization"

3. **RoboGPT**:
   - 搜索: "RoboGPT ALFRED" 或 "GPT ALFRED robot"

### 方法 4: GitHub 搜索

在 GitHub 搜索相关仓库：

```bash
# 搜索 ALFRED 相关的项目
site:github.com ALFRED benchmark
site:github.com ALFRED implementation
site:github.com ALFRED SOTA
```

---

## 📈 生成符合 Leaderboard 格式的结果

### 1. 使用框架运行评估

```bash
python run_alfred_pf.py \
    --mode pf \
    --eval_split tests_unseen \
    --model gpt-4 \
    --decomposer_mode llm \
    --output_dir results_alfred_pf_leaderboard
```

### 2. 转换结果为 Leaderboard 格式

ALFRED Leaderboard 需要特定格式的 JSON 文件。你的框架执行器已经生成了结果，但可能需要调整格式。

创建转换脚本：

```python
# convert_to_leaderboard_format.py
import json
from pathlib import Path

def convert_results(framework_results_path, output_path):
    """
    将框架结果转换为 ALFRED Leaderboard 格式
    """
    with open(framework_results_path, 'r') as f:
        framework_results = json.load(f)
    
    # Leaderboard 格式（参考 ALFRED 官方评估脚本的输出格式）
    leaderboard_results = []
    
    for result in framework_results:
        leaderboard_entry = {
            "trial": result.get("task_id", ""),
            "type": result.get("task_type", ""),
            "repeat_idx": result.get("repeat_idx", 0),
            "goal_instr": result.get("goal_instr", ""),
            "completed_goal_conditions": result.get("completed_goal_conditions", 0),
            "total_goal_conditions": result.get("total_goal_conditions", 1),
            "goal_condition_success": result.get("goal_condition_success_rate", 0.0),
            "success_spl": result.get("success_spl", 0.0),
            "path_len_weighted_success_spl": result.get("path_length_weighted_success_spl", 0.0),
            "goal_condition_spl": result.get("goal_condition_spl", 0.0),
            "path_len_weighted_goal_condition_spl": result.get("path_length_weighted_goal_condition_spl", 0.0),
            "path_len_weight": result.get("expert_path_length", 0),
            "reward": result.get("reward", 0.0),
        }
        leaderboard_results.append(leaderboard_entry)
    
    # 保存
    with open(output_path, 'w') as f:
        json.dump(leaderboard_results, f, indent=2)
    
    print(f"✅ 结果已转换为 Leaderboard 格式: {output_path}")
    return output_path

if __name__ == "__main__":
    framework_results = "results_alfred_pf/task_results_xxxxx.json"
    output = "leaderboard_submission.json"
    convert_results(framework_results, output)
```

### 3. 使用 ALFRED 官方评估脚本格式

更推荐的方法是直接使用 ALFRED 官方的评估脚本格式，这样可以确保完全兼容。

参考 `c:\ALFRED\alfred\models\eval\eval_task.py` 的输出格式。

---

## 📊 对比指标说明

### 核心指标

1. **Success Rate (SR)**
   - 任务完全成功的比例
   - 你的目标：超过基线（~5%）或接近 SOTA（~68%）

2. **Goal Condition Success (GC)**
   - 目标条件满足率
   - SOTA: ~75% (Unseen)

3. **Path Length Weighted Success Rate (PLWSR)**
   - 考虑路径长度的成功率
   - 不仅完成，还要高效
   - SOTA: ~45-52% (Unseen)

4. **Path Length Weighted Goal Condition Success Rate**
   - 考虑路径长度的目标条件成功率
   - SOTA: ~48-64% (Unseen)

### 对比表格模板

| 方法 | Unseen SR | Unseen PLWSR | Unseen GC | Unseen PLW GC | 备注 |
|------|-----------|--------------|-----------|---------------|------|
| **Human** | 91.00% | 85.80% | 94.50% | 87.60% | 人类基准 |
| **GRL** (Rank 1) | 68.52% | 45.47% | 75.76% | 48.66% | 当前SOTA |
| **EPO** (Rank 2) | 62.35% | 51.99% | 67.52% | 64.15% | - |
| **RoboGPT** (Rank 3) | 62.00% | 33.61% | 72.09% | 38.66% | - |
| **Baseline** | ~4-5% | ~2-3% | ~3-4% | ~2-3% | Seq2Seq+PM |
| **你的框架** | ? | ? | ? | ? | 待测试 |

---

## 🎯 推荐对比流程

### 步骤 1: 运行框架评估

```bash
# 运行 Unseen 测试集（与 Leaderboard 对比）
python run_alfred_pf.py \
    --mode pf \
    --eval_split tests_unseen \
    --model gpt-4 \
    --decomposer_mode llm \
    --max_steps 1000 \
    --output_dir results_pf_tests_unseen
```

### 步骤 2: 计算指标

使用框架的结果文件，计算以下指标：

```python
# 从结果文件计算指标
results = load_results("results_pf_tests_unseen/task_results_xxx.json")

metrics = {
    "unseen_success_rate": calculate_success_rate(results),
    "unseen_plwsr": calculate_plwsr(results),
    "unseen_gc": calculate_gc(results),
    "unseen_plw_gc": calculate_plw_gc(results),
}
```

### 步骤 3: 生成对比报告

```python
# 创建对比报告
leaderboard_baselines = {
    "GRL": {"unseen_sr": 0.6852, "unseen_plwsr": 0.4547, ...},
    "EPO": {"unseen_sr": 0.6235, "unseen_plwsr": 0.5199, ...},
    "Baseline": {"unseen_sr": 0.05, "unseen_plwsr": 0.03, ...},
}

your_results = {
    "unseen_sr": 0.xx,
    "unseen_plwsr": 0.xx,
    ...
}

# 生成对比表格
generate_comparison_table(leaderboard_baselines, your_results)
```

### 步骤 4: 分析差异

- **如果超过 SOTA**: 分析哪些方面做得好
- **如果低于 SOTA**: 分析差距，找出改进方向
- **如果接近 Baseline**: 需要大幅改进

---

## 📝 提交到 Leaderboard（可选）

如果你想将结果提交到 ALFRED Leaderboard：

1. **生成结果文件**（符合 Leaderboard 格式）
2. **发送到**: askforalfred@googlegroups.com
3. **通过 Google Drive/Dropbox 提供下载链接**

**注意**：根据 ALFRED README，Leaderboard 已于 2025年4月停止更新，但仍可能收到反馈。

---

## 🔗 有用的资源

1. **ALFRED Leaderboard**: https://askforalfred.com/leaderboard/
2. **ALFRED GitHub**: https://github.com/askforalfred/alfred
3. **ALFRED 论文**: https://arxiv.org/abs/1912.01734
4. **ALFRED SOTA 模型列表**: 见 README.md

---

## 💡 建议

由于排名第一的 GRL 方法目前是 "Anonymous until acceptance"（待发表），代码和论文暂时不公开。

**建议对比策略**：

1. **先与基线对比**：确保超过基线（~5%）
2. **再与已公开的 SOTA 方法对比**：如 FILM, MOCA 等（README 中列出的方法，通常有 GitHub 链接）
3. **分析指标差异**：关注哪些指标有差距，针对性改进
4. **持续跟踪**：等 GRL 论文发表后，再详细对比

---

**文档版本**: v1.0  
**创建日期**: 2025-12-23  
**最后更新**: 2025-12-23

