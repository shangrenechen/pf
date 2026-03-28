#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
交互式对话管理器 - 类似大语言模型的对话界面
"""
import os
from typing import Dict, Any, Optional
from .enhanced_task_manager import EnhancedTaskManager
from ..models.task import TaskType
from ..executors.spacy_executor import SpacyExecutor
from ..utils.logger import default_logger as logger


class InteractiveManager:
    """
    交互式对话管理器
    
    功能:
    - 自然语言对话界面
    - 智能判断使用本地模型/GitHub智能体/云端模型
    - 用户选择引导
    """
    
    def __init__(self, github_token: Optional[str] = None):
        """初始化交互式管理器"""
        self.manager = EnhancedTaskManager(github_token=github_token)
        self.conversation_history = []
        self.local_model_available = self._check_local_models()
        
        # 如果有本地模型，自动加载
        if self.local_model_available:
            try:
                spacy_executor = SpacyExecutor(model_name="zh_core_web_sm")
                self.manager.local_executor = spacy_executor
                logger.info("✅ 本地 spaCy 模型已加载")
            except Exception as e:
                logger.warning(f"本地模型加载失败: {e}")
                self.local_model_available = False
        
        logger.info("交互式对话管理器初始化完成")
    
    def _check_local_models(self) -> bool:
        """检查本地模型是否可用"""
        try:
            import spacy
            try:
                spacy.load("zh_core_web_sm")
                return True
            except OSError:
                return False
        except ImportError:
            return False
    
    def start_conversation(self):
        """启动对话界面"""
        print("\n" + "="*70)
        print("🤖 智能任务助手 - 交互式对话模式")
        print("="*70)
        print("\n欢迎使用智能任务助手！")
        print("我可以帮您:")
        print("  • 处理各种 NLP 任务")
        print("  • 推荐适合的 GitHub 智能体")
        print("  • 调用本地或云端模型")
        print("\n输入 'exit' 或 'quit' 退出\n")
        
        # 显示当前状态
        self._display_status()
        
        while True:
            try:
                # 获取用户输入
                user_input = input("\n👤 您: ").strip()
                
                if not user_input:
                    continue
                
                # 退出命令
                if user_input.lower() in ['exit', 'quit', '退出', '再见']:
                    print("\n👋 再见！感谢使用！")
                    break
                
                # 帮助命令
                if user_input.lower() in ['help', '帮助']:
                    self._show_help()
                    continue
                
                # 状态命令
                if user_input.lower() in ['status', '状态']:
                    self._display_status()
                    continue
                
                # 处理用户任务
                self._process_user_request(user_input)
                
            except KeyboardInterrupt:
                print("\n\n👋 再见！")
                break
            except Exception as e:
                print(f"\n❌ 错误: {e}")
                logger.error(f"处理用户请求失败: {e}")
    
    def _display_status(self):
        """显示当前系统状态"""
        print("\n" + "-"*70)
        print("📊 当前系统状态")
        print("-"*70)
        
        if self.local_model_available:
            print("✅ 本地模型: 可用 (spaCy zh_core_web_sm)")
        else:
            print("❌ 本地模型: 不可用")
        
        print("✅ GitHub 搜索: 可用")
        print("✅ 云端模型: 可用 (需配置 API Key)")
        print("-"*70)
    
    def _show_help(self):
        """显示帮助信息"""
        print("\n" + "-"*70)
        print("📚 帮助信息")
        print("-"*70)
        print("\n可用命令:")
        print("  help/帮助   - 显示此帮助信息")
        print("  status/状态 - 显示系统状态")
        print("  exit/quit  - 退出程序")
        print("\n使用示例:")
        print("  • '分析这段文本的情感'")
        print("  • '我需要一个对话机器人'")
        print("  • '帮我提取文档关键信息'")
        print("-"*70)
    
    def _process_user_request(self, user_input: str):
        """处理用户请求"""
        print("\n🤖 助手: 正在分析您的需求...")
        
        # 保存对话历史
        self.conversation_history.append({
            "role": "user",
            "content": user_input
        })
        
        # 1. 判断任务类型
        task_type = self._identify_task_type(user_input)
        print(f"\n📝 任务类型: {task_type.value}")
        
        # 2. 判断执行策略
        strategy = self._decide_execution_strategy(user_input, task_type)
        
        # 3. 根据策略执行
        if strategy == "local":
            self._execute_with_local_model(user_input, task_type)
        elif strategy == "search_agent":
            self._search_and_recommend_agents(user_input, task_type)
        elif strategy == "cloud":
            self._execute_with_cloud_model(user_input, task_type)
        elif strategy == "ask_user":
            self._ask_user_preference(user_input, task_type)
    
    def _identify_task_type(self, user_input: str) -> TaskType:
        """识别任务类型"""
        user_input_lower = user_input.lower()
        
        # 关键词匹配
        if any(kw in user_input_lower for kw in ['对话', '聊天', 'chatbot', '机器人']):
            return TaskType.DIALOGUE
        elif any(kw in user_input_lower for kw in ['摘要', '总结', 'summary', '概括']):
            return TaskType.DOCUMENT_SUMMARY
        elif any(kw in user_input_lower for kw in ['图片', '图像', 'image', '识别']):
            return TaskType.IMAGE_UNDERSTANDING
        elif any(kw in user_input_lower for kw in ['规划', '计划', 'planning', '安排']):
            return TaskType.PLANNING
        elif any(kw in user_input_lower for kw in ['分析', 'analysis', '数据']):
            return TaskType.GENERAL  # 数据分析归类为通用任务
        else:
            return TaskType.GENERAL
    
    def _decide_execution_strategy(self, user_input: str, task_type: TaskType) -> str:
        """
        决定执行策略
        
        Returns:
            "local" - 使用本地模型
            "search_agent" - 搜索GitHub智能体
            "cloud" - 使用云端模型
            "ask_user" - 询问用户
        """
        # 如果用户明确说需要一个工具/智能体
        if any(kw in user_input.lower() for kw in ['需要一个', '找一个', '推荐', '工具']):
            return "search_agent"
        
        # 如果有本地模型且任务简单
        if self.local_model_available and task_type in [TaskType.GENERAL, TaskType.PLANNING]:
            return "local"
        
        # 如果没有本地模型，询问用户
        if not self.local_model_available:
            return "ask_user"
        
        # 复杂任务询问用户
        return "ask_user"
    
    def _execute_with_local_model(self, user_input: str, task_type: TaskType):
        """使用本地模型执行"""
        print("\n💻 使用本地模型处理...")
        
        try:
            result = self.manager.process_task(user_input, task_type)
            
            print("\n" + "="*70)
            print("✅ 处理完成")
            print("="*70)
            print(f"\n成功: {result['success_count']}/{result['total_subtasks']} 个子任务")
            print(f"\n📊 结果摘要:\n{result['summary']}")
            
            # 保存回复
            self.conversation_history.append({
                "role": "assistant",
                "content": result['summary']
            })
            
        except Exception as e:
            print(f"\n❌ 本地模型处理失败: {e}")
            print("是否尝试其他方式？")
            self._ask_user_preference(user_input, task_type)
    
    def _search_and_recommend_agents(self, user_input: str, task_type: TaskType):
        """搜索并推荐GitHub智能体"""
        print("\n🔍 正在GitHub上搜索相关智能体...")
        
        try:
            result = self.manager.process_task_with_agent_search(
                description=user_input,
                task_type=task_type,
                search_agents=True,
                max_agents=3
            )
            
            if result['agent_count'] > 0:
                print(f"\n✅ 找到 {result['agent_count']} 个相关智能体")
                self.manager.display_agent_recommendations(result['recommended_agents'])
                
                # 询问用户是否需要更多信息
                print("\n💡 提示: 您可以根据上述步骤部署这些智能体")
            else:
                print("\n⚠️  未找到相关智能体，建议使用云端模型")
                self._ask_use_cloud_model(user_input, task_type)
                
        except Exception as e:
            print(f"\n❌ 搜索失败: {e}")
            self._ask_user_preference(user_input, task_type)
    
    def _execute_with_cloud_model(self, user_input: str, task_type: TaskType):
        """使用云端模型执行"""
        print("\n☁️  使用云端模型处理...")
        
        # 检查API配置
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("\n⚠️  未配置云端 API Key")
            print("请在 .env 文件中配置 OPENAI_API_KEY")
            return
        
        try:
            # 这里可以集成云端模型调用
            print("✅ 云端模型调用成功（模拟）")
            print(f"\n处理任务: {user_input}")
            
        except Exception as e:
            print(f"\n❌ 云端模型调用失败: {e}")
    
    def _ask_user_preference(self, user_input: str, task_type: TaskType):
        """询问用户偏好"""
        print("\n" + "="*70)
        print("🤔 请选择执行方式")
        print("="*70)
        
        options = []
        
        if self.local_model_available:
            options.append(("1", "使用本地模型 (快速、隐私)"))
        
        options.append(("2", "搜索GitHub智能体 (推荐适合的工具)"))
        options.append(("3", "使用云端模型 (功能强大)"))
        options.append(("0", "取消"))
        
        print()
        for opt_num, opt_desc in options:
            print(f"  {opt_num}. {opt_desc}")
        
        choice = input("\n请选择 (0-3): ").strip()
        
        if choice == "1" and self.local_model_available:
            self._execute_with_local_model(user_input, task_type)
        elif choice == "2":
            self._search_and_recommend_agents(user_input, task_type)
        elif choice == "3":
            self._execute_with_cloud_model(user_input, task_type)
        elif choice == "0":
            print("✅ 已取消")
        else:
            print("❌ 无效的选择")
    
    def _ask_use_cloud_model(self, user_input: str, task_type: TaskType):
        """询问是否使用云端模型"""
        choice = input("\n是否使用云端模型？ (y/n): ").strip().lower()
        if choice in ['y', 'yes', '是']:
            self._execute_with_cloud_model(user_input, task_type)
        else:
            print("✅ 已取消")


def main():
    """主函数 - 启动交互式界面"""
    manager = InteractiveManager()
    manager.start_conversation()


if __name__ == "__main__":
    main()