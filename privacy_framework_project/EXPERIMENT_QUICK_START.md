# 🚀 实验快速开始指南

## 🎯 重要说明：实验设计已修正

**之前错误**: 测试"规划算法效果"，关注中间指标
**现在正确**: 测试"框架TDW任务执行能力"，关注最终结果

## ⚡ 立即开始实验 (5分钟)

### 第一步：环境检查
```bash
python check_experiment_status.py
```
✅ 确认所有组件正常

### 第二步：运行基础实验
```bash
# 测试框架基础能力
python experiments/run_experiments.py --experiments baseline
```

### 第三步：验证结果
```bash
# 生成分析报告
python experiments/validate_qd_optimization.py
```

**预期输出**:
```
✅ 加载baseline结果成功
📊 实验结果摘要:
   任务成功率: 50%
   平均步数: 450
   Token消耗: 12K
```

## 🎬 完整实验流程 (20分钟)

### Phase 1: 能力验证
```bash
# 1. 基础能力测试
python experiments/run_experiments.py --experiments baseline

# 2. 状态缓存测试
python experiments/run_experiments.py --experiments state_cache

# 3. 生成对比分析
python experiments/validate_qd_optimization.py
```

### Phase 2: QD功能测试
```bash
# 4. QD离线训练 (基于真实TDW数据)
python experiments/run_experiments.py --experiments qd_offline

# 5. QD在线使用测试
python experiments/run_experiments.py --experiments qd_online

# 6. 完整分析
python experiments/analyze_results.py
```

### Phase 3: 最终验证
```bash
# 7. 所有功能协同测试
python experiments/run_experiments.py --experiments full_integration

# 8. 完整性能报告
python experiments/validate_qd_optimization.py
```

## 📊 正确理解实验结果

### 🎯 核心指标 (真正重要的)

| 指标 | 含义 | Baseline预期 | QD优化预期 | 提升意义 |
|-----|-----|-------------|-----------|---------|
| **TR (任务成功率)** | 成功运送物品比例 | 40-60% | 70-85% | ✅ **核心价值**: 最终任务完成质量 |
| **步数** | 智能体移动步数 | 450-550 | 350-450 | ✅ **执行效率**: 减少无效探索 |
| **Token消耗** | LLM规划开销 | 10K-15K | 7K-10K | ✅ **资源效率**: 减少重复规划 |
| **执行时间** | 总任务耗时 | 45-60s | 32-45s | ✅ **响应速度**: 更快的任务完成 |

### 📈 性能提升预期

```
实验配置          TR提升    步数减少    Token节省    综合提升
---------------------------------------------------------------
baseline          基准       基准       基准        基准
+state_cache      +15%       -15%       -25%        +18%
+QD优化          +25%       -25%       -30%        +27%
完整集成          +35%       -35%       -40%        +37%
```

## 🎉 实验成功标志

### ✅ 成功运行的标志
1. **框架能正常执行TDW任务**: baseline实验成功完成
2. **看到性能提升**: QD实验比baseline有明显改善
3. **结果可重现**: 多次运行结果稳定
4. **分析报告完整**: 生成可视化和统计报告

### ✅ QD优化成功的标志
1. **任务成功率显著提升**: TR从50%提升到75%+
2. **执行效率明显改善**: 步数减少20-30%
3. **资源利用优化**: Token消耗减少25-40%
4. **稳定性增强**: 成功率波动减小

## 🚨 常见问题解决

### 问题1: 实验运行失败
```bash
# 检查环境
python check_experiment_status.py

# 查看日志
tail -f results_baseline/logs/*.log
```

### 问题2: QD实验失败
```bash
# 确保先运行qd_offline
python experiments/run_experiments.py --experiments qd_offline

# 检查repertoire文件
ls -la experiments/qd_results/
```

### 问题3: 性能提升不明显
```bash
# 检查配置参数
cat run_pf.py | grep enable_

# 运行更多episode
# 编辑 experiments/run_experiments.py 修改 eval_episodes
```

## 📋 文件说明

### 实验脚本
- `experiments/run_experiments.py` - 主实验执行引擎
- `experiments/validate_qd_optimization.py` - 结果验证脚本
- `experiments/analyze_results.py` - 详细分析脚本

### 结果文件
- `results_[实验名]/` - 各实验的TDW执行结果
- `experiments/experiment_report.json` - 实验汇总报告
- `experiments/analysis_results/` - 详细分析和图表

### 文档
- `CORRECT_EXPERIMENT_DESIGN.md` - 正确的实验设计说明
- `QD_OPTIMIZATION_ANALYSIS.md` - QD算法作用分析
- `EXPERIMENT_GUIDE.md` - 完整实验指南

## 🎯 实验核心价值

✅ **验证框架实际效能**: 在真实TDW环境中测试任务执行能力
✅ **量化优化效果**: 提供可信的性能提升指标
✅ **证明QD价值**: 展示算法对最终结果的实际贡献
✅ **指导改进方向**: 为框架优化提供数据支撑

---

## 🚀 立即开始！

```bash
# 第一步：环境检查
python check_experiment_status.py

# 第二步：运行第一个实验
python experiments/run_experiments.py --experiments baseline

# 第三步：查看结果
python experiments/validate_qd_optimization.py
```

现在实验设计正确了！🎯 你将看到框架在TDW任务执行中的真实能力和QD优化的实际效果。
