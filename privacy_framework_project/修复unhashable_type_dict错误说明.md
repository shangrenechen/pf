# 修复 `unhashable type: 'dict'` 错误说明

## 问题描述

在处理 `data_dailylifeapis` 数据集时，出现了 `unhashable type: 'dict'` 错误，导致某些请求处理失败，在预测文件中产生空任务。

## 错误原因

该错误发生在 `_infer_links_from_arguments`、`_build_task_links` 和 `_build_task_links_conservative` 方法中。这些方法使用 `seen_links` 集合来跟踪已处理的链接，其中 `link_key` 是一个元组 `(source_name, tool_name)`。

问题可能出现在以下情况：
1. `tool_name` 或 `source_name` 不是字符串类型（可能是字典或其他不可哈希类型）
2. `arguments` 列表包含字典而不是字符串（对于 resource 类型应该是字符串列表）
3. 从元数据中提取的 `tool_name` 可能是非字符串类型

## 修复方案

在所有相关方法中添加了类型检查和验证：

### 1. `_infer_links_from_arguments` 方法
- 确保 `tool_name` 是字符串类型
- 确保 `arguments` 是列表类型
- 只处理字符串类型的参数（跳过字典）
- 确保 `source_name` 是字符串类型才创建链接

### 2. `_build_task_links` 方法
- 确保 `tool_name` 是字符串类型
- 确保 `depends_on` 是列表类型
- 确保 `source_name` 和 `tool_name` 都是字符串类型才创建链接

### 3. `_build_task_links_conservative` 方法
- 添加了与 `_build_task_links` 相同的类型检查

### 4. `_convert_to_taskbench_format` 方法
- 在创建 `task_node` 之前验证 `tool_name` 是字符串类型
- 验证 `arguments` 是列表类型
- 在填充 `node_name_to_index` 时验证 `tool_name` 是字符串类型
- 添加了警告日志，帮助调试无效的工具名称

## 修复效果

修复后，代码将：
1. 跳过无效的工具名称（非字符串类型），而不是崩溃
2. 正确处理参数列表，只处理字符串类型的参数
3. 在创建链接时确保所有键都是可哈希的字符串类型
4. 提供详细的警告日志，帮助识别数据质量问题

## 测试建议

重新运行 `data_dailylifeapis` 数据集的测试，检查：
1. 是否还有 `unhashable type: 'dict'` 错误
2. 空任务数量是否减少
3. 警告日志中是否有无效工具名称的提示

## 相关文件

- `taskbench_adapter.py`: 主要修复文件
  - `_infer_links_from_arguments` 方法（第 781-892 行）
  - `_build_task_links` 方法（第 632-718 行）
  - `_build_task_links_conservative` 方法（第 720-779 行）
  - `_convert_to_taskbench_format` 方法（第 171-306 行）

