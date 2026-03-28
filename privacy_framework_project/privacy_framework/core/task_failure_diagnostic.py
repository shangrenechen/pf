#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
任务失败诊断分析器

功能：
1. 收集任务执行信息（子任务、LLM推理、框架规划等）
2. 调用LLM分析失败原因
3. 区分是模型推理问题还是框架缺陷
"""
from typing import Dict, Any, List, Optional
import logging
import json
from datetime import datetime

logger = logging.getLogger(__name__)


class TaskFailureDiagnostic:
    """任务失败诊断分析器"""
    
    def __init__(self, llm_provider=None):
        """
        初始化诊断分析器
        
        Args:
            llm_provider: LLM提供者（可选，如果提供则使用LLM分析，否则返回基础分析）
        """
        self.llm_provider = llm_provider
        self.diagnostic_history: List[Dict[str, Any]] = []
    
    def analyze_task_failure(
        self,
        task_info: Dict[str, Any],
        subtask_execution_history: List[Dict[str, Any]],
        llm_reasoning_history: List[str],
        framework_planning: Dict[str, Any],
        final_evaluation: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        分析任务失败原因
        
        Args:
            task_info: 任务基本信息（任务类型、目标、数量等）
            subtask_execution_history: 子任务执行历史
            llm_reasoning_history: LLM推理历史
            framework_planning: 框架规划信息（子任务列表、路径规划等）
            final_evaluation: 最终评估结果（完成率、进度等）
        
        Returns:
            诊断报告，包含：
            - failure_category: 失败类别（"model_reasoning" / "framework_defect" / "unknown"）
            - root_cause: 根本原因分析
            - model_issues: 模型推理问题列表
            - framework_issues: 框架缺陷列表
            - recommendations: 改进建议
        """
        logger.info("🔍 开始分析任务失败原因...")
        
        # 1. 收集诊断数据
        diagnostic_data = self._collect_diagnostic_data(
            task_info, subtask_execution_history, llm_reasoning_history,
            framework_planning, final_evaluation
        )
        
        # 2. 基础分析（无需LLM）
        basic_analysis = self._basic_analysis(diagnostic_data)
        
        # 3. LLM深度分析（如果提供了LLM）
        if self.llm_provider:
            try:
                llm_analysis = self._llm_analysis(diagnostic_data, basic_analysis)
                # 合并分析结果
                analysis = {**basic_analysis, **llm_analysis}
            except Exception as e:
                logger.warning(f"⚠️ LLM分析失败: {e}，使用基础分析结果")
                analysis = basic_analysis
        else:
            analysis = basic_analysis
        
        # 4. 生成诊断报告
        diagnostic_report = {
            "timestamp": datetime.now().isoformat(),
            "task_info": task_info,
            "analysis": analysis,
            "diagnostic_data": diagnostic_data,
        }
        
        # 5. 保存到历史
        self.diagnostic_history.append(diagnostic_report)
        
        # 6. 输出诊断结果
        self._print_diagnostic_report(diagnostic_report)
        
        logger.info("✅ 任务失败诊断分析完成")
        return diagnostic_report
    
    def _collect_diagnostic_data(
        self,
        task_info: Dict[str, Any],
        subtask_execution_history: List[Dict[str, Any]],
        llm_reasoning_history: List[str],
        framework_planning: Dict[str, Any],
        final_evaluation: Dict[str, Any],
    ) -> Dict[str, Any]:
        """收集诊断数据"""
        return {
            "task_info": task_info,
            "subtask_count": len(framework_planning.get("subtasks", [])),
            "subtask_execution_history": subtask_execution_history,
            "llm_reasoning_count": len(llm_reasoning_history),
            "llm_reasoning_samples": llm_reasoning_history[-5:] if llm_reasoning_history else [],  # 最后5条
            "framework_planning": framework_planning,
            "final_evaluation": final_evaluation,
            "completion_rate": final_evaluation.get("completion_rate", 0),
            "current_quantity": final_evaluation.get("current_quantity", 0),
            "target_quantity": final_evaluation.get("target_quantity", 0),
        }
    
    def _basic_analysis(self, diagnostic_data: Dict[str, Any]) -> Dict[str, Any]:
        """基础分析（无需LLM）"""
        analysis = {
            "failure_category": "unknown",
            "root_cause": "",
            "model_issues": [],
            "framework_issues": [],
            "recommendations": [],
        }
        
        task_info = diagnostic_data["task_info"]
        subtask_history = diagnostic_data["subtask_execution_history"]
        final_eval = diagnostic_data["final_evaluation"]
        framework_planning = diagnostic_data["framework_planning"]
        
        # 分析1：检查子任务完成情况
        completed_subtasks = sum(1 for h in subtask_history if h.get("completed", False))
        total_subtasks = diagnostic_data["subtask_count"]
        subtask_success_rate = (completed_subtasks / total_subtasks * 100) if total_subtasks > 0 else 0
        
        # 分析2：检查LLM是否遵循框架指导
        llm_followed_guidance = self._check_llm_guidance_compliance(subtask_history)
        
        # 分析3：检查路径规划是否成功
        path_planning_success = self._check_path_planning_success(framework_planning)
        
        # 分析4：检查进度停滞
        progress_stalled = self._check_progress_stall(subtask_history, final_eval)
        
        # 判断失败类别
        if subtask_success_rate < 50:
            # 大部分子任务失败，可能是框架规划问题
            analysis["failure_category"] = "framework_defect"
            analysis["root_cause"] = f"子任务成功率过低（{subtask_success_rate:.1f}%），框架规划可能存在问题"
            analysis["framework_issues"].append(f"子任务完成率低：{completed_subtasks}/{total_subtasks}")
        elif not llm_followed_guidance:
            # LLM没有遵循框架指导
            analysis["failure_category"] = "model_reasoning"
            analysis["root_cause"] = "LLM没有遵循框架生成的子任务指导，自行推理导致失败"
            analysis["model_issues"].append("LLM未遵循框架指导")
        elif not path_planning_success:
            # 路径规划失败
            analysis["failure_category"] = "framework_defect"
            analysis["root_cause"] = "框架路径规划失败，导致导航子任务无法执行"
            analysis["framework_issues"].append("路径规划失败")
        elif progress_stalled:
            # 进度停滞
            analysis["failure_category"] = "model_reasoning"
            analysis["root_cause"] = "LLM执行过程中进度停滞，可能是推理能力不足"
            analysis["model_issues"].append("执行过程中进度停滞")
        else:
            # 其他原因
            analysis["failure_category"] = "unknown"
            analysis["root_cause"] = "失败原因不明确，需要进一步分析"
        
        # 生成建议
        if analysis["failure_category"] == "framework_defect":
            analysis["recommendations"].extend([
                "检查框架的子任务拆解逻辑是否正确",
                "验证路径规划算法是否适用于当前场景",
                "检查目标位置推断是否准确",
            ])
        elif analysis["failure_category"] == "model_reasoning":
            analysis["recommendations"].extend([
                "增强框架指导的强制约束机制",
                "检查LLM prompt是否包含框架指导",
                "考虑使用更强的模型或调整prompt",
            ])
        
        return analysis
    
    def _check_llm_guidance_compliance(self, subtask_history: List[Dict[str, Any]]) -> bool:
        """检查LLM是否遵循框架指导"""
        # 检查是否有"LLM未遵循指导"的标记
        for h in subtask_history:
            if h.get("llm_violated_guidance", False):
                return False
        return True
    
    def _check_path_planning_success(self, framework_planning: Dict[str, Any]) -> bool:
        """检查路径规划是否成功"""
        subtasks = framework_planning.get("subtasks", [])
        for subtask in subtasks:
            if subtask.get("metadata", {}).get("action_type") == "navigation":
                # 检查是否有auto_skill_calls（预生成路径）
                if not subtask.get("metadata", {}).get("auto_skill_calls"):
                    return False
        return True
    
    def _check_progress_stall(self, subtask_history: List[Dict[str, Any]], final_eval: Dict[str, Any]) -> bool:
        """检查进度是否停滞"""
        # 检查是否有进度停滞的标记
        for h in subtask_history:
            if h.get("progress_stalled", False):
                return True
        return False
    
    def _llm_analysis(self, diagnostic_data: Dict[str, Any], basic_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """使用LLM进行深度分析"""
        if not self.llm_provider:
            return {}
        
        # 构建分析prompt
        prompt = self._build_analysis_prompt(diagnostic_data, basic_analysis)
        
        try:
            # 调用LLM
            response = self.llm_provider.create_completion([{"role": "user", "content": prompt}])
            
            # 解析响应（假设返回JSON格式）
            import json
            try:
                llm_result = json.loads(response)
            except:
                # 如果不是JSON，尝试提取关键信息
                llm_result = {"analysis": response}
            
            return {
                "llm_analysis": llm_result.get("analysis", ""),
                "llm_category": llm_result.get("category", basic_analysis["failure_category"]),
                "llm_recommendations": llm_result.get("recommendations", []),
            }
        except Exception as e:
            logger.error(f"LLM分析异常: {e}")
            return {}
    
    def _build_analysis_prompt(self, diagnostic_data: Dict[str, Any], basic_analysis: Dict[str, Any]) -> str:
        """构建分析prompt"""
        task_info = diagnostic_data["task_info"]
        final_eval = diagnostic_data["final_evaluation"]
        
        prompt = f"""你是一个任务失败诊断专家。请分析以下任务失败的原因，判断是模型推理能力的问题还是框架本身的缺陷。

任务信息：
- 任务类型: {task_info.get('evaluator', 'unknown')}
- 目标对象: {task_info.get('object', 'unknown')}
- 目标数量: {task_info.get('quantity', 0)}
- 实际完成: {final_eval.get('current_quantity', 0)}
- 完成率: {final_eval.get('completion_rate', 0):.1f}%

子任务执行情况：
- 总子任务数: {diagnostic_data['subtask_count']}
- 已完成子任务: {sum(1 for h in diagnostic_data['subtask_execution_history'] if h.get('completed', False))}

基础分析结果：
- 失败类别: {basic_analysis['failure_category']}
- 根本原因: {basic_analysis['root_cause']}

请提供深度分析，包括：
1. 失败的根本原因（是模型推理问题还是框架缺陷）
2. 具体的证据和理由
3. 改进建议

请以JSON格式返回：
{{
    "category": "model_reasoning" 或 "framework_defect" 或 "unknown",
    "analysis": "详细分析",
    "evidence": ["证据1", "证据2"],
    "recommendations": ["建议1", "建议2"]
}}
"""
        return prompt
    
    def _print_diagnostic_report(self, report: Dict[str, Any]):
        """打印诊断报告"""
        analysis = report["analysis"]
        task_info = report["task_info"]
        
        print("\n" + "="*80)
        print("🔍 任务失败诊断报告")
        print("="*80)
        print(f"任务: {task_info.get('evaluator', 'unknown')} - {task_info.get('object', 'unknown')}")
        print(f"失败类别: {analysis['failure_category']}")
        print(f"根本原因: {analysis['root_cause']}")
        print("\n模型推理问题:")
        for issue in analysis.get('model_issues', []):
            print(f"  - {issue}")
        print("\n框架缺陷:")
        for issue in analysis.get('framework_issues', []):
            print(f"  - {issue}")
        print("\n改进建议:")
        for rec in analysis.get('recommendations', []):
            print(f"  - {rec}")
        print("="*80 + "\n")
    
    def get_diagnostic_history(self) -> List[Dict[str, Any]]:
        """获取诊断历史"""
        return self.diagnostic_history
    
    def save_diagnostic_report(self, report: Dict[str, Any], filepath: str):
        """保存诊断报告到文件"""
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            logger.info(f"✅ 诊断报告已保存到: {filepath}")
        except Exception as e:
            logger.error(f"❌ 保存诊断报告失败: {e}")

