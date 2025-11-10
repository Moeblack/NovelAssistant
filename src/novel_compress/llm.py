import os
import time
import json
import logging
from typing import Dict, Any, Optional
from openai import OpenAI, APIError, RateLimitError, APITimeoutError
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

logger = logging.getLogger(__name__)

class LLMClient:
    def __init__(self):
        # 如果没有设置 API Key，OpenAI 客户端会抛出错误，这在初始化时是预期的
        self.client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL")
        )
        self.model = os.getenv("LLM_MODEL", "gpt-4-1106-preview")

    def generate_json(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        temperature: float = 0.1,
        max_retries: int = 3,
        initial_backoff: int = 2
    ) -> Dict[str, Any]:
        """调用 LLM 并强制返回 JSON 格式的数据。
        包含针对速率限制和超时的指数退避重试逻辑。
        """
        retries = 0
        while retries <= max_retries:
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=temperature,
                )
                
                content = response.choices[0].message.content
                if not content:
                    raise APIError("LLM 返回了空内容", request=response)

                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    logger.error(f"JSON 解析失败。原始内容: {content}")
                    # 如果是 JSON 格式错误，重试可能无法解决，除非是偶然的截断
                    # 这里我们选择抛出错误，或者可以尝试修复 JSON
                    raise APIError("LLM 返回了无效的 JSON", request=response)

            except (RateLimitError, APITimeoutError, APIError) as e:
                retries += 1
                if retries > max_retries:
                    logger.error(f"LLM 调用失败，已达到最大重试次数 ({max_retries}): {e}")
                    raise e
                
                sleep_time = initial_backoff * (2 ** (retries - 1))
                logger.warning(f"LLM 调用遇到错误: {e}. 将在 {sleep_time} 秒后重试 ({retries}/{max_retries})...")
                time.sleep(sleep_time)
            except Exception as e:
                # 对于未预料到的错误，不进行重试
                logger.error(f"LLM 调用遇到未预料的错误: {e}")
                raise e

# 全局单例实例
_llm_client: Optional[LLMClient] = None

def get_llm_client() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client