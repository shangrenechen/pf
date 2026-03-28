#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
核心模块 - 包含任务拆解、反馈循环、经验学习等核心组件
"""

from typing import Dict, List, Any, Optional
from ..utils.logger import default_logger as logger

# 导出核心类
from .semantic_topology import EnhancedSubtaskGraph
from .topological_planner import TopologicalPlanner

__all__ = [
    "ObservationPreprocessor",
    "EnhancedSubtaskGraph",
    "TopologicalPlanner",
]


class ObservationPreprocessor:
    """
    🆕 观察数据预处理器
    
    功能:
    1. 从原始观察中提取关键信息
    2. 结构化组织数据
    3. 过滤无关信息
    4. 生成简化的观察摘要
    """
    
    def __init__(self):
        self.key_fields = [
            "player_position",
            "player_inventory",
            "target_objects",
            "obstacles",
            "available_actions",
            "task_progress",
            "nearby_npcs",
            "current_location",
        ]
        logger.info("🔧 观察数据预处理器已初始化")
    
    def preprocess(self, raw_obs: Dict[str, Any], task_description: str = "") -> Dict[str, Any]:
        """
        🔧 预处理观察数据
        
        Args:
            raw_obs: 原始观察数据
            task_description: 任务描述（用于相关性过滤）
        
        Returns:
            结构化的简化观察
        """
        if not raw_obs:
            return self._get_empty_observation()
        
        logger.debug(f"开始预处理观察数据 (原始大小: {len(str(raw_obs))} 字符)")
        
        # 提取关键信息
        processed = {
            "player": self._extract_player_info(raw_obs),
            "environment": self._extract_environment_info(raw_obs),
            "targets": self._extract_target_objects(raw_obs, task_description),
            "actions": self._extract_available_actions(raw_obs),
            "progress": self._extract_task_progress(raw_obs),
            "summary": self._generate_summary(raw_obs, task_description),
        }
        
        logger.debug(f"预处理完成 (简化大小: {len(str(processed))} 字符)")
        return processed
    
    def _extract_player_info(self, obs: Dict[str, Any]) -> Dict[str, Any]:
        """提取玩家信息"""
        player_info = {}
        
        if "position" in obs:
            player_info["position"] = obs["position"]
        elif "player_position" in obs:
            player_info["position"] = obs["player_position"]
        
        if "inventory" in obs:
            player_info["inventory"] = self._simplify_inventory(obs["inventory"])
        
        if "current_item" in obs:
            player_info["current_item"] = obs["current_item"]
        
        if "status" in obs:
            player_info["status"] = obs["status"]
        
        return player_info
    
    def _extract_environment_info(self, obs: Dict[str, Any]) -> Dict[str, Any]:
        """提取环境信息"""
        env_info = {}
        
        if "current_location" in obs:
            env_info["location"] = obs["current_location"]
        
        if "surroundings" in obs:
            env_info["surroundings"] = obs["surroundings"]
        elif "surroundingsdata" in obs:
            env_info["surroundings"] = self._simplify_surroundings(obs["surroundingsdata"])
        
        if "weather" in obs:
            env_info["weather"] = obs["weather"]
        if "time" in obs:
            env_info["time"] = obs["time"]
        
        return env_info
    
    def _extract_target_objects(self, obs: Dict[str, Any], task_description: str) -> Dict[str, Any]:
        """提取与任务相关的目标对象"""
        targets = {}
        
        if "crops" in obs or "Crops on current map" in obs:
            crops = obs.get("crops") or obs.get("Crops on current map", [])
            targets["crops"] = self._filter_crops(crops, task_description)
        
        if "items" in obs:
            targets["items"] = obs["items"]
        
        if "npcs" in obs:
            targets["npcs"] = obs["npcs"]
        
        if "buildings" in obs:
            targets["buildings"] = obs["buildings"]
        
        return targets
    
    def _extract_available_actions(self, obs: Dict[str, Any]) -> List[str]:
        """提取可用动作"""
        actions = []
        
        if "available_actions" in obs:
            actions = obs["available_actions"]
        elif "valid_actions" in obs:
            actions = obs["valid_actions"]
        
        return actions if isinstance(actions, list) else []
    
    def _extract_task_progress(self, obs: Dict[str, Any]) -> Dict[str, Any]:
        """提取任务进度"""
        progress = {}
        
        if "task_progress" in obs:
            progress["current"] = obs["task_progress"]
        
        if "progress" in obs:
            progress["percentage"] = obs["progress"]
        
        if "completed" in obs:
            progress["completed"] = obs["completed"]
        
        return progress
    
    def _generate_summary(self, obs: Dict[str, Any], task_description: str) -> str:
        """生成观察摘要"""
        summary_parts = []
        
        if "position" in obs or "player_position" in obs:
            pos = obs.get("position") or obs.get("player_position")
            summary_parts.append(f"位置: {pos}")
        
        if "inventory" in obs:
            inv_count = len(obs["inventory"]) if isinstance(obs["inventory"], list) else 0
            summary_parts.append(f"库存: {inv_count}")
        
        if "crops" in obs or "Crops on current map" in obs:
            crops = obs.get("crops") or obs.get("Crops on current map", [])
            unwatered = sum(1 for c in crops if isinstance(c, dict) and not c.get("isWatered", False))
            summary_parts.append(f"未浇水: {unwatered}")
        
        return " | ".join(summary_parts) if summary_parts else "观察已加载"
    
    def _simplify_inventory(self, inventory: Any) -> List[Dict[str, Any]]:
        """简化库存信息"""
        if not isinstance(inventory, list):
            return []
        
        simplified = []
        for item in inventory:
            if isinstance(item, dict):
                simplified.append({
                    "name": item.get("name") or item.get("object_name"),
                    "quantity": item.get("quantity", 1),
                    "id": item.get("id"),
                })
        
        return simplified
    
    def _simplify_surroundings(self, surroundings: Any) -> Dict[str, Any]:
        """简化周围环境信息"""
        if not isinstance(surroundings, dict):
            return {}
        
        simplified = {}
        
        for direction in ["up", "down", "left", "right"]:
            if direction in surroundings:
                tile = surroundings[direction]
                if isinstance(tile, dict):
                    simplified[direction] = {
                        "type": tile.get("type"),
                        "passable": tile.get("passable", True),
                        "has_object": "object" in tile or "name" in tile,
                    }
        
        return simplified
    
    def _filter_crops(self, crops: Any, task_description: str) -> List[Dict[str, Any]]:
        """过滤与任务相关的作物"""
        if not isinstance(crops, list):
            return []
        
        filtered = []
        is_watering_task = "水" in task_description or "浇" in task_description
        
        for crop in crops:
            if not isinstance(crop, dict):
                continue
            
            if is_watering_task:
                if not crop.get("isWatered", False):
                    filtered.append({
                        "position": crop.get("position"),
                        "type": crop.get("type"),
                        "watered": crop.get("isWatered", False),
                        "state": crop.get("state"),
                    })
            else:
                filtered.append({
                    "position": crop.get("position"),
                    "type": crop.get("type"),
                    "watered": crop.get("isWatered", False),
                    "state": crop.get("state"),
                })
        
        return filtered
    
    def _get_empty_observation(self) -> Dict[str, Any]:
        """返回空观察"""
        return {
            "player": {},
            "environment": {},
            "targets": {},
            "actions": [],
            "progress": {},
            "summary": "无可用观察数据",
        }
    
    def format_for_llm(self, processed_obs: Dict[str, Any]) -> str:
        """将处理后的观察格式化为LLM友好的文本"""
        lines = []
        
        if processed_obs.get("player"):
            lines.append("【玩家信息】")
            player = processed_obs["player"]
            if "position" in player:
                lines.append(f"  位置: {player['position']}")
            if "inventory" in player:
                lines.append(f"  库存: {len(player['inventory'])} 件")
            if "current_item" in player:
                lines.append(f"  当前物品: {player['current_item']}")
        
        if processed_obs.get("environment"):
            lines.append("【环境信息】")
            env = processed_obs["environment"]
            if "location" in env:
                lines.append(f"  位置: {env['location']}")
            if "weather" in env:
                lines.append(f"  天气: {env['weather']}")
        
        if processed_obs.get("targets"):
            lines.append("【目标对象】")
            targets = processed_obs["targets"]
            if "crops" in targets and targets["crops"]:
                lines.append(f"  作物: {len(targets['crops'])} 个")
                for crop in targets["crops"][:3]:
                    lines.append(f"    - {crop.get('type', '未知')} (位置: {crop.get('position')})")
        
        if processed_obs.get("actions"):
            lines.append("【可用动作】")
            for action in processed_obs["actions"][:5]:
                lines.append(f"  - {action}")
        
        if processed_obs.get("progress"):
            lines.append("【任务进度】")
            progress = processed_obs["progress"]
            if "current" in progress:
                lines.append(f"  进度: {progress['current']}")
            if "percentage" in progress:
                lines.append(f"  完成度: {progress['percentage']}%")
        
        return "\n".join(lines)
