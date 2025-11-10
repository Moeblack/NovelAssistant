import re
from typing import List

# 简单的场景分隔符：通常是多个空行，或者特定的符号如 "***", "---"
SCENE_SEPARATOR_REGEX = re.compile(r"\n\s*(\*\*\*|---|___|\u2026\u2026)\s*\n|\n\s*\n\s*\n")

def chunk_by_scene(text: str, max_chars: int = 15000) -> List[str]:
    """将长文本分割成场景。
    
    首先尝试使用明确的场景分隔符进行分割。
    如果分割后的块仍然太大，则会进一步按段落分割并重新组合，尽量接近但不超过 max_chars。
    
    Args:
        text: 要分割的完整章节文本。
        max_chars: 目标最大字符数（近似对应于 token 限制，保守起见设为 15k，约 20k-30k tokens）。
        
    Returns:
        场景文本列表。
    """
    # 1. 尝试使用明确的分隔符分割
    # re.split 如果使用了捕获组会保留分隔符，这里我们不需要保留
    raw_chunks = re.split(SCENE_SEPARATOR_REGEX, text)
    # 过滤掉 None (由捕获组产生) 和空字符串/纯空白字符串
    chunks = [c.strip() for c in raw_chunks if c and c.strip()]
    
    if not chunks:
        return [text]

    final_chunks = []
    for chunk in chunks:
        if len(chunk) <= max_chars:
            final_chunks.append(chunk)
        else:
            # 如果某个场景仍然太大，按段落强制分割
            final_chunks.extend(_split_by_paragraph(chunk, max_chars))
            
    return final_chunks

def _split_by_paragraph(text: str, max_chars: int) -> List[str]:
    """将大块文本按段落分割，并重新组合成不超过 max_chars 的小块。"""
    paragraphs = text.split('\n')
    chunks = []
    current_chunk = []
    current_len = 0
    
    for p in paragraphs:
        p_len = len(p) + 1 # +1 for newline
        if current_len + p_len > max_chars:
            # 当前块已满，保存并开始新块
            if current_chunk:
                chunks.append("\n".join(current_chunk))
            current_chunk = [p]
            current_len = p_len
        else:
            current_chunk.append(p)
            current_len += p_len
            
    if current_chunk:
        chunks.append("\n".join(current_chunk))
        
    return chunks