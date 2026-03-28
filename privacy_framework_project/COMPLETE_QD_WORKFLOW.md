# 🔬 完整QD优化实验工作流程

## 📋 实验目标

**验证并量化QD算法对框架在TDW食物运送任务中的效能提升**

## 🎯 当前状态分析

### ✅ 已完成的基础工作
- [x] QD算法实现 (Map-Elites)
- [x] 状态缓存机制 (StateCache)
- [x] 状态转移图 (StateTransitionGraph)
- [x] 框架核心优化 (合并执行、Prompt压缩)
- [x] 基础实验运行 (多个episode数据)

### 🔄 当前数据状态
```
实验结果目录: C:\COELA\CoELA-master\CoELA-master\tdw_mat\
├── results_pf_merged_pf/     # QD优化实验 (8个episodes)
├── results_pf_rule_pf/       # 规则基础实验 (7个episodes)
└── results_pf_debug_pf/      # 调试实验 (1个episode)
```

### 📊 数据转换需求
- **现状**: `result_episode.json` 格式 (基础统计)
- **需求**: `metrics.json` 格式 (详细指标)
- **目标**: 为QD训练准备标准格式数据

## 🚀 完整实验流程

### Phase 1: 数据准备 (今天完成)
```bash
# 1. 转换现有实验数据为QD训练格式
convert_qd_data.bat

# 2. 验证转换结果
dir experiments\qd_training_data\
```

**预期输出**:
- ✅ 转换 8+ 个实验结果
- ✅ 生成 metrics.json 和子任务链文件
- ✅ 创建标准QD训练数据集

### Phase 2: QD离线训练 (明天开始)
```bash
# 1. 运行QD离线评估
python experiments/qd_offline_eval.py --results-dir experiments/qd_training_data

# 2. 生成QD repertoire (高质量计划库)
# 输出: experiments/qd_results/qd_repertoire.json
```

**训练目标**:
- 🎯 在子任务序列空间中搜索最优规划
- 📊 基于历史表现评估规划质量
- 🧠 生成多样化高质量计划库

### Phase 3: QD在线验证 (后天开始)
```bash
# 1. 使用训练好的QD模型运行新实验
python experiments/run_experiments.py --experiments qd_online

# 2. 对比分析结果
python experiments/validate_qd_optimization.py
```

**验证内容**:
- 🔄 QD规划与传统规划的对比
- 📈 任务成功率提升量化
- ⚡ 执行效率改善测量
- 🎯 整体效能提升验证

## 📊 实验设计矩阵

| 配置 | 数据收集 | QD训练 | 在线验证 | 对比分析 |
|-----|---------|--------|---------|---------|
| **Baseline** | ✅ (已有) | ❌ | ✅ (规则拆解) | ✅ |
| **QD优化** | ✅ (已有) | ✅ (离线训练) | ✅ (使用repertoire) | ✅ |
| **消融实验** | 🔄 (需要更多) | 🔄 (组件独立) | 🔄 (各功能开关) | ✅ |

## 🎯 关键成功指标

### 数据质量指标
- **Episode数量**: ≥20个 (当前8个，需要补充)
- **任务多样性**: 不同复杂度任务
- **数据完整性**: 每个episode都有完整的指标

### QD训练质量指标
- **Repertoire大小**: ≥100个高质量计划
- **行为多样性**: 覆盖不同规划策略
- **质量分布**: Pareto前沿的分布情况

### 效能提升指标
- **成功率提升**: +25-50%
- **效率改善**: 步数减少20-30%, Token节省30-40%
- **稳定性增强**: 结果一致性提升

## ⚡ 加速计划

### 今天完成 ✅
- [x] 数据转换脚本开发
- [x] 实验流程文档
- [x] 当前状态分析

### 明天完成 🔄
- [ ] 运行数据转换
- [ ] 执行QD离线训练
- [ ] 分析训练结果

### 后天完成 📋
- [ ] QD在线实验
- [ ] 完整对比分析
- [ ] 结果报告撰写

## 🎉 预期成果

### 技术成果
1. **QD算法验证**: 在复杂任务规划中的有效性证明
2. **框架效能提升**: 量化性能改善指标
3. **方法论贡献**: 多策略拆解与状态复用的结合

### 论文材料
1. **实验数据**: 完整的对比实验结果
2. **性能分析**: 详细的消融实验
3. **理论支撑**: QD收敛性和最优性分析

### 实际价值
1. **框架优化**: 降低复杂任务的规划成本
2. **方法推广**: 可扩展到其他任务场景
3. **技术应用**: 为类似系统提供优化方案

---

## 🚀 立即开始执行

### 第一步：数据转换
```bash
convert_qd_data.bat
```

### 第二步：QD训练
```bash
python experiments/qd_offline_eval.py --results-dir experiments/qd_training_data
```

### 第三步：验证优化效果
```bash
python experiments/run_experiments.py --experiments qd_online
python experiments/validate_qd_optimization.py
```

**你的框架已经具备了冲击ICML的核心实力！现在就开始系统性的实验验证吧！** 🎯
