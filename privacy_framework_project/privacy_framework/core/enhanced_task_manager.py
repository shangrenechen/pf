#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
增强的任务管理器 - 集成智能体搜索和本地模型
"""
from typing import Dict, Any, Optional, List
from .task_manager import TaskManager
from .agent_searcher import AgentSearcher, AgentInfo
from ..models.task import Task, TaskType
from ..utils.logger import default_logger as logger


class EnhancedTaskManager(TaskManager):
    """
    增强的任务管理器
    
    新增功能:
    - 智能体自动发现
    - 部署指导生成
    - 多模型集成
    """
    
    def __init__(self, config=None, github_token: Optional[str] = None):
        super().__init__(config)
        self.agent_searcher = AgentSearcher(github_token)
        logger.info("增强任务管理器初始化完成")
    
    def process_task_with_agent_search(
        self,
        description: str,
        task_type: TaskType = TaskType.GENERAL,
        search_agents: bool = True,
        max_agents: int = 5
    ) -> Dict[str, Any]:
        """
        处理任务并搜索相关智能体
        
        Args:
            description: 任务描述
            task_type: 任务类型
            search_agents: 是否搜索智能体
            max_agents: 最大返回智能体数
        
        Returns:
            包含任务结果和智能体推荐的字典
        """
        logger.info(f"\n{'='*60}")
        logger.info(f"增强任务处理: {description}")
        logger.info(f"{'='*60}\n")
        
        # 1. 正常处理任务
        task_result = self.process_task(description, task_type)
        
        # 2. 搜索相关智能体
        recommended_agents = []
        if search_agents:
            logger.info("\n🔍 搜索相关智能体...")
            agents = self.agent_searcher.search_agents(description, max_agents)
            
            for agent in agents:
                deployment_guide = self.agent_searcher.get_deployment_guide(agent)
                recommended_agents.append({
                    "agent_info": agent.to_dict(),
                    "deployment_guide": deployment_guide
                })
            
            logger.info(f"找到 {len(recommended_agents)} 个推荐智能体")
        
        # 3. 组合结果
        enhanced_result = {
            "task_result": task_result,
            "recommended_agents": recommended_agents,
            "agent_count": len(recommended_agents),
        }
        
        return enhanced_result
    
    def display_agent_recommendations(self, agents_data: List[Dict[str, Any]]):
        """
        显示智能体推荐
        
        Args:
            agents_data: 智能体数据列表
        """
        print("\n" + "="*70)
        print("🤖 推荐的智能体")
        print("="*70)
        
        for idx, data in enumerate(agents_data, 1):
            agent_info = data["agent_info"]
            deployment = data["deployment_guide"]
            
            print(f"\n{idx}. {agent_info['name']}")
            print(f"   ⭐ Stars: {agent_info['stars']}")
            print(f"   📝 描述: {agent_info['description']}")
            print(f"   🔗 仓库: {agent_info['repo_url']}")
            print(f"   💻 语言: {agent_info['language']}")
            print(f"   📊 匹配度: {agent_info['match_score']:.1f}/100")
            print(f"   🔧 部署难度: {deployment['complexity']}")
            
            print(f"\n   📋 部署步骤:")
            for step in deployment['steps']:
                print(f"      {step}")
            
            print(f"\n   ✅ 所需环境:")
            for req in deployment['requirements']:
                print(f"      - {req}")
            
            print(f"\n   📖 详细文档: {deployment['readme_url']}")
            print("-" * 70)