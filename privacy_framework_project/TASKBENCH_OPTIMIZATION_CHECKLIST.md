# TaskBench 集成优化清单

## ✅ 已完成的优化

### 1. 隐私评估功能禁用
- ✅ **状态**：已在适配器中禁用隐私评估
- ✅ **实现**：`taskbench_adapter.py` 中设置 `disable_privacy=True`，并设置 `privacy_evaluator.enable_ml = False`
- ✅ **原因**：TaskBench 不涉及隐私敏感数据，禁用可加快处理速度

### 2. TaskBench 专用拆解器
- ✅ **状态**：已创建 `TaskBenchTaskDecomposer`
- ✅ **功能**：在 LLM 提示中包含工具列表，提高工具匹配准确度
- ✅ **优势**：LLM 可以直接看到可用工具，生成更准确的工具调用

### 3. 工具名称提取优化
- ✅ **状态**：多策略工具名称匹配
- ✅ **策略**：
  1. 精确匹配（忽略大小写和空格）
  2. 关键词匹配
  3. 工具描述匹配
  4. 结果文本匹配

### 4. 断点续传支持
- ✅ **状态**：已实现
- ✅ **功能**：自动跳过已处理的请求，支持中断后继续

## 🔄 需要进一步优化的方面

### 1. 参数提取准确度 ✅ 已完成

**问题**：
- 参数提取可能不完整，影响 t-F1 和 v-F1 分数
- 当前主要依赖 LLM 输出和简单文本匹配

**已实施的优化**：
1. ✅ 使用改进的正则表达式提取完整文件名（包括扩展名）
2. ✅ 从用户请求中提取文件名和引用的字符串
3. ✅ 从子任务名称中提取参数
4. ✅ 处理 `<node-j>` 格式的依赖引用
5. ✅ 从结果文本和摘要中提取参数
6. ✅ 去重并保持参数顺序

**预期提升**：v-F1 提升 5-10%

### 2. 依赖关系构建 ✅ 已完成

**问题**：
- task_links 可能不准确，影响 e-F1 分数
- 当前主要依赖子任务的 `depends_on` 元数据

**已实施的优化**：
1. ✅ 对于 resource 类型，通过参数中的 `<node-j>` 自动推断依赖关系
2. ✅ 新增 `_infer_links_from_arguments` 方法，从参数引用构建链接
3. ✅ 改进 `_build_task_links` 方法，支持从 metadata 和索引推断依赖
4. ✅ 避免重复链接

**预期提升**：e-F1 提升 10-15%

### 3. 任务步骤生成质量 ✅ 已完成

**问题**：
- task_steps 的质量影响 R1、R2、BsF 分数
- 当前主要从子任务名称生成，可能不够详细

**已实施的优化**：
1. ✅ Temporal 类型：包含参数信息，格式化为 "Step x: Call xxx tool with xxx: 'xxx'"
2. ✅ Resource 类型：使用子任务描述（如果可用），包含关键参数
3. ✅ 智能显示参数：只显示短参数（<30字符），避免描述过长
4. ✅ 改进描述生成逻辑，优先使用详细描述

**预期提升**：R1 提升 3-5%，R2 提升 2-4%

### 4. 并发处理支持 ⚠️ 中优先级

**问题**：
- 当前是顺序处理，速度较慢
- `--multiworker` 参数已定义但未实现

**优化方案**：
```python
# 在 taskbench_adapter.py 的 main 函数中

import asyncio
from concurrent.futures import ThreadPoolExecutor

async def process_batch(adapter, requests, max_workers):
    """并发处理一批请求"""
    semaphore = asyncio.Semaphore(max_workers)
    
    async def process_one(request):
        async with semaphore:
            return adapter.process_user_request(
                request["user_request"],
                request["id"]
            )
    
    tasks = [process_one(req) for req in requests]
    return await asyncio.gather(*tasks)

# 在主函数中使用
if multiworker > 1:
    results = asyncio.run(process_batch(adapter, remaining_requests, multiworker))
else:
    # 顺序处理
    ...
```

**预期提升**：处理速度提升 3-5倍（取决于并发数）

### 5. 错误处理和重试机制 ⚠️ 低优先级

**问题**：
- API 调用可能失败，需要重试机制
- 错误信息需要更详细

**优化方案**：
```python
# 在 taskbench_adapter.py 中添加重试装饰器

from functools import wraps
import time

def retry_on_failure(max_retries=3, delay=1):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries - 1:
                        raise
                    logger.warning(f"尝试 {attempt+1}/{max_retries} 失败，{delay}秒后重试: {e}")
                    time.sleep(delay)
        return wrapper
    return decorator

@retry_on_failure(max_retries=3, delay=2)
def process_user_request(self, user_request: str, request_id: str):
    ...
```

### 6. 结果验证和修复 ⚠️ 低优先级

**问题**：
- 生成的预测可能不符合 TaskBench 格式要求
- 需要验证和自动修复

**优化方案**：
```python
# 在 taskbench_adapter.py 中添加验证方法

def _validate_taskbench_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
    """验证和修复 TaskBench 结果格式"""
    
    # 1. 检查必需字段
    if "task_steps" not in result:
        result["task_steps"] = []
    if "task_nodes" not in result:
        result["task_nodes"] = []
    
    # 2. 验证工具名称是否在工具列表中
    for node in result.get("task_nodes", []):
        tool_name = node.get("task")
        if tool_name and tool_name not in self.tool_map:
            # 尝试修复：查找最相似的工具名称
            similar_tool = self._find_similar_tool(tool_name)
            if similar_tool:
                logger.warning(f"修复工具名称: {tool_name} -> {similar_tool}")
                node["task"] = similar_tool
    
    # 3. 验证参数格式
    if self.dependency_type == "resource":
        # Resource 类型：参数应该是字符串列表
        for node in result.get("task_nodes", []):
            args = node.get("arguments", [])
            if args and isinstance(args[0], dict):
                # 错误格式，需要转换
                node["arguments"] = [arg.get("value", str(arg)) for arg in args]
    
    return result
```

## 📊 优化优先级总结

| 优先级 | 优化项 | 预期提升 | 实现难度 |
|--------|--------|----------|----------|
| 🔴 高 | 参数提取准确度 | v-F1 +5-10% | 中等 |
| 🔴 高 | 依赖关系构建 | e-F1 +10-15% | 中等 |
| 🟡 中 | 任务步骤生成质量 | R1 +3-5% | 简单 |
| 🟡 中 | 并发处理支持 | 速度 +3-5倍 | 中等 |
| 🟢 低 | 错误处理和重试 | 稳定性提升 | 简单 |
| 🟢 低 | 结果验证和修复 | 格式正确性 | 简单 |

## 🎯 建议的实施顺序

1. **第一阶段**（立即实施）：
   - ✅ 隐私评估禁用（已完成）
   - ✅ TaskBench 专用拆解器（已完成）
   - ✅ 参数提取优化（已完成）
   - ✅ 依赖关系构建优化（已完成）

2. **第二阶段**（短期）：
   - ✅ 任务步骤生成质量优化（已完成）
   - 🔄 并发处理支持

3. **第三阶段**（长期）：
   - 🔄 错误处理和重试机制
   - 🔄 结果验证和修复

## 📝 测试建议

在实施每个优化后，建议：

1. **小样本测试**：使用 `--max_samples 10` 测试优化效果
2. **指标对比**：对比优化前后的评估指标
3. **错误分析**：分析失败案例，找出问题
4. **逐步推广**：确认优化有效后，再处理完整数据集

## 🔗 相关文档

- [TaskBench 集成指南](TASKBENCH_INTEGRATION_GUIDE.md)
- [TaskBench 对比实验指南](TASKBENCH_COMPARISON_GUIDE.md)
- [TaskBench 快速开始](TASKBENCH_QUICKSTART.md)

