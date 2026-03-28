#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
智能体搜索器 - 在GitHub搜索适合任务的Agent
"""
import requests
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from ..utils.logger import default_logger as logger


@dataclass
class AgentInfo:
    """智能体信息"""
    name: str
    repo_url: str
    description: str
    stars: int
    language: str
    topics: List[str]
    last_updated: str
    readme_url: str
    match_score: float = 0.0
    deployment_complexity: str = "medium"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "repo_url": self.repo_url,
            "description": self.description,
            "stars": self.stars,
            "language": self.language,
            "topics": self.topics,
            "last_updated": self.last_updated,
            "readme_url": self.readme_url,
            "match_score": self.match_score,
            "deployment_complexity": self.deployment_complexity,
        }


class AgentSearcher:
    """
    智能体搜索器
    
    功能:
    - 在GitHub搜索相关Agent项目
    - 评估Agent与任务的匹配度
    - 提取部署信息
    """
    
    def __init__(self, github_token: Optional[str] = None):
        self.github_token = github_token
        self.api_base = "https://api.github.com"
        self.headers = {"Accept": "application/vnd.github.v3+json"}
        if github_token:
            self.headers["Authorization"] = f"token {github_token}"
        
        # 任务类型到搜索关键词的映射
        self.task_keywords_map = {
            "dialogue": ["chatbot", "dialogue", "conversation"],
            "document_summary": ["summarization", "document", "text summary"],
            "image_understanding": ["vision", "image", "ocr"],
            "data_analysis": ["data analysis", "analytics"],
            "code_generation": ["code generation", "coding agent"],
            "web_scraping": ["web scraping", "crawler"],
        }
    
    def search_agents(self, task_description: str, max_results: int = 10) -> List[AgentInfo]:
        """搜索适合任务的智能体"""
        logger.info(f"开始搜索智能体: {task_description}")
        
        # 1. 提取关键词
        keywords = self._extract_keywords(task_description)
        
        # 2. 搜索GitHub
        query = " ".join(keywords[:3]) + " agent"
        agents = self._search_github(query, max_results)
        
        # 3. 评估匹配度
        scored_agents = self._score_agents(agents, task_description)
        
        # 4. 排序并返回
        return sorted(scored_agents, key=lambda x: x.match_score, reverse=True)
    
    def _search_github(self, query: str, max_results: int) -> List[AgentInfo]:
        """在GitHub搜索仓库"""
        try:
            url = f"{self.api_base}/search/repositories"
            params = {
                "q": query,
                "sort": "stars",
                "order": "desc",
                "per_page": max_results
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                agents = []
                
                for item in data.get("items", []):
                    agent = AgentInfo(
                        name=item["name"],
                        repo_url=item["html_url"],
                        description=item.get("description", "无描述"),
                        stars=item["stargazers_count"],
                        language=item.get("language", "Unknown"),
                        topics=item.get("topics", []),
                        last_updated=item["updated_at"],
                        readme_url=f"{item['html_url']}/blob/main/README.md"
                    )
                    agents.append(agent)
                
                return agents
            else:
                logger.warning(f"GitHub API 请求失败: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"搜索GitHub失败: {e}")
            return []
    
    def _extract_keywords(self, task_description: str) -> List[str]:
        """从任务描述中提取关键词"""
        keywords = []
        for task_type, type_keywords in self.task_keywords_map.items():
            for keyword in type_keywords:
                if keyword.lower() in task_description.lower():
                    keywords.extend(type_keywords[:2])
                    break
        keywords.extend(["agent", "ai", "llm"])
        return list(set(keywords))
    
    def _score_agents(self, agents: List[AgentInfo], task_description: str) -> List[AgentInfo]:
        """评估智能体与任务的匹配度"""
        for agent in agents:
            score = 0.0
            
            # 描述相关性
            desc_score = self._calculate_similarity(
                task_description.lower(),
                agent.description.lower()
            )
            score += desc_score * 40
            
            # Stars数量
            stars_score = min(agent.stars / 1000, 1.0)
            score += stars_score * 30
            
            # 语言匹配
            if agent.language in ["Python", "JavaScript", "TypeScript"]:
                score += 10
            
            agent.match_score = score
            agent.deployment_complexity = self._estimate_complexity(agent)
        
        return agents
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度"""
        words1 = set(text1.split())
        words2 = set(text2.split())
        if not words1 or not words2:
            return 0.0
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        return len(intersection) / len(union)
    
    def _estimate_complexity(self, agent: AgentInfo) -> str:
        """估算部署复杂度"""
        if agent.language == "Python":
            return "low" if "docker" not in agent.topics else "medium"
        elif agent.language in ["JavaScript", "TypeScript"]:
            return "medium"
        return "high"
    
    def get_deployment_guide(self, agent: AgentInfo) -> Dict[str, Any]:
        """获取部署指南"""
        guide = {
            "agent_name": agent.name,
            "repo_url": agent.repo_url,
            "complexity": agent.deployment_complexity,
            "steps": [],
            "requirements": [],
        }
        
        if agent.language == "Python":
            guide["steps"] = [
                f"1. 克隆仓库: git clone {agent.repo_url}",
                f"2. 进入目录: cd {agent.name}",
                "3. 安装依赖: pip install -r requirements.txt",
                "4. 配置环境变量 (查看 .env.example)",
                "5. 运行项目: python main.py",
            ]
            guide["requirements"] = ["Python 3.8+", "pip"]
        elif agent.language in ["JavaScript", "TypeScript"]:
            guide["steps"] = [
                f"1. 克隆仓库: git clone {agent.repo_url}",
                f"2. 进入目录: cd {agent.name}",
                "3. 安装依赖: npm install",
                "4. 配置环境变量",
                "5. 运行: npm start",
            ]
            guide["requirements"] = ["Node.js 16+", "npm"]
        
        guide["readme_url"] = agent.readme_url
        return guide