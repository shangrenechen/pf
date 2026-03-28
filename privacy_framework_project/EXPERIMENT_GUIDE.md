# TDW 高级功能实验指南

## 实验概述

本实验套件用于验证框架中实现的四大核心功能：
1. **状态缓存 (State Cache)**：跨episode状态复用
2. **QD搜索 (Quality-Diversity)**：路径多样性优化
3. **状态转移图 (State Transition Graph)**：灵活的状态跳转
4. **随机性优化 (Stochastic Optimization)**：通过性能反馈持续改进

## 实验设计

### 1. 基线实验 (baseline)
**目的**：建立性能基准线

**配置**：
- 关闭所有高级优化功能
- 使用原始PF框架
- 标准任务拆解和执行

**预期结果**：
- 基础成功率和性能指标
- 作为后续实验的对比基准

**运行命令**：
```bash
python experiments/run_experiments.py --experiments baseline
```

### 2. 状态缓存实验 (state_cache)
**目的**：验证状态复用的效果

**配置**：
- 启用状态缓存功能
- 自动学习和复用历史成功计划
- 跨episode经验共享

**预期结果**：
- 相比baseline，减少重复规划
- Token消耗减少20-40%
- 决策延迟降低

**运行命令**：
```bash
python experiments/run_experiments.py --experiments state_cache
```

### 3. QD离线训练实验 (qd_offline)
**目的**：收集数据并训练QD模型

**配置**：
- 运行多个episode收集历史数据
- 训练MAP-Elites模型
- 生成行为空间中的精英解集合

**预期结果**：
- QD repertoire文件 (`experiments/qd_results/qd_repertoire.json`)
- 多样化的高质量计划集合
- 行为空间覆盖分析

**运行命令**：
```bash
python experiments/run_experiments.py --experiments qd_offline
```

### 4. QD在线使用实验 (qd_online)
**目的**：使用训练好的QD模型进行规划

**前提条件**：需要先运行`qd_offline`实验

**配置**：
- 加载训练好的QD repertoire
- 在规划时参考多样性计划库
- 基于行为特征选择最优计划

**预期结果**：
- 更优的路径选择
- 平均步数减少15-30%
- 成功率提升

**运行命令**：
```bash
python experiments/run_experiments.py --experiments qd_online
```

### 5. 完整集成实验 (full_integration)
**目的**：所有高级功能协同工作

**配置**：
- 启用所有高级功能
- 状态缓存 + QD搜索 + 状态转移图
- 最大化性能优化

**预期结果**：
- 综合性能最优
- TR +10-20%, 步数 -30%, Token -40%
- 完全学习型规划系统

**运行命令**：
```bash
python experiments/run_experiments.py --experiments full_integration
```

## 实验执行流程

### Phase 1: 建立基准
```bash
# 运行基线实验
python experiments/run_experiments.py --experiments baseline

# 验证基础功能正常
```

### Phase 2: 功能验证
```bash
# 逐个验证高级功能
python experiments/run_experiments.py --experiments state_cache
python experiments/run_experiments.py --experiments qd_offline
python experiments/run_experiments.py --experiments qd_online
```

### Phase 3: 性能对比
```bash
# 运行所有实验进行对比
python experiments/run_experiments.py --all
```

### Phase 4: 结果分析
```bash
# 查看实验报告
cat experiments/experiment_report.json

# 分析性能提升
python experiments/analyze_results.py
```

## 实验配置说明

### 核心配置参数

```python
experiment_configs = {
    # 状态缓存相关
    "enable_state_cache": True,              # 启用状态缓存
    "cache_min_success_rate": 0.6,          # 缓存命中最小成功率
    "cache_max_avg_steps": None,            # 缓存命中最大平均步数

    # QD搜索相关
    "enable_qd_offline_training": True,     # 启用QD离线训练
    "qd_iterations": 200,                   # QD搜索迭代次数
    "qd_behavior_bins": [5, 5, 5, 3],      # 行为空间分箱
    "qd_repertoire_path": "experiments/qd_results/qd_repertoire.json",

    # 状态转移图相关
    "enable_state_transition_graph": True,  # 启用状态转移图

    # 执行优化
    "enable_merged_execution": True,        # 合并LLM调用
    "compress_prompt": True,               # 压缩prompt
}
```

### 环境要求

- **Python环境**: tdw_mat (包含TDW和相关依赖)
- **LLM API**: OpenAI GPT-4 (或兼容接口)
- **磁盘空间**: 至少2GB (用于结果和缓存存储)
- **运行时间**: 单个实验5-15分钟，全套实验1-2小时

## 结果分析

### 性能指标

1. **任务成功率 (TR)**: 目标对象成功放置比例
2. **平均步数**: 智能体执行的总步数
3. **Token消耗**: LLM API调用消耗的token数
4. **决策延迟**: 每次规划的耗时

### 预期性能提升

| 实验配置 | TR提升 | 步数减少 | Token节省 | 延迟降低 |
|---------|-------|---------|----------|---------|
| baseline | 基准 | 基准 | 基准 | 基准 |
| state_cache | +5% | -10% | -30% | -60% |
| qd_online | +10% | -25% | -15% | -20% |
| full_integration | +15% | -35% | -40% | -70% |

### 结果文件结构

```
experiments/
├── experiment_report.json          # 实验汇总报告
├── qd_results/                     # QD搜索结果
│   ├── qd_repertoire.json         # 训练好的repertoire
│   ├── best_qd_plan.json          # 最优计划
│   └── qd_stats.json              # 训练统计
└── state_cache/                    # 状态缓存
    └── state_cache.json            # 缓存数据

results_[experiment_name]/          # 各实验结果
├── metrics.json                    # 性能指标
├── subtask_chain_[id].json         # 子任务链
├── dependency_graphs/              # 可视化图表
└── logs/                           # 日志文件
```

## 故障排除

### 常见问题

1. **QD repertoire不存在**
   ```
   错误: QD repertoire文件不存在
   解决: 先运行 qd_offline 实验
   ```

2. **LLM API调用失败**
   ```
   错误: OpenAI API调用失败
   解决: 检查API密钥和网络连接
   ```

3. **内存不足**
   ```
   错误: 内存不足
   解决: 减少episode数量或增加系统内存
   ```

4. **结果目录冲突**
   ```
   错误: 结果目录已存在
   解决: 删除旧结果或修改output_dir
   ```

### 调试命令

```bash
# 检查实验状态
python experiments/run_experiments.py --experiments baseline --verbose

# 只运行QD相关实验
python experiments/run_experiments.py --experiments qd_offline qd_online

# 跳过QD实验
python experiments/run_experiments.py --all --skip-qd

# 查看详细日志
tail -f results_*/logs/*.log
```

## 实验最佳实践

1. **循序渐进**: 先验证baseline，再逐步启用高级功能
2. **结果对比**: 每次实验后查看experiment_report.json
3. **参数调优**: 根据结果调整缓存阈值和QD参数
4. **多次运行**: 每个实验运行3-5次取平均值
5. **日志分析**: 详细查看日志文件诊断问题

## 扩展实验

### 自定义实验配置

```python
# 在 run_experiments.py 中添加新实验
configs["custom_experiment"] = {
    **base_config,
    "output_dir": "results_custom",
    "custom_parameter": "value",
    "description": "自定义实验描述"
}
```

### 多episode实验

```bash
# 修改配置运行更多episode
config["eval_episodes"] = list(range(10))  # 运行10个episode
```

### 参数敏感性分析

```bash
# 测试不同缓存阈值的影响
configs["cache_test_1"] = {**state_cache_config, "cache_min_success_rate": 0.5}
configs["cache_test_2"] = {**state_cache_config, "cache_min_success_rate": 0.8}
```

---

## 快速开始

最简单的实验流程：

```bash
# 1. 运行基线
python experiments/run_experiments.py --experiments baseline

# 2. 验证状态缓存效果
python experiments/run_experiments.py --experiments state_cache

# 3. 查看结果
cat experiments/experiment_report.json
```

这将验证框架的核心优化功能，并提供性能提升的量化指标！
