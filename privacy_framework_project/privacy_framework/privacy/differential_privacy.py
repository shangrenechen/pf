#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
差分隐私模块 - 学术级隐私保护

差分隐私是一种数学上严格的隐私保护框架，通过在数据中添加随机噪声，
使得无法从结果中推断出单个个体的信息。
"""
from typing import Union, List, Dict, Any
import numpy as np

try:
    from diffprivlib.mechanisms import Laplace, Gaussian
    from diffprivlib.tools import mean, sum as dp_sum, count_nonzero
    DIFFPRIVLIB_AVAILABLE = True
except ImportError:
    DIFFPRIVLIB_AVAILABLE = False

from ..utils.logger import default_logger as logger


class DifferentialPrivacy:
    """
    差分隐私处理器
    
    参数：
        epsilon (float): 隐私预算，越小隐私保护越强，但数据准确性越低
                        常用值：0.1(强隐私), 1.0(中等), 10.0(弱隐私)
        delta (float): 失败概率，通常设为 1/n^2，n 为数据集大小
    """
    
    def __init__(self, epsilon: float = 1.0, delta: float = 1e-5):
        if not DIFFPRIVLIB_AVAILABLE:
            raise ImportError(
                "diffprivlib 未安装。请运行: pip install diffprivlib"
            )
        
        self.epsilon = epsilon
        self.delta = delta
        
        logger.info(
            f"差分隐私初始化: epsilon={epsilon}, delta={delta}"
        )
    
    def add_noise(self, value: float, sensitivity: float = 1.0) -> float:
        """
        对单个数值添加 Laplace 噪声
        
        Args:
            value: 原始数值
            sensitivity: 敏感度，表示单个个体对结果的最大影响
        
        Returns:
            添加噪声后的数值
        
        Example:
            >>> dp = DifferentialPrivacy(epsilon=1.0)
            >>> noisy_value = dp.add_noise(100.0, sensitivity=1.0)
            >>> print(noisy_value)  # 约 100 ± 几个单位
        """
        mechanism = Laplace(epsilon=self.epsilon, sensitivity=sensitivity)
        noisy_value = mechanism.randomise(value)
        
        logger.debug(
            f"添加 Laplace 噪声: {value:.2f} -> {noisy_value:.2f} "
            f"(epsilon={self.epsilon}, sensitivity={sensitivity})"
        )
        
        return noisy_value
    
    def private_mean(
        self,
        data: Union[List[float], np.ndarray],
        bounds: tuple = (0, 1)
    ) -> float:
        """计算差分隐私平均值"""
        data_array = np.array(data)
        result = mean(
            data_array,
            epsilon=self.epsilon,
            bounds=bounds
        )
        
        logger.info(
            f"差分隐私平均值: 真实={np.mean(data_array):.2f}, "
            f"隐私={result:.2f}"
        )
        
        return result


def get_recommended_epsilon(privacy_level: str) -> float:
    """根据隐私级别获取推荐的 epsilon 值"""
    recommendations = {
        "high": 0.1,      # 强隐私保护
        "medium": 1.0,    # 中等隐私保护
        "low": 10.0       # 弱隐私保护
    }
    return recommendations.get(privacy_level.lower(), 1.0)


class AdaptivePrivacyBudget:
    """
    自适应隐私预算分配器
    
    算法特性:
    - 指数衰减策略
    - 基于重要性的动态分配
    - 隐私损失跟踪
    - 组合定理优化
    """
    
    def __init__(
        self,
        total_epsilon: float = 1.0,
        delta: float = 1e-5,
        allocation_strategy: str = "adaptive"
    ):
        self.total_epsilon = total_epsilon
        self.delta = delta
        self.allocation_strategy = allocation_strategy
        self.spent_epsilon = 0.0
        self.query_history = []
        self.alpha = 0.1
        
        logger.info(
            f"自适应隐私预算分配器初始化: "
            f"总预算={total_epsilon:.3f}, 策略={allocation_strategy}"
        )
    
    def allocate_budget(
        self,
        query_importance: float = 1.0,
        remaining_queries: int = 1,
        sensitivity: float = 1.0
    ) -> Dict[str, float]:
        """分配隐私预算"""
        available = self.total_epsilon - self.spent_epsilon
        
        if available <= 0:
            logger.warning("隐私预算已耗尽！")
            return {
                "epsilon": 0.0,
                "noise_scale": float('inf'),
                "available": 0.0
            }
        
        if self.allocation_strategy == "uniform":
            allocated = available / remaining_queries if remaining_queries > 0 else available
        elif self.allocation_strategy == "exponential":
            allocated = self.total_epsilon * ((1 - self.alpha) ** len(self.query_history))
            allocated = min(allocated, available)
        else:  # adaptive
            base = available / remaining_queries if remaining_queries > 0 else available
            importance_factor = 0.5 + query_importance * 0.5
            allocated = min(base * importance_factor, available * 0.5)
        
        noise_scale = sensitivity / allocated if allocated > 0 else float('inf')
        
        self.spent_epsilon += allocated
        self.query_history.append({
            "allocated": allocated,
            "importance": query_importance,
            "sensitivity": sensitivity
        })
        
        logger.info(
            f"隐私预算分配: ε={allocated:.4f}, "
            f"噪声={noise_scale:.4f}, 剩余={available-allocated:.4f}"
        )
        
        return {
            "epsilon": allocated,
            "noise_scale": noise_scale,
            "available": available - allocated,
            "total_spent": self.spent_epsilon
        }
    
    def calculate_composition_bound(self, query_count: int) -> float:
        """计算组合隐私损失界"""
        if query_count == 0:
            return 0.0
        composition_factor = np.sqrt(2 * query_count * np.log(1 / self.delta))
        return composition_factor * self.spent_epsilon / query_count
    
    def recommend_noise_level(self, sensitivity: float, target_epsilon: float) -> Dict[str, float]:
        """推荐噪声水平"""
        laplace_scale = sensitivity / target_epsilon if target_epsilon > 0 else float('inf')
        gaussian_factor = np.sqrt(2 * np.log(1.25 / self.delta))
        gaussian_scale = (sensitivity * gaussian_factor) / target_epsilon if target_epsilon > 0 else float('inf')
        
        return {
            "laplace_scale": laplace_scale,
            "gaussian_scale": gaussian_scale,
            "sensitivity": sensitivity,
            "epsilon": target_epsilon
        }
    
    def get_budget_status(self) -> Dict[str, Any]:
        """获取预算状态"""
        remaining = self.total_epsilon - self.spent_epsilon
        usage_rate = self.spent_epsilon / self.total_epsilon if self.total_epsilon > 0 else 0
        
        return {
            "total_epsilon": self.total_epsilon,
            "spent_epsilon": self.spent_epsilon,
            "remaining_epsilon": remaining,
            "usage_rate": usage_rate,
            "query_count": len(self.query_history),
            "composition_bound": self.calculate_composition_bound(len(self.query_history))
        }