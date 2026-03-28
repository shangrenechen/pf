"""
基于任务混合拆解反馈框架的 ALFRED Agent

整合TaskManager、EnvironmentBridge和ActionExecutor，实现ALFRED任务的智能执行
"""

import os
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

# Windows 兼容性：处理 fcntl 模块缺失
try:
    import fcntl
except ImportError:
    # Windows 系统没有 fcntl 模块，创建一个兼容层
    class fcntl_module:
        LOCK_EX = 2
        LOCK_SH = 1
        LOCK_NB = 4
        LOCK_UN = 8
        
        @staticmethod
        def flock(fd, op):
            # Windows 上不需要文件锁，直接返回
            pass
        
        @staticmethod
        def lockf(fd, op, length=0, start=0, whence=0):
            # Windows 上不需要文件锁，直接返回
            pass
    
    sys.modules['fcntl'] = fcntl_module()

# ALFRED路径配置
ALFRED_ROOT = os.environ.get('ALFRED_ROOT', '')
if ALFRED_ROOT and ALFRED_ROOT not in sys.path:
    sys.path.insert(0, ALFRED_ROOT)
# 还需要添加 gen 目录（graph 模块在其中）
if ALFRED_ROOT:
    gen_path = os.path.join(ALFRED_ROOT, 'gen')
    if os.path.exists(gen_path) and gen_path not in sys.path:
        sys.path.insert(0, gen_path)

from ..core.task_manager import TaskManager
from ..models.task import TaskType
from ..core.feedback_loop import FeedbackLoop, FeedbackType
from ..utils.logger import default_logger as logger
from .alfred_task_manager import ALFREDTaskManager
from .alfred_environment_bridge import ALFREDEnvironmentBridge
from .alfred_action_executor import ALFREDActionExecutor
from .alfred_task_adapter import ALFREDTaskAdapter

# ALFRED导航图支持
GRAPH_AVAILABLE = False
try:
    from gen.graph.graph_obj import Graph
    GRAPH_AVAILABLE = True
except ImportError:
    # 静默失败，只在真正使用时才警告
    pass

THOR_ENV_AVAILABLE = False
try:
    # 尝试导入 ThorEnv
    # 路径已经在上面设置好了（包括 gen 目录）
    from env.thor_env import ThorEnv
    THOR_ENV_AVAILABLE = True
except ImportError:
    # 静默失败，只在真正使用时才警告
    pass


@dataclass
class ALFREDAgentConfig:
    """ALFRED Agent配置"""
    model: str = "gpt-4"
    decomposer_mode: str = "llm"
    enable_parallel: bool = True
    max_workers: int = 2
    disable_privacy_evaluation: bool = True
    max_steps: int = 1000
    max_fails: int = 10


class ALFREDAgent:
    """
    ALFRED智能体
    
    整合框架的所有功能，用于执行ALFRED任务
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化ALFRED智能体
        
        Args:
            config: 配置字典
        """
        # 解析配置
        if config is None:
            config = {}
        
        self.config = ALFREDAgentConfig(
            model=config.get("model", "gpt-4"),
            decomposer_mode=config.get("decomposer_mode", "llm"),
            enable_parallel=config.get("enable_parallel", True),
            max_workers=config.get("max_workers", 2),
            disable_privacy_evaluation=config.get("disable_privacy_evaluation", True),
            max_steps=config.get("max_steps", 1000),
            max_fails=config.get("max_fails", 10),
        )
        
        # 初始化环境
        self.env = None
        if THOR_ENV_AVAILABLE:
            try:
                self.env = ThorEnv()
                logger.info("✅ AI2THOR环境已初始化")
            except Exception as e:
                logger.error(f"初始化AI2THOR环境失败: {e}")
                self.env = None
        
        # 初始化组件
        self.env_bridge = ALFREDEnvironmentBridge(self.env)
        self.action_executor = ALFREDActionExecutor(self.env_bridge)
        self.task_adapter = ALFREDTaskAdapter()
        
        # 初始化任务管理器
        self.task_manager = ALFREDTaskManager(
            config={
                "model": self.config.model,
                "decomposer_mode": self.config.decomposer_mode,
                "disable_privacy_evaluation": self.config.disable_privacy_evaluation,
            },
            enable_parallel=self.config.enable_parallel,
            max_workers=self.config.max_workers,
            disable_privacy_evaluation=self.config.disable_privacy_evaluation,
            model=self.config.model,
            decomposer_mode=self.config.decomposer_mode,
        )
        
        # 状态跟踪
        self.current_task = None
        self.current_step = 0
        self.current_fails = 0
        self.action_history = []
        # 🆕 失败位置记录（用于避免重复尝试）
        self.failed_positions = []  # 记录失败的位置（position + rotation）
        self.failed_action_history = []  # 记录失败的动作序列模式
        
        # 🆕 反馈循环（从task_manager获取，如果task_manager有的话）
        self.feedback_loop = getattr(self.task_manager, 'feedback_loop', None)
        if self.feedback_loop is None:
            # 如果task_manager没有，自己创建一个
            self.feedback_loop = FeedbackLoop(stuck_threshold=10, efficiency_threshold=0.3)
            logger.info("✅ 创建了独立的反馈循环实例")
        else:
            logger.info("✅ 使用任务管理器的反馈循环")
        
        # 🆕 ALFRED导航图（用于路径规划）
        self.graph = None
        self.graph_available = GRAPH_AVAILABLE
        self.current_scene_id = None  # 当前场景ID，用于初始化Graph
        # 不输出警告，只在真正使用时才提示
        if self.graph_available:
            logger.debug("✅ ALFRED导航图支持已启用（将在reset时初始化）")
        
        # 🆕 进度监控
        self.last_observation = None
        self.last_evaluation_result = None
        
        # 只在真正需要时输出日志（避免在导入时输出）
        if THOR_ENV_AVAILABLE:
            logger.debug(f"✅ ALFRED智能体初始化完成 [model={self.config.model}, mode={self.config.decomposer_mode}, feedback_loop=启用, graph={'可用' if self.graph_available else '不可用'}]")
    
    def reset(self, scene_name_or_num=None, traj_data: Optional[Dict[str, Any]] = None):
        """
        重置智能体状态
        
        Args:
            scene_name_or_num: 场景名称或编号（例如 "FloorPlan1" 或 1）
            traj_data: ALFRED轨迹数据（可选）
        """
        # 重置环境
        if self.env and scene_name_or_num:
            try:
                self.env.reset(scene_name_or_num)
                logger.info(f"✅ 环境已重置: {scene_name_or_num}")
            except Exception as e:
                logger.error(f"重置环境失败: {e}")
        elif scene_name_or_num:
            logger.warning(f"环境未初始化，无法重置场景: {scene_name_or_num}")
        
        # 🆕 初始化导航图（如果可用）
        if self.graph_available and scene_name_or_num:
            try:
                # 提取场景ID（从 "FloorPlan1" 提取 "1"）
                scene_id = None
                if isinstance(scene_name_or_num, str):
                    # 例如: "FloorPlan1" -> "1"
                    import re
                    match = re.search(r'(\d+)', scene_name_or_num)
                    if match:
                        scene_id = match.group(1)
                elif isinstance(scene_name_or_num, int):
                    scene_id = str(scene_name_or_num)
                
                if scene_id:
                    self.current_scene_id = scene_id
                    # 初始化Graph（需要scene_id）
                    self.graph = Graph(scene_id=scene_id, construct_graph=True, use_gt=True)
                    logger.info(f"✅ ALFRED导航图已初始化 (scene_id={scene_id})")
                else:
                    logger.warning(f"⚠️ 无法从场景名称提取scene_id: {scene_name_or_num}")
                    self.graph = None
            except Exception as e:
                logger.warning(f"⚠️ 导航图初始化失败: {e}")
                self.graph = None
        
        # 重置反馈循环
        if self.feedback_loop:
            self.feedback_loop.reset()
        
        # 重置状态（但不清空任务，任务应该在set_task时设置）
        # self.current_task = None  # 不清空任务，保持任务信息
        self.current_step = 0
        self.current_fails = 0
        self.action_history = []
        self.failed_positions = []  # 🆕 清空失败位置记录
        self.failed_action_history = []  # 🆕 清空失败动作历史
        self.action_executor.clear_action_history()
        self.last_observation = None  # 🆕 清空观察历史
        self.last_evaluation_result = None  # 🆕 清空评估结果
        
        # 调试：检查任务是否保留
        if self.current_task:
            logger.info(f"✅ 智能体状态已重置（任务信息保留: {self.current_task.task_id}）")
        else:
            logger.warning("⚠️  智能体状态已重置，但当前任务为None（可能需要在reset前调用set_task）")
    
    def act(self, observation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        根据当前观察生成动作
        
        Args:
            observation: 当前观察（可选，如果不提供则从环境获取）
            
        Returns:
            Dict: 动作字典
        """
        # 检查步数限制
        if self.current_step >= self.config.max_steps:
            logger.warning(f"达到最大步数限制: {self.config.max_steps}")
            return {"action": "Stop", "reason": "max_steps_reached"}
        
        # 检查失败次数限制
        if self.current_fails >= self.config.max_fails:
            logger.warning(f"达到最大失败次数限制: {self.config.max_fails}")
            return {"action": "Stop", "reason": "max_fails_reached"}
        
        # 获取观察
        if observation is None:
            observation = self.env_bridge.get_observation()
        
        # 如果没有当前任务，需要生成任务描述（这通常由外部调用者提供）
        if self.current_task is None:
            logger.warning("当前没有任务，需要先调用set_task()")
            logger.debug(f"当前状态: step={self.current_step}, fails={self.current_fails}")
            return {"action": "Stop", "reason": "no_task"}
        
        # 使用框架处理任务
        try:
            # 构建任务描述（包含当前状态）
            task_description = self._build_task_description_with_state(observation)
            
            # 调用任务管理器处理（这一步会进行任务拆解和规划）
            # 注意：在ALFRED中，任务描述通常已经包含goal和instructions
            logger.info("="*80)
            logger.info(f"🔄 步骤 {self.current_step} - 调用任务管理器")
            logger.info(f"任务描述长度: {len(task_description)} 字符")
            logger.info(f"当前观察: position={observation.get('agent_state', {}).get('position', {})}")
            
            result = self.task_manager.process_task(
                description=task_description,
                task_type=TaskType.GENERAL,
                current_observation=observation,
            )
            
            # 🆕 记录任务管理器返回的结果摘要
            logger.info("📊 任务管理器返回结果:")
            logger.info(f"  子任务数量: {len(result.get('subtasks', []))}")
            logger.info(f"  摘要: {result.get('summary', 'N/A')[:200]}")
            logger.info(f"  状态: {result.get('status', 'unknown')}")
            
            # 从结果中提取动作
            action = self._extract_action_from_result(result, observation)
            
            logger.info(f"✅ 提取到的动作: {action}")
            logger.info("="*80)
            
            # 记录动作历史
            self.action_history.append({
                "step": self.current_step,
                "action": action,
                "observation": observation,
            })
            
            self.current_step += 1
            
            return action
            
        except Exception as e:
            logger.error(f"生成动作失败: {e}", exc_info=True)
            self.current_fails += 1
            return {"action": "Stop", "reason": f"error: {str(e)}"}
    
    def set_task(self, alfred_task: Dict[str, Any]):
        """
        设置当前任务
        
        Args:
            alfred_task: ALFRED任务字典（JSON格式）
        """
        # 使用适配器转换任务
        task = self.task_adapter.adapt_task(alfred_task)
        self.current_task = task
        
        # 重置相关状态
        self.current_step = 0
        self.current_fails = 0
        # 🆕 清空失败记录
        self.failed_positions = []
        self.failed_action_history = []
        
        logger.info(f"✅ 任务已设置: {task.task_id}")
    
    def _build_task_description_with_state(self, observation: Dict[str, Any]) -> str:
        """
        构建包含当前状态的任务描述
        
        Args:
            observation: 当前观察
            
        Returns:
            str: 完整的任务描述
        """
        if self.current_task is None:
            return ""
        
        # 获取原始任务描述
        base_description = self.current_task.description
        
        # 添加当前状态信息
        state_info = []
        
        # Agent位置
        agent_state = observation.get("agent_state", {})
        position = agent_state.get("position", {})
        if position:
            state_info.append(f"Current position: {position}")
        
        # 手持物体
        holding_objects = agent_state.get("holding_objects", [])
        if holding_objects:
            state_info.append(f"Holding: {', '.join(holding_objects)}")
        else:
            state_info.append("Holding: nothing")
        
        # 可见物体（前5个）
        objects = observation.get("objects", [])
        visible_objects = [obj for obj in objects if obj.get("visible", False)][:5]
        if visible_objects:
            obj_names = [obj.get("object_type", "unknown") for obj in visible_objects]
            state_info.append(f"Visible objects: {', '.join(obj_names)}")
        
        # 组合描述
        if state_info:
            state_text = "\nCurrent state:\n" + "\n".join(f"- {info}" for info in state_info)
            return base_description + "\n\n" + state_text
        
        return base_description
    
    def _extract_action_from_result(self, result: Dict[str, Any], observation: Dict[str, Any]) -> Dict[str, Any]:
        """
        从框架结果中提取动作
        
        Args:
            result: 任务管理器返回的结果
            observation: 当前观察
            
        Returns:
            Dict: 动作字典
        """
        # 方法1: 从子任务结果中提取 action_sequence
        subtasks = result.get("subtasks", [])
        if subtasks and len(subtasks) > 0:
            # 找到第一个有动作序列的子任务
            for subtask in subtasks:
                # subtask 可能是 Subtask 对象或字典
                if hasattr(subtask, 'result'):
                    subtask_result = subtask.result
                elif isinstance(subtask, dict):
                    subtask_result = subtask.get("result", {})
                else:
                    continue
                
                # 检查是否有 action_sequence
                if isinstance(subtask_result, dict):
                    action_sequence = subtask_result.get("action_sequence", [])
                    if action_sequence and len(action_sequence) > 0:
                        action = action_sequence[0]
                        logger.debug(f"从子任务 '{subtask.name if hasattr(subtask, 'name') else 'unknown'}' 提取动作: {action}")
                        return action
        
        # 方法2: 如果没有动作序列，使用动作执行器根据子任务描述生成动作
        logger.info("🔍 尝试方法2: 使用动作执行器根据子任务描述生成动作")
        if subtasks and len(subtasks) > 0:
            first_subtask = subtasks[0]
            # 如果 first_subtask 是 Subtask 对象
            if hasattr(first_subtask, 'description'):
                subtask_name = getattr(first_subtask, 'name', 'unknown')
                subtask_desc = getattr(first_subtask, 'description', '')
                logger.info(f"   处理子任务: {subtask_name}")
                logger.info(f"   描述: {subtask_desc[:150]}{'...' if len(subtask_desc) > 150 else ''}")
                # 使用动作执行器根据描述生成动作
                try:
                    # 创建一个临时子任务用于生成动作
                    temp_result = self.action_executor.execute(first_subtask)
                    action_sequence = temp_result.get("action_sequence", [])
                    if action_sequence and len(action_sequence) > 0:
                        action = action_sequence[0]
                        logger.info(f"✅ 方法2成功: 使用动作执行器生成动作: {action}")
                        return action
                    else:
                        logger.info(f"❌ 方法2失败: 动作执行器返回空序列")
                except Exception as e:
                    logger.info(f"❌ 方法2失败: 动作执行器异常: {e}")
            elif isinstance(first_subtask, dict):
                logger.info(f"   子任务是字典格式，尝试处理")
                try:
                    # 创建临时Subtask对象
                    from ..models.subtask import Subtask
                    temp_subtask = Subtask(
                        name=first_subtask.get("name", "temp"),
                        description=first_subtask.get("description", ""),
                        metadata=first_subtask.get("metadata", {})
                    )
                    temp_result = self.action_executor.execute(temp_subtask)
                    action_sequence = temp_result.get("action_sequence", [])
                    if action_sequence and len(action_sequence) > 0:
                        action = action_sequence[0]
                        logger.info(f"✅ 方法2成功: 从字典格式子任务生成动作: {action}")
                        return action
                except Exception as e:
                    logger.info(f"❌ 方法2失败: 处理字典格式子任务异常: {e}")
        else:
            logger.info("❌ 方法2失败: 没有子任务")
        
        # 方法3: 如果还是无法提取，尝试从 summary 中推断（改进版：更严格的匹配）
        logger.info("🔍 尝试方法3: 从 summary 中推断动作（改进版，使用更严格的匹配）")
        summary = result.get("summary", "")
        if summary:
            summary_lower = summary.lower()
            logger.info(f"   Summary: {summary[:200]}{'...' if len(summary) > 200 else ''}")
            
            # 🆕 改进：使用更精确的关键词匹配，避免误判
            # 优先匹配明确的动作指令
            action_patterns = [
                # 精确匹配（优先级高）
                (r"\b(turn|rotate)\s+left\b", "RotateLeft"),
                (r"\b(turn|rotate)\s+right\b", "RotateRight"),
                (r"\blook\s+up\b", "LookUp"),
                (r"\blook\s+down\b", "LookDown"),
                (r"\bpick\s+up\b", "PickupObject"),
                (r"\bput\s+down\b", "PutObject"),
                (r"\bopen\b", "OpenObject"),
                (r"\bclose\b", "CloseObject"),
                (r"\btoggle\b", "ToggleObject"),
                # 中文匹配
                (r"向左转|左转", "RotateLeft"),
                (r"向右转|右转", "RotateRight"),
                (r"向上看", "LookUp"),
                (r"向下看", "LookDown"),
                (r"抓取|拿起", "PickupObject"),
                (r"放置|放下", "PutObject"),
                (r"打开", "OpenObject"),
                (r"关闭", "CloseObject"),
                # 导航动作（优先级较低，需要更明确的上下文）
                (r"\bmove\s+forward\b|\bmove\s+ahead\b|\bgo\s+forward\b", "MoveAhead"),
                (r"前进|向前走", "MoveAhead"),
            ]
            
            import re
            for pattern, action_name in action_patterns:
                if re.search(pattern, summary_lower):
                    action = {"action": action_name}
                    logger.info(f"✅ 方法3成功: 从 summary 匹配到动作 '{action_name}' (模式: {pattern})")
                    return action
            
            logger.info("❌ 方法3失败: summary 中没有匹配到明确的动作指令")
        else:
            logger.info("❌ 方法3失败: result 中没有 summary")
        
        # 方法4: 默认动作（探索性动作）- 改进版：考虑失败历史
        logger.warning("⚠️ 无法从结果中提取动作，使用默认探索动作")
        
        # 🆕 改进：根据失败历史智能选择动作，避免重复失败
        agent_state = observation.get("agent_state", {})
        current_position = agent_state.get("position", {})
        current_rotation = agent_state.get("rotation", {})
        current_state_key = (str(current_position), str(current_rotation))
        
        # 尝试不同的默认动作，避免卡在同一个地方
        default_actions = [
            {"action": "RotateLeft"},  # 左转
            {"action": "RotateRight"},  # 右转
            {"action": "MoveAhead"},  # 前进
            {"action": "LookUp"},  # 向上看
            {"action": "LookDown"},  # 向下看
        ]
        
        # 🆕 改进：根据失败位置历史选择动作
        # 如果当前位置曾经失败过，优先选择旋转动作而不是MoveAhead
        position_failed = any(
            key[0] == str(current_position) and key[1] == str(current_rotation) 
            for key in self.failed_positions
        )
        if position_failed:
            logger.info(f"⚠️ 当前位置曾经失败过，优先选择旋转动作")
            # 优先选择旋转动作
            rotation_actions = [
                {"action": "RotateLeft"},
                {"action": "RotateRight"},
            ]
            action_idx = (self.current_step // 2) % len(rotation_actions)  # 交替使用左右转
            default_action = rotation_actions[action_idx]
        else:
            # 正常循环使用所有动作
            action_idx = self.current_step % len(default_actions)
            default_action = default_actions[action_idx]
        
        logger.info(f"🔧 方法4: 使用默认动作 (步数={self.current_step}, 索引={action_idx}): {default_action}")
        return default_action
    
    def step(self, action: Dict[str, Any]) -> Tuple[Dict[str, Any], bool, Dict[str, Any]]:
        """
        执行动作并返回结果
        
        Args:
            action: 动作字典
            
        Returns:
            Tuple[observation, done, info]: 观察、完成标志、信息
        """
        # 🆕 记录执行前的位置（用于失败分析）
        observation_before = self.env_bridge.get_observation()
        agent_state = observation_before.get("agent_state", {})
        pre_position = agent_state.get("position", {})
        pre_rotation = agent_state.get("rotation", {})
        
        # 执行动作
        logger.info(f"🎮 执行动作: {action.get('action', 'unknown')}")
        result = self.env_bridge.execute_action(action)
        
        # 检查是否成功
        success = result.get("success", False)
        error = result.get("error_message", "")
        
        if not success:
            self.current_fails += 1
            logger.warning(f"❌ 动作执行失败 (失败次数: {self.current_fails}/{self.config.max_fails})")
            logger.warning(f"   动作: {action.get('action', 'unknown')}")
            logger.warning(f"   错误信息: {error}")
            
            # 🆕 记录失败位置
            state_key = (str(pre_position), str(pre_rotation), action.get('action', ''))
            if state_key not in self.failed_positions:
                self.failed_positions.append(state_key)
                logger.info(f"📍 记录失败位置: position={pre_position}, rotation={pre_rotation}, action={action.get('action')}")
            
            # 🆕 增强碰撞恢复：当MoveAhead失败时，立即尝试旋转
            action_name = action.get("action", "").lower()
            if action_name == "moveahead" or "blocking" in error.lower() or "blocked" in error.lower():
                logger.info("🔄 检测到MoveAhead失败或阻挡，立即尝试旋转回避")
                # 🆕 智能选择旋转方向：避免重复尝试相同的旋转
                rotate_actions = [
                    {"action": "RotateLeft"},
                    {"action": "RotateRight"},
                ]
                # 根据失败次数交替选择左右转
                rotate_idx = (self.current_fails - 1) % len(rotate_actions)
                rotate_action = rotate_actions[rotate_idx]
                
                logger.info(f"   尝试旋转回避: {rotate_action['action']}")
                rotate_result = self.env_bridge.execute_action(rotate_action)
                
                if rotate_result.get("success", False):
                    logger.info("✅ 旋转回避成功，使用旋转后的结果")
                    result = rotate_result
                    success = True  # 标记为成功，因为旋转成功了
                    self.current_fails -= 1  # 回退一次失败计数（因为旋转成功了）
                else:
                    logger.warning(f"   旋转回避也失败: {rotate_result.get('error_message', 'unknown')}")
        
        # 获取新观察
        observation = result.get("observation", self.env_bridge.get_observation())
        
        # 🆕 评估任务进度（用于进度监控）
        evaluation_result = self._evaluate_task_progress(observation)
        self.last_evaluation_result = evaluation_result
        
        # 检查是否完成（需要调用任务评估器）
        done = self._check_task_completion(observation)
        
        # 🆕 调用反馈循环（在执行后）
        if self.feedback_loop and self.last_observation is not None:
            subtask_result = {
                "status": "success" if success else "failure",
                "subtask_name": f"Step {self.current_step}",
                "action_type": action.get("action", "unknown"),
                "error_message": error if not success else None
            }
            feedback = self.feedback_loop.analyze(
                subtask_result=subtask_result,
                current_obs=observation,
                previous_obs=self.last_observation,
                evaluation_result=self.last_evaluation_result
            )
            if feedback.needs_adjustment:
                logger.info(f"📊 反馈: {feedback.message}")
                if feedback.recommendation:
                    logger.info(f"   💡 建议: {feedback.recommendation}")
        
        # 更新观察历史
        self.last_observation = observation
        
        # 构建info
        info = {
            "success": success,
            "step": self.current_step,
            "fails": self.current_fails,
            "error": result.get("error_message", ""),
        }
        
        return observation, done, info
    
    def _check_task_completion(self, observation: Dict[str, Any]) -> bool:
        """
        检查任务是否完成
        
        Args:
            observation: 当前观察
            
        Returns:
            bool: 是否完成
        """
        # TODO: 实现任务完成检查
        # 这需要根据ALFRED的任务类型和goal conditions来判断
        # 可以调用ALFRED的任务评估器
        
        # 暂时返回False（由外部评估器判断）
        return False
    
    def get_action_history(self) -> List[Dict[str, Any]]:
        """获取动作历史"""
        return self.action_history.copy()
    
    def _evaluate_task_progress(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        """
        🆕 评估任务进度（用于进度监控）
        
        Args:
            observation: 当前观察
            
        Returns:
            Dict: 包含进度信息的评估结果
        """
        if not self.current_task:
            return {
                "current_quantity": 0,
                "target_quantity": 1,
                "progress": 0.0,
                "is_suspicious": False,
            }
        
        # 从任务metadata中获取goal conditions信息
        metadata = getattr(self.current_task, 'metadata', {})
        pddl_params = metadata.get("pddl_params", {})
        goal_conditions = pddl_params.get("goal_conditions", [])
        
        total_conditions = len(goal_conditions) if goal_conditions else 1
        
        # 🆕 简化实现：基于已执行的步骤数估算进度
        # 注意：这是一个启发式方法，真正的进度评估需要检查goal conditions的满足情况
        # 但考虑到goal conditions检查的复杂性，这里使用步骤数作为代理指标
        
        # 如果有expert路径长度，可以基于此估算进度
        expert_path_length = 0
        if hasattr(self.current_task, 'metadata') and self.current_task.metadata:
            # 尝试从metadata中获取expert路径长度（如果有的话）
            traj_data = metadata.get("traj_data", {})
            if traj_data:
                expert_path_length = len(traj_data.get("plan", {}).get("low_actions", []))
        
        # 基于步骤数估算进度（启发式）
        if expert_path_length > 0:
            # 如果已完成50%以上的步骤，假设有一定进度
            estimated_progress = min(1.0, self.current_step / max(expert_path_length * 0.8, 1))
            current_quantity = int(estimated_progress * total_conditions)
        else:
            # 没有expert路径信息，保守估计
            current_quantity = 0
        
        return {
            "current_quantity": current_quantity,
            "target_quantity": total_conditions,
            "progress": float(current_quantity) / float(max(total_conditions, 1)),
            "is_suspicious": False,
            "step_count": self.current_step,
            "estimated": True,  # 标记这是估算值
        }
    
    def plan_path_to_position(
        self,
        target_position: Dict[str, float],
        current_observation: Optional[Dict[str, Any]] = None
    ) -> Optional[List[Dict[str, Any]]]:
        """
        🆕 使用ALFRED导航图规划到目标位置的路径
        
        Args:
            target_position: 目标位置 {"x": float, "z": float}（世界坐标）
            current_observation: 当前观察（可选，如果不提供则从环境获取）
            
        Returns:
            List[Dict]: 动作序列，如果规划失败返回None
        """
        if not self.graph or not self.graph_available:
            logger.warning("⚠️ 导航图不可用，无法规划路径")
            return None
        
        try:
            # 获取当前位置
            if current_observation is None:
                current_observation = self.env_bridge.get_observation()
            
            agent_state = current_observation.get("agent_state", {})
            current_pos = agent_state.get("position", {})
            current_rot = agent_state.get("rotation", {})
            
            if not current_pos or not target_position:
                logger.warning("⚠️ 缺少位置信息，无法规划路径")
                return None
            
            # 转换世界坐标到Graph坐标（需要除以AGENT_STEP_SIZE）
            # 注意：这里假设ALFRED使用constants.AGENT_STEP_SIZE=0.25
            AGENT_STEP_SIZE = 0.25
            
            current_x = int(current_pos.get("x", 0) / AGENT_STEP_SIZE)
            current_z = int(current_pos.get("z", 0) / AGENT_STEP_SIZE)
            target_x = int(target_position.get("x", 0) / AGENT_STEP_SIZE)
            target_z = int(target_position.get("z", 0) / AGENT_STEP_SIZE)
            
            # 转换旋转角度到方向 (0=北, 1=东, 2=南, 3=西)
            # ALFRED使用0-360度，需要转换为0-3
            rotation_y = current_rot.get("y", 0)
            direction = int((rotation_y + 45) % 360 / 90) % 4
            
            # 获取horizon（俯仰角，通常是0或-30）
            horizon = agent_state.get("horizon", 0)
            horizon_idx = 0 if horizon >= -15 else 1  # 0=水平，1=向下
            
            # 构建pose格式: (x, y, direction, horizon)
            start_pose = (current_x, current_z, direction, horizon_idx)
            target_pose = (target_x, target_z, direction, horizon_idx)  # 目标方向使用当前方向
            
            # 调用Graph的get_shortest_path
            try:
                actions, path = self.graph.get_shortest_path(start_pose, target_pose)
                logger.info(f"✅ 路径规划成功: {len(actions)} 个动作")
                return actions
            except Exception as e:
                logger.warning(f"⚠️ 路径规划失败: {e}")
                return None
                
        except Exception as e:
            logger.error(f"路径规划异常: {e}", exc_info=True)
            return None
    
    def stop(self):
        """停止环境"""
        if self.env:
            try:
                self.env.stop()
                logger.info("✅ AI2THOR环境已停止")
            except Exception as e:
                logger.error(f"停止环境失败: {e}")

