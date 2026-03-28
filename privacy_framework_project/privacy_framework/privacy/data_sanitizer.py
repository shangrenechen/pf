"""
数据脱敏模块
"""
import re
from typing import Dict, Any, List
from ..utils.logger import default_logger as logger


class DataSanitizer:
    def __init__(self):
        self.patterns = self._init_patterns()
    
    def _init_patterns(self) -> Dict[str, tuple]:
        return {
            "id_card": (r"\\b\\d{15}[\\dXx]\\b|\\b\\d{18}\\b", "[ID_CARD]"),
            "phone": (r"\\b1[3-9]\\d{9}\\b", "[PHONE]"),
            "email": (r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}", "[EMAIL]"),
            "bank_card": (r"\\b\\d{16,19}\\b", "[BANK_CARD]"),
        }
    
    def sanitize(self, text: str) -> Dict[str, Any]:
        sanitized_text = text
        replacements = []
        
        for name, (pattern, replacement) in self.patterns.items():
            matches = list(re.finditer(pattern, sanitized_text, re.IGNORECASE))
            if matches:
                for match in matches:
                    replacements.append({"type": name, "position": match.span()})
                sanitized_text = re.sub(pattern, replacement, sanitized_text, flags=re.IGNORECASE)
        
        result = {
            "original_text": text,
            "sanitized_text": sanitized_text,
            "replacements": replacements,
            "is_sanitized": len(replacements) > 0
        }
        
        if result["is_sanitized"]:
            logger.info(f"数据脱敏完成: 替换了 {len(replacements)} 处敏感信息")
        
        return result
