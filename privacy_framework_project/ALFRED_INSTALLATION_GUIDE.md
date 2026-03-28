# ALFRED 基准测试环境安装指南

本文档介绍如何安装和配置 ALFRED 基准测试环境。

## 📋 前置要求

- **操作系统**: Linux / macOS / Windows (WSL)
- **Python**: Python 3.x
- **磁盘空间**: 至少 20GB 可用空间（用于下载数据和模型）
- **网络**: 稳定的网络连接（需要下载约 17GB 的数据）

## 🚀 安装步骤

### 1. 克隆仓库

首先，克隆 ALFRED 仓库到本地：

```bash
git clone https://github.com/askforalfred/alfred.git alfred
export ALFRED_ROOT=$(pwd)/alfred
```

**注意**: 
- **Windows PowerShell**：使用 `$env:ALFRED_ROOT = "C:\ALFRED\alfred"` （注意 `$env:` 和变量名之间**没有空格**）
- **Windows CMD**：使用 `set ALFRED_ROOT=C:\ALFRED\alfred`
- **持久设置**：建议将 `ALFRED_ROOT` 添加到系统环境变量中，以便持久使用（见下方说明）

### 2. 创建虚拟环境

推荐使用虚拟环境来隔离依赖：

```bash
# 创建虚拟环境（使用系统站点包，以访问系统级安装的包）
virtualenv -p $(which python3) --system-site-packages alfred_env

# 或者在 Windows 上
# virtualenv -p python alfred_env --system-site-packages
```

**激活虚拟环境**：

```bash
# Linux/macOS
source alfred_env/bin/activate

# Windows
alfred_env\Scripts\activate
```

### 3. 安装 Python 依赖

进入项目目录并安装依赖：

```bash
cd $ALFRED_ROOT
# Windows: cd $env:ALFRED_ROOT

# 升级 pip
pip install --upgrade pip

# 安装依赖
pip install -r requirements.txt
```

### 4. 下载轨迹数据和 ResNet 特征（可选）

**重要说明**：这一步是**可选的**，取决于你的使用场景：

#### 场景 1: 仅测试框架任务规划能力 ⭐

如果你只是想**测试框架在任务规划上的能力**，**不需要下载**这些数据：
- ✅ AI2THOR 环境可以独立运行
- ✅ 可以直接使用环境进行任务测试
- ✅ 只需要安装依赖和 AI2THOR 即可
- ❌ 不需要训练数据（trajectory JSONs）
- ❌ 不需要预提取特征（ResNet features）
- ❌ 不需要训练模型

**跳过这一步，直接进入步骤 5 验证安装**。

#### 场景 2: 训练模型或完整基准测试

如果你需要**训练模型**或运行**完整的基准测试**，则需要下载约 17GB 的数据：

```bash
cd $ALFRED_ROOT/data
# Windows: cd $env:ALFRED_ROOT\data

# 下载数据
sh download_data.sh json_feat

# Windows 上如果无法运行 .sh 脚本，可以：
# 1. 使用 Git Bash
# 2. 或查看 download_data.sh 脚本内容，手动下载对应的文件
```

**下载时间**: 根据网络速度，可能需要 1-3 小时。

**数据说明**：
- **轨迹 JSON**：包含专家演示的动作序列，用于训练模型
- **ResNet 特征**：预提取的图像特征，用于加速训练
- **用途**：训练 seq2seq 模型、复现论文结果、提交 Leaderboard

### 5. 验证安装

运行一个简单的测试来验证安装是否成功：

```bash
cd $ALFRED_ROOT
python -c "import alfred; print('ALFRED 安装成功！')"
```

## 🎓 使用场景说明

### 场景 A: 仅测试框架任务规划能力（推荐用于框架集成）⭐

如果你的目标是**测试框架在任务规划上的能力**，你只需要：

1. ✅ 完成步骤 1-3（克隆、虚拟环境、安装依赖）
2. ✅ 跳过步骤 4（不需要下载训练数据）
3. ✅ 验证环境可用（步骤 5）
4. ✅ 直接使用 AI2THOR 环境测试框架

**优势**：
- 节省时间和磁盘空间（不需要下载 17GB 数据）
- 快速验证框架集成
- 足够测试任务规划、拆解、执行等核心能力

**测试方式**：
```python
# 可以直接使用 AI2THOR 环境
from ai2thor.controller import Controller

controller = Controller()
controller.reset('FloorPlan1')
# 使用框架进行任务规划测试
```

### 场景 B: 训练模型（完整基准测试）

如果你需要**训练模型**或运行**完整的基准测试**：

1. ✅ 完成步骤 1-4（包括下载数据）
2. ✅ 使用以下命令训练：

```bash
cd $ALFRED_ROOT
python models/train/train_seq2seq.py \
    --data data/json_feat_2.1.0 \
    --model seq2seq_im_mask \
    --dout exp/model:lr:0.0001:batch:8:wd:0.0005
```

**参数说明**：
- `--data`: 数据目录路径（需要先下载）
- `--model`: 模型类型
- `--dout`: 输出目录（包含模型参数）

**何时需要训练模型**：
- 复现论文中的实验结果
- 提交到 ALFRED Leaderboard
- 需要完整的端到端模型

## 🔧 故障排查

### 问题 1: Git Clone 失败 - RPC failed / early EOF

**错误信息**：
```
error: RPC failed; curl 18 transfer closed with outstanding read data remaining
error: XXX bytes of body are still expected
fatal: early EOF
fatal: fetch-pack: invalid index-pack output
```

**原因**：
- 网络连接不稳定，传输中断
- GitHub 服务器响应超时
- 仓库较大（ALFRED 仓库包含大量数据文件）
- 缓冲区设置过小

**解决方案**（按优先级尝试）：

#### 方案 1: 增加 Git 缓冲区大小（推荐）

```bash
# 设置更大的缓冲区（单位：字节，500MB）
git config --global http.postBuffer 524288000

# 设置更长的超时时间
git config --global http.lowSpeedLimit 0
git config --global http.lowSpeedTime 999999

# 然后再试一次
git clone https://github.com/askforalfred/alfred.git alfred
```

#### 方案 2: 使用浅克隆（Shallow Clone）

```bash
# 只克隆最新的提交，减少数据传输量
git clone --depth 1 https://github.com/askforalfred/alfred.git alfred

# 如果需要完整历史，后续可以：
cd alfred
git fetch --unshallow
```

#### 方案 3: 使用 SSH 协议（如果配置了 SSH key）

```bash
git clone git@github.com:askforalfred/alfred.git alfred
```

#### 方案 4: 分步克隆（使用 Git LFS）

如果仓库包含大文件（LFS），可能需要：

```bash
# 安装 Git LFS（如果还没安装）
git lfs install

# 然后正常克隆
git clone https://github.com/askforalfred/alfred.git alfred
```

#### 方案 5: 使用代理（如果在网络受限环境）

```bash
# 设置 HTTP 代理
git config --global http.proxy http://proxy.example.com:8080
git config --global https.proxy https://proxy.example.com:8080

# 然后重试
git clone https://github.com/askforalfred/alfred.git alfred
```

#### 方案 6: 手动下载 ZIP 文件

如果以上方法都失败，可以：

1. 访问：https://github.com/askforalfred/alfred/archive/refs/heads/master.zip
2. 下载 ZIP 文件
3. 解压到目标目录
4. 重命名为 `alfred`

**注意**：ZIP 方式不会包含 `.git` 历史，如果不需要版本控制历史，这是一个可行的替代方案。

### 问题 2: 无法找到 `virtualenv` 命令

**解决方案**：
```bash
pip install virtualenv
```

### 问题 3: Windows 上无法运行 `.sh` 脚本

**解决方案**：
1. 安装 Git Bash 或 WSL
2. 或者查看 `download_data.sh` 脚本内容，手动下载所需文件

### 问题 4: 下载速度慢或失败

**解决方案**：
- 使用代理或 VPN
- 检查网络连接
- 尝试使用断点续传工具
- 考虑在网络较好的时间段下载

### 问题 5: 内存不足

**解决方案**：
- ALFRED 需要较多内存，建议至少 16GB RAM
- 如果内存不足，可以减少批次大小（batch size）

### 问题 6: CUDA 相关错误

**解决方案**：
- 确保安装了正确版本的 PyTorch 和 CUDA
- 如果不需要 GPU，可以在代码中设置使用 CPU

## 📚 额外资源

### ALFWorld 集成

ALFRED 还支持 ALFWorld - 交互式 TextWorld 环境：

访问: [ALFWorld 项目](https://github.com/alfworld/alfworld)

### 官方文档

更多信息请参考：
- [ALFRED GitHub 仓库](https://github.com/askforalfred/alfred)
- [ALFRED 论文](https://arxiv.org/abs/1912.01734)

## ✅ 安装检查清单

使用前请确认：

- [ ] 已克隆 ALFRED 仓库
- [ ] 已设置 `ALFRED_ROOT` 环境变量
- [ ] 已创建并激活虚拟环境
- [ ] 已安装所有 Python 依赖
- [ ] 已下载轨迹数据和 ResNet 特征（~17GB）
- [ ] 可以成功导入 `alfred` 模块
- [ ] 磁盘空间充足

## 🎯 下一步

安装完成后，你可以：

1. **运行基准测试**: 使用 ALFRED 提供的评估脚本
2. **训练模型**: 按照第 5 步训练自己的模型
3. **集成到你的框架**: 参考项目中的其他集成文档

---

**安装完成后，你就可以开始使用 ALFRED 基准测试环境了！** 🎉

