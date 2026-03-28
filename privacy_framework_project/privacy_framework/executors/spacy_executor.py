"""
spaCy 本地执行器 - 用于 NLP 任务
"""
from typing import Any
try:
    import spacy
    SPACY_AVAILABLE = True
except ImportError:
    SPACY_AVAILABLE = False

from .base_executor import BaseExecutor
from ..models.subtask import Subtask
from ..utils.logger import default_logger as logger


class SpacyExecutor(BaseExecutor):
    """基于 spaCy 的本地 NLP 执行器"""
    
    def __init__(self, model_name: str = "zh_core_web_sm"):
        """
        初始化 spaCy 执行器
        
        Args:
            model_name: spaCy 模型名称
                       中文: zh_core_web_sm, zh_core_web_md, zh_core_web_lg
                       英文: en_core_web_sm, en_core_web_md, en_core_web_lg
        """
        if not SPACY_AVAILABLE:
            raise ImportError(
                "spaCy 未安装。请运行: pip install spacy\n"
                f"然后下载模型: python -m spacy download {model_name}"
            )
        
        try:
            self.nlp = spacy.load(model_name)
            logger.info(f"spaCy 模型加载成功: {model_name}")
        except OSError:
            logger.error(f"spaCy 模型未找到: {model_name}")
            logger.info(f"请运行: python -m spacy download {model_name}")
            raise
    
    def execute(self, subtask: Subtask) -> Any:
        """执行 NLP 任务"""
        logger.info(f"spaCy 执行子任务: {subtask.name}")
        
        try:
            text = subtask.description
            doc = self.nlp(text)
            
            # 提取各种 NLP 信息
            result = {
                "status": "success",
                "subtask_name": subtask.name,
                "execution_mode": "local_spacy",
                "entities": [(ent.text, ent.label_) for ent in doc.ents],
                "tokens": [token.text for token in doc],
                "pos_tags": [(token.text, token.pos_) for token in doc],
                "sentences": [sent.text for sent in doc.sents],
            }
            
            # noun_chunks 仅在支持的语言中提取（如英文）
            try:
                result["noun_chunks"] = [chunk.text for chunk in doc.noun_chunks]
            except NotImplementedError:
                # 中文模型不支持 noun_chunks
                result["noun_chunks"] = []
                logger.debug("当前模型不支持 noun_chunks")
            
            subtask.result = result
            logger.info(
                f"spaCy 执行完成: 识别到 {len(doc.ents)} 个实体, "
                f"{len(list(doc.sents))} 个句子"
            )
            return result
            
        except Exception as e:
            error_msg = f"spaCy 执行失败: {str(e)}"
            logger.error(error_msg)
            subtask.error = error_msg
            return {"status": "error", "message": error_msg}