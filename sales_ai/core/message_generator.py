"""
消息生成器 - 负责根据SOP和对话上下文生成合适的回复
"""

import asyncio
import logging
import random
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from dataclasses import dataclass

from .sop_manager import SOPManager, Task, SubTask
from .conversation_state import ConversationStateManager, ConversationState, MessageType
from .llm_interface import LLMInterface, LLMMessage, LLMResponse
from ..utils.helpers import (
    replace_template_variables, 
    process_newline_tags,
    select_random_template,
    clean_message_content,
    extract_age_from_text,
    extract_phone_from_text,
    extract_order_number_from_text,
    extract_skin_problems_from_text,
    calculate_skin_cycle,
    simulate_typing_delay
)


class MessageGenerationMode(Enum):
    """消息生成模式"""
    TEMPLATE_ONLY = "template_only"        # 仅使用模板
    AI_ENHANCED = "ai_enhanced"            # AI增强模板
    AI_GENERATED = "ai_generated"          # 完全AI生成
    HYBRID = "hybrid"                      # 混合模式


@dataclass
class GenerationContext:
    """消息生成上下文"""
    user_id: str
    current_task: Task
    current_subtask: SubTask
    subtask_index: int
    conversation_history: str
    user_profile: Dict[str, Any]
    extracted_data: Dict[str, Any]
    generation_mode: MessageGenerationMode = MessageGenerationMode.HYBRID
    custom_variables: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.custom_variables is None:
            self.custom_variables = {}


class MessageGenerator:
    """消息生成器"""
    
    def __init__(self, sop_manager: SOPManager, llm_interface: LLMInterface, 
                 conversation_manager: ConversationStateManager):
        self.sop_manager = sop_manager
        self.llm_interface = llm_interface
        self.conversation_manager = conversation_manager
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 产品匹配规则
        self.product_response_map = {
            "益生菌": [
                "哇~恭喜您抽中我们家益生菌，\n我们的复合益生菌固体饮料（活菌型）有膳食纤维，膳食纤维有助于维持正常的肠道功能~\n\n饮用方法：\n每天饭后半小时用40度以下100-150ml的温水冲服1-2袋即可\n注：腹泻患者不建议使用的;服用抗生素期间，需间隔2-3小时"
            ],
            "胶原蛋白": [
                "恭喜您抽中胶原蛋白肽！这是我们的明星产品~\n\n服用方法：\n每天1-2瓶，建议餐后30分钟饮用\n可以直接饮用或加入温水中搅拌均匀\n\n🌟坚持使用2-3个月您就能看到肌肤的明显改善哦"
            ],
            "虾青素": [
                "恭喜您抽中虾青素！这是天然的抗氧化之王~\n\n虾青素凝胶糖果：\n👉每天一粒\n【随餐，或餐后15分钟，温水吞服即可】\n\n🈲注意：孕期和哺乳期不建议服用哦"
            ]
        }
        
        # 皮肤问题解决方案
        self.skin_problem_solutions = {
            "暗沉": "【暗沉/肤色不均】的形成，是由于皮肤基底层的营养补充不足，导致肌底层细胞更新的新陈代谢速度减慢，黑色素生成速度增加。需要坚持补充胶原蛋白肽来改善肌底营养~",
            "色斑": "【色斑沉积】主要是由于黑色素代谢异常和自由基损伤造成的。虾青素可以清除自由基，配合胶原蛋白肽补充营养，双重作用帮助淡化色斑~",
            "毛孔粗大": "【毛孔粗大】主要是因为皮肤胶原蛋白和弹性纤维减少，皮肤弹性降低。坚持补充胶原蛋白肽可以改善皮肤弹性，收缩毛孔~",
            "皱纹": "【松弛/皱纹】的产生，是因为皮肤真皮层的胶原蛋白流失加剧。胶原蛋白肽可以直接补充流失的胶原蛋白，改善皮肤弹性和紧致度~",
            "干燥": "【干燥缺水】是因为表皮层屏障破损，水分容易散失。升级肽中的透明质酸成分可以强化锁水能力，改善肌肤干燥问题~",
            "痘痘": "【痘坑痘印】需要加快皮肤的代谢修复。胶原蛋白肽可以补充肌肤所缺水分，加快皮肤的代谢，对痘印修复很有帮助~"
        }
    
    async def generate_message(self, context: GenerationContext) -> str:
        """生成消息的主入口"""
        try:
            self.logger.debug(f"开始生成消息 - 用户: {context.user_id}, 任务: {context.current_task.id}")
            
            # 根据生成模式选择策略
            if context.generation_mode == MessageGenerationMode.TEMPLATE_ONLY:
                message = await self._generate_template_message(context)
            elif context.generation_mode == MessageGenerationMode.AI_GENERATED:
                message = await self._generate_ai_message(context)
            elif context.generation_mode == MessageGenerationMode.AI_ENHANCED:
                message = await self._generate_ai_enhanced_message(context)
            else:  # HYBRID
                message = await self._generate_hybrid_message(context)
            
            # 清理和后处理
            message = clean_message_content(message)
            
            self.logger.debug(f"消息生成完成 - 长度: {len(message)}")
            return message
            
        except Exception as e:
            self.logger.error(f"消息生成失败: {e}")
            # 返回备用消息
            return await self._generate_fallback_message(context)
    
    async def _generate_template_message(self, context: GenerationContext) -> str:
        """基于模板生成消息"""
        templates = context.current_subtask.templates
        if not templates:
            return "感谢您的回复，我会为您提供专业的护肤建议。"
        
        # 选择模板
        selected_template = select_random_template(templates)
        
        # 处理特殊情况：客户回复特定产品或问题
        if context.current_subtask.message_generator == "SA":
            processed_template = await self._process_smart_template(context, selected_template)
        else:
            processed_template = selected_template
        
        # 替换变量
        variables = self._build_template_variables(context)
        message = replace_template_variables(processed_template, variables)
        
        # 处理换行标签
        message = process_newline_tags(message)
        
        return message
    
    async def _generate_ai_message(self, context: GenerationContext) -> str:
        """完全由AI生成消息"""
        system_prompt = self.llm_interface.get_system_prompt("task_generation")
        
        prompt = self._build_ai_generation_prompt(context)
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=prompt)
        ]
        
        response = await self.llm_interface.chat_with_retry(messages, max_tokens=800)
        
        if response.success:
            return response.content
        else:
            self.logger.warning(f"AI生成失败，使用模板: {response.error_message}")
            return await self._generate_template_message(context)
    
    async def _generate_ai_enhanced_message(self, context: GenerationContext) -> str:
        """AI增强的模板消息"""
        # 先生成模板消息
        template_message = await self._generate_template_message(context)
        
        # 使用AI进行增强
        system_prompt = """你是一个专业的美肤顾问，请对以下话术进行优化，使其更加自然、亲切、专业。
要求：
1. 保持原有的核心信息不变
2. 语言更加自然流畅
3. 适当增加专业建议
4. 保持亲切的语气
5. 不要改变产品推荐的本意"""
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=f"请优化以下话术：\n{template_message}")
        ]
        
        response = await self.llm_interface.chat_with_retry(messages, max_tokens=600)
        
        if response.success:
            return response.content
        else:
            return template_message
    
    async def _generate_hybrid_message(self, context: GenerationContext) -> str:
        """混合模式生成消息"""
        # 检查是否有特殊情况需要AI处理
        if self._should_use_ai_generation(context):
            return await self._generate_ai_enhanced_message(context)
        else:
            return await self._generate_template_message(context)
    
    def _should_use_ai_generation(self, context: GenerationContext) -> bool:
        """判断是否应该使用AI生成"""
        # 如果客户提供了复杂信息或特殊问题，使用AI
        conversation = self.conversation_manager.get_or_create_conversation(context.user_id)
        recent_messages = conversation.get_recent_messages(3)
        
        for message in recent_messages:
            if message.type == MessageType.USER and len(message.content) > 50:
                return True
        
        # 如果有提取的用户数据，使用AI个性化处理
        if context.extracted_data:
            return True
        
        return False
    
    async def _process_smart_template(self, context: GenerationContext, template: str) -> str:
        """处理智能模板（SA类型）"""
        # 检查是否有特定的触发条件
        conversation = self.conversation_manager.get_or_create_conversation(context.user_id)
        recent_user_message = None
        
        for message in reversed(conversation.messages):
            if message.type == MessageType.USER:
                recent_user_message = message.content
                break
        
        if not recent_user_message:
            return template
        
        # 检查皮肤问题相关回复
        if "皮肤问题" in context.current_subtask.subject:
            skin_problems = extract_skin_problems_from_text(recent_user_message)
            if skin_problems:
                # 返回针对性的解决方案
                solutions = []
                for problem in skin_problems[:2]:  # 最多处理两个问题
                    if problem in self.skin_problem_solutions:
                        solutions.append(self.skin_problem_solutions[problem])
                
                if solutions:
                    return "\n\n".join(solutions)
        
        # 检查产品相关回复
        if "中奖商品" in context.current_subtask.subject:
            for product, responses in self.product_response_map.items():
                if product in recent_user_message:
                    return select_random_template(responses)
        
        return template
    
    def _build_template_variables(self, context: GenerationContext) -> Dict[str, Any]:
        """构建模板变量"""
        variables = {
            "用户名": context.user_profile.get("name", "亲爱的"),
            "年龄": context.user_profile.get("age", ""),
            "顾问名": "小美",  # 可以配置化
        }
        
        # 添加提取的数据
        variables.update(context.extracted_data)
        
        # 添加自定义变量
        variables.update(context.custom_variables)
        
        # 计算皮肤代谢周期
        if "年龄" in variables and variables["年龄"]:
            try:
                age = int(variables["年龄"])
                cycle_days = calculate_skin_cycle(age)
                variables["代谢周期"] = cycle_days
            except (ValueError, TypeError):
                pass
        
        return variables
    
    def _build_ai_generation_prompt(self, context: GenerationContext) -> str:
        """构建AI生成提示词"""
        prompt_parts = [
            f"当前任务：{context.current_task.subject}",
            f"子任务：{context.current_subtask.subject}",
            f"任务描述：{context.current_subtask.description}",
        ]
        
        if context.conversation_history:
            prompt_parts.append(f"对话历史：\n{context.conversation_history}")
        
        if context.user_profile:
            profile_info = []
            if context.user_profile.get("age"):
                profile_info.append(f"年龄：{context.user_profile['age']}岁")
            if context.user_profile.get("skin_problems"):
                profile_info.append(f"皮肤问题：{', '.join(context.user_profile['skin_problems'])}")
            if context.user_profile.get("product_preferences"):
                profile_info.append(f"产品偏好：{', '.join(context.user_profile['product_preferences'])}")
            
            if profile_info:
                prompt_parts.append(f"客户信息：{'; '.join(profile_info)}")
        
        prompt_parts.append("请生成一条合适的回复消息，要求专业、亲切、符合任务目标。")
        
        return "\n\n".join(prompt_parts)
    
    async def _generate_fallback_message(self, context: GenerationContext) -> str:
        """生成备用消息"""
        fallback_messages = [
            "感谢您的回复，我正在为您查找最适合的建议。",
            "好的，我了解了您的情况，让我为您提供专业的护肤建议。",
            "谢谢您提供的信息，我会根据您的需求给出专业建议。",
            "收到您的消息了，我会为您制定个性化的护肤方案。"
        ]
        
        return select_random_template(fallback_messages)
    
    async def generate_initial_message(self, user_id: str) -> str:
        """生成初始欢迎消息"""
        try:
            # 获取第一个任务
            first_task = self.sop_manager.get_first_task()
            if not first_task or not first_task.subtasks:
                return "欢迎来到五个女博士！我是您的专属美肤顾问，很高兴为您服务！"
            
            # 创建对话状态
            conversation = self.conversation_manager.get_or_create_conversation(user_id)
            conversation.start_task(first_task.id, first_task.get_timeout_seconds())
            
            # 构建生成上下文
            context = GenerationContext(
                user_id=user_id,
                current_task=first_task,
                current_subtask=first_task.subtasks[0],
                subtask_index=0,
                conversation_history="",
                user_profile={},
                extracted_data={},
                generation_mode=MessageGenerationMode.TEMPLATE_ONLY
            )
            
            # 生成初始消息
            message = await self.generate_message(context)
            
            # 记录消息
            conversation.add_message(MessageType.ASSISTANT, message)
            await self.conversation_manager.save_conversation(user_id)
            
            return message
            
        except Exception as e:
            self.logger.error(f"生成初始消息失败: {e}")
            return "欢迎来到五个女博士！我是您的专属美肤顾问，很高兴为您服务！"
    
    async def process_user_message(self, user_id: str, user_message: str) -> str:
        """处理用户消息并生成回复"""
        try:
            # 获取对话状态
            conversation = self.conversation_manager.get_or_create_conversation(user_id)
            
            # 记录用户消息
            conversation.add_message(MessageType.USER, user_message)
            
            # 获取当前任务
            if not conversation.current_task:
                # 如果没有当前任务，开始第一个任务
                first_task = self.sop_manager.get_first_task()
                if first_task:
                    conversation.start_task(first_task.id, first_task.get_timeout_seconds())
                else:
                    return "抱歉，系统出现问题，请稍后再试。"
            
            current_task = self.sop_manager.get_task_by_id(conversation.current_task.task_id)
            if not current_task:
                return "抱歉，系统出现问题，请稍后再试。"
            
            # 获取当前子任务
            subtask_index = conversation.current_task.subtask_index
            if subtask_index >= len(current_task.subtasks):
                # 任务完成，切换到下一个任务
                return await self._handle_task_completion(user_id, user_message)
            
            current_subtask = current_task.subtasks[subtask_index]
            
            # 分析用户回复
            analysis = self.sop_manager.analyze_customer_response(
                current_task.id, subtask_index, user_message
            )
            
            # 更新对话状态
            if analysis["extracted_info"]:
                conversation.update_task_progress(extracted_data=analysis["extracted_info"])
            
            # 构建生成上下文
            context = GenerationContext(
                user_id=user_id,
                current_task=current_task,
                current_subtask=current_subtask,
                subtask_index=subtask_index,
                conversation_history=conversation.get_conversation_context(),
                user_profile=conversation.user_profile.__dict__,
                extracted_data=analysis["extracted_info"]
            )
            
            # 生成回复
            response = await self.generate_message(context)
            
            # 处理任务进度
            if analysis["completed"] or not current_subtask.depends_on_reply:
                await self._advance_task_progress(conversation, current_task)
            
            # 记录AI回复
            conversation.add_message(MessageType.ASSISTANT, response)
            await self.conversation_manager.save_conversation(user_id)
            
            # 模拟打字延迟
            await simulate_typing_delay(response)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理用户消息失败: {e}")
            return "抱歉，我暂时无法处理您的消息，请稍后再试。"
    
    async def _advance_task_progress(self, conversation: ConversationState, current_task: Task) -> None:
        """推进任务进度"""
        try:
            current_subtask_index = conversation.current_task.subtask_index
            
            # 检查是否还有更多子任务
            if current_subtask_index + 1 < len(current_task.subtasks):
                # 进入下一个子任务
                conversation.update_task_progress(subtask_index=current_subtask_index + 1)
                self.logger.debug(f"进入下一个子任务: {current_subtask_index + 1}")
            else:
                # 当前任务完成，检查是否有下一个任务
                next_task = self.sop_manager.get_next_task(current_task.id)
                if next_task:
                    conversation.start_task(next_task.id, next_task.get_timeout_seconds())
                    self.logger.info(f"开始下一个任务: {next_task.id}")
                else:
                    conversation.complete_task()
                    self.logger.info("所有任务已完成")
        
        except Exception as e:
            self.logger.error(f"推进任务进度失败: {e}")
    
    async def _handle_task_completion(self, user_id: str, user_message: str) -> str:
        """处理任务完成情况"""
        conversation = self.conversation_manager.get_or_create_conversation(user_id)
        
        # 检查是否有下一个任务
        next_task = None
        if conversation.current_task:
            next_task = self.sop_manager.get_next_task(conversation.current_task.task_id)
        
        if next_task:
            # 开始下一个任务
            conversation.start_task(next_task.id, next_task.get_timeout_seconds())
            
            context = GenerationContext(
                user_id=user_id,
                current_task=next_task,
                current_subtask=next_task.subtasks[0],
                subtask_index=0,
                conversation_history=conversation.get_conversation_context(),
                user_profile=conversation.user_profile.__dict__,
                extracted_data={}
            )
            
            return await self.generate_message(context)
        else:
            # 所有任务完成
            conversation.complete_task()
            return "感谢您的耐心！如果您还有任何护肤方面的问题，随时可以咨询我。我会继续为您提供专业的建议和优质的服务！"
    
    async def handle_timeout(self, user_id: str) -> Optional[str]:
        """处理超时情况"""
        try:
            conversation = self.conversation_manager.get_or_create_conversation(user_id)
            
            if not conversation.current_task:
                return None
            
            current_task = self.sop_manager.get_task_by_id(conversation.current_task.task_id)
            if not current_task:
                return None
            
            # 设置超时状态
            conversation.set_timeout()
            
            # 查找超时处理的子任务
            timeout_subtasks = []
            for i, subtask in enumerate(current_task.subtasks):
                if "跟进" in subtask.subject or "超时" in subtask.subject:
                    timeout_subtasks.append((i, subtask))
            
            if timeout_subtasks:
                # 选择合适的超时子任务
                retry_count = conversation.current_task.retry_count
                subtask_index, timeout_subtask = timeout_subtasks[min(retry_count - 1, len(timeout_subtasks) - 1)]
                
                # 更新任务进度
                conversation.update_task_progress(subtask_index=subtask_index)
                
                # 生成超时消息
                context = GenerationContext(
                    user_id=user_id,
                    current_task=current_task,
                    current_subtask=timeout_subtask,
                    subtask_index=subtask_index,
                    conversation_history=conversation.get_conversation_context(),
                    user_profile=conversation.user_profile.__dict__,
                    extracted_data={}
                )
                
                message = await self.generate_message(context)
                
                # 记录消息
                conversation.add_message(MessageType.ASSISTANT, message, {"type": "timeout_follow_up"})
                await self.conversation_manager.save_conversation(user_id)
                
                return message
            
            return None
            
        except Exception as e:
            self.logger.error(f"处理超时失败: {e}")
            return None
    
    def get_generation_stats(self) -> Dict[str, Any]:
        """获取生成统计信息"""
        # 这里可以添加统计逻辑
        return {
            "total_generations": 0,
            "success_rate": 0.0,
            "average_response_time": 0.0,
            "mode_distribution": {}
        }