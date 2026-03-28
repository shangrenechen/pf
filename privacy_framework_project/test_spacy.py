from privacy_framework.executors.spacy_executor import SpacyExecutor
from privacy_framework.models.subtask import Subtask

executor = SpacyExecutor()
subtask = Subtask(
    name="NLP测试",
    description="张三在北京工作，他的手机号是13800138000。",
    subtask_id="test-spacy"
)

result = executor.execute(subtask)
print(f"实体: {result['entities']}")
print(f"词性: {result['pos_tags'][:5]}")