# ALFRED 数据需求说明

## 📊 数据需求对比

### 基线模型（Seq2Seq）需要的数据

| 数据类型 | 大小 | 必需性 | 用途 |
|---------|------|--------|------|
| **轨迹 JSON** | ~2-3 GB | ✅ 必需 | 任务定义、目标条件、场景信息 |
| **ResNet 特征** | ~15 GB | ✅ 必需 | 图像特征（用于训练和推理） |
| **预训练模型** | ~500 MB | ✅ 必需 | 模型权重（用于评估） |

### 你的框架需要的数据

| 数据类型 | 大小 | 必需性 | 用途 |
|---------|------|--------|------|
| **轨迹 JSON** | ~2-3 GB | ✅ **必需** | 任务定义、目标条件、场景信息 |
| **ResNet 特征** | ~15 GB | ❌ **不需要** | 框架使用 LLM 规划，不依赖预提取特征 |
| **预训练模型** | ~500 MB | ❌ **不需要** | 框架不训练或使用基线模型 |

## 🎯 结论

### 最小需求（仅测试框架功能）

**只需要下载轨迹 JSON 数据**：
- 用于加载任务定义
- 获取目标条件
- 了解场景信息

```bash
cd $ALFRED_ROOT
python scripts/download_data.py --data_type traj
```

### 完整需求（对比基线结果）

如果要对比基线模型的性能：

1. **轨迹 JSON**（必需）
2. **ResNet 特征**（可选，仅基线模型需要）
3. **预训练模型**（可选，仅基线模型需要）

## 💡 关于对比基线结果

### 方案 1: 使用论文中的数据（推荐）

**不需要下载 ResNet 特征和预训练模型**，可以直接使用论文中报告的基线性能：

**基线性能（ALFRED 论文 Table 4）**：
- **Test Seen**:
  - Success Rate: ~4-5%
  - Goal Condition Success: ~3-4%
  - SPL: ~2-3%
- **Test Unseen**:
  - Success Rate: ~3-4%
  - Goal Condition Success: ~2-3%
  - SPL: ~1-2%

这样可以直接对比你的框架结果，不需要运行基线模型。

### 方案 2: 运行基线模型（需要完整数据）

如果你想在自己的数据上运行基线模型：

1. 下载 ResNet 特征（15 GB）
2. 下载预训练模型（500 MB）
3. 运行基线评估脚本

```bash
# 下载 ResNet 特征
python scripts/download_data.py --data_type feats

# 下载预训练模型
wget https://ai2-vision-alfred.s3-us-west-2.amazonaws.com/seq2seq_pm_chkpt.zip
unzip seq2seq_pm_chkpt.zip

# 运行基线评估
python models/eval/eval_seq2seq.py \
    --model_path exp/seq2seq_pm_chkpt/best_seen.pth \
    --eval_split valid_seen \
    --data data/json_feat_2.1.0 \
    --model models.model.seq2seq_im_mask \
    --gpu
```

## 🔍 检查数据是否已下载

```bash
# 检查轨迹 JSON
ls -lh $ALFRED_ROOT/data/json_2.1.0/valid_seen/

# 检查 ResNet 特征（如果已下载）
ls -lh $ALFRED_ROOT/data/json_feat_2.1.0/valid_seen/
```

## 📝 总结

**对于你的框架**：
- ✅ **只需下载轨迹 JSON**（~2-3 GB）
- ❌ 不需要 ResNet 特征
- ❌ 不需要预训练模型

**对于对比基线**：
- ✅ 可以使用论文中的数据（不需要额外下载）
- ✅ 或者下载完整数据并运行基线模型（需要 ~18 GB 空间）

---

**文档版本**: v1.0  
**创建日期**: 2025-12-23

