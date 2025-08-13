"""
简化的LLM接口 - 支持多种大语言模型API
不依赖复杂的第三方库，使用基础的HTTP请求
"""

import json
import logging
import asyncio
from typing import Dict, Any, Optional, List
from pathlib import Path
from dataclasses import dataclass
from enum import Enum

# 使用内置的urllib.request替代aiohttp
import urllib.request
import urllib.parse
import urllib.error
import ssl


class ModelProvider(Enum):
    """模型提供商"""
    OPENAI = "openai"
    CLAUDE = "claude"
    QWEN = "qwen"
    ERNIE = "ernie"
    ZHIPU = "zhipu"
    MOONSHOT = "moonshot"
    LOCAL = "local"


@dataclass
class LLMMessage:
    """LLM消息格式"""
    role: str
    content: str
    name: Optional[str] = None


@dataclass
class LLMResponse:
    """LLM响应格式"""
    content: str
    model: str
    provider: ModelProvider
    usage: Dict[str, Any]
    response_time: float
    metadata: Dict[str, Any]
    success: bool = True
    error: Optional[str] = None


class SimpleLLMInterface:
    """简化的LLM接口"""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config = {}
        self.current_provider = None
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 系统提示词
        self.system_prompts = {
            "default": """你是五个女博士护肤品公司的专业美肤顾问，负责为客户提供专业的护肤建议和产品推荐。
你需要：
1. 严格按照SOP流程进行对话
2. 保持专业、亲切、耐心的态度
3. 根据客户的具体情况提供个性化建议
4. 适当使用表情符号增加亲和力
5. 在合适的时机推荐相关产品""",
            
            "task_generation": """请根据当前SOP任务要求和客户的对话上下文，生成一条合适的回复消息。
要求：
1. 符合当前任务的目标和话术风格
2. 考虑客户的回复内容，进行个性化调整
3. 保持自然的对话流程
4. 适当加入专业知识和建议""",
            
            "smart_analysis": """请分析客户的回复内容，判断：
1. 客户是否回答了当前任务的关键问题
2. 客户对产品的兴趣程度
3. 是否需要切换到特定的子任务或话术
4. 推荐下一步应该采取的行动"""
        }
    
    async def initialize(self) -> bool:
        """初始化LLM接口"""
        try:
            # 加载配置
            if not self._load_config():
                # 如果加载失败，使用模拟模式
                self.logger.warning("LLM配置加载失败，使用模拟模式")
                self.current_provider = ModelProvider.LOCAL
                return True
            
            # 选择默认模型
            default_model = self.config.get("default_model", "qwen")
            if default_model in self.config:
                self.current_provider = ModelProvider(default_model)
                self.logger.info(f"使用模型: {default_model}")
            else:
                # 使用第一个可用的模型
                available_models = [k for k in self.config.keys() 
                                  if k not in ["default_model", "system_prompts"]]
                if available_models:
                    self.current_provider = ModelProvider(available_models[0])
                    self.logger.info(f"使用模型: {available_models[0]}")
                else:
                    self.current_provider = ModelProvider.LOCAL
                    self.logger.warning("没有可用的模型配置，使用本地模拟模式")
            
            return True
            
        except Exception as e:
            self.logger.error(f"LLM接口初始化失败: {e}")
            self.current_provider = ModelProvider.LOCAL
            return True  # 仍然返回True，使用模拟模式
    
    def _load_config(self) -> bool:
        """加载配置文件"""
        try:
            if not self.config_path.exists():
                return False
            
            # 简单解析YAML配置
            with open(self.config_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 简单的YAML解析（只处理基本格式）
            self.config = self._parse_simple_yaml(content)
            
            # 加载系统提示词
            if "system_prompts" in self.config:
                self.system_prompts.update(self.config["system_prompts"])
            
            return True
            
        except Exception as e:
            self.logger.error(f"配置文件加载失败: {e}")
            return False
    
    def _parse_simple_yaml(self, content: str) -> Dict[str, Any]:
        """简单的YAML解析器"""
        config = {}
        current_section = None
        current_key = None
        
        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # 处理多行字符串结束
            if current_key and (line.startswith('-') or ':' in line):
                current_key = None
            
            # 处理多行字符串内容
            if current_key:
                if current_key not in config[current_section]:
                    config[current_section][current_key] = line
                else:
                    config[current_section][current_key] += '\n' + line
                continue
            
            # 处理键值对
            if ':' in line:
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()
                
                # 去除引号
                if value.startswith('"') and value.endswith('"'):
                    value = value[1:-1]
                elif value.startswith("'") and value.endswith("'"):
                    value = value[1:-1]
                elif value == 'true':
                    value = True
                elif value == 'false':
                    value = False
                elif value.isdigit():
                    value = int(value)
                elif value.replace('.', '').isdigit():
                    value = float(value)
                elif value == '|':
                    # 多行字符串开始
                    current_key = key
                    continue
                
                # 判断是否为新的section
                if not value and not line.startswith(' '):
                    current_section = key
                    config[current_section] = {}
                else:
                    if current_section:
                        config[current_section][key] = value
                    else:
                        config[key] = value
        
        return config
    
    async def chat(self, messages: List[LLMMessage], **kwargs) -> LLMResponse:
        """发送聊天请求"""
        try:
            if self.current_provider == ModelProvider.LOCAL:
                return self._mock_response(messages)
            
            provider_config = self.config.get(self.current_provider.value, {})
            if not provider_config or not provider_config.get("api_key"):
                self.logger.warning(f"模型 {self.current_provider.value} 配置不完整，使用模拟响应")
                return self._mock_response(messages)
            
            # 构建请求
            if self.current_provider == ModelProvider.QWEN:
                return await self._call_qwen_api(messages, provider_config, **kwargs)
            else:
                self.logger.warning(f"模型 {self.current_provider.value} 暂不支持，使用模拟响应")
                return self._mock_response(messages)
                
        except Exception as e:
            self.logger.error(f"LLM调用失败: {e}")
            return LLMResponse(
                content="抱歉，系统暂时无法处理您的请求，请稍后再试。",
                model="error",
                provider=self.current_provider,
                usage={},
                response_time=0.1,
                metadata={},
                success=False,
                error=str(e)
            )
    
    async def _call_qwen_api(self, messages: List[LLMMessage], config: Dict[str, Any], **kwargs) -> LLMResponse:
        """调用通义千问API"""
        import time
        start_time = time.time()
        
        try:
            # 构建请求数据
            request_data = {
                "model": config.get("model", "qwen-turbo"),
                "messages": [{"role": msg.role, "content": msg.content} for msg in messages],
                "temperature": config.get("temperature", 0.7),
                "max_tokens": config.get("max_tokens", 1000),
            }
            
            # 准备HTTP请求
            url = config.get("base_url", "https://dashscope.aliyuncs.com/compatible-mode/v1") + "/chat/completions"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {config['api_key']}"
            }
            
            # 发送请求 (同步方式，简化处理)
            data = json.dumps(request_data).encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=headers, method='POST')
            
            # 创建SSL上下文
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            
            with urllib.request.urlopen(req, context=ssl_context, timeout=30) as response:
                response_data = json.loads(response.read().decode('utf-8'))
            
            # 解析响应
            if "choices" in response_data and response_data["choices"]:
                content = response_data["choices"][0]["message"]["content"]
                usage = response_data.get("usage", {})
            else:
                raise Exception(f"API响应格式错误: {response_data}")
            
            response_time = time.time() - start_time
            
            return LLMResponse(
                content=content,
                model=config.get("model", "qwen-turbo"),
                provider=ModelProvider.QWEN,
                usage=usage,
                response_time=response_time,
                metadata={"raw_response": response_data},
                success=True
            )
            
        except Exception as e:
            self.logger.error(f"通义千问API调用失败: {e}")
            return self._mock_response(messages, error=str(e))
    
    def _mock_response(self, messages: List[LLMMessage], error: Optional[str] = None) -> LLMResponse:
        """生成模拟响应"""
        # 获取最后一条用户消息
        user_message = ""
        for msg in reversed(messages):
            if msg.role == "user":
                user_message = msg.content
                break
        
        # 生成智能的模拟响应
        mock_responses = self._generate_mock_response(user_message)
        
        import random
        import time
        
        content = random.choice(mock_responses)
        
        return LLMResponse(
            content=content,
            model="mock-model",
            provider=ModelProvider.LOCAL,
            usage={"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            response_time=0.5 + random.random() * 0.5,
            metadata={"mock": True, "user_message": user_message},
            success=not error,
            error=error
        )
    
    def _generate_mock_response(self, user_message: str) -> List[str]:
        """根据用户消息生成智能的模拟响应"""
        message_lower = user_message.lower()
        
        # 根据关键词匹配生成不同的响应
        if any(word in message_lower for word in ["你好", "hi", "hello", "第一次"]):
            return [
                "您好！欢迎来到五个女博士！我是您的专属美肤顾问小美🎈 很高兴为您服务！请问您是第几次购买我们家产品呢？",
                "欢迎加入五个女博士！我是专业美肤顾问小美✨ 请问您想了解护肤方案还是有特定的皮肤问题需要解决呢？",
                "您好呀！我是五个女博士的美肤顾问🌸 很开心能为您提供专业的护肤建议，请问您今天想咨询什么问题？"
            ]
        
        elif any(word in message_lower for word in ["价格", "多少钱", "贵", "便宜", "优惠"]):
            return [
                "我理解您关心价格问题😊 作为VIP客户，您可以享受专属优惠，比平台便宜20-40%！而且我们的产品性价比很高，投资皮肤健康比后期医美划算很多呢~",
                "价格确实重要！让我为您介绍一下我们的优惠政策：首次购买有新客户专享价，老客户还有复购折扣。最重要的是效果好，很多客户用了都说值得💕",
                "关于价格，我们有多种套餐可选。相比日常护肤品，我们的胶原蛋白肽是从内调理，效果更持久。而且现在有活动价格，我详细给您介绍下~"
            ]
        
        elif any(word in message_lower for word in ["皮肤", "暗沉", "毛孔", "皱纹", "干燥", "色斑"]):
            return [
                "我了解您的皮肤困扰💙 您提到的问题其实很常见，主要原因是25岁后胶原蛋白流失加速。我们的升级版胶原蛋白肽正好针对这些问题，内调外养效果特别好~",
                "针对您的皮肤问题，我有专业的建议给您🌟 这些问题大多源于胶原蛋白不足，我们的产品含有高活性胶原肽，能从根本上改善肌肤状态。",
                "您的皮肤问题我很理解，很多同龄客户都有类似困扰。好消息是，通过科学的胶原蛋白补充是可以改善的。我给您分析一下具体的解决方案~"
            ]
        
        elif any(word in message_lower for word in ["老客户", "买过", "复购", "第二次"]):
            return [
                "欢迎老朋友回来！😊 感谢您对我们的信任和支持！这次有什么新的需求吗？我们有升级版产品可以推荐给您~",
                "哎呀老客户！太好了💕 您之前用的怎么样？这次想继续巩固效果，还是想试试我们的新品升级版？",
                "老客户您好！真的太感谢您的支持了🙏 这次我给您推荐最新的升级产品，效果比之前的更好，而且有老客户专属优惠呢~"
            ]
        
        elif any(word in message_lower for word in ["年龄", "岁", "多大"]):
            return [
                "好的，了解您的年龄有助于我为您制定更精准的护肤方案📊 不同年龄段的皮肤代谢周期不同，我来帮您计算一下最佳的护理方案~",
                "谢谢您告诉我年龄信息🌸 这样我可以根据您的年龄段推荐最适合的产品。您这个年龄正好是皮肤护理的关键期呢~",
                "明白了！您这个年龄段的代谢周期我来帮您算一下，这样能更科学地安排护肤方案💫"
            ]
        
        elif any(word in message_lower for word in ["产品", "胶原蛋白", "虾青素"]):
            return [
                "我来为您详细介绍我们的明星产品🌟 我们有经典版胶原蛋白肽和升级版，还有胶原蛋白+虾青素组合。根据您的情况，我建议您选择...",
                "好的！我们的胶原蛋白肽是纯天然提取，分子小易吸收💎 有多种规格可选，我根据您的需求来推荐最适合的~",
                "关于产品，我特别推荐我们的升级版胶原蛋白肽✨ 它比普通版吸收率提高30%，效果更明显。要不我详细给您介绍一下？"
            ]
        
        else:
            return [
                "我明白您的意思😊 让我为您详细解答一下。根据您的情况，我有一些专业的建议分享给您~",
                "好的，我了解了您的想法💫 作为专业美肤顾问，我建议您这样处理会更好一些...",
                "谢谢您的分享！基于您的情况，我有几个专业建议希望对您有帮助🌸"
            ]
    
    async def chat_with_retry(self, messages: List[LLMMessage], max_retries: int = 3, **kwargs) -> LLMResponse:
        """带重试的聊天请求"""
        for attempt in range(max_retries):
            response = await self.chat(messages, **kwargs)
            if response.success:
                return response
            
            if attempt < max_retries - 1:
                self.logger.warning(f"请求失败，{2**attempt}秒后重试 (第{attempt+1}次)")
                await asyncio.sleep(2**attempt)
        
        return response
    
    def get_system_prompt(self, prompt_type: str = "default") -> str:
        """获取系统提示词"""
        return self.system_prompts.get(prompt_type, self.system_prompts["default"])