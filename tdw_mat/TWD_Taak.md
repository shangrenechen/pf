TDW-MAT 任务命令（Windows）
所有命令均在 Anaconda Prompt 执行，环境与目录参考：

```
conda activate tdw_mat
cd C:\COELA\CoELA-master\CoELA-master\tdw_mat
```

如需只跑部分 episode，把 `--eval_episodes 0 11 ...` 改成 `--eval_episodes 0` 等。

## 任务概览

| 类别 | 脚本/命令 | 说明 |
| --- | --- | --- |
| H 基线（单） | `scripts/test_H.sh` | 单个 RHP agent |
| H 基线（双） | `scripts/test_HH.sh` | 两个 RHP agent |
| H + LLM | `scripts/test_HL.sh` | 一名 RHP + 一名 LLM |
| 单 LLM | `scripts/test_LM.sh` | 单个 CoELA（gpt-4） |
| 双 LLM（GPT-4） | `scripts/test_LMs-gpt-4.sh` | 两个 gpt-4 LLM |
| 双 LLM（Llama2） | `scripts/test_LMs-llama2-13b-chat.sh` | HuggingFace 本地模型 |
| 双 LLM（Collama） | `scripts/test_LMs-Collama.sh` | Collama LoRA |
| 无 GT 版本 | `scripts/wo_gt_mask/*.sh` | 同上各模式，添加 `--no_gt_mask` |
| PF 模式 | `privacy_framework_project/run_pf.py` | 隐私框架决策 |

---

## 1. RHP 基线（单 Agent）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --experiment_name H ^
  --run_id run_1 ^
  --port 10001 ^
  --agents h_agent ^
  --max_frames 2000 ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 6 ^
  --screen_size 768 
 
```

## 2. RHP ×2（HH）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --experiment_name HH ^
  --run_id run_1 ^
  --port 10002 ^
  --agents h_agent h_agent ^
  --max_frames 3000 ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 11 17 18 1 2 3 21 22 23 4 5 6 7 8 9 10 12 13 14 15 16 19 20 ^
  --screen_size 256
```

## 3. RHP + LLM（HL）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --experiment_name HL ^
  --run_id HL_1 ^
  --port 10003 ^
  --agents h_agent lm_agent ^
  --communication ^
  --prompt_template_path LLM/prompt_com.csv ^
  --max_tokens 256 ^
  --cot ^
  --lm_id gpt-4 ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 11 17 18 1 2 3 21 22 23 4 5 6 7 8 9 10 12 13 14 15 16 19 20 ^
  --screen_size 256
```

## 4. 单 LLM（LM）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --lm_id gpt-4 ^
  --experiment_name LM-gpt-4 ^
  --run_id run_1 ^
  --port 10010 ^
  --agents lm_agent ^
  --prompt_template_path LLM/prompt_single.csv ^
  --max_tokens 256 ^
  --cot ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 18  ^
  --max_frames 3000 ^
  --screen_size 768
```

## 5. 双 LLM（GPT-4，LMs）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --lm_id gpt-4 ^
  --experiment_name LMs-gpt-4 ^
  --run_id run_1 ^
  --port 10004 ^
  --agents lm_agent lm_agent ^
  --communication ^
  --prompt_template_path LLM/prompt_com.csv ^
  --max_tokens 256 ^
  --cot ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 11 17 18 1 2 3 21 22 23 4 5 6 7 8 9 10 12 13 14 15 16 19 20 ^
  --screen_size 256 ^
  --no_save_img
```

## 6. 双 LLM（Llama-2-13B Chat）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --source hf ^
  --lm_id "D:/Models/Llama-2-13b-chat-hf" ^
  --experiment_name LMs-Llama2 ^
  --run_id run_1 ^
  --port 10005 ^
  --agents lm_agent lm_agent ^
  --communication ^
  --prompt_template_path LLM/prompt_com.csv ^
  --max_tokens 256 ^
  --cot ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 11 17 18 1 2 3 21 22 23 4 5 6 7 8 9 10 12 13 14 15 16 19 20 ^
  --screen_size 256 ^
  --no_save_img
```

> **注意**：`--lm_id` 换成你本地 HF 模型的绝对路径。

## 7. 双 LLM（Collama-13B）

```bash
python tdw-gym/challenge.py ^
  --output_dir results ^
  --source hf ^
  --lm_id "D:/Models/Collama-13b-chat-lora" ^
  --experiment_name LMs-Collama ^
  --run_id run_1 ^
  --port 10006 ^
  --agents lm_agent lm_agent ^
  --communication ^
  --prompt_template_path LLM/prompt_com.csv ^
  --max_tokens 256 ^
  --cot ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 11 17 18 1 2 3 21 22 23 4 5 6 7 8 9 10 12 13 14 15 16 19 20 ^
  --screen_size 256 ^
  --no_save_img
```

## 8. 无 GT Segmentation 版本

进入 `scripts/wo_gt_mask/`，命令与以上完全一致，只是多了 `--no_gt_mask`（并且需先安装 detection pipeline）。
示例（单 LLM 无 GT）：

```bash
python tdw-gym/challenge.py ^
  --output_dir results_wo_gt ^
  --lm_id gpt-4 ^
  --experiment_name LM-gpt-4-woGT ^
  --run_id run_1 ^
  --port 10020 ^
  --agents lm_agent ^
  --prompt_template_path LLM/prompt_single.csv ^
  --max_tokens 256 ^
  --cot ^
  --data_prefix dataset/dataset_test/ ^
  --eval_episodes 0 ^
  --screen_size 256 ^
  --no_gt_mask
```

## 9. 隐私框架（PF 模式）

在 `privacy_framework_project` 下运行：

```bash
conda activate tdw_mat
cd C:\cursor测试\privacy_framework_project
python run_pf.py
```

`run_pf.py` 默认配置：

```python
subtask = Subtask(
    name="TDW-PF-Test",
    metadata={
        "mode": "pf",
        "lm_id": "gpt-4",
        "eval_episodes": [0],
        "port": 10011,
        "screen_size": 256,
        "max_frames": 3000,
        "data_path": "test_env.json",
    }
)
```

可按需修改 `eval_episodes`、`data_path`、`lm_id` 等，支持使用同一套 TDW 环境但由隐私框架的 TaskManager 决策。

---

## Episode 数量说明

- `dataset/dataset_test/test_env.json` 定义了 **6 个场景 × 2 种任务（food/stuff） × 2 种容器设置** = **24 个 Episodes**。
- 脚本里的 `--eval_episodes 0 11 17 ...` 是官方顺序，一次性跑 24 集。
- 若只运行某一集，改为 `--eval_episodes 0` 即可。

---

如需更多组合（例如改模型、缩小 episode 列表、切换数据集），在命令里修改相应参数即可。
