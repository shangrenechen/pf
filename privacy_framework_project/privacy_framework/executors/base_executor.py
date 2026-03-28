"""
基础执行器
"""
from abc import ABC, abstractmethod
from typing import Any
from ..models.subtask import Subtask


class BaseExecutor(ABC):
    @abstractmethod
    def execute(self, subtask: Subtask) -> Any:
        pass
