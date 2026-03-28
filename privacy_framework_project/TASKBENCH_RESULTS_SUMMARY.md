# TaskBench 评估结果摘要

## 评估配置
- **模型**: gpt-4
- **数据域**: Multimedia Tools
- **依赖类型**: resource
- **评估样本数**: 10 个请求
- **评估日期**: 2025-12-29

---

## 总体结果（Overall）

### 任务分解质量（ROUGE 指标）
- **ROUGE-1**: 0.5246 (52.46%)
- **ROUGE-2**: 0.2158 (21.58%)
- **ROUGE-L**: 0.4281 (42.81%)
- **ROUGE-Lsum**: 0.4884 (48.84%)

### 工具调用性能（Node F1）
- **Micro F1**: 0.9136 (91.36%)
  - Precision: 0.9737 (97.37%)
  - Recall: 0.8605 (86.05%)
- **Macro F1**: 0.5381 (53.81%)
  - Precision: 0.5500 (55.00%)
  - Recall: 0.5313 (53.13%)

### 参数预测性能（Argument F1）
- **Task-ArgName Binary F1**: 0.8132 (81.32%)
- **Task-ArgName-Value Binary F1**: 0.6000 (60.00%)

### 依赖关系性能（Link F1）
- **Link Binary F1**: 0.6122 (61.22%)

### 编辑距离
- **Edit Distance**: 0.14 (越小越好，0 为完美匹配)

---

## 按任务类型分类结果

### Single 任务（单工具任务）
- **样本数**: 0（无数据）

### Chain 任务（链式任务）
- **ROUGE-1**: 0.5502 (55.02%)
- **ROUGE-2**: 0.2438 (24.38%)
- **ROUGE-L**: 0.4361 (43.61%)
- **ROUGE-Lsum**: 0.5129 (51.29%)

**工具调用性能**:
- Micro F1: 0.8966 (89.66%)
  - Precision: 0.9629 (96.29%)
  - Recall: 0.8387 (83.87%)
- Macro F1: 0.4650 (46.50%)

**参数预测**:
- Task-ArgName F1: 0.7813 (78.13%)
- Task-ArgName-Value F1: 0.4848 (48.48%)

**依赖关系**:
- Link F1: 0.4848 (48.48%)
- Edit Distance: 0.1714

### DAG 任务（有向无环图任务）
- **ROUGE-1**: 0.4619 (46.19%)
- **ROUGE-2**: 0.1540 (15.40%)
- **ROUGE-L**: 0.4019 (40.19%)
- **ROUGE-Lsum**: 0.4262 (42.62%)

**工具调用性能**:
- Micro F1: 0.9565 (95.65%)
  - Precision: 1.0000 (100.00%)
  - Recall: 0.9167 (91.67%)
- Macro F1: 0.2000 (20.00%)

**参数预测**:
- Task-ArgName F1: 0.8889 (88.89%)
- Task-ArgName-Value F1: 0.8235 (82.35%)

**依赖关系**:
- Link F1: 0.8750 (87.50%)
- Edit Distance: 0.0667

---

## 按工具数量分类结果

### 3 个工具
- **ROUGE-1**: 0.5051 (50.51%)
- **ROUGE-2**: 0.2157 (21.57%)
- **ROUGE-L**: 0.4007 (40.07%)
- **ROUGE-Lsum**: 0.4381 (43.81%)

**工具调用性能**:
- Micro F1: 0.9565 (95.65%)
  - Precision: 1.0000 (100.00%)
  - Recall: 0.9167 (91.67%)
- Macro F1: 0.2250 (22.50%)

**参数预测**:
- Task-ArgName F1: 0.8571 (85.71%)
- Task-ArgName-Value F1: 0.7333 (73.33%)

**依赖关系**:
- Link F1: 0.7273 (72.73%)
- Edit Distance: 0.0500

### 4 个工具
- **ROUGE-1**: 0.5443 (54.43%)
- **ROUGE-2**: 0.2465 (24.65%)
- **ROUGE-L**: 0.4578 (45.78%)
- **ROUGE-Lsum**: 0.5235 (52.35%)

**工具调用性能**:
- Micro F1: 1.0000 (100.00%)
  - Precision: 1.0000 (100.00%)
  - Recall: 1.0000 (100.00%)
- Macro F1: 0.3250 (32.50%)

**参数预测**:
- Task-ArgName F1: 0.9714 (97.14%)
- Task-ArgName-Value F1: 0.6842 (68.42%)

**依赖关系**:
- Link F1: 0.6957 (69.57%)
- Edit Distance: 0.0667

### 5 个工具
- **ROUGE-1**: 0.5516 (55.16%)
- **ROUGE-2**: 0.1891 (18.91%)
- **ROUGE-L**: 0.4456 (44.56%)
- **ROUGE-Lsum**: 0.5516 (55.16%)

**工具调用性能**:
- Micro F1: 0.7000 (70.00%)
  - Precision: 0.8750 (87.50%)
  - Recall: 0.5833 (58.33%)
- Macro F1: 0.1667 (16.67%)

**参数预测**:
- Task-ArgName F1: 0.3333 (33.33%)
- Task-ArgName-Value F1: 0.1000 (10.00%)

**依赖关系**:
- Link F1: 0.0000 (0.00%)
- Edit Distance: 0.5000

---

## 关键发现

### 优势
1. **工具调用准确率高**: Micro F1 达到 91.36%，说明框架能够准确识别和选择正确的工具
2. **参数名称识别好**: Task-ArgName F1 达到 81.32%，说明能够正确识别参数名称
3. **简单任务表现优秀**: 3-4 个工具的任务，Micro F1 接近或达到 100%
4. **DAG 任务依赖关系识别好**: Link F1 达到 87.50%

### 需要改进的方面
1. **参数值预测**: Task-ArgName-Value F1 为 60.00%，需要提升参数值的准确性
2. **复杂任务**: 5 个以上工具的任务性能下降明显
3. **ROUGE-2 分数较低**: 0.2158，说明任务分解的细节描述可能不够精确
4. **Macro F1 较低**: 0.5381，说明某些工具类型的识别准确率有待提升

### 工具类型表现
表现优秀的工具类型（100% F1）:
- Audio Downloader
- Text Search
- Video Search
- Text-to-Image
- Audio Noise Reduction
- Audio Effects
- Audio Splicer
- Voice Changer
- Text Summarizer
- Text Translator
- Text Sentiment Analysis
- Text Grammar Checker
- Topic Generator
- Audio-to-Image
- Image-to-Video
- Video-to-Audio
- Video Speed Changer
- Video Synchronization

需要改进的工具类型（0% F1）:
- Image Downloader
- Video Downloader
- Text Downloader
- Image Search
- Image Search (by Image)
- URL Extractor
- Text-to-Video
- Text-to-Audio
- Image-to-Text
- Video-to-Text
- Video-to-Image
- Image Stitcher
- Image Colorizer
- Image Style Transfer
- Video Stabilizer
- Video Voiceover
- Text Paraphraser
- Article Spinner

---

## 与基线对比建议

要了解您的框架与 TaskBench 基线的对比情况，建议：

1. **查看 TaskBench 论文或 README** 中的基线结果
2. **运行官方基线模型** 进行对比
3. **重点关注**:
   - ROUGE 分数（任务分解质量）
   - Node F1（工具调用准确率）
   - Argument F1（参数预测准确率）

---

## 评估指标说明

- **ROUGE**: 评估任务分解步骤与标准答案的相似度
- **Node F1**: 评估工具选择的准确率
- **Argument F1**: 评估参数预测的准确率
- **Link F1**: 评估工具间依赖关系的识别准确率
- **Edit Distance**: 评估整体序列的编辑距离（越小越好）

---

## 备注

- BERTScore 指标因缺少 `bert_score` 模块而跳过，但不影响其他指标的计算
- 评估基于 10 个样本，结果可能因样本选择而有所波动
- 建议在完整数据集上运行评估以获得更准确的结果

