"""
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
    def openai_api_base(self) -> str:
        return self.get_env("OPENAI_API_BASE", "")
    
    @property
    def openai_model(self) -> str:
        return self.get_env("OPENAI_MODEL", "gpt-3.5-turbo")
    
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
