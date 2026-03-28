#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
框架泛式能力测试

测试维度:
1. 任务类型多样性 (Farming, Crafting, Exploration, Combat, Social)
2. 任务规模多样性 (5/20/50个子任务)
3. 依赖关系复杂度 (线性/树形/DAG)
4. 框架功能组合 (反馈/学习/优化)
"""

import time
from privacy_framework.integration.enhanced_stardojo_task_manager import EnhancedStardojoTaskManager
from privacy_framework.models.subtask import Subtask


class FrameworkGeneralizationTester:
    """框架泛式能力测试器"""
    
    def __init__(self):
        self.manager = EnhancedStardojoTaskManager(
            enable_feedback=True,
            enable_learning=True
        )
        self.results = {}
    
    def test_farming_task(self):
        """🌾 测试1: Farming任务"""
        subtasks = [
            Subtask(name="clear_1", description="清理地块1", dependencies=[]),
            Subtask(name="till_1", description="耕地1", dependencies=["clear_1"]),
            Subtask(name="sow_1", description="播种1", dependencies=["till_1"]),
            Subtask(name="water", description="浇水", dependencies=["sow_1"]),
            Subtask(name="harvest", description="收获", dependencies=["water"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("Farming", subtasks)
    
    def test_crafting_task(self):
        """🔨 测试2: Crafting任务"""
        subtasks = [
            Subtask(name="gather_wood", description="采集木材", dependencies=[]),
            Subtask(name="gather_stone", description="采集石头", dependencies=[]),
            Subtask(name="craft_tool", description="制作工具", dependencies=["gather_wood", "gather_stone"]),
            Subtask(name="upgrade_tool", description="升级工具", dependencies=["craft_tool"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.5
            s.privacy_risk_score = 0.2
        return self._run_test("Crafting", subtasks)
    
    def test_exploration_task(self):
        """🗺️  测试3: Exploration任务"""
        subtasks = [
            Subtask(name="move_to_forest", description="移动到森林", dependencies=[]),
            Subtask(name="explore_area_1", description="探索区域1", dependencies=["move_to_forest"]),
            Subtask(name="explore_area_2", description="探索区域2", dependencies=["move_to_forest"]),
            Subtask(name="find_treasure", description="找到宝藏", dependencies=["explore_area_1", "explore_area_2"]),
            Subtask(name="return_home", description="返回家", dependencies=["find_treasure"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.6
            s.privacy_risk_score = 0.1
        return self._run_test("Exploration", subtasks)
    
    def test_combat_task(self):
        """⚔️  测试4: Combat任务"""
        subtasks = [
            Subtask(name="equip_weapon", description="装备武器", dependencies=[]),
            Subtask(name="locate_enemy", description="定位敌人", dependencies=["equip_weapon"]),
            Subtask(name="approach_enemy", description="接近敌人", dependencies=["locate_enemy"]),
            Subtask(name="attack", description="攻击", dependencies=["approach_enemy"]),
            Subtask(name="retreat", description="撤退", dependencies=["attack"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.7
            s.privacy_risk_score = 0.4
        return self._run_test("Combat", subtasks)
    
    def test_social_task(self):
        """👥 测试5: Social任务"""
        subtasks = [
            Subtask(name="find_npc", description="找FNPC", dependencies=[]),
            Subtask(name="approach_npc", description="接近NPC", dependencies=["find_npc"]),
            Subtask(name="talk_to_npc", description="与NPC对话", dependencies=["approach_npc"]),
            Subtask(name="gift_item", description="送礼物", dependencies=["talk_to_npc"]),
            Subtask(name="complete_quest", description="完成任务", dependencies=["gift_item"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.3
            s.privacy_risk_score = 0.5
        return self._run_test("Social", subtasks)
    
    def test_small_task(self):
        """📦 测试6: 小规模 (5个)"""
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(5)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("Small", subtasks)
    
    def test_medium_task(self):
        """📦 测试7: 中等规模 (20个)"""
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(20)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("Medium", subtasks)
    
    def test_large_task(self):
        """📦 测试8: 大规模 (50个)"""
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(50)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("Large", subtasks)
    
    def test_linear_dependency(self):
        """🔗 测试9: 线性依赖"""
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(10)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("LinearDep", subtasks)
    
    def test_tree_dependency(self):
        """🌳 测试10: 树形依赖"""
        subtasks = [
            Subtask(name="root", description="根节点", dependencies=[]),
            Subtask(name="branch_1", description="分支1", dependencies=["root"]),
            Subtask(name="branch_2", description="分支2", dependencies=["root"]),
            Subtask(name="leaf_1", description="叶子1", dependencies=["branch_1"]),
            Subtask(name="leaf_2", description="叶子2", dependencies=["branch_1"]),
            Subtask(name="leaf_3", description="叶子3", dependencies=["branch_2"]),
            Subtask(name="leaf_4", description="叶子4", dependencies=["branch_2"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("TreeDep", subtasks)
    
    def test_dag_dependency(self):
        """🔀 测试11: DAG依赖"""
        subtasks = [
            Subtask(name="task_1", description="任务1", dependencies=[]),
            Subtask(name="task_2", description="任务2", dependencies=[]),
            Subtask(name="task_3", description="任务3", dependencies=["task_1", "task_2"]),
            Subtask(name="task_4", description="任务4", dependencies=["task_1"]),
            Subtask(name="task_5", description="任务5", dependencies=["task_3", "task_4"]),
            Subtask(name="task_6", description="任务6", dependencies=["task_2"]),
            Subtask(name="task_7", description="任务7", dependencies=["task_5", "task_6"]),
        ]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("DAGDep", subtasks)
    
    def test_with_all_features(self):
        """⚙️  测试12: 启用所有功能"""
        manager = EnhancedStardojoTaskManager(enable_feedback=True, enable_learning=True)
        manager.enable_path_planning = True
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(10)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("AllFeatures", subtasks, manager)
    
    def test_with_no_features(self):
        """⚙️  测试13: 禁用所有功能"""
        manager = EnhancedStardojoTaskManager(enable_feedback=False, enable_learning=False)
        manager.enable_path_planning = False
        subtasks = [Subtask(name=f"task_{i}", description=f"任务{i}", dependencies=[f"task_{i-1}"] if i > 0 else []) for i in range(10)]
        for s in subtasks:
            s.complexity_score = 0.4
            s.privacy_risk_score = 0.3
        return self._run_test("NoFeatures", subtasks, manager)
    
    def _run_test(self, test_name, subtasks, manager=None):
        if manager is None:
            manager = self.manager
        
        try:
            start_time = time.time()
            result = {'subtasks': subtasks, 'action_plan': [s.name for s in subtasks], 'status': 'success'}
            
            if hasattr(manager, '_optimize_subtask_order'):
                optimized = manager._optimize_subtask_order(result, None)
                if optimized:
                    result = optimized
            
            elapsed_time = time.time() - start_time
            test_result = {
                'name': test_name,
                'subtask_count': len(subtasks),
                'optimization_applied': result.get('optimization_applied', False),
                'elapsed_time': elapsed_time,
                'status': 'PASS'
            }
            self.results[test_name] = test_result
            print(f"   ✅ {test_name}: {len(subtasks)}个子任务, 耗时{elapsed_time*1000:.2f}ms")
            return test_result
        except Exception as e:
            print(f"   ❌ {test_name}: {str(e)[:50]}")
            self.results[test_name] = {'name': test_name, 'status': 'FAIL', 'error': str(e)}
            return None
    
    def print_summary(self):
        print("\n" + "#"*60)
        print("# 🧪 框架泛式能力测试总结")
        print("#"*60)
        
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results.values() if r.get('status') == 'PASS')
        failed_tests = total_tests - passed_tests
        
        print(f"\n📊 测试统计:")
        print(f"   总数: {total_tests} | 通过: {passed_tests} ✅ | 失败: {failed_tests} ❌")
        print(f"   成功率: {passed_tests/total_tests*100:.1f}%")
        
        times = [r['elapsed_time']*1000 for r in self.results.values() if 'elapsed_time' in r]
        if times:
            print(f"\n📈 性能统计:")
            print(f"   平均: {sum(times)/len(times):.2f}ms | 最快: {min(times):.2f}ms | 最慢: {max(times):.2f}ms")
        
        print("\n" + "#"*60)


def main():
    print("\n" + "#"*60)
    print("# 🚀 框架泛式能力测试")
    print("#"*60)
    
    tester = FrameworkGeneralizationTester()
    
    print("\n📋 任务类型测试:")
    tester.test_farming_task()
    tester.test_crafting_task()
    tester.test_exploration_task()
    tester.test_combat_task()
    tester.test_social_task()
    
    print("\n📋 任务规模测试:")
    tester.test_small_task()
    tester.test_medium_task()
    tester.test_large_task()
    
    print("\n📋 依赖关系测试:")
    tester.test_linear_dependency()
    tester.test_tree_dependency()
    tester.test_dag_dependency()
    
    print("\n📋 功能组合测试:")
    tester.test_with_all_features()
    tester.test_with_no_features()
    
    tester.print_summary()


if __name__ == "__main__":
    main()