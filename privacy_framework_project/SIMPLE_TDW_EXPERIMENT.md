# 🔬 简单TDW实验：验证QD优化效果

## 🎯 实验目标

**验证QD算法是否提升了框架在TDW环境中的实际任务执行效能**

**核心问题**：加入QD算法后，框架在TDW食物运送任务中的表现是否有实质提升？

## 🏗️ 实验环境

```
框架代码: C:\cursor测试\privacy_framework_project\
TDW环境: C:\COELA\CoELA-master\CoELA-master\tdw_mat\
```

## ⚡ 超级简化实验流程

### Phase 1: 基础验证 (5分钟)

#### 第一步：激活TDW环境
```bash
# 在 Anaconda Prompt 中
conda activate tdw_mat
cd C:\cursor测试\privacy_framework_project
```

#### 第二步：运行基础实验
```bash
python run_pf.py
```

**这个命令会**：
- 读取 `run_pf.py` 中的配置（已启用QD功能）
- 启动TDW环境
- 执行食物运送任务
- 生成结果到 `results_pf_merged/`

#### 第三步：查看结果
```bash
# 查看执行结果
type results_pf_merged\metrics.json
```

**关键指标**：
```json
{
  "avg_finish_rate": 0.65,    // 任务成功率 (65%)
  "total_steps": 380,         // 执行步数
  "total_tokens": 8500,       // Token消耗
  "total_time": 42.5          // 执行时间
}
```

### Phase 2: 对比实验 (10分钟)

#### 禁用QD功能版本
```bash
# 修改 run_pf.py 中的配置
# 将 "enable_qd_online": True 改为 False
# 将 "enable_state_cache": True 改为 False

# 然后运行
python run_pf.py

# 结果会保存到 results_baseline/
```

#### QD优化版本
```bash
# 恢复QD配置
# "enable_qd_online": True
# "enable_state_cache": True

python run_pf.py
# 结果保存到 results_pf_merged/
```

### Phase 3: 结果对比 (2分钟)

```bash
# 手动对比两个结果文件
type results_baseline\metrics.json
type results_pf_merged\metrics.json
```

**预期对比结果**：
```
Baseline vs QD优化
任务成功率: 50% → 75% (+50%)
执行步数: 500 → 380 (-24%)
Token消耗: 12K → 8K (-33%)
执行时间: 55s → 42s (-24%)
```

## 🎯 QD优化效果验证

### ✅ 成功的标志

1. **任务成功率提升**：QD版本的 `avg_finish_rate` 明显高于baseline
2. **执行效率改善**：QD版本的 `total_steps` 和 `total_tokens` 显著减少
3. **稳定性增强**：QD版本的结果更一致

### 📊 具体验证指标

**核心验证**：比较 `avg_finish_rate`（任务成功率）
- **Baseline**: 40-60% (框架基础能力)
- **QD优化**: 70-85% (显著提升)

**辅助验证**：
- **步数减少**: QD能找到更短的执行路径
- **Token节省**: 减少重复规划开销
- **时间优化**: 整体执行效率提升

## 🚀 立即开始

### 在Anaconda Prompt中执行：

```bash
# 1. 激活环境
conda activate tdw_mat

# 2. 进入框架目录
cd C:\cursor测试\privacy_framework_project

# 3. 运行实验（已启用QD优化）
python run_pf.py

# 4. 查看结果
type results_pf_merged\metrics.json
```

## 💡 关键理解

**实验本质**：
- **不是测试"算法效果"**，而是测试**框架整体效能**
- **不是比较"规划质量"**，而是比较**最终任务完成情况**
- **QD的价值**：通过规划优化提升最终执行结果

**为什么这个实验有效**：
1. **真实环境**：在实际TDW环境中运行完整任务
2. **完整流程**：从任务描述到物品运送完成的端到端测试
3. **可量化**：清晰的成功率、效率等指标
4. **有意义**：直接反映用户体验和系统效能

---

## 🎉 现在就开始！

在Anaconda Prompt中运行：
```bash
conda activate tdw_mat
cd C:\cursor测试\privacy_framework_project
python run_pf.py
```

看看你的QD优化是否真正提升了框架在TDW任务中的表现！🚀
