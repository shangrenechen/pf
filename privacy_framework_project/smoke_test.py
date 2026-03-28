from privacy_framework.core.task_manager import TaskManager
from privacy_framework.models.task import TaskType


def main():
    m = TaskManager(enable_parallel=False)
    r = m.process_task("smoke test: decompose and execute", task_type=TaskType.GENERAL)
    print("ok", isinstance(r, dict), r.get("total_subtasks"))


if __name__ == "__main__":
    main()


