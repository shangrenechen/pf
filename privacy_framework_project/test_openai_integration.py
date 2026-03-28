from privacy_framework.executors.cloud_executor import CloudExecutor
from privacy_framework.models.subtask import Subtask

# 测试
executor = CloudExecutor()
subtask = Subtask(
    name="测试",
    description="请用一句话解释什么是人工智能。",
    subtask_id="test-001"
)

result = executor.execute(subtask)
print(f"状态: {result['status']}")
print(f"模式: {result['execution_mode']}")
print(f"结果: {result['result']}")

if 'usage' in result:
    print(f"Tokens: {result['usage']['total_tokens']}")