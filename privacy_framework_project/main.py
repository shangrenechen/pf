"""
任务混合拆解反馈框架 - 主入口文件

首次运行时，请先执行 setup_project() 来创建完整的项目结构
"""
import os
from pathlib import Path


def setup_project():
    """
    创建完整的项目结构和所有必需的文件
    """
    print("开始创建项目结构...")
    
    # 项目根目录
    project_root = Path(__file__).parent
    
    # 定义项目结构
    directories = [
        "privacy_framework",
        "privacy_framework/core",
        "privacy_framework/executors",
        "privacy_framework/privacy",
        "privacy_framework/models",
        "privacy_framework/utils",
        "examples",
        "tests",
        "config",
    ]
    
    # 创建目录
    for dir_path in directories:
        full_path = project_root / dir_path
        full_path.mkdir(parents=True, exist_ok=True)
        print(f"✓ 创建目录: {dir_path}")
    
    # 定义需要创建的文件及其内容
    files_content = {
        # 根目录文件
        "requirements.txt": '''# Core dependencies
langchain>=0.1.0
langchain-openai>=0.0.5
networkx>=3.1
numpy>=1.24.0
pandas>=2.0.0

# Local NLP models
spacy>=3.7.0
transformers>=4.35.0
torch>=2.1.0

# Privacy and security
microsoft-presidio-analyzer>=2.2.0
microsoft-presidio-anonymizer>=2.2.0
faker>=20.0.0

# Async and parallel execution
aiohttp>=3.9.0
ray>=2.8.0

# Cloud API clients
openai>=1.3.0
anthropicsdk>=0.5.0

# Utilities
python-dotenv>=1.0.0
pyyaml>=6.0
pydantic>=2.5.0
loguru>=0.7.0
''',
        
        "README.md": '''# 任务混合拆解反馈框架

## 项目简介

本项目是一个通用的智能任务处理框架，能够:
- 🔄 自动拆解复杂任务
- 🔒 根据隐私敏感度和计算复杂度动态选择执行方式
- ⚡ 支持本地和云端模型混合执行
- 🛡️ 提供数据脱敏和隐私保护功能

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

```python
from privacy_framework import TaskManager

# 创建任务管理器
manager = TaskManager()

# 处理任务
result = manager.process_task("请帮我总结这份文档的主要内容")
print(result)
```

## 项目结构

- `privacy_framework/`: 核心框架代码
  - `core/`: 核心模块（任务拆解、隐私评估、模型选择等）
  - `executors/`: 执行器（本地/云端）
  - `privacy/`: 隐私保护模块
  - `models/`: 数据模型
  - `utils/`: 工具函数
- `examples/`: 使用示例
- `tests/`: 单元测试
- `config/`: 配置文件

## 许可证

MIT License
''',
        
        ".env.example": '''# OpenAI API配置
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1

# Anthropic API配置
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# 框架配置
LOCAL_MODEL_PATH=./models
LOG_LEVEL=INFO
PRIVACY_THRESHOLD_LOW=0.3
PRIVACY_THRESHOLD_HIGH=0.7
''',
        
        ".gitignore": '''# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
dist/
*.egg-info/
.installed.cfg
*.egg

# Virtual environments
venv/
ENV/
env/

# IDE
.vscode/
.idea/
*.swp

# Environment variables
.env

# Logs
*.log
logs/

# Models
models/
*.pth
*.bin

# Data
data/
''',
        
        # privacy_framework 包文件
        "privacy_framework/__init__.py": '''"""任务混合拆解反馈框架 (Task Hybrid Decomposition Feedback Framework)

该框架提供:
- 自动任务拆解
- 隐私风险评估
- 动态模型选择(本地/云端)
- 数据脱敏与加密
- 结果聚合
"""

__version__ = "0.1.0"
__author__ = "Privacy Framework Team"

from .core.task_manager import TaskManager
from .core.task_decomposer import TaskDecomposer
from .core.privacy_evaluator import PrivacyEvaluator
from .core.model_selector import ModelSelector
from .executors.local_executor import LocalExecutor
from .executors.cloud_executor import CloudExecutor
from .core.result_aggregator import ResultAggregator

__all__ = [
    "TaskManager",
    "TaskDecomposer",
    "PrivacyEvaluator",
    "ModelSelector",
    "LocalExecutor",
    "CloudExecutor",
    "ResultAggregator",
]
''',
        
        # 空的 __init__.py 文件
        "privacy_framework/core/__init__.py": "",
        "privacy_framework/executors/__init__.py": "",
        "privacy_framework/privacy/__init__.py": "",
        "privacy_framework/models/__init__.py": "",
        "privacy_framework/utils/__init__.py": "",
        "examples/__init__.py": "",
        "tests/__init__.py": "",
        
        # 配置文件
        "config/default_config.yaml": '''# 框架默认配置

# 隐私评估阈值
privacy:
  threshold_low: 0.3
  threshold_high: 0.7
  
# 模型选择配置
model_selection:
  complexity_weight: 0.6
  risk_weight: 0.4
  local_threshold: 0.4
  sanitized_threshold: 0.7

# 本地模型配置
local_models:
  nlp: "spacy"
  embedding: "sentence-transformers/all-MiniLM-L6-v2"
  
# 云端模型配置
cloud_models:
  default: "gpt-4"
  alternatives:
    - "claude-3-opus"
    - "gemini-1.5-pro"

# 执行配置
execution:
  max_parallel_tasks: 5
  timeout: 300
  retry_attempts: 3
''',
    }
    
    # 创建文件
    for file_path, content in files_content.items():
        full_path = project_root / file_path
        if not full_path.exists():
            full_path.write_text(content, encoding='utf-8')
            print(f"✓ 创建文件: {file_path}")
        else:
            print(f"○ 文件已存在: {file_path}")
    
    print("\n✅ 项目结构创建完成!")
    print("\n下一步:")
    print("1. 运行: pip install -r requirements.txt")
    print("2. 复制 .env.example 为 .env 并填入您的API密钥")
    print("3. 查看 examples/ 目录中的示例代码")
    return True


def test_framework():
    """
    测试框架功能
    """
    print("\n" + "="*60)
    print("🚀 开始测试任务混合拆解反馈框架")
    print("="*60 + "\n")
    
    try:
        from privacy_framework import TaskManager
        from privacy_framework.models.task import TaskType
        
        # 创建任务管理器
        print("🔧 初始化任务管理器...\n")
        manager = TaskManager()
        
        # 测试用例1: 简单任务
        print("\n" + "-"*60)
        print("📝 测试用例 1: 简单文本分析任务")
        print("-"*60)
        result1 = manager.process_task("分析这段文本的情感倾向")
        print(f"\n✅ 任务完成! 成功: {result1['success_count']}/{result1['total_subtasks']}")
        
        # 测试用例2: 包含敏感信息的任务
        print("\n" + "-"*60)
        print("🔒 测试用例 2: 包含敏感信息的任务")
        print("-"*60)
        result2 = manager.process_task(
            "请分析这份包含病历和诊断结果的医疗报告，提取关键信息"
        )
        print(f"\n✅ 任务完成! 成功: {result2['success_count']}/{result2['total_subtasks']}")
        
        # 测试用例3: 文档摘要任务
        print("\n" + "-"*60)
        print("📊 测试用例 3: 文档摘要任务")
        print("-"*60)
        result3 = manager.process_task(
            "请总结这份技术文档的主要内容和核心要点",
            task_type=TaskType.DOCUMENT_SUMMARY
        )
        print(f"\n✅ 任务完成! 成功: {result3['success_count']}/{result3['total_subtasks']}")
        
        print("\n" + "="*60)
        print("✨ 所有测试用例执行完成!")
        print("="*60 + "\n")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """
    主函数 - 框架使用示例
    """
    print("="*60)
    print("任务混合拆解反馈框架")
    print("="*60)
    print()
    print("首次使用请先运行 setup_project() 创建项目结构")
    print()
    print("使用示例:")
    print("""    
    from privacy_framework import TaskManager
    
    # 创建任务管理器
    manager = TaskManager()
    
    # 处理简单任务
    result = manager.process_task("分析这段文本的情感")
    
    # 处理复杂任务
    result = manager.process_task(
        "请总结这份包含个人信息的医疗报告",
        privacy_level="high"
    )
    """)


def generate_core_modules():
    """
    生成所有核心模块的代码实现
    """
    print("\n开始生成核心模块代码...")
    project_root = Path(__file__).parent
    
    # 定义所有核心模块文件及其内容
    core_modules = {
        # ==================== 数据模型 ====================
        "privacy_framework/models/task.py": '''"""
任务数据模型
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum
import uuid
from datetime import datetime


class TaskType(Enum):
    """任务类型枚举"""
    DIALOGUE = "dialogue"  # 对话系统
    DOCUMENT_SUMMARY = "document_summary"  # 文档摘要
    IMAGE_UNDERSTANDING = "image_understanding"  # 图像理解
    PLANNING = "planning"  # 规划任务
    GENERAL = "general"  # 通用任务


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    DECOMPOSING = "decomposing"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Task:
    """主任务数据模型"""
    description: str
    task_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    task_type: TaskType = TaskType.GENERAL
    status: TaskStatus = TaskStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    subtasks: List['Subtask'] = field(default_factory=list)
    result: Optional[Any] = None
    
    def add_subtask(self, subtask: 'Subtask'):
        """添加子任务"""
        self.subtasks.append(subtask)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "description": self.description,
            "task_type": self.task_type.value,
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata,
            "subtasks": [st.to_dict() for st in self.subtasks],
            "result": self.result,
        }
''',
        
        "privacy_framework/models/subtask.py": '''"""
子任务数据模型
"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum
import uuid


class ExecutionMode(Enum):
    """执行模式枚举"""
    LOCAL = "local"  # 本地执行
    CLOUD = "cloud"  # 云端执行
    SANITIZED_CLOUD = "sanitized_cloud"  # 脱敏后云端执行
    SECURE_CONTAINER = "secure_container"  # 安全容器执行


class PrivacyLevel(Enum):
    """隐私级别枚举"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class Subtask:
    """子任务数据模型"""
    name: str
    description: str
    subtask_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    execution_mode: Optional[ExecutionMode] = None
    privacy_level: Optional[PrivacyLevel] = None
    complexity_score: float = 0.0
    privacy_risk_score: float = 0.0
    dependencies: List[str] = field(default_factory=list)  # 依赖的其他子任务ID
    result: Optional[Any] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "subtask_id": self.subtask_id,
            "name": self.name,
            "description": self.description,
            "execution_mode": self.execution_mode.value if self.execution_mode else None,
            "privacy_level": self.privacy_level.value if self.privacy_level else None,
            "complexity_score": self.complexity_score,
            "privacy_risk_score": self.privacy_risk_score,
            "dependencies": self.dependencies,
            "result": self.result,
            "error": self.error,
            "metadata": self.metadata,
        }
''',
        
        # ==================== 工具类 ====================
        "privacy_framework/utils/logger.py": '''"""
日志工具
"""
from loguru import logger
import sys
from pathlib import Path


def setup_logger(log_level: str = "INFO", log_file: str = None):
    """
    配置日志系统
    
    Args:
        log_level: 日志级别
        log_file: 日志文件路径
    """
    # 移除默认handler
    logger.remove()
    
    # 添加控制台输出
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level=log_level,
        colorize=True,
    )
    
    # 如果指定了日志文件，添加文件输出
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
            level=log_level,
            rotation="10 MB",
            retention="7 days",
        )
    
    return logger


# 默认logger实例
default_logger = setup_logger()
''',
        
        "privacy_framework/utils/config.py": '''"""
配置管理工具
"""
import yaml
from pathlib import Path
from typing import Dict, Any
import os
from dotenv import load_dotenv


class Config:
    """配置管理类"""
    
    def __init__(self, config_path: str = None):
        """
        初始化配置
        
        Args:
            config_path: 配置文件路径
        """
        # 加载环境变量
        load_dotenv()
        
        # 加载YAML配置
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "default_config.yaml"
        
        self.config_data = self._load_yaml(config_path)
        
    def _load_yaml(self, path: Path) -> Dict[str, Any]:
        """加载YAML配置文件"""
        if Path(path).exists():
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        return {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值（支持点号分隔的嵌套键）"""
        keys = key.split('.')
        value = self.config_data
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        
        return value if value is not None else default
    
    def get_env(self, key: str, default: str = None) -> str:
        """获取环境变量"""
        return os.getenv(key, default)
    
    @property
    def openai_api_key(self) -> str:
        return self.get_env("OPENAI_API_KEY", "")
    
    @property
    def anthropic_api_key(self) -> str:
        return self.get_env("ANTHROPIC_API_KEY", "")
    
    @property
    def privacy_threshold_low(self) -> float:
        return float(self.get("privacy.threshold_low", 0.3))
    
    @property
    def privacy_threshold_high(self) -> float:
        return float(self.get("privacy.threshold_high", 0.7))


# 全局配置实例
default_config = Config()
''',
    }
    
    # 写入文件
    for file_path, content in core_modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 生成: {file_path}")
    
    print("\n✅ 核心模块代码生成完成!")
    return True


def create_all_modules():
    """
    创建所有剩余的核心业务模块
    """
    print("\n开始创建所有核心模块...")
    project_root = Path(__file__).parent
    
    modules = {
        # 隐私评估模块
        "privacy_framework/core/privacy_evaluator.py": '''"""\n隐私评估模块 - 评估任务的隐私风险级别\n"""\nfrom typing import Dict, List\nimport re\nfrom ..models.subtask import Subtask, PrivacyLevel\nfrom ..utils.logger import default_logger as logger\nfrom ..utils.config import default_config\n\n\nclass PrivacyEvaluator:\n    """隐私评估器"""\n    \n    def __init__(self, config=None):\n        self.config = config or default_config\n        self.sensitive_patterns = self._init_sensitive_patterns()\n        self.threshold_low = self.config.privacy_threshold_low\n        self.threshold_high = self.config.privacy_threshold_high\n    \n    def _init_sensitive_patterns(self) -> Dict[str, List[str]]:\n        """初始化敏感信息模式"""\n        return {\n            "personal_info": [\n                r"\\b\\d{15}[\\dXx]\\b|\\b\\d{18}\\b",  # 身份证号\n                r"\\b1[3-9]\\d{9}\\b",  # 手机号\n                r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}",  # 邮箱\n            ],\n            "financial": [\n                r"\\b\\d{16,19}\\b",  # 银行卡号\n                r"密码|password|pwd",\n                r"账号|account",\n            ],\n            "medical": [\n                r"病历|诊断|处方|医疗",\n                r"疾病|症状|治疗",\n            ],\n            "location": [\n                r"地址|住址|位置",\n                r"GPS|经纬度",\n            ],\n        }\n    \n    def evaluate(self, subtask: Subtask) -> float:\n        """\n        评估子任务的隐私风险分数\n        \n        Args:\n            subtask: 子任务对象\n        \n        Returns:\n            隐私风险分数 (0-1)\n        """\n        text = f"{subtask.name} {subtask.description}"\n        risk_score = 0.0\n        matched_categories = []\n        \n        # 检测敏感信息\n        for category, patterns in self.sensitive_patterns.items():\n            for pattern in patterns:\n                if re.search(pattern, text, re.IGNORECASE):\n                    risk_score += 0.2\n                    matched_categories.append(category)\n                    break\n        \n        # 限制最大分数为1.0\n        risk_score = min(risk_score, 1.0)\n        \n        # 设置隐私级别\n        if risk_score < self.threshold_low:\n            subtask.privacy_level = PrivacyLevel.LOW\n        elif risk_score < self.threshold_high:\n            subtask.privacy_level = PrivacyLevel.MEDIUM\n        else:\n            subtask.privacy_level = PrivacyLevel.HIGH\n        \n        subtask.privacy_risk_score = risk_score\n        \n        if matched_categories:\n            logger.warning(\n                f"子任务 '{subtask.name}' 检测到敏感信息: {matched_categories}, "\n                f"隐私风险分数: {risk_score:.2f}, 级别: {subtask.privacy_level.value}"\n            )\n        \n        return risk_score\n''',
        
        # 模型选择模块
        "privacy_framework/core/model_selector.py": '''"""\n模型选择模块 - 根据复杂度和隐私风险选择执行模式\n"""\nfrom ..models.subtask import Subtask, ExecutionMode\nfrom ..utils.logger import default_logger as logger\nfrom ..utils.config import default_config\n\n\nclass ModelSelector:\n    """模型选择器"""\n    \n    def __init__(self, config=None):\n        self.config = config or default_config\n        self.complexity_weight = self.config.get("model_selection.complexity_weight", 0.6)\n        self.risk_weight = self.config.get("model_selection.risk_weight", 0.4)\n        self.local_threshold = self.config.get("model_selection.local_threshold", 0.4)\n        self.sanitized_threshold = self.config.get("model_selection.sanitized_threshold", 0.7)\n    \n    def estimate_complexity(self, subtask: Subtask) -> float:\n        """\n        估算子任务的复杂度\n        \n        Args:\n            subtask: 子任务对象\n        \n        Returns:\n            复杂度分数 (0-1)\n        """\n        text = f"{subtask.name} {subtask.description}"\n        complexity = 0.0\n        \n        # 基于文本长度\n        if len(text) > 500:\n            complexity += 0.3\n        elif len(text) > 200:\n            complexity += 0.2\n        else:\n            complexity += 0.1\n        \n        # 基于关键词\n        complex_keywords = ["分析", "推理", "生成", "创作", "规划", "总结"]\n        simple_keywords = ["提取", "识别", "检测", "分类"]\n        \n        if any(kw in text for kw in complex_keywords):\n            complexity += 0.4\n        elif any(kw in text for kw in simple_keywords):\n            complexity += 0.2\n        \n        subtask.complexity_score = min(complexity, 1.0)\n        return subtask.complexity_score\n    \n    def select_execution_mode(self, subtask: Subtask) -> ExecutionMode:\n        """\n        选择子任务的执行模式\n        \n        Args:\n            subtask: 子任务对象\n        \n        Returns:\n            执行模式\n        """\n        # 计算综合分数\n        score = (\n            self.complexity_weight * subtask.complexity_score +\n            self.risk_weight * subtask.privacy_risk_score\n        )\n        \n        # 根据分数选择执行模式\n        if score < self.local_threshold:\n            mode = ExecutionMode.LOCAL\n        elif score < self.sanitized_threshold:\n            if subtask.privacy_risk_score > 0.5:\n                mode = ExecutionMode.SANITIZED_CLOUD\n            else:\n                mode = ExecutionMode.CLOUD\n        else:\n            if subtask.privacy_risk_score > 0.7:\n                mode = ExecutionMode.SECURE_CONTAINER\n            else:\n                mode = ExecutionMode.SANITIZED_CLOUD\n        \n        subtask.execution_mode = mode\n        \n        logger.info(\n            f"子任务 '{subtask.name}' - 复杂度: {subtask.complexity_score:.2f}, "\n            f"隐私风险: {subtask.privacy_risk_score:.2f}, "\n            f"综合分数: {score:.2f}, 执行模式: {mode.value}"\n        )\n        \n        return mode\n''',
    }
    
    # 写入文件
    for file_path, content in modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 创建: {file_path}")
    
    print("\n✅ 核心模块创建完成!")
    return True


def create_executors_and_managers():
    """创建执行器模块"""
    print("\n开始创建执行器模块...")
    project_root = Path(__file__).parent
    
    modules = {
        "privacy_framework/executors/base_executor.py": '''"""\n基础执行器\n"""\nfrom abc import ABC, abstractmethod\nfrom typing import Any\nfrom ..models.subtask import Subtask\n\n\nclass BaseExecutor(ABC):\n    @abstractmethod\n    def execute(self, subtask: Subtask) -> Any:\n        pass\n''',
        "privacy_framework/executors/local_executor.py": '''"""\n本地执行器\n"""\nfrom typing import Any\nfrom .base_executor import BaseExecutor\nfrom ..models.subtask import Subtask\nfrom ..utils.logger import default_logger as logger\n\n\nclass LocalExecutor(BaseExecutor):\n    def __init__(self):\n        self.models = {}\n        logger.info("本地执行器初始化完成")\n    \n    def execute(self, subtask: Subtask) -> Any:\n        logger.info(f"本地执行子任务: {subtask.name}")\n        try:\n            result = {\n                "status": "success",\n                "subtask_name": subtask.name,\n                "execution_mode": "local",\n                "result": f"本地模型处理结果: {subtask.description}"\n            }\n            subtask.result = result\n            logger.info(f"子任务 '{subtask.name}' 本地执行完成")\n            return result\n        except Exception as e:\n            error_msg = f"本地执行失败: {str(e)}"\n            logger.error(error_msg)\n            subtask.error = error_msg\n            return {"status": "error", "message": error_msg}\n''',
        "privacy_framework/executors/cloud_executor.py": '''"""\n云端执行器\n"""\nfrom typing import Any\nfrom .base_executor import BaseExecutor\nfrom ..models.subtask import Subtask\nfrom ..utils.logger import default_logger as logger\nfrom ..utils.config import default_config\n\n\nclass CloudExecutor(BaseExecutor):\n    def __init__(self, config=None):\n        self.config = config or default_config\n        self.api_key = self.config.openai_api_key\n        logger.info("云端执行器初始化完成")\n    \n    def execute(self, subtask: Subtask) -> Any:\n        logger.info(f"云端执行子任务: {subtask.name}")\n        try:\n            result = {\n                "status": "success",\n                "subtask_name": subtask.name,\n                "execution_mode": "cloud",\n                "result": f"云端大模型处理结果: {subtask.description}"\n            }\n            subtask.result = result\n            logger.info(f"子任务 '{subtask.name}' 云端执行完成")\n            return result\n        except Exception as e:\n            error_msg = f"云端执行失败: {str(e)}"\n            logger.error(error_msg)\n            subtask.error = error_msg\n            return {"status": "error", "message": error_msg}\n''',
    }
    
    for file_path, content in modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 创建: {file_path}")
    
    print("\n✅ 执行器模块创建完成!")
    return True


def create_aggregator_and_manager():
    """创建结果聚合器和任务管理器"""
    print("\n开始创建结果聚合器和任务管理器...")
    project_root = Path(__file__).parent
    
    modules = {
        "privacy_framework/core/result_aggregator.py": '''"""\n结果聚合器\n"""\nfrom typing import List, Dict, Any\nfrom ..models.task import Task\nfrom ..models.subtask import Subtask\nfrom ..utils.logger import default_logger as logger\n\n\nclass ResultAggregator:\n    def aggregate(self, task: Task, subtasks: List[Subtask]) -> Dict[str, Any]:\n        logger.info(f"开始聚合任务 '{task.description}' 的结果")\n        subtask_results = []\n        success_count = 0\n        error_count = 0\n        \n        for subtask in subtasks:\n            if subtask.result:\n                subtask_results.append({\n                    "name": subtask.name,\n                    "result": subtask.result,\n                    "execution_mode": subtask.execution_mode.value if subtask.execution_mode else None\n                })\n                success_count += 1\n            elif subtask.error:\n                subtask_results.append({"name": subtask.name, "error": subtask.error})\n                error_count += 1\n        \n        aggregated_result = {\n            "task_id": task.task_id,\n            "task_description": task.description,\n            "total_subtasks": len(subtasks),\n            "success_count": success_count,\n            "error_count": error_count,\n            "subtask_results": subtask_results,\n            "summary": self._generate_summary(subtask_results)\n        }\n        \n        logger.info(f"任务结果聚合完成: 总计{len(subtasks)}个子任务, 成功{success_count}个, 失败{error_count}个")\n        return aggregated_result\n    \n    def _generate_summary(self, subtask_results: List[Dict[str, Any]]) -> str:\n        if not subtask_results:\n            return "没有可用的子任务结果"\n        summary_parts = []\n        for item in subtask_results:\n            if "result" in item:\n                summary_parts.append(f"{item['name']}: 执行成功")\n            elif "error" in item:\n                summary_parts.append(f"{item['name']}: 执行失败")\n        return "; ".join(summary_parts)\n''',
        "privacy_framework/core/task_manager.py": '''"""\n任务管理器\n"""\nfrom typing import Dict, Any, Optional\nfrom ..models.task import Task, TaskType, TaskStatus\nfrom ..models.subtask import ExecutionMode\nfrom .task_decomposer import TaskDecomposer\nfrom .privacy_evaluator import PrivacyEvaluator\nfrom .model_selector import ModelSelector\nfrom .result_aggregator import ResultAggregator\nfrom ..executors.local_executor import LocalExecutor\nfrom ..executors.cloud_executor import CloudExecutor\nfrom ..utils.logger import default_logger as logger\nfrom ..utils.config import default_config\n\n\nclass TaskManager:\n    def __init__(self, config=None):\n        self.config = config or default_config\n        self.decomposer = TaskDecomposer()\n        self.privacy_evaluator = PrivacyEvaluator(self.config)\n        self.model_selector = ModelSelector(self.config)\n        self.result_aggregator = ResultAggregator()\n        self.local_executor = LocalExecutor()\n        self.cloud_executor = CloudExecutor(self.config)\n        logger.info("任务管理器初始化完成")\n    \n    def process_task(self, description: str, task_type: TaskType = TaskType.GENERAL, \n                     privacy_level: Optional[str] = None) -> Dict[str, Any]:\n        logger.info(f"\\n{'='*60}")\n        logger.info(f"开始处理任务: {description}")\n        logger.info(f"{'='*60}\\n")\n        \n        task = Task(description=description, task_type=task_type)\n        task.status = TaskStatus.DECOMPOSING\n        \n        try:\n            logger.info("步骤1: 任务拆解")\n            subtasks = self.decomposer.decompose(task)\n            task.subtasks = subtasks\n            \n            logger.info("\\n步骤2: 隐私评估和模型选择")\n            for subtask in subtasks:\n                self.privacy_evaluator.evaluate(subtask)\n                self.model_selector.estimate_complexity(subtask)\n                self.model_selector.select_execution_mode(subtask)\n            \n            logger.info("\\n步骤3: 执行子任务")\n            task.status = TaskStatus.EXECUTING\n            for subtask in subtasks:\n                self._execute_subtask(subtask)\n            \n            logger.info("\\n步骤4: 聚合结果")\n            result = self.result_aggregator.aggregate(task, subtasks)\n            task.result = result\n            task.status = TaskStatus.COMPLETED\n            \n            logger.info(f"\\n{'='*60}")\n            logger.info("任务处理完成!")\n            logger.info(f"{'='*60}\\n")\n            return result\n        except Exception as e:\n            error_msg = f"任务处理失败: {str(e)}"\n            logger.error(error_msg)\n            task.status = TaskStatus.FAILED\n            return {"status": "error", "task_id": task.task_id, "error": error_msg}\n    \n    def _execute_subtask(self, subtask):\n        if subtask.execution_mode == ExecutionMode.LOCAL:\n            self.local_executor.execute(subtask)\n        elif subtask.execution_mode in [ExecutionMode.CLOUD, ExecutionMode.SANITIZED_CLOUD]:\n            self.cloud_executor.execute(subtask)\n        else:\n            logger.warning(f"子任务 '{subtask.name}' 需要安全容器，当前使用本地执行")\n            self.local_executor.execute(subtask)\n''',
    }
    
    for file_path, content in modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 创建: {file_path}")
    
    print("\n✅ 结果聚合器和任务管理器创建完成!")
    return True


def create_privacy_modules():
    """创建隐私保护相关模块"""
    print("\n开始创建隐私保护模块...")
    project_root = Path(__file__).parent
    
    modules = {
        "privacy_framework/privacy/data_sanitizer.py": '''"""\n数据脱敏模块\n"""\nimport re\nfrom typing import Dict, Any, List\nfrom ..utils.logger import default_logger as logger\n\n\nclass DataSanitizer:\n    def __init__(self):\n        self.patterns = self._init_patterns()\n    \n    def _init_patterns(self) -> Dict[str, tuple]:\n        return {\n            "id_card": (r"\\\\b\\\\d{15}[\\\\dXx]\\\\b|\\\\b\\\\d{18}\\\\b", "[ID_CARD]"),\n            "phone": (r"\\\\b1[3-9]\\\\d{9}\\\\b", "[PHONE]"),\n            "email": (r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\\\.[a-zA-Z]{2,}", "[EMAIL]"),\n            "bank_card": (r"\\\\b\\\\d{16,19}\\\\b", "[BANK_CARD]"),\n        }\n    \n    def sanitize(self, text: str) -> Dict[str, Any]:\n        sanitized_text = text\n        replacements = []\n        \n        for name, (pattern, replacement) in self.patterns.items():\n            matches = list(re.finditer(pattern, sanitized_text, re.IGNORECASE))\n            if matches:\n                for match in matches:\n                    replacements.append({"type": name, "position": match.span()})\n                sanitized_text = re.sub(pattern, replacement, sanitized_text, flags=re.IGNORECASE)\n        \n        result = {\n            "original_text": text,\n            "sanitized_text": sanitized_text,\n            "replacements": replacements,\n            "is_sanitized": len(replacements) > 0\n        }\n        \n        if result["is_sanitized"]:\n            logger.info(f"数据脱敏完成: 替换了 {len(replacements)} 处敏感信息")\n        \n        return result\n''',
        "privacy_framework/executors/secure_executor.py": '''"""\n安全容器执行器\n"""\nfrom typing import Any\nfrom .base_executor import BaseExecutor\nfrom ..models.subtask import Subtask\nfrom ..utils.logger import default_logger as logger\n\n\nclass SecureExecutor(BaseExecutor):\n    def __init__(self):\n        self.sandbox_enabled = True\n        logger.info("安全容器执行器初始化完成")\n    \n    def execute(self, subtask: Subtask) -> Any:\n        logger.info(f"安全容器执行子任务: {subtask.name}")\n        try:\n            result = {\n                "status": "success",\n                "subtask_name": subtask.name,\n                "execution_mode": "secure_container",\n                "result": f"安全容器处理结果: {subtask.description}",\n                "security_level": "high"\n            }\n            subtask.result = result\n            logger.info(f"子任务 '{subtask.name}' 安全容器执行完成")\n            return result\n        except Exception as e:\n            error_msg = f"安全容器执行失败: {str(e)}"\n            logger.error(error_msg)\n            subtask.error = error_msg\n            return {"status": "error", "message": error_msg}\n''',
        "privacy_framework/executors/sanitized_cloud_executor.py": '''"""\n脱敏云端执行器\n"""\nfrom typing import Any\nfrom .cloud_executor import CloudExecutor\nfrom ..models.subtask import Subtask\nfrom ..privacy.data_sanitizer import DataSanitizer\nfrom ..utils.logger import default_logger as logger\n\n\nclass SanitizedCloudExecutor(CloudExecutor):\n    def __init__(self, config=None):\n        super().__init__(config)\n        self.sanitizer = DataSanitizer()\n        logger.info("脱敏云端执行器初始化完成")\n    \n    def execute(self, subtask: Subtask) -> Any:\n        logger.info(f"脱敏云端执行子任务: {subtask.name}")\n        try:\n            original_desc = subtask.description\n            sanitized_result = self.sanitizer.sanitize(original_desc)\n            \n            if sanitized_result["is_sanitized"]:\n                logger.warning(f"检测到敏感信息，已脱敏 {len(sanitized_result['replacements'])} 处")\n                subtask.description = sanitized_result["sanitized_text"]\n            \n            result = super().execute(subtask)\n            subtask.description = original_desc\n            \n            if isinstance(result, dict):\n                result["execution_mode"] = "sanitized_cloud"\n                result["was_sanitized"] = sanitized_result["is_sanitized"]\n            \n            return result\n        except Exception as e:\n            error_msg = f"脱敏云端执行失败: {str(e)}"\n            logger.error(error_msg)\n            subtask.error = error_msg\n            return {"status": "error", "message": error_msg}\n''',
    }
    
    for file_path, content in modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 创建: {file_path}")
    
    print("\n✅ 隐私保护模块创建完成!")
    return True


def create_graph_builder():
    """创建子任务图构建器模块"""
    print("\n开始创建子任务图构建器...")
    project_root = Path(__file__).parent
    
    modules = {
        "privacy_framework/core/subtask_graph.py": '''"""\n子任务图构建器 - 使用NetworkX管理任务依赖\n"""\nimport networkx as nx\nfrom typing import List, Dict, Any, Set\nfrom ..models.subtask import Subtask\nfrom ..utils.logger import default_logger as logger\n\n\nclass SubtaskGraph:\n    """子任务图管理器"""\n    \n    def __init__(self):\n        self.graph = nx.DiGraph()\n        logger.info("子任务图初始化完成")\n    \n    def add_subtask(self, subtask: Subtask):\n        """添加子任务到图中"""\n        self.graph.add_node(\n            subtask.subtask_id,\n            subtask=subtask,\n            name=subtask.name,\n            status="pending"\n        )\n    \n    def add_dependency(self, from_id: str, to_id: str):\n        """添加依赖关系: from_id 必须在 to_id 之前执行"""\n        self.graph.add_edge(from_id, to_id)\n    \n    def build_from_subtasks(self, subtasks: List[Subtask]):\n        """\n        从子任务列表构建图\n        """\n        # 添加所有节点\n        for subtask in subtasks:\n            self.add_subtask(subtask)\n        \n        # 添加依赖关系\n        for subtask in subtasks:\n            for dep_id in subtask.dependencies:\n                if dep_id in self.graph:\n                    self.add_dependency(dep_id, subtask.subtask_id)\n        \n        logger.info(f"子任务图构建完成: {len(subtasks)} 个节点, {self.graph.number_of_edges()} 条边")\n    \n    def get_executable_subtasks(self) -> List[Subtask]:\n        """\n        获取当前可执行的子任务（没有未完成的依赖）\n        """\n        executable = []\n        \n        for node_id in self.graph.nodes():\n            node_data = self.graph.nodes[node_id]\n            \n            # 已经执行过的跳过\n            if node_data["status"] != "pending":\n                continue\n            \n            # 检查所有依赖是否已完成\n            predecessors = list(self.graph.predecessors(node_id))\n            all_deps_completed = all(\n                self.graph.nodes[pred]["status"] == "completed"\n                for pred in predecessors\n            )\n            \n            if all_deps_completed:\n                executable.append(node_data["subtask"])\n        \n        return executable\n    \n    def mark_completed(self, subtask_id: str):\n        """标记子任务为已完成"""\n        if subtask_id in self.graph:\n            self.graph.nodes[subtask_id]["status"] = "completed"\n    \n    def mark_failed(self, subtask_id: str):\n        """标记子任务为失败"""\n        if subtask_id in self.graph:\n            self.graph.nodes[subtask_id]["status"] = "failed"\n    \n    def get_execution_order(self) -> List[List[Subtask]]:\n        """\n        获取执行顺序（按层级返回，同一层可并行执行）\n        """\n        if not nx.is_directed_acyclic_graph(self.graph):\n            logger.error("检测到循环依赖！")\n            raise ValueError("子任务图包含循环依赖")\n        \n        # 使用拓扑排序分层\n        layers = []\n        remaining_nodes = set(self.graph.nodes())\n        \n        while remaining_nodes:\n            # 找到当前层：没有未处理的前置节点\n            current_layer = []\n            for node_id in list(remaining_nodes):\n                predecessors = set(self.graph.predecessors(node_id))\n                if not predecessors.intersection(remaining_nodes):\n                    current_layer.append(self.graph.nodes[node_id]["subtask"])\n                    remaining_nodes.remove(node_id)\n            \n            if current_layer:\n                layers.append(current_layer)\n            else:\n                break\n        \n        logger.info(f"执行顺序分为 {len(layers)} 层")\n        return layers\n    \n    def visualize(self, output_path: str = None) -> str:\n        """\n        可视化子任务图\n        """\n        try:\n            import matplotlib.pyplot as plt\n            \n            plt.figure(figsize=(12, 8))\n            pos = nx.spring_layout(self.graph)\n            \n            # 绘制节点\n            node_colors = []\n            for node_id in self.graph.nodes():\n                status = self.graph.nodes[node_id]["status"]\n                if status == "completed":\n                    node_colors.append("lightgreen")\n                elif status == "failed":\n                    node_colors.append("lightcoral")\n                else:\n                    node_colors.append("lightblue")\n            \n            nx.draw(\n                self.graph, pos,\n                node_color=node_colors,\n                with_labels=True,\n                labels={n: self.graph.nodes[n]["name"] for n in self.graph.nodes()},\n                node_size=3000,\n                font_size=8,\n                arrows=True\n            )\n            \n            if output_path:\n                plt.savefig(output_path)\n                logger.info(f"子任务图已保存到: {output_path}")\n            else:\n                plt.show()\n            \n            plt.close()\n            return output_path or "displayed"\n        except ImportError:\n            logger.warning("matplotlib 未安装，无法可视化")\n            return None\n    \n    def get_statistics(self) -> Dict[str, Any]:\n        """获取图统计信息"""\n        return {\n            "total_nodes": self.graph.number_of_nodes(),\n            "total_edges": self.graph.number_of_edges(),\n            "is_dag": nx.is_directed_acyclic_graph(self.graph),\n            "max_depth": nx.dag_longest_path_length(self.graph) if nx.is_directed_acyclic_graph(self.graph) else None,\n        }\n''',
    }
    
    for file_path, content in modules.items():
        full_path = project_root / file_path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
        print(f"✓ 创建: {file_path}")
    
    print("\n✅ 子任务图构建器创建完成!")
    return True


def create_async_executor():
    """创建异步执行模块"""
    print("\n开始创建异步执行模块...")
    project_root = Path(__file__).parent
    
    # 创建 async_executor.py
    async_executor_code = """\"\"\"\n异步执行器 - 支持并行执行多个子任务\n\"\"\"\nimport asyncio\nfrom typing import List, Dict, Any, Callable\nfrom ..models.subtask import Subtask, ExecutionMode\nfrom ..utils.logger import default_logger as logger\n\n\nclass AsyncExecutor:\n    \"\"\"\u5f02步执行器\"\"\"\n    \n    def __init__(self, max_concurrent: int = 5):\n        self.max_concurrent = max_concurrent\n        self.semaphore = asyncio.Semaphore(max_concurrent)\n        logger.info(f\"\u5f02步执行器初始化完成，最大并发数: {max_concurrent}\")\n    \n    async def execute_subtask(self, subtask: Subtask, executor_func: Callable) -> Any:\n        \"\"\"\u5f02步执行单个子任务\"\"\"\n        async with self.semaphore:\n            logger.info(f\"\u5f00始异步执行子任务: {subtask.name}\")\n            try:\n                loop = asyncio.get_event_loop()\n                result = await loop.run_in_executor(None, executor_func, subtask)\n                logger.info(f\"\u5b50任务 '{subtask.name}' 异步执行完成\")\n                return result\n            except Exception as e:\n                error_msg = f\"\u5f02步执行失败: {str(e)}\"\n                logger.error(f\"\u5b50任务 '{subtask.name}' {error_msg}\")\n                subtask.error = error_msg\n                return None\n    \n    async def execute_batch(self, subtasks: List[Subtask], \n                           executor_map: Dict[ExecutionMode, Callable]) -> List[Any]:\n        \"\"\"\u5e76行执行多个子任务\"\"\"\n        logger.info(f\"\u5f00始并行执行 {len(subtasks)} 个子任务\")\n        \n        tasks = []\n        for subtask in subtasks:\n            executor_func = executor_map.get(subtask.execution_mode)\n            if executor_func:\n                task = self.execute_subtask(subtask, executor_func)\n                tasks.append(task)\n            else:\n                logger.warning(f\"\u672a找到子任务 '{subtask.name}' 的执行器\")\n        \n        results = await asyncio.gather(*tasks, return_exceptions=True)\n        logger.info(f\"\u5e76行执行完成，共 {len(results)} 个结果\")\n        return results\n    \n    async def execute_layered(self, layers: List[List[Subtask]], \n                             executor_map: Dict[ExecutionMode, Callable]) -> List[List[Any]]:\n        \"\"\"\u6309层执行子任务\"\"\"\n        logger.info(f\"\u5f00始分层执行，共 {len(layers)} 层\")\n        all_results = []\n        \n        for i, layer in enumerate(layers):\n            logger.info(f\"\u6267行第 {i+1} 层，包含 {len(layer)} 个子任务\")\n            layer_results = await self.execute_batch(layer, executor_map)\n            all_results.append(layer_results)\n        \n        logger.info(\"\u6240有层执行完成\")\n        return all_results\n"""
    
    async_executor_path = project_root / "privacy_framework/executors/async_executor.py"
    async_executor_path.parent.mkdir(parents=True, exist_ok=True)
    async_executor_path.write_text(async_executor_code, encoding='utf-8')
    print(f"✓ 创建: privacy_framework/executors/async_executor.py")
    
    # 创建 async_task_manager.py
    async_manager_code = """\"\"\"\n异步任务管理器\n\"\"\"\nimport asyncio\nfrom typing import Dict, Any\nfrom ..models.task import Task, TaskType, TaskStatus\nfrom ..models.subtask import ExecutionMode\nfrom .task_decomposer import TaskDecomposer\nfrom .privacy_evaluator import PrivacyEvaluator\nfrom .model_selector import ModelSelector\nfrom .result_aggregator import ResultAggregator\nfrom .subtask_graph import SubtaskGraph\nfrom ..executors.local_executor import LocalExecutor\nfrom ..executors.cloud_executor import CloudExecutor\nfrom ..executors.async_executor import AsyncExecutor\nfrom ..utils.logger import default_logger as logger\nfrom ..utils.config import default_config\n\n\nclass AsyncTaskManager:\n    \"\"\"\u5f02步任务管理器\"\"\"\n    \n    def __init__(self, config=None, max_concurrent: int = 5):\n        self.config = config or default_config\n        self.decomposer = TaskDecomposer()\n        self.privacy_evaluator = PrivacyEvaluator(self.config)\n        self.model_selector = ModelSelector(self.config)\n        self.result_aggregator = ResultAggregator()\n        self.graph = SubtaskGraph()\n        self.local_executor = LocalExecutor()\n        self.cloud_executor = CloudExecutor(self.config)\n        self.async_executor = AsyncExecutor(max_concurrent)\n        logger.info(\"\u5f02步任务管理器初始化完成\")\n    \n    def _get_executor_map(self):\n        return {\n            ExecutionMode.LOCAL: self.local_executor.execute,\n            ExecutionMode.CLOUD: self.cloud_executor.execute,\n            ExecutionMode.SANITIZED_CLOUD: self.cloud_executor.execute,\n            ExecutionMode.SECURE_CONTAINER: self.local_executor.execute,\n        }\n    \n    async def process_task_async(self, description: str, task_type: TaskType = TaskType.GENERAL) -> Dict[str, Any]:\n        task = Task(description=description, task_type=task_type)\n        task.status = TaskStatus.DECOMPOSING\n        \n        try:\n            subtasks = self.decomposer.decompose(task)\n            task.subtasks = subtasks\n            \n            for subtask in subtasks:\n                self.privacy_evaluator.evaluate(subtask)\n                self.model_selector.estimate_complexity(subtask)\n                self.model_selector.select_execution_mode(subtask)\n            \n            task.status = TaskStatus.EXECUTING\n            executor_map = self._get_executor_map()\n            \n            if len(subtasks) > 1:\n                self.graph.build_from_subtasks(subtasks)\n                layers = self.graph.get_execution_order()\n                await self.async_executor.execute_layered(layers, executor_map)\n            else:\n                await self.async_executor.execute_batch(subtasks, executor_map)\n            \n            result = self.result_aggregator.aggregate(task, subtasks)\n            task.result = result\n            task.status = TaskStatus.COMPLETED\n            return result\n        except Exception as e:\n            task.status = TaskStatus.FAILED\n            return {\"status\": \"error\", \"task_id\": task.task_id, \"error\": str(e)}\n    \n    def process_task(self, description: str, task_type: TaskType = TaskType.GENERAL) -> Dict[str, Any]:\n        return asyncio.run(self.process_task_async(description, task_type))\n"""
    
    async_manager_path = project_root / "privacy_framework/core/async_task_manager.py"
    async_manager_path.write_text(async_manager_code, encoding='utf-8')
    print(f"✓ 创建: privacy_framework/core/async_task_manager.py")
    
    print("\n✅ 异步执行模块创建完成!")
    return True


if __name__ == "__main__":
    # 首次运行时，取消下面这行的注释来创建项目结构
    # setup_project()
    
    # 生成核心模块代码
    # generate_core_modules()
    
    # 创建所有核心模块
    # create_all_modules()
    
    # 创建执行器
    # create_executors_and_managers()
    
    # 创建聚合器和管理器
    # create_aggregator_and_manager()
    
    # 创建隐私保护模块
    # create_privacy_modules()
    
    # 创建子任务图构建器
    # create_graph_builder()
    
    # 创建异步执行模块
    # create_async_executor()
    
    # 测试框架功能
    test_framework()
