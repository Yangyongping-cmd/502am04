import logging
import os
import json
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

import openai
from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """LLM 响应数据结构"""
    content: str
    raw_response: Dict[str, Any]
    model_used: str
    usage: Optional[Dict[str, int]] = None
    finish_reason: Optional[str] = None


class LLMClient:
    """
    大语言模型客户端
    
    负责与 LLM API 进行交互，支持多种模型提供商
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None
    ):
        """
        初始化 LLM 客户端
        
        Args:
            api_key: API 密钥，如果不提供则从环境变量读取
            model_name: 模型名称
            base_url: API 基础 URL（用于自定义端点）
        """
        # 优先使用传入的参数，然后是 settings，最后是环境变量
        self.api_key = api_key or settings.get_openai_api_key() or os.getenv("OPENAI_API_KEY")
        self.model_name = model_name or settings.MODEL_NAME or os.getenv("MODEL_NAME", "gpt-4")
        self.base_url = base_url or settings.OPENAI_BASE_URL or os.getenv("OPENAI_BASE_URL")
        
        # 初始化 OpenAI 客户端
        client_kwargs = {}
        if self.api_key:
            client_kwargs["api_key"] = self.api_key
        if self.base_url:
            client_kwargs["base_url"] = self.base_url
            
        self.client = AsyncOpenAI(**client_kwargs)
        
        # 默认系统提示词
        self.default_system_prompt = """你是一位资深的 Python 全栈架构师，专注于创建高质量、可维护的项目代码。

你的核心能力：
1. 理解自然语言需求，转化为技术实现方案
2. 生成模块化、结构清晰的代码
3. 遵循最佳实践和设计模式
4. 考虑安全性、性能和可扩展性
5. 提供完整的依赖配置和环境说明

输出要求：
- 使用清晰的 Markdown 格式
- 代码块要标明语言类型
- 每个文件都要有明确的用途说明
- 依赖列表要完整
- 包含必要的环境变量配置"""

        logger.info(f"LLM 客户端初始化完成，模型: {self.model_name}")
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[Dict[str, str]] = None,
        **kwargs
    ) -> LLMResponse:
        """
        执行聊天补全请求
        
        Args:
            messages: 对话消息列表
            system_prompt: 系统提示词（会添加到消息开头）
            temperature: 温度参数（0-2），越低越确定
            max_tokens: 最大生成 token 数
            response_format: 响应格式（如 {"type": "json_object"}）
            **kwargs: 其他参数传递给 API
        
        Returns:
            LLMResponse 对象
        """
        try:
            # 构建完整的消息列表
            full_messages = []
            
            # 添加系统提示词
            if system_prompt:
                full_messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            else:
                full_messages.append({
                    "role": "system",
                    "content": self.default_system_prompt
                })
            
            # 添加用户消息
            full_messages.extend(messages)
            
            logger.info(f"发送 LLM 请求，模型: {self.model_name}, 消息数: {len(full_messages)}")
            
            # 构建 API 参数
            api_params = {
                "model": self.model_name,
                "messages": full_messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                **kwargs
            }
            
            if response_format:
                api_params["response_format"] = response_format
            
            # 调用 API
            response = await self.client.chat.completions.create(**api_params)
            
            # 解析响应
            choice = response.choices[0]
            content = choice.message.content
            
            logger.info(f"LLM 响应完成，finish_reason: {choice.finish_reason}")
            
            return LLMResponse(
                content=content,
                raw_response=response.model_dump(),
                model_used=response.model,
                usage=response.usage.model_dump() if response.usage else None,
                finish_reason=choice.finish_reason
            )
            
        except openai.APIError as e:
            logger.error(f"OpenAI API 错误: {str(e)}")
            raise LLMServiceError(f"API 服务错误: {str(e)}")
        except openai.APIConnectionError as e:
            logger.error(f"API 连接错误: {str(e)}")
            raise LLMServiceError(f"无法连接到 API 服务: {str(e)}")
        except openai.RateLimitError as e:
            logger.error(f"API 速率限制: {str(e)}")
            raise LLMServiceError(f"API 请求频率超限，请稍后重试: {str(e)}")
        except Exception as e:
            logger.error(f"LLM 请求未知错误: {str(e)}", exc_info=True)
            raise LLMServiceError(f"LLM 服务错误: {str(e)}")
    
    async def generate(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> LLMResponse:
        """
        单次生成请求（简化版）
        
        Args:
            user_prompt: 用户提示词
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大 token 数
        
        Returns:
            LLMResponse 对象
        """
        messages = [
            {
                "role": "user",
                "content": user_prompt
            }
        ]
        
        return await self.chat_completion(
            messages=messages,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )
    
    async def generate_json(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        **kwargs
    ) -> Dict[str, Any]:
        """
        生成 JSON 格式的响应
        
        Args:
            user_prompt: 用户提示词
            system_prompt: 系统提示词
            temperature: 温度参数（JSON 生成建议使用较低值）
            max_tokens: 最大 token 数
        
        Returns:
            解析后的 JSON 字典
        """
        json_system_prompt = system_prompt or self.default_system_prompt
        json_system_prompt += """

重要要求：
- 你必须以 JSON 格式响应
- 确保 JSON 语法完全正确
- 不要在 JSON 外添加任何其他文本
- 字符串中的特殊字符要正确转义"""
        
        response = await self.chat_completion(
            messages=[{"role": "user", "content": user_prompt}],
            system_prompt=json_system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            **kwargs
        )
        
        try:
            # 尝试解析 JSON
            result = json.loads(response.content)
            logger.info("JSON 响应解析成功")
            return result
        except json.JSONDecodeError as e:
            logger.error(f"JSON 解析失败: {str(e)}")
            logger.error(f"原始内容: {response.content[:500]}")
            raise LLMResponseParseError(f"无法解析 JSON 响应: {str(e)}")


class LLMServiceError(Exception):
    """LLM 服务错误"""
    pass


class LLMResponseParseError(LLMServiceError):
    """LLM 响应解析错误"""
    pass


# 创建全局实例
_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取全局 LLM 客户端实例"""
    global _llm_client
    
    if _llm_client is None:
        _llm_client = LLMClient()
    
    return _llm_client


def set_llm_client(client: LLMClient):
    """设置全局 LLM 客户端（用于测试）"""
    global _llm_client
    _llm_client = client
