"""
评估系统桥接 - 连接框架的结果聚合和StarDojo的任务评估
"""

import threading
import time
from typing import Dict, Any, List, Optional
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class EvaluationTimeoutError(Exception):
    """评估超时异常"""
    pass


class EvaluationBridge:
    """
    评估系统桥接器
    
    负责：
    1. 将框架的执行结果转换为StarDojo的评估格式
    2. 调用StarDojo的TaskBase.evaluate方法
    3. 整合评估结果到框架的结果聚合中
    """
    
    def __init__(self, evaluation_timeout: int = 10):
        """
        初始化评估桥接器
        
        Args:
            evaluation_timeout: 评估超时时间（秒），默认10秒
        """
        self.evaluation_history = []
        self.evaluation_timeout = evaluation_timeout
        logger.info(f"评估系统桥接器已初始化（超时时间: {evaluation_timeout}秒）")
    
    def _evaluate_with_timeout(self, stardojo_task: Any, obs: Dict[str, Any], 
                               task_proxy: Any, timeout: int) -> Dict[str, Any]:
        """
        带超时的评估方法（使用线程实现）
        
        Args:
            stardojo_task: StarDojo任务对象
            obs: 游戏观察状态
            task_proxy: 任务代理
            timeout: 超时时间（秒）
            
        Returns:
            Dict: 评估结果
            
        Raises:
            EvaluationTimeoutError: 如果评估超时
        """
        start_time = time.time()
        result_container = {'result': None, 'exception': None}
        
        def evaluate_task():
            """在单独线程中执行评估"""
            try:
                result_container['result'] = stardojo_task.evaluate(obs, task_proxy)
            except Exception as e:
                result_container['exception'] = e
        
        # 创建并启动评估线程
        eval_thread = threading.Thread(target=evaluate_task, daemon=True)
        eval_thread.start()
        eval_thread.join(timeout=timeout)
        
        elapsed_time = time.time() - start_time
        
        # 检查是否超时
        if eval_thread.is_alive():
            logger.warning(f"⚠️  评估线程仍在运行，可能已超时（已等待 {elapsed_time:.2f}秒）")
            raise EvaluationTimeoutError(f"评估超时（{elapsed_time:.2f}秒）")
        
        # 检查是否有异常
        if result_container['exception']:
            raise result_container['exception']
        
        # 检查是否有结果
        if result_container['result'] is None:
            raise EvaluationTimeoutError(f"评估未返回结果（耗时 {elapsed_time:.2f}秒）")
        
        # 记录耗时警告
        if elapsed_time > timeout * 0.8:
            logger.warning(f"⚠️  评估耗时较长: {elapsed_time:.2f}秒（超时时间: {timeout}秒）")
        
        return result_container['result']
    
    def evaluate_with_stardojo(self, stardojo_task: Any, obs: Dict[str, Any], 
                               task_proxy: Any, subtasks: List[Subtask],
                               last_action: Optional[str] = None,
                               game_executor: Optional[Any] = None) -> Dict[str, Any]:
        """
        使用StarDojo的评估器评估任务完成情况
        
        Args:
            stardojo_task: StarDojo任务对象
            obs: 游戏观察状态
            task_proxy: 任务代理
            game_executor: 🆕 游戏执行器，用于获取最新观察
            subtasks: 已执行的子任务列表
            last_action: 上次执行的动作类型（用于校验评估结果）
            
        Returns:
            Dict: 评估结果
        """
        logger.info("🔍 开始使用StarDojo评估器评估任务...")
        start_time = time.time()
        
        # 🔧 修复：在评估前尝试获取最新观察
        if game_executor:
            try:
                fresh_obs = game_executor.get_current_observation()
                if fresh_obs and isinstance(fresh_obs, dict) and len(fresh_obs) > 0:
                    logger.debug("✅ 已从游戏执行器获取最新观察")
                    obs = fresh_obs
            except Exception as e:
                logger.debug(f"⚠️  从游戏执行器获取观察失败: {e}")
        
        try:
            # 调用StarDojo的评估方法（带超时保护）
            evaluation = self._evaluate_with_timeout(
                stardojo_task, obs, task_proxy, self.evaluation_timeout
            )
            
            # 提取评估结果
            completed = evaluation.get("completed", False)
            current_quantity = evaluation.get("quantity", 0)
            target_quantity = stardojo_task.quantity
            
            # 计算完成度
            completion_rate = (current_quantity / target_quantity * 100) if target_quantity > 0 else 0
            
            logger.info(f"✅ 评估完成")
            logger.info(f"   状态: {'已完成' if completed else '进行中'}")
            logger.info(f"   进度: {current_quantity}/{target_quantity} ({completion_rate:.1f}%)")
            
            # 构建评估结果
            result = {
                "status": "completed" if completed else "in_progress",
                "completed": completed,
                "current_quantity": current_quantity,
                "target_quantity": target_quantity,
                "completion_rate": completion_rate,
                "evaluator": stardojo_task.evaluator,
                "object": stardojo_task.object,
            }
            
            # 🆕 校验评估结果的合理性
            is_valid, validation_msg = self._validate_evaluation_result(
                result, last_action, subtasks
            )
            
            if not is_valid:
                logger.warning(f"⚠️  评估结果可能不准确: {validation_msg}")
                result["validation_warning"] = validation_msg
                result["is_suspicious"] = True
            else:
                result["is_suspicious"] = False
            
            # 记录评估历史
            self.evaluation_history.append({
                "task_description": stardojo_task.llm_description,
                "evaluation": result,
                "subtasks_count": len(subtasks),
            })
            
            elapsed_time = time.time() - start_time
            logger.info(f"⏱️  评估耗时: {elapsed_time:.2f}秒")
            
            return result
            
        except EvaluationTimeoutError as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ 评估超时: {str(e)}")
            logger.error(f"   耗时: {elapsed_time:.2f}秒")
            logger.error(f"   建议: 检查游戏是否卡顿，或增加评估超时时间")
            
            # 返回超时结果，但不标记为完成
            return {
                "status": "timeout",
                "error": str(e),
                "completed": False,
                "current_quantity": 0,
                "target_quantity": getattr(stardojo_task, 'quantity', 0),
                "completion_rate": 0.0,
                "timeout": True,
            }
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ 评估失败: {str(e)}")
            logger.error(f"   耗时: {elapsed_time:.2f}秒")
            import traceback
            logger.error(f"   堆栈跟踪:\n{traceback.format_exc()}")
            
            return {
                "status": "error",
                "error": str(e),
                "completed": False,
                "current_quantity": 0,
                "target_quantity": getattr(stardojo_task, 'quantity', 0),
                "completion_rate": 0.0,
            }
    
    def evaluate_subtask_contribution(self, subtask: Subtask, 
                                     before_obs: Dict[str, Any],
                                     after_obs: Dict[str, Any]) -> Dict[str, Any]:
        """
        评估单个子任务的贡献度
        
        Args:
            subtask: 子任务
            before_obs: 执行前的观察状态
            after_obs: 执行后的观察状态
            
        Returns:
            Dict: 贡献度评估
        """
        logger.info(f"📊 评估子任务贡献: {subtask.name}")
        
        contribution = {
            "subtask_name": subtask.name,
            "action_type": subtask.metadata.get("action_type", "unknown"),
            "executed": subtask.result is not None,
            "success": False,
            "changes": [],
        }
        
        # 检查是否成功执行
        if subtask.result and subtask.result.get("status") == "success":
            contribution["success"] = True
        
        # 检测环境变化
        if before_obs and after_obs:
            changes = self._detect_state_changes(before_obs, after_obs, subtask)
            contribution["changes"] = changes
            contribution["has_impact"] = len(changes) > 0
        
        logger.info(f"   成功: {contribution['success']}")
        logger.info(f"   影响: {len(contribution['changes'])} 个变化")
        
        return contribution
    
    def _detect_state_changes(self, before: Dict[str, Any], 
                             after: Dict[str, Any], 
                             subtask: Subtask) -> List[Dict[str, Any]]:
        """检测游戏状态变化"""
        changes = []
        
        # 检查库存变化
        if "inventory" in before and "inventory" in after:
            inv_changes = self._compare_inventory(before["inventory"], after["inventory"])
            changes.extend(inv_changes)
        
        # 检查周围环境变化
        if "surroundingsdata" in before and "surroundingsdata" in after:
            env_changes = self._compare_surroundings(
                before["surroundingsdata"], 
                after["surroundingsdata"]
            )
            changes.extend(env_changes)
        
        # 检查技能变化
        if "player" in before and "player" in after:
            if "skills" in before["player"] and "skills" in after["player"]:
                skill_changes = self._compare_skills(
                    before["player"]["skills"],
                    after["player"]["skills"]
                )
                changes.extend(skill_changes)
        
        return changes
    
    def _compare_inventory(self, before: List, after: List) -> List[Dict[str, Any]]:
        """比较库存变化"""
        changes = []
        
        # 简化比较（实际应该更详细）
        if len(after) != len(before):
            changes.append({
                "type": "inventory",
                "change": "items_changed",
                "details": f"物品数量变化: {len(before)} -> {len(after)}"
            })
        
        return changes
    
    def _compare_surroundings(self, before: List, after: List) -> List[Dict[str, Any]]:
        """比较周围环境变化"""
        changes = []
        
        # 统计物体数量
        before_count = len([t for t in before if t.get("object_at_tile")])
        after_count = len([t for t in after if t.get("object_at_tile")])
        
        if before_count != after_count:
            changes.append({
                "type": "environment",
                "change": "objects_changed",
                "details": f"物体数量变化: {before_count} -> {after_count}"
            })
        
        return changes
    
    def _compare_skills(self, before: Dict, after: Dict) -> List[Dict[str, Any]]:
        """比较技能变化"""
        changes = []
        
        for skill_name, after_val in after.items():
            before_val = before.get(skill_name, 0)
            if after_val != before_val:
                changes.append({
                    "type": "skill",
                    "change": f"{skill_name}_increased",
                    "details": f"{skill_name}: {before_val} -> {after_val}"
                })
        
        return changes
    
    def create_evaluation_summary(self, task_result: Dict[str, Any],
                                  stardojo_evaluation: Dict[str, Any],
                                  subtask_contributions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        创建综合评估摘要
        
        Args:
            task_result: 框架的任务结果
            stardojo_evaluation: StarDojo的评估结果
            subtask_contributions: 子任务贡献列表
            
        Returns:
            Dict: 综合评估摘要
        """
        logger.info("📋 创建综合评估摘要...")
        
        # 统计成功的子任务
        successful_subtasks = sum(1 for c in subtask_contributions if c.get("success", False))
        total_subtasks = len(subtask_contributions)
        
        # 统计有影响的子任务
        impactful_subtasks = sum(1 for c in subtask_contributions if c.get("has_impact", False))
        
        # 综合评估
        summary = {
            "overall_status": stardojo_evaluation.get("status", "unknown"),
            "task_completed": stardojo_evaluation.get("completed", False),
            "completion_rate": stardojo_evaluation.get("completion_rate", 0),
            "execution_statistics": {
                "total_subtasks": total_subtasks,
                "successful_subtasks": successful_subtasks,
                "impactful_subtasks": impactful_subtasks,
                "success_rate": (successful_subtasks / total_subtasks * 100) if total_subtasks > 0 else 0,
                "impact_rate": (impactful_subtasks / total_subtasks * 100) if total_subtasks > 0 else 0,
            },
            "progress": {
                "current": stardojo_evaluation.get("current_quantity", 0),
                "target": stardojo_evaluation.get("target_quantity", 0),
                "remaining": stardojo_evaluation.get("target_quantity", 0) - stardojo_evaluation.get("current_quantity", 0),
            },
            "stardojo_evaluation": stardojo_evaluation,
            "subtask_contributions": subtask_contributions,
        }
        
        logger.info("✅ 评估摘要创建完成")
        logger.info(f"   整体状态: {summary['overall_status']}")
        logger.info(f"   完成率: {summary['completion_rate']:.1f}%")
        logger.info(f"   子任务成功率: {summary['execution_statistics']['success_rate']:.1f}%")
        
        return summary
    
    def get_evaluation_history(self) -> List[Dict[str, Any]]:
        """获取评估历史"""
        return self.evaluation_history
    
    def clear_history(self):
        """清除评估历史"""
        self.evaluation_history = []
        logger.info("评估历史已清除")
    
    def _validate_evaluation_result(self, result: Dict[str, Any], 
                                   last_action: Optional[str],
                                   subtasks: List[Subtask]) -> tuple[bool, str]:
        """
        🆕 校验评估结果的合理性
        
        Args:
            result: 评估结果
            last_action: 上次执行的动作
            subtasks: 已执行的子任务列表
            
        Returns:
            (is_valid, message): 是否有效及原因
        """
        current_qty = result.get('current_quantity', 0)
        evaluator = result.get('evaluator', '')
        
        # 检查1: 如果有关键动作但进度为0，可能是评估时机问题
        if current_qty == 0 and last_action:
            # 检查最近的子任务是否包含关键动作
            recent_subtasks = subtasks[-5:] if len(subtasks) >= 5 else subtasks
            has_key_action = any(
                subtask.result and 
                subtask.result.get('action_type') in ['use', 'harvest', 'plant', 'water']
                for subtask in recent_subtasks
            )
            
            if has_key_action:
                return False, f"检测到关键动作({last_action})但进度为0，可能是评估时机不当"
        
        # 检查2: 浇水任务特殊处理
        if evaluator == 'water' and current_qty == 0:
            # 检查是否有use动作
            use_actions = sum(
                1 for subtask in subtasks[-10:]
                if subtask.result and subtask.result.get('action_type') == 'use'
            )
            
            if use_actions > 3:
                return False, f"浇水任务执行了{use_actions}次use动作但进度为0，评估器可能有问题"
        
        return True, "评估结果正常"
    
    def export_evaluation_report(self, filepath: str):
        """导出评估报告"""
        import json
        
        try:
            report = {
                "total_evaluations": len(self.evaluation_history),
                "evaluations": self.evaluation_history,
            }
            
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 评估报告已导出到: {filepath}")
        except Exception as e:
            logger.error(f"❌ 导出评估报告失败: {str(e)}")

