# 多轮迭代 QD 实验设计表（建议：3 轮）

目标：让 **QD（MAP-Elites）离线训练 + 在线排序偏好 + StateCache 统计回写** 形成闭环，并能在 TDW 上观察到 **TR（成功率）/ steps / tokens** 的逐轮改善。

---

## 统一约定（避免“跑了但对比不公平”）

- **固定项**（三轮都保持一致）：
  - `lm_id`、`decomposer_mode`、`max_frames`、`screen_size`、`port`（或确保端口冲突可控）
  - `enable_merged_execution`、`compress_prompt`（若研究 token/效率，建议始终开启；否则保持始终关闭）
  - 任务集合（episode 列表）尽量固定，或用同一随机种子抽样
- **每轮产出**：
  - TDW 原始结果：`tdw_mat/results_pf_merged_pf/<episode>/...`
  - QD 训练数据：`privacy_framework_project/experiments/qd_training_data/episode_*_metrics.json`
  - QD 模型输出：`privacy_framework_project/experiments/qd_results/qd_repertoire.json`、`best_qd_plan.json`
  - 对比汇总：建议运行 `compare_qd_effect.py` 或写一个小脚本做 per-episode 聚合

---

## 第 1 轮：建立“可复现基线 + 数据管道”

- **运行配置**：
  - Baseline：`enable_state_cache=False`，`enable_qd_online=False`
  - QD/PF：`enable_state_cache=True`，`enable_qd_online=False`（本轮不启用在线 QD）
- **建议 episode 数**：10–15（先小规模，确保数据完整）
- **步骤**：
  1. 跑 Baseline（得到 `results_baseline_*` 或你约定的 baseline 目录）
  2. 跑 PF（不开 QD online）（得到 `results_pf_merged_pf`）
  3. 转换数据：`convert_qd_data.bat`（或直接跑 `prepare_qd_training_data.py`）
  4. 离线训练：`python experiments/qd_offline_eval.py --results-dir experiments/qd_training_data`
- **对比指标**（必须记录）：
  - **TR**：episode success / completion_rate（至少一种）
  - **steps**：每个 episode 的 steps（均值/中位数/方差）
  - **tokens**：total_tokens（均值/中位数）
  - **time**：episode_time 或 total_time（可选）
- **本轮期望**：
  - 不追求提升，只验证：数据齐全 + QD 能产出 repertoire（repertoire size > 0）

---

## 第 2 轮：打开 QD 在线，观察“排序偏好”是否改变行为

- **运行配置**：
  - `enable_state_cache=True`
  - `enable_qd_online=True`
  - `qd_repertoire_path=experiments/qd_results/qd_repertoire.json`
  - 建议用 `python toggle_qd_config.py enable` 自动指向最新 repertoire
- **建议 episode 数**：与第 1 轮相同（10–15），且尽量同一任务集合
- **步骤**：
  1. 确保 repertoire 是“第 1 轮训练输出”
  2. 跑 PF + QD online（新结果目录建议：`results_pf_merged_pf_round2`，避免覆盖）
  3. 观察日志关键字：
     - `🧠 命中 StateCache`
     - `🧬 QD在线排序生效: repertoire=..., best_quality=..., plan_len=...`
- **对比指标**：
  - **TR/steps/tokens** 同第 1 轮
  - **QD 命中率**（新增）：出现 `🧬 QD在线排序生效` 的 episode 占比（粗粒度即可）
- **本轮期望**：
  - 若 QD plan 与当前 subtasks 有交集（如 food 的 f1/f2/f3/f4），应看到：
    - steps 或 tokens 有一定下降趋势（不保证每个 episode 都降）
    - 日志中明确出现 QD online 生效

---

## 第 3 轮：再训练一次 QD，用“第 2 轮真实数据”强化 repertoire

- **运行配置**：同第 2 轮（QD online 开启）
- **建议 episode 数**：15–30（让 StateCache 统计更稳定，QD 训练数据更多）
- **步骤**：
  1. 汇总第 1 + 第 2 轮结果 → 重新转换训练数据（确保 `qd_training_data` 清理后重建）
  2. 重新离线训练 QD（iterations 可从 200 提到 500）
  3. `toggle_qd_config.py enable`（更新为最新 repertoire）
  4. 再跑一轮 PF + QD online
- **对比指标**：
  - **TR/steps/tokens** 同前两轮
  - **repertoire size**：`qd_stats.json` 里的 `total_repertoire_size`（应增长或至少稳定）
- **本轮期望**：
  - 如果 evaluator 更贴近真实执行（后续可做），TR 提升会更明显；
  - 目前 evaluator 是启发式/模拟，更多体现为“排序偏好 + 减少探索”带来的 steps/tokens 改善。

---

## 推荐汇总表（你可以直接填）

| 轮次 | QD offline 训练数据量 | QD online 是否启用 | repertoire size | TR(成功率) | steps(均值/中位) | tokens(均值/中位) |
|---|---:|---|---:|---:|---:|---:|
| Round 1 |  | 否 |  |  |  |  |
| Round 2 |  | 是 |  |  |  |  |
| Round 3 |  | 是（更新 repertoire） |  |  |  |  |


