"""
TDW 指标收集器

收集和计算TDW任务的性能指标：
- TR↑（任务成功率）
- MD↓（移动距离）
- TC (K)↓（计算成本）
- IT (s)↓（推理时间）
"""

import time
import psutil
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from ..utils.logger import default_logger as logger


@dataclass
class TdwMetrics:
    """
    TDW 任务指标
    
    指标说明：
    - TR (Task Success Rate): 任务成功率，越高越好
    - MD (Movement Distance): 移动距离，越低越好
    - TC (Computation Cost): 计算成本（千单位），越低越好
    - IT (Inference Time): 推理时间（秒），越低越好
    """
    # 任务成功率（%）
    task_success_rate: float = 0.0
    
    # 移动距离（步数或单位距离）
    movement_distance: float = 0.0
    
    # 计算成本（千单位，基于token或CPU时间）
    computation_cost_k: float = 0.0
    
    # 推理时间（秒）
    inference_time_s: float = 0.0
    
    # 额外指标
    total_steps: int = 0
    total_tokens: int = 0
    total_time: float = 0.0
    episodes_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "TR": self.task_success_rate,  # ↑ 越高越好
            "MD": self.movement_distance,  # ↓ 越低越好
            "TC_K": self.computation_cost_k,  # ↓ 越低越好
            "IT_s": self.inference_time_s,  # ↓ 越低越好
            "total_steps": self.total_steps,
            "total_tokens": self.total_tokens,
            "total_time": self.total_time,
            "episodes_count": self.episodes_count
        }
    
    def __str__(self) -> str:
        """格式化输出"""
        return (
            f"📊 TDW 任务指标:\n"
            f"  TR↑ (任务成功率): {self.task_success_rate:.2f}%\n"
            f"  MD↓ (移动距离): {self.movement_distance:.2f}\n"
            f"  TC↓ (计算成本): {self.computation_cost_k:.2f}K\n"
            f"  IT↓ (推理时间): {self.inference_time_s:.2f}s\n"
            f"  总步数: {self.total_steps}\n"
            f"  总Token: {self.total_tokens}\n"
            f"  总耗时: {self.total_time:.2f}s"
        )


class TdwMetricsCollector:
    """
    TDW 指标收集器
    
    功能：
    1. 收集任务执行过程中的各项指标
    2. 计算任务成功率、移动距离、计算成本、推理时间
    3. 输出格式化的指标报告
    """
    
    def __init__(self):
        self.process = psutil.Process(os.getpid())
        self.start_time = None
        self.start_cpu_time = None
        self.start_memory = None
        
        # 累计指标
        self.total_inference_time = 0.0
        self.total_tokens = 0
        self.total_steps = 0
        self.total_movement = 0.0  # 累计移动距离
        
        # Episode指标
        self.episode_results: List[Dict[str, Any]] = []
        
        logger.info("TDW 指标收集器初始化完成")
    
    def start_collection(self):
        """开始收集指标"""
        self.start_time = time.time()
        self.start_cpu_time = self.process.cpu_times().user + self.process.cpu_times().system
        self.start_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        
        # 重置累计指标
        self.total_inference_time = 0.0
        self.total_tokens = 0
        self.total_steps = 0
        self.total_movement = 0.0
        self.episode_results = []
        
        logger.debug("📊 开始收集指标")
    
    def record_inference(self, inference_time: float, tokens: int = 0):
        """
        记录一次推理
        
        Args:
            inference_time: 推理时间（秒）
            tokens: 消耗的token数
        """
        self.total_inference_time += inference_time
        if tokens > 0:
            self.total_tokens += tokens
        logger.debug(f"📊 记录推理: {inference_time:.3f}s, {tokens} tokens")
    
    def record_step(self, movement_distance: float = 1.0):
        """
        记录一步移动
        
        Args:
            movement_distance: 移动距离（默认1步=1单位）
        """
        self.total_steps += 1
        self.total_movement += movement_distance
        logger.debug(f"📊 记录移动: {movement_distance:.2f} (累计: {self.total_movement:.2f})")
    
    def record_episode(self, episode_result: Dict[str, Any]):
        """
        记录一个episode的结果
        
        Args:
            episode_result: Episode结果，包含finish, total, steps等
        """
        self.episode_results.append(episode_result)
        logger.debug(f"📊 记录Episode: finish={episode_result.get('finish', 0)}/{episode_result.get('total', 0)}")
    
    def calculate_metrics(self) -> TdwMetrics:
        """
        计算最终指标
        
        Returns:
            TdwMetrics: 计算得到的指标
        """
        # 1. 任务成功率（TR）
        total_finish = sum(ep.get("finish", 0) for ep in self.episode_results)
        total_objects = sum(ep.get("total", 0) for ep in self.episode_results)
        task_success_rate = (total_finish / total_objects * 100) if total_objects > 0 else 0.0
        
        # 2. 移动距离（MD）
        # 使用步数作为移动距离的近似（每步约1单位距离）
        # 如果有精确的移动距离数据，可以使用
        movement_distance = self.total_movement if self.total_movement > 0 else self.total_steps
        
        # 3. 计算成本（TC，千单位）
        # 使用token数作为计算成本的近似（1K tokens = 1K单位）
        # 也可以使用CPU时间
        end_cpu_time = self.process.cpu_times().user + self.process.cpu_times().system
        cpu_time_used = end_cpu_time - (self.start_cpu_time or 0)
        # 使用token数（更准确）或CPU时间（备选）
        if self.total_tokens > 0:
            computation_cost_k = self.total_tokens / 1000.0  # 转换为千单位
        else:
            computation_cost_k = cpu_time_used / 1000.0  # CPU时间（秒）转换为千单位
        
        # 4. 推理时间（IT）
        inference_time_s = self.total_inference_time
        
        # 总时间
        total_time = time.time() - (self.start_time or time.time())
        
        metrics = TdwMetrics(
            task_success_rate=task_success_rate,
            movement_distance=movement_distance,
            computation_cost_k=computation_cost_k,
            inference_time_s=inference_time_s,
            total_steps=self.total_steps,
            total_tokens=self.total_tokens,
            total_time=total_time,
            episodes_count=len(self.episode_results)
        )
        
        logger.info("✅ 指标计算完成")
        return metrics
    
    def get_summary(self) -> str:
        """
        获取指标摘要（格式化输出）
        
        Returns:
            格式化的指标字符串
        """
        metrics = self.calculate_metrics()
        return str(metrics)
    
    def export_to_json(self, filepath: str):
        """
        导出指标到JSON文件
        
        Args:
            filepath: 输出文件路径
        """
        metrics = self.calculate_metrics()
        import json
        from pathlib import Path
        
        output_path = Path(filepath)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "metrics": metrics.to_dict(),
            "episode_results": self.episode_results,
            "timestamp": time.time()
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"📊 指标已导出到: {filepath}")

