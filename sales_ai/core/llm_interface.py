"""
大模型API调用接口 - 支持多种大模型API
"""

import asyncio
import aiohttp
import json
import logging
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
import yaml
from dataclasses import dataclass
from enum import Enum


class ModelProvider(Enum):
    """模型提供商枚举"""
    OPENAI = "openai"
    CLAUDE = "claude"
    QWEN = "qwen"
    ERNIE = "ernie"
    ZHIPU = "zhipu"
    MOONSHOT = "moonshot"
    LOCAL = "local"


@dataclass
class LLMResponse:
    """大模型响应数据类"""
    content: str                    # 响应内容
    model: str                      # 使用的模型
    provider: ModelProvider         # 提供商
    usage: Dict[str, Any]          # 使用统计
    response_time: float           # 响应时间（秒）
    metadata: Dict[str, Any]       # 元数据
    success: bool = True           # 是否成功
    error_message: str = ""        # 错误信息


@dataclass
class LLMMessage:
    """大模型消息格式"""
    role: str       # 角色：system, user, assistant
    content: str    # 消息内容
    
    def to_dict(self) -> Dict[str, str]:
        return {"role": self.role, "content": self.content}


class BaseLLMProvider(ABC):
    """大模型提供商基类"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.api_key = config.get("api_key", "")
        self.base_url = config.get("base_url", "")
        self.model = config.get("model", "")
        self.temperature = config.get("temperature", 0.7)
        self.max_tokens = config.get("max_tokens", 1000)
        self.timeout = config.get("timeout", 30)
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
    
    @abstractmethod
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """聊天完成接口"""
        pass
    
    @abstractmethod
    def get_provider(self) -> ModelProvider:
        """获取提供商类型"""
        pass
    
    def validate_config(self) -> bool:
        """验证配置"""
        required_fields = ["api_key", "model"]
        for field in required_fields:
            if not self.config.get(field):
                self.logger.error(f"配置缺少必要字段: {field}")
                return False
        return True


class OpenAIProvider(BaseLLMProvider):
    """OpenAI API提供商"""
    
    def get_provider(self) -> ModelProvider:
        return ModelProvider.OPENAI
    
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """调用OpenAI API"""
        start_time = time.time()
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [msg.to_dict() for msg in messages],
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens)
        }
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                ) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        content = data["choices"][0]["message"]["content"]
                        usage = data.get("usage", {})
                        
                        return LLMResponse(
                            content=content,
                            model=self.model,
                            provider=self.get_provider(),
                            usage=usage,
                            response_time=response_time,
                            metadata={"response_data": data}
                        )
                    else:
                        error_text = await response.text()
                        return LLMResponse(
                            content="",
                            model=self.model,
                            provider=self.get_provider(),
                            usage={},
                            response_time=response_time,
                            metadata={},
                            success=False,
                            error_message=f"API error {response.status}: {error_text}"
                        )
        
        except Exception as e:
            response_time = time.time() - start_time
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=response_time,
                metadata={},
                success=False,
                error_message=f"Request failed: {str(e)}"
            )


class ClaudeProvider(BaseLLMProvider):
    """Claude API提供商"""
    
    def get_provider(self) -> ModelProvider:
        return ModelProvider.CLAUDE
    
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """调用Claude API"""
        start_time = time.time()
        
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
        
        # Claude API格式转换
        system_message = ""
        user_messages = []
        
        for msg in messages:
            if msg.role == "system":
                system_message = msg.content
            else:
                user_messages.append(msg.to_dict())
        
        payload = {
            "model": self.model,
            "messages": user_messages,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "temperature": kwargs.get("temperature", self.temperature)
        }
        
        if system_message:
            payload["system"] = system_message
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.post(
                    f"{self.base_url}/v1/messages",
                    headers=headers,
                    json=payload
                ) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        content = data["content"][0]["text"]
                        usage = data.get("usage", {})
                        
                        return LLMResponse(
                            content=content,
                            model=self.model,
                            provider=self.get_provider(),
                            usage=usage,
                            response_time=response_time,
                            metadata={"response_data": data}
                        )
                    else:
                        error_text = await response.text()
                        return LLMResponse(
                            content="",
                            model=self.model,
                            provider=self.get_provider(),
                            usage={},
                            response_time=response_time,
                            metadata={},
                            success=False,
                            error_message=f"API error {response.status}: {error_text}"
                        )
        
        except Exception as e:
            response_time = time.time() - start_time
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=response_time,
                metadata={},
                success=False,
                error_message=f"Request failed: {str(e)}"
            )


class QwenProvider(BaseLLMProvider):
    """通义千问API提供商"""
    
    def get_provider(self) -> ModelProvider:
        return ModelProvider.QWEN
    
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """调用通义千问API"""
        start_time = time.time()
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "input": {
                "messages": [msg.to_dict() for msg in messages]
            },
            "parameters": {
                "temperature": kwargs.get("temperature", self.temperature),
                "max_tokens": kwargs.get("max_tokens", self.max_tokens)
            }
        }
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                ) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        content = data["output"]["choices"][0]["message"]["content"]
                        usage = data.get("usage", {})
                        
                        return LLMResponse(
                            content=content,
                            model=self.model,
                            provider=self.get_provider(),
                            usage=usage,
                            response_time=response_time,
                            metadata={"response_data": data}
                        )
                    else:
                        error_text = await response.text()
                        return LLMResponse(
                            content="",
                            model=self.model,
                            provider=self.get_provider(),
                            usage={},
                            response_time=response_time,
                            metadata={},
                            success=False,
                            error_message=f"API error {response.status}: {error_text}"
                        )
        
        except Exception as e:
            response_time = time.time() - start_time
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=response_time,
                metadata={},
                success=False,
                error_message=f"Request failed: {str(e)}"
            )


class ErnieProvider(BaseLLMProvider):
    """文心一言API提供商"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.secret_key = config.get("secret_key", "")
        self.access_token = None
        self.token_expires_at = 0
    
    def get_provider(self) -> ModelProvider:
        return ModelProvider.ERNIE
    
    async def get_access_token(self) -> Optional[str]:
        """获取访问令牌"""
        if self.access_token and time.time() < self.token_expires_at:
            return self.access_token
        
        url = f"{self.base_url}/oauth/2.0/token"
        params = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.secret_key
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params) as response:
                    if response.status == 200:
                        data = await response.json()
                        self.access_token = data["access_token"]
                        self.token_expires_at = time.time() + data["expires_in"] - 300  # 提前5分钟过期
                        return self.access_token
                    else:
                        self.logger.error(f"获取access_token失败: {response.status}")
                        return None
        except Exception as e:
            self.logger.error(f"获取access_token异常: {e}")
            return None
    
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """调用文心一言API"""
        start_time = time.time()
        
        access_token = await self.get_access_token()
        if not access_token:
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=time.time() - start_time,
                metadata={},
                success=False,
                error_message="无法获取访问令牌"
            )
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "messages": [msg.to_dict() for msg in messages],
            "temperature": kwargs.get("temperature", self.temperature),
            "max_output_tokens": kwargs.get("max_tokens", self.max_tokens)
        }
        
        url = f"{self.base_url}/rpc/2.0/ai_custom/v1/wenxinworkshop/chat/{self.model}?access_token={access_token}"
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.post(url, headers=headers, json=payload) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        content = data.get("result", "")
                        usage = data.get("usage", {})
                        
                        return LLMResponse(
                            content=content,
                            model=self.model,
                            provider=self.get_provider(),
                            usage=usage,
                            response_time=response_time,
                            metadata={"response_data": data}
                        )
                    else:
                        error_text = await response.text()
                        return LLMResponse(
                            content="",
                            model=self.model,
                            provider=self.get_provider(),
                            usage={},
                            response_time=response_time,
                            metadata={},
                            success=False,
                            error_message=f"API error {response.status}: {error_text}"
                        )
        
        except Exception as e:
            response_time = time.time() - start_time
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=response_time,
                metadata={},
                success=False,
                error_message=f"Request failed: {str(e)}"
            )


class LocalProvider(BaseLLMProvider):
    """本地模型提供商（如Ollama）"""
    
    def get_provider(self) -> ModelProvider:
        return ModelProvider.LOCAL
    
    def validate_config(self) -> bool:
        """本地模型不需要API Key"""
        return bool(self.config.get("model"))
    
    async def chat_completion(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """调用本地模型API"""
        start_time = time.time()
        
        headers = {
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [msg.to_dict() for msg in messages],
            "temperature": kwargs.get("temperature", self.temperature),
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "stream": False
        }
        
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                ) as response:
                    response_time = time.time() - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        content = data["choices"][0]["message"]["content"]
                        usage = data.get("usage", {})
                        
                        return LLMResponse(
                            content=content,
                            model=self.model,
                            provider=self.get_provider(),
                            usage=usage,
                            response_time=response_time,
                            metadata={"response_data": data}
                        )
                    else:
                        error_text = await response.text()
                        return LLMResponse(
                            content="",
                            model=self.model,
                            provider=self.get_provider(),
                            usage={},
                            response_time=response_time,
                            metadata={},
                            success=False,
                            error_message=f"API error {response.status}: {error_text}"
                        )
        
        except Exception as e:
            response_time = time.time() - start_time
            return LLMResponse(
                content="",
                model=self.model,
                provider=self.get_provider(),
                usage={},
                response_time=response_time,
                metadata={},
                success=False,
                error_message=f"Request failed: {str(e)}"
            )


class LLMInterface:
    """大模型接口管理器"""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config = {}
        self.providers: Dict[str, BaseLLMProvider] = {}
        self.default_provider = None
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 提供商类映射
        self.provider_classes = {
            ModelProvider.OPENAI: OpenAIProvider,
            ModelProvider.CLAUDE: ClaudeProvider,
            ModelProvider.QWEN: QwenProvider,
            ModelProvider.ERNIE: ErnieProvider,
            ModelProvider.LOCAL: LocalProvider
        }
    
    async def initialize(self) -> bool:
        """初始化大模型接口"""
        try:
            # 加载配置
            if not await self.load_config():
                return False
            
            # 初始化提供商
            if not await self.initialize_providers():
                return False
            
            self.logger.info("大模型接口初始化完成")
            return True
            
        except Exception as e:
            self.logger.error(f"初始化大模型接口失败: {e}")
            return False
    
    async def load_config(self) -> bool:
        """加载配置文件"""
        try:
            if not self.config_path.exists():
                self.logger.error(f"配置文件不存在: {self.config_path}")
                return False
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f)
            
            self.logger.info("成功加载大模型配置")
            return True
            
        except Exception as e:
            self.logger.error(f"加载配置文件失败: {e}")
            return False
    
    async def initialize_providers(self) -> bool:
        """初始化所有可用的提供商"""
        default_model = self.config.get("default_model", "openai")
        providers_initialized = 0
        
        for provider_name, provider_config in self.config.items():
            if provider_name in ["default_model", "system_prompts"]:
                continue
            
            try:
                # 获取提供商枚举
                provider_enum = ModelProvider(provider_name)
                provider_class = self.provider_classes.get(provider_enum)
                
                if not provider_class:
                    self.logger.warning(f"不支持的提供商: {provider_name}")
                    continue
                
                # 创建提供商实例
                provider = provider_class(provider_config)
                
                # 验证配置
                if provider.validate_config():
                    self.providers[provider_name] = provider
                    providers_initialized += 1
                    
                    # 设置默认提供商
                    if provider_name == default_model:
                        self.default_provider = provider
                    
                    self.logger.info(f"初始化提供商: {provider_name}")
                else:
                    self.logger.warning(f"提供商配置无效: {provider_name}")
                    
            except ValueError:
                self.logger.warning(f"未知的提供商类型: {provider_name}")
            except Exception as e:
                self.logger.error(f"初始化提供商失败 {provider_name}: {e}")
        
        if providers_initialized == 0:
            self.logger.error("没有成功初始化任何提供商")
            return False
        
        # 如果没有设置默认提供商，使用第一个可用的
        if not self.default_provider and self.providers:
            self.default_provider = list(self.providers.values())[0]
            self.logger.info(f"使用默认提供商: {self.default_provider.get_provider().value}")
        
        self.logger.info(f"成功初始化 {providers_initialized} 个提供商")
        return True
    
    async def chat(self, messages: Union[List[LLMMessage], List[Dict[str, str]]], 
                   provider: Optional[str] = None, **kwargs) -> LLMResponse:
        """聊天接口"""
        # 选择提供商
        selected_provider = None
        if provider and provider in self.providers:
            selected_provider = self.providers[provider]
        else:
            selected_provider = self.default_provider
        
        if not selected_provider:
            return LLMResponse(
                content="",
                model="",
                provider=ModelProvider.OPENAI,
                usage={},
                response_time=0,
                metadata={},
                success=False,
                error_message="没有可用的提供商"
            )
        
        # 转换消息格式
        llm_messages = []
        for msg in messages:
            if isinstance(msg, dict):
                llm_messages.append(LLMMessage(role=msg["role"], content=msg["content"]))
            else:
                llm_messages.append(msg)
        
        # 调用提供商
        try:
            response = await selected_provider.chat_completion(llm_messages, **kwargs)
            
            if response.success:
                self.logger.debug(f"成功调用 {selected_provider.get_provider().value}: {response.response_time:.2f}s")
            else:
                self.logger.error(f"调用失败 {selected_provider.get_provider().value}: {response.error_message}")
            
            return response
            
        except Exception as e:
            self.logger.error(f"调用提供商异常: {e}")
            return LLMResponse(
                content="",
                model=selected_provider.model,
                provider=selected_provider.get_provider(),
                usage={},
                response_time=0,
                metadata={},
                success=False,
                error_message=f"调用异常: {str(e)}"
            )
    
    async def chat_with_retry(self, messages: Union[List[LLMMessage], List[Dict[str, str]]], 
                             max_retries: int = 3, **kwargs) -> LLMResponse:
        """带重试的聊天接口"""
        last_response = None
        
        for attempt in range(max_retries):
            response = await self.chat(messages, **kwargs)
            
            if response.success:
                return response
            
            last_response = response
            
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 指数退避
                self.logger.warning(f"调用失败，{wait_time}秒后重试 (尝试 {attempt + 1}/{max_retries})")
                await asyncio.sleep(wait_time)
        
        return last_response
    
    def get_system_prompt(self, prompt_type: str = "default") -> str:
        """获取系统提示词"""
        system_prompts = self.config.get("system_prompts", {})
        return system_prompts.get(prompt_type, "")
    
    def get_available_providers(self) -> List[str]:
        """获取可用的提供商列表"""
        return list(self.providers.keys())
    
    def get_provider_info(self, provider_name: str) -> Optional[Dict[str, Any]]:
        """获取提供商信息"""
        if provider_name not in self.providers:
            return None
        
        provider = self.providers[provider_name]
        return {
            "name": provider_name,
            "type": provider.get_provider().value,
            "model": provider.model,
            "base_url": provider.base_url,
            "temperature": provider.temperature,
            "max_tokens": provider.max_tokens,
            "timeout": provider.timeout
        }