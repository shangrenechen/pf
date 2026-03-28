#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""差分隐私测试"""
from privacy_framework.privacy.differential_privacy import (
    DifferentialPrivacy,
    get_recommended_epsilon
)
import numpy as np

print("\n" + "="*70)
print("🔒 差分隐私测试")
print("="*70)

# 测试 1: 单个数值添加噪声
print("\n📊 测试 1: 单个数值添加 Laplace 噪声")
print("-" * 70)

dp = DifferentialPrivacy(epsilon=1.0)

original_value = 100.0
print(f"原始值: {original_value}")

# 多次添加噪声看看分布
noisy_values = [dp.add_noise(original_value, sensitivity=1.0) for _ in range(5)]
print(f"添加噪声后 (5次): {[f'{v:.2f}' for v in noisy_values]}")
print(f"平均值: {np.mean(noisy_values):.2f}")

# 测试 2: 差分隐私平均值
print("\n📊 测试 2: 差分隐私平均值")
print("-" * 70)

grades = [85, 90, 78, 92, 88, 76, 95, 82, 89, 91]
print(f"学生成绩: {grades}")
print(f"真实平均分: {np.mean(grades):.2f}")

private_avg = dp.private_mean(grades, bounds=(0, 100))
print(f"差分隐私平均分: {private_avg:.2f}")
print(f"误差: {abs(np.mean(grades) - private_avg):.2f}")

print("\n" + "="*70)
print("✅ 测试完成！")
print("="*70)