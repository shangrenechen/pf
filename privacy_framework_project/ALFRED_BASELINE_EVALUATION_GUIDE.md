# ALFRED 基线评估与对比指南

## 📋 概述

本文档说明如何运行 ALFRED 的**基线模型**，以便与你的框架进行性能对比。

## 🔍 ALFRED 基线模型信息

根据 [ALFRED 论文](https://arxiv.org/abs/1912.01734) 和代码：

### 基线模型：Seq2Seq + Progress Monitor

**模型架构**：
- 基于视觉-语言导航任务的 seq2seq 模型
- 使用 ResNet 提取图像特征
- 编码器-解码器架构，将指令和观察映射到动作序列
- 包含 Progress Monitor (PM) 辅助损失函数

**性能表现**（论文中报告）：
- **整体成功率**：< 5%
- **子目标成功率**：稍好，但仍然有限
- **结论**：基线模型在复杂任务上表现很差，说明 ALFRED 任务的挑战性

### 评估指标

ALFRED 使用以下指标评估模型性能：

| 指标 | 说明 | 计算公式 |
|------|------|----------|
| **Success Rate** | 任务完成率 | 完成的任务数 / 总任务数 |
| **Goal Condition Success** | 目标条件满足率 | 满足所有目标条件的任务数 / 总任务数 |
| **Path Length (PL)** | 路径长度 | 执行的动作步骤数 |
| **Success Weighted by Path Length (SPL)** | 成功率加权路径长度 | Success × (Expert PL / Agent PL) |
| **Subgoal Success Rate** | 子目标成功率 | 各子目标类型（Goto, Pickup, Put, etc.）的成功率 |

## 🚀 运行基线评估

### 前置要求

**重要**：运行基线评估需要：
- ✅ 下载训练数据（约 17GB）- 因为需要加载预训练模型或训练基线模型
- ✅ 安装所有依赖（PyTorch, AI2THOR 等）
- ✅ GPU（推荐，CPU 会很慢）

### 方法 1: 使用预训练模型（推荐）

ALFRED 提供了预训练的基线模型：

```bash
# 1. 下载预训练模型（Seq2Seq+PM）
cd $ALFRED_ROOT
wget https://ai2-vision-alfred.s3-us-west-2.amazonaws.com/seq2seq_pm_chkpt.zip
unzip seq2seq_pm_chkpt.zip

# 2. 评估模型
python models/eval/eval_seq2seq.py \
    --model_path exp/seq2seq_pm_chkpt/best_seen.pth \
    --eval_split valid_seen \
    --data data/json_feat_2.1.0 \
    --model models.model.seq2seq_im_mask \
    --gpu \
    --num_threads 3
```

**参数说明**：
- `--model_path`: 模型检查点路径
- `--eval_split`: 评估数据集（valid_seen, valid_unseen, tests_seen, tests_unseen）
- `--data`: 数据目录（需要下载的数据）
- `--model`: 模型类型
- `--gpu`: 使用 GPU
- `--num_threads`: 并行评估线程数

### 方法 2: 训练基线模型

如果你想从头训练基线模型：

```bash
# 1. 训练模型（需要下载数据）
cd $ALFRED_ROOT
python models/train/train_seq2seq.py \
    --data data/json_feat_2.1.0 \
    --model seq2seq_im_mask \
    --dout exp/baseline_model \
    --splits data/splits/oct21.json \
    --gpu \
    --batch 8 \
    --pm_aux_loss_wt 0.1 \
    --subgoal_aux_loss_wt 0.1 \
    --preprocess

# 2. 评估训练好的模型
python models/eval/eval_seq2seq.py \
    --model_path exp/baseline_model/best_seen.pth \
    --eval_split valid_seen \
    --data data/json_feat_2.1.0 \
    --model models.model.seq2seq_im_mask \
    --gpu \
    --num_threads 3
```

### 评估输出

评估脚本会生成 JSON 结果文件：`task_results_<timestamp>.json`

**结果格式**：
```json
{
  "tasks": [
    {
      "task_id": "...",
      "success": true/false,
      "goal_condition_success": true/false,
      "path_length": 123,
      "expert_path_length": 100,
      "subgoals": [...]
    }
  ],
  "results": {
    "success": 0.04,  // 4% 成功率
    "goal_condition_success": 0.03,
    "spl": 0.02,
    "path_length": 150.5,
    "subgoal_success": {
      "Goto": 0.45,
      "Pickup": 0.12,
      ...
    }
  }
}
```

## 📊 框架与基线对比

### 对比策略

由于你的框架使用 **LLM 进行规划**（而不是训练 seq2seq 模型），对比时需要：

#### 方案 1: 直接运行框架 vs 基线模型

在相同任务上运行两个系统并对比：

```python
# 1. 使用基线模型评估
python models/eval/eval_seq2seq.py \
    --model_path exp/seq2seq_pm_chkpt/best_seen.pth \
    --eval_split valid_seen \
    --data data/json_feat_2.1.0 \
    --model models.model.seq2seq_im_mask \
    --gpu \
    --num_threads 3

# 2. 使用你的框架评估（需要先实现 ALFRED 集成）
python your_framework/alfred_eval.py \
    --eval_split valid_seen \
    --data data/json_2.1.0  # 只需要 JSON，不需要特征

# 3. 对比结果
python compare_results.py \
    --baseline_results task_results_baseline.json \
    --framework_results task_results_framework.json
```

#### 方案 2: 使用已发布的基线性能（论文数据）

如果暂时无法运行基线模型，可以使用论文中报告的性能作为参考：

**基线性能（论文 Table 4）**：
- **Test Seen**:
  - Success: ~4-5%
  - Goal Condition Success: ~3-4%
  - SPL: ~2-3%
- **Test Unseen**:
  - Success: ~3-4%
  - Goal Condition Success: ~2-3%
  - SPL: ~1-2%

**注意**：这些是论文中的数字，具体数值可能因版本和评估设置略有不同。

### 对比指标

重点关注以下指标：

1. **Success Rate**：你的框架能否超过 5%？
2. **Goal Condition Success**：能否满足所有目标条件？
3. **SPL**：不仅完成，还要高效（路径短）
4. **Subgoal Success**：各子目标类型的表现
5. **执行效率**：LLM 调用次数、推理时间等

## 🔧 框架评估实现

### 评估脚本模板

```python
# alfred_framework_eval.py
from privacy_framework import TaskManager
from privacy_framework.integration.alfred_bridge import ALFREDEnvironmentBridge

def evaluate_framework(eval_split='valid_seen'):
    """
    使用框架评估 ALFRED 任务
    """
    # 1. 加载任务列表
    tasks = load_alfred_tasks(eval_split)
    
    # 2. 初始化框架
    manager = TaskManager(
        decomposer_mode="llm",
        disable_privacy_evaluation=True
    )
    
    # 3. 初始化环境
    env_bridge = ALFREDEnvironmentBridge()
    
    results = []
    for task in tasks:
        # 4. 使用框架执行任务
        result = execute_with_framework(manager, env_bridge, task)
        results.append(result)
    
    # 5. 计算指标
    metrics = compute_metrics(results)
    
    # 6. 保存结果
    save_results(results, metrics, 'framework_results.json')
    
    return metrics

def execute_with_framework(manager, env_bridge, task):
    """使用框架执行单个任务"""
    # 重置环境
    obs = env_bridge.reset(task)
    
    success = False
    path_length = 0
    max_steps = 1000
    
    while path_length < max_steps:
        # 使用框架生成动作
        action = manager.process_task(
            description=task['goal'] + " " + task['instructions'][current_step],
            current_observation=obs
        )
        
        # 执行动作
        obs, done = env_bridge.step(action)
        path_length += 1
        
        if done:
            success = env_bridge.check_task_completion(task)
            break
    
    return {
        'task_id': task['task_id'],
        'success': success,
        'path_length': path_length,
        'goal_condition_success': success  # 简化，实际需要检查所有条件
    }
```

## 📈 性能对比分析

### 预期优势

你的框架相比基线可能有以下优势：

1. **任务拆解能力**：
   - 基线：seq2seq 模型直接生成动作序列，难以处理长序列
   - 框架：使用 LLM 进行智能任务拆解，将复杂任务分解为子任务

2. **规划能力**：
   - 基线：端到端学习，缺乏显式规划
   - 框架：显式规划，可以理解和推理任务结构

3. **错误恢复**：
   - 基线：一旦出错难以恢复
   - 框架：有停滞检测和纠偏机制

4. **可解释性**：
   - 基线：黑盒模型，难以理解决策过程
   - 框架：任务拆解和执行过程可解释

### 潜在劣势

1. **执行效率**：
   - 基线：单次前向传播，速度快
   - 框架：需要多次 LLM 调用，可能较慢

2. **成本**：
   - 基线：训练一次，推理免费
   - 框架：每次执行都需要调用 LLM API，有成本

3. **泛化能力**：
   - 基线：在训练数据分布内可能表现更好
   - 框架：依赖 LLM 的通用能力

## ✅ 对比检查清单

进行对比评估时，确保：

- [ ] 使用**相同的评估数据集**（如 valid_seen）
- [ ] 使用**相同的评估指标**（Success Rate, SPL 等）
- [ ] 使用**相同的约束条件**（max_steps=1000, max_fails=10）
- [ ] 运行**足够多的任务**（至少 100+ 个任务，论文使用数百个）
- [ ] **多次运行取平均**（如果任务有随机性）
- [ ] 记录**详细的执行日志**（用于分析和调试）

## 🎯 推荐的对比流程

1. **阶段 1: 快速验证**（10-20 个任务）
   - 验证框架集成是否正确
   - 检查基本功能是否正常
   - 不需要运行完整基线

2. **阶段 2: 小规模对比**（50-100 个任务）
   - 运行基线模型（使用预训练模型）
   - 运行框架
   - 初步对比性能

3. **阶段 3: 完整评估**（所有验证集任务）
   - 使用论文中的完整评估集
   - 生成详细的对比报告
   - 分析优势和劣势

## 📚 参考资源

- [ALFRED 论文](https://arxiv.org/abs/1912.01734) - 包含基线性能数据
- [ALFRED Models README](models/README.md) - 训练和评估详细说明
- [ALFRED Leaderboard](https://askforalfred.com/leaderboard/) - 查看其他方法的性能
- [评估脚本](models/eval/) - 参考官方评估实现

---

**最后更新**：2025-12-23  
**注意**：基线性能数据来自论文，实际运行结果可能因版本、随机种子等略有不同。

