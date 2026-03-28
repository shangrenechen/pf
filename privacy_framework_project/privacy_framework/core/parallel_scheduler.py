#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
并行调度器 - 基于 DAG 的高性能任务调度

算法特性:
- 基于拓扑排序的层次化调度
- 支持并行执行同一层的独立任务
- 动态负载均衡
- 失败重试机制
"""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Any, Callable
from collections import defaultdict

from ..models.subtask import Subtask, ExecutionMode
from .subtask_graph import SubtaskGraph
from ..utils.logger import default_logger as logger


class ParallelScheduler:
    """
    并行调度器
    
    核心算法:
    1. 构建 DAG 依赖图
    2. 拓扑排序分层
    3. 每层并行执行
    4. 动态负载均衡
    """
    
    def __init__(self, max_workers: int = 4, retry_limit: int = 3):
        """
        初始化调度器
        
        Args:
            max_workers: 最大并行工作线程数
            retry_limit: 失败重试次数
        """
        self.max_workers = max_workers
        self.retry_limit = retry_limit
        self.graph = SubtaskGraph()
        self.execution_stats = defaultdict(dict)
        
        logger.info(
            f"并行调度器初始化: max_workers={max_workers}, "
            f"retry_limit={retry_limit}"
        )
    
    def schedule_and_execute(
        self,
        subtasks: List[Subtask],
        executor_map: Dict[ExecutionMode, Callable]
    ) -> Dict[str, Any]:
        """
        调度并执行子任务
        
        Args:
            subtasks: 子任务列表
            executor_map: 执行模式到执行器的映射
        
        Returns:
            执行统计信息
        """
        start_time = time.time()
        
        # 步骤 1: 构建依赖图
        logger.info("⚙️  步骤 1/4: 构建任务依赖图...")
        self.graph.build_from_subtasks(subtasks)
        
        # 步骤 2: 获取执行层次
        logger.info("⚙️  步骤 2/4: 计算执行层次...")
        layers = self.graph.get_execution_order()
        logger.info(f"📊 分为 {len(layers)} 层，可并行执行")
        
        # 步骤 3: 逐层并行执行
        logger.info("⚙️  步骤 3/4: 开始并行执行...")
        total_executed = 0
        total_failed = 0
        
        for layer_idx, layer_subtasks in enumerate(layers):
            logger.info(
                f"\n🚀 执行第 {layer_idx + 1}/{len(layers)} 层: "
                f"{len(layer_subtasks)} 个并行任务"
            )
            
            # 并行执行当前层
            results = self._execute_layer_parallel(
                layer_subtasks,
                executor_map
            )
            
            # 统计结果
            for subtask_id, success in results.items():
                if success:
                    total_executed += 1
                    self.graph.mark_completed(subtask_id)
                else:
                    total_failed += 1
                    self.graph.mark_failed(subtask_id)
        
        # 步骤 4: 生成统计报告
        elapsed_time = time.time() - start_time
        
        stats = {
            "total_subtasks": len(subtasks),
            "executed": total_executed,
            "failed": total_failed,
            "layers": len(layers),
            "elapsed_time": elapsed_time,
            "avg_time_per_task": elapsed_time / len(subtasks) if subtasks else 0,
            "parallelism_factor": len(subtasks) / len(layers) if layers else 1,
        }
        
        logger.info(
            f"\n✅ 步骤 4/4: 执行完成\n"
            f"  总任务数: {stats['total_subtasks']}\n"
            f"  成功: {stats['executed']}\n"
            f"  失败: {stats['failed']}\n"
            f"  层数: {stats['layers']}\n"
            f"  总耗时: {stats['elapsed_time']:.2f}s\n"
            f"  平均耗时: {stats['avg_time_per_task']:.2f}s/任务\n"
            f"  并行度: {stats['parallelism_factor']:.2f}x"
        )
        
        return stats
    
    def _execute_layer_parallel(
        self,
        layer_subtasks: List[Subtask],
        executor_map: Dict[ExecutionMode, Callable]
    ) -> Dict[str, bool]:
        """
        并行执行一层任务
        
        Args:
            layer_subtasks: 当前层的子任务
            executor_map: 执行器映射
        
        Returns:
            {subtask_id: success} 字典
        """
        results = {}
        
        # 如果只有一个任务，直接执行
        if len(layer_subtasks) == 1:
            subtask = layer_subtasks[0]
            success = self._execute_with_retry(subtask, executor_map)
            results[subtask.subtask_id] = success
            return results
        
        # 多任务并行执行
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_subtask = {
                executor.submit(
                    self._execute_with_retry,
                    subtask,
                    executor_map
                ): subtask
                for subtask in layer_subtasks
            }
            
            # 等待完成
            for future in as_completed(future_to_subtask):
                subtask = future_to_subtask[future]
                try:
                    success = future.result()
                    results[subtask.subtask_id] = success
                    
                    status = "✅ 成功" if success else "❌ 失败"
                    logger.info(f"  {status} - {subtask.name}")
                    
                except Exception as e:
                    logger.error(f"  ❌ 异常 - {subtask.name}: {e}")
                    results[subtask.subtask_id] = False
        
        return results
    
    def _execute_with_retry(
        self,
        subtask: Subtask,
        executor_map: Dict[ExecutionMode, Callable]
    ) -> bool:
        """
        带重试的执行
        
        Args:
            subtask: 子任务
            executor_map: 执行器映射
        
        Returns:
            是否成功
        """
        executor = executor_map.get(subtask.execution_mode)
        if not executor:
            logger.error(
                f"未找到执行器: {subtask.execution_mode}"
            )
            return False
        
        for attempt in range(self.retry_limit):
            try:
                start_time = time.time()
                
                # 执行任务
                executor(subtask)
                
                elapsed = time.time() - start_time
                
                # 记录统计
                self.execution_stats[subtask.subtask_id] = {
                    "attempts": attempt + 1,
                    "elapsed_time": elapsed,
                    "success": True
                }
                
                if attempt > 0:
                    logger.info(
                        f"  重试成功 ({attempt + 1}/{self.retry_limit}): "
                        f"{subtask.name}"
                    )
                
                return True
                
            except Exception as e:
                logger.warning(
                    f"  尝试 {attempt + 1}/{self.retry_limit} 失败: "
                    f"{subtask.name} - {e}"
                )
                
                if attempt < self.retry_limit - 1:
                    # 指数退避
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
        
        # 所有重试都失败
        self.execution_stats[subtask.subtask_id] = {
            "attempts": self.retry_limit,
            "success": False
        }
        
        return False
    
    def get_execution_stats(self) -> Dict[str, Any]:
        """获取执行统计信息"""
        return dict(self.execution_stats)
