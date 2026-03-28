#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
实验结果分析脚本

分析实验报告，生成性能对比图表和统计报告。
"""

import json
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, Any, List
import pandas as pd
import seaborn as sns
from datetime import datetime

# 设置matplotlib后端
import matplotlib
matplotlib.use('Agg')  # 使用非GUI后端

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

class ExperimentAnalyzer:
    """实验结果分析器"""

    def __init__(self, report_path: Path):
        self.report_path = Path(report_path)
        self.report_data = self.load_report()

    def load_report(self) -> Dict[str, Any]:
        """加载实验报告"""
        if not self.report_path.exists():
            raise FileNotFoundError(f"实验报告不存在: {self.report_path}")

        with open(self.report_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def extract_metrics(self) -> pd.DataFrame:
        """提取性能指标"""

        experiments = self.report_data.get('experiments', {})
        metrics_data = []

        for exp_name, result in experiments.items():
            if not result.get('success', False):
                continue

            metrics = {
                'experiment': exp_name,
                'success': result.get('success', False),
                'completion_rate': result.get('avg_finish_rate', 0),
                'avg_steps': result.get('avg_steps', 0),
                'total_time': result.get('total_time', 0),
                'total_tokens': result.get('total_tokens', 0),
                'episodes': result.get('episodes_count', 1),
            }

            # 添加QD相关指标
            if 'qd_result' in result:
                qd = result['qd_result']
                metrics.update({
                    'qd_repertoire_size': qd.get('repertoire_size', 0),
                    'qd_best_quality': qd.get('best_quality', 0),
                    'qd_training_time': qd.get('training_time', 0),
                })

            metrics_data.append(metrics)

        return pd.DataFrame(metrics_data)

    def create_performance_comparison(self) -> Dict[str, Any]:
        """创建性能对比分析"""

        comparison = self.report_data.get('performance_comparison', {})
        if not comparison:
            return {}

        # 计算平均提升
        improvements = {}
        for exp_name, comp in comparison.items():
            improvements[exp_name] = {
                'steps_improvement_pct': comp.get('steps_improvement', 0) * 100,
                'tokens_improvement_pct': comp.get('tokens_improvement', 0) * 100,
                'exp_steps': comp.get('exp_steps', 0),
                'exp_tokens': comp.get('exp_tokens', 0),
            }

        return improvements

    def generate_summary_report(self) -> str:
        """生成摘要报告"""

        summary = self.report_data.get('summary', {})
        experiments = self.extract_metrics()
        comparison = self.create_performance_comparison()

        report = []
        report.append("# 实验结果摘要报告")
        report.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")

        # 总体统计
        report.append("## 总体统计")
        report.append(f"- 总实验数: {summary.get('total_experiments', 0)}")
        report.append(f"- 成功实验数: {summary.get('successful_experiments', 0)}")
        report.append(f"- 最佳表现实验: {summary.get('best_performing_experiment', 'N/A')}")
        report.append("")

        # 详细指标
        if not experiments.empty:
            report.append("## 详细性能指标")
            report.append("| 实验 | 成功率 | 平均步数 | 总耗时 | Token消耗 |")
            report.append("|------|-------|---------|-------|----------|")

            for _, row in experiments.iterrows():
                report.append(f"| {row['experiment']} | {row['success']} | {row['avg_steps']:.0f} | {row['total_time']:.1f}s | {row['total_tokens']:.0f} |")
            report.append("")

        # 性能提升对比
        if comparison:
            report.append("## 性能提升对比 (相对于baseline)")
            report.append("| 实验 | 步数提升 | Token节省 |")
            report.append("|------|---------|----------|")

            for exp_name, comp in comparison.items():
                steps_pct = comp['steps_improvement_pct']
                tokens_pct = comp['tokens_improvement_pct']
                report.append(f"| {exp_name} | {steps_pct:+.1f}% | {tokens_pct:+.1f}% |")
            report.append("")

        # QD实验特殊报告
        qd_experiments = experiments[experiments['experiment'].str.contains('qd')]
        if not qd_experiments.empty:
            report.append("## QD实验详情")
            for _, row in qd_experiments.iterrows():
                report.append(f"### {row['experiment']}")
                report.append(f"- Repertoire大小: {row.get('qd_repertoire_size', 'N/A')}")
                report.append(f"- 最优质量: {row.get('qd_best_quality', 'N/A'):.3f}")
                report.append(f"- 训练时间: {row.get('qd_training_time', 'N/A'):.1f}s")
                report.append("")

        return "\n".join(report)

    def generate_visualizations(self, output_dir: Path):
        """生成可视化图表"""

        output_dir.mkdir(parents=True, exist_ok=True)
        experiments = self.extract_metrics()
        comparison = self.create_performance_comparison()

        if experiments.empty:
            print("⚠️  无实验数据可供可视化")
            return

        # 设置样式
        sns.set_style("whitegrid")
        plt.figure(figsize=(15, 10))

        # 1. 步数对比图
        plt.subplot(2, 3, 1)
        if 'avg_steps' in experiments.columns:
            sns.barplot(data=experiments, x='experiment', y='avg_steps', palette='Blues')
            plt.title('平均步数对比')
            plt.xticks(rotation=45)
            plt.ylabel('步数')

        # 2. Token消耗对比图
        plt.subplot(2, 3, 2)
        if 'total_tokens' in experiments.columns:
            sns.barplot(data=experiments, x='experiment', y='total_tokens', palette='Greens')
            plt.title('Token消耗对比')
            plt.xticks(rotation=45)
            plt.ylabel('Token数')

        # 3. 时间消耗对比图
        plt.subplot(2, 3, 3)
        if 'total_time' in experiments.columns:
            sns.barplot(data=experiments, x='experiment', y='total_time', palette='Reds')
            plt.title('执行时间对比')
            plt.xticks(rotation=45)
            plt.ylabel('时间(秒)')

        # 4. 性能提升雷达图
        if comparison:
            plt.subplot(2, 3, 4)
            exp_names = list(comparison.keys())
            steps_imp = [comp['steps_improvement_pct'] for comp in comparison.values()]
            tokens_imp = [comp['tokens_improvement_pct'] for comp in comparison.values()]

            # 归一化到0-100范围用于雷达图
            max_steps = max(abs(s) for s in steps_imp) if steps_imp else 1
            max_tokens = max(abs(t) for t in tokens_imp) if tokens_imp else 1

            norm_steps = [(s / max_steps) * 50 + 50 for s in steps_imp]  # 0-100范围
            norm_tokens = [(t / max_tokens) * 50 + 50 for t in tokens_imp]

            angles = [n / float(len(exp_names)) * 2 * 3.14159 for n in range(len(exp_names))]
            angles += angles[:1]

            for i, exp_name in enumerate(exp_names):
                values = [norm_steps[i], norm_tokens[i]]
                values += values[:1]
                plt.polar(angles[:2] + [angles[0]], values, 'o-', linewidth=2, label=exp_name)
                plt.fill(angles[:2] + [angles[0]], values, alpha=0.25)

            plt.title('性能提升雷达图')
            plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

        # 5. QD质量分布（如果有QD数据）
        qd_data = experiments[experiments['experiment'].str.contains('qd')]
        if not qd_data.empty and 'qd_best_quality' in qd_data.columns:
            plt.subplot(2, 3, 5)
            plt.plot(qd_data['experiment'], qd_data['qd_best_quality'], 'o-', linewidth=2, markersize=8)
            plt.title('QD最优质量趋势')
            plt.xticks(rotation=45)
            plt.ylabel('质量分数')
            plt.grid(True)

        # 6. 成功率对比
        plt.subplot(2, 3, 6)
        success_data = experiments[experiments['success'] == True]
        if not success_data.empty:
            success_counts = experiments.groupby('experiment')['success'].sum()
            success_counts.plot(kind='bar', color='skyblue')
            plt.title('实验成功统计')
            plt.xticks(rotation=45)
            plt.ylabel('成功次数')

        plt.tight_layout()
        chart_path = output_dir / "performance_comparison.png"
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()

        print(f"📊 可视化图表已保存: {chart_path}")

        # 生成单独的性能提升柱状图
        if comparison:
            plt.figure(figsize=(10, 6))

            exp_names = list(comparison.keys())
            steps_imp = [comp['steps_improvement_pct'] for comp in comparison.values()]
            tokens_imp = [comp['tokens_improvement_pct'] for comp in comparison.values()]

            x = range(len(exp_names))
            width = 0.35

            plt.bar([i - width/2 for i in x], steps_imp, width, label='步数提升', color='lightcoral', alpha=0.7)
            plt.bar([i + width/2 for i in x], tokens_imp, width, label='Token节省', color='lightgreen', alpha=0.7)

            plt.xlabel('实验配置')
            plt.ylabel('提升百分比 (%)')
            plt.title('性能提升对比 (相对于Baseline)')
            plt.xticks(x, exp_names, rotation=45)
            plt.legend()
            plt.grid(True, alpha=0.3)

            # 添加数值标签
            for i, (s, t) in enumerate(zip(steps_imp, tokens_imp)):
                plt.text(i - width/2, s + (1 if s >= 0 else -3), '.1f', ha='center', va='bottom' if s >= 0 else 'top', fontsize=9)
                plt.text(i + width/2, t + (1 if t >= 0 else -3), '.1f', ha='center', va='bottom' if t >= 0 else 'top', fontsize=9)

            plt.tight_layout()
            improvement_chart_path = output_dir / "performance_improvement.png"
            plt.savefig(improvement_chart_path, dpi=300, bbox_inches='tight')
            plt.close()

            print(f"📈 性能提升图表已保存: {improvement_chart_path}")

    def analyze_qd_effectiveness(self) -> Dict[str, Any]:
        """分析QD搜索的有效性"""

        experiments = self.extract_metrics()
        qd_experiments = experiments[experiments['experiment'].str.contains('qd')]

        if qd_experiments.empty:
            return {}

        analysis = {
            'qd_experiments_count': len(qd_experiments),
            'avg_repertoire_size': qd_experiments['qd_repertoire_size'].mean(),
            'avg_best_quality': qd_experiments['qd_best_quality'].mean(),
            'avg_training_time': qd_experiments['qd_training_time'].mean(),
        }

        # 与非QD实验对比
        non_qd_experiments = experiments[~experiments['experiment'].str.contains('qd')]
        if not non_qd_experiments.empty:
            analysis.update({
                'steps_improvement_vs_non_qd': (
                    qd_experiments['avg_steps'].mean() - non_qd_experiments['avg_steps'].mean()
                ) / non_qd_experiments['avg_steps'].mean() * 100,
                'tokens_improvement_vs_non_qd': (
                    qd_experiments['total_tokens'].mean() - non_qd_experiments['total_tokens'].mean()
                ) / non_qd_experiments['total_tokens'].mean() * 100,
            })

        return analysis

    def generate_detailed_report(self, output_dir: Path):
        """生成详细分析报告"""

        output_dir.mkdir(parents=True, exist_ok=True)

        # 生成摘要报告
        summary_report = self.generate_summary_report()
        summary_path = output_dir / "analysis_report.md"
        summary_path.write_text(summary_report, encoding='utf-8')

        # 生成可视化
        self.generate_visualizations(output_dir)

        # QD分析
        qd_analysis = self.analyze_qd_effectiveness()
        if qd_analysis:
            qd_report = "# QD搜索效果分析\n\n"
            qd_report += f"- QD实验数量: {qd_analysis['qd_experiments_count']}\n"
            qd_report += f"- 平均Repertoire大小: {qd_analysis['avg_repertoire_size']:.1f}\n"
            qd_report += f"- 平均最优质量: {qd_analysis['avg_best_quality']:.3f}\n"
            qd_report += f"- 平均训练时间: {qd_analysis['avg_training_time']:.1f}s\n"

            if 'steps_improvement_vs_non_qd' in qd_analysis:
                qd_report += f"- 相对非QD实验步数提升: {qd_analysis['steps_improvement_vs_non_qd']:+.1f}%\n"
                qd_report += f"- 相对非QD实验Token节省: {qd_analysis['tokens_improvement_vs_non_qd']:+.1f}%\n"

            qd_path = output_dir / "qd_analysis.md"
            qd_path.write_text(qd_report, encoding='utf-8')

        print("
✅ 分析报告生成完成:"        print(f"   📄 摘要报告: {summary_path}")
        if qd_analysis:
            print(f"   🎯 QD分析: {qd_path}")
        print(f"   📊 可视化图表: {output_dir}/")


def main():
    """主函数"""

    import argparse
    parser = argparse.ArgumentParser(description="实验结果分析脚本")
    parser.add_argument(
        "--report",
        type=str,
        default="experiments/experiment_report.json",
        help="实验报告文件路径"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="experiments/analysis_results",
        help="分析结果输出目录"
    )

    args = parser.parse_args()

    try:
        # 创建分析器
        analyzer = ExperimentAnalyzer(Path(args.report))

        # 生成详细报告
        output_dir = Path(args.output)
        analyzer.generate_detailed_report(output_dir)

        print("🎉 实验结果分析完成！")
        print("查看结果：")
        print(f"  - 分析报告: {output_dir}/analysis_report.md")
        print(f"  - 可视化图表: {output_dir}/performance_comparison.png")
        print(f"  - 性能提升图: {output_dir}/performance_improvement.png")

    except Exception as e:
        print(f"❌ 分析失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
