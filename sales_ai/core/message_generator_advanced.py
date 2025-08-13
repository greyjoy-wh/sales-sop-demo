"""
增强版消息生成器 - 支持弱顺序跳转和智能响应
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from .message_generator import MessageGenerator, GenerationContext, MessageGenerationMode
from .sop_manager_advanced import AdvancedSOPManager
from .conversation_state import ConversationStateManager, MessageType
from .llm_interface import LLMInterface
from .intelligent_router import TaskGoalStatus


@dataclass
class AdvancedGenerationContext(GenerationContext):
    """增强版生成上下文"""
    skip_reason: Optional[str] = None        # 跳过原因
    jump_target: Optional[str] = None        # 跳转目标
    response_strategy: Dict[str, Any] = None # 响应策略
    
    def __post_init__(self):
        super().__post_init__()
        if self.response_strategy is None:
            self.response_strategy = {}


class AdvancedMessageGenerator(MessageGenerator):
    """增强版消息生成器"""
    
    def __init__(self, sop_manager: AdvancedSOPManager, llm_interface: LLMInterface,
                 conversation_manager: ConversationStateManager):
        super().__init__(sop_manager, llm_interface, conversation_manager)
        self.advanced_sop_manager = sop_manager  # 保存增强版管理器引用
        
        # 跳转话术模板
        self.jump_templates = {
            "skip_to_product": [
                "我了解您的需求，让我直接为您推荐最适合的产品。",
                "既然您是老客户，我们直接聊聊新产品的升级优势吧。",
                "感谢您的信任！让我为您介绍最新的产品方案。"
            ],
            "skip_to_price": [
                "我理解您关心价格，让我直接说明我们的优惠政策。",
                "价格确实重要，作为VIP客户您可以享受专属优惠。",
                "让我为您介绍一下我们的价格优势和优惠活动。"
            ],
            "skip_to_skin": [
                "我注意到您提到了皮肤问题，让我为您详细分析一下。",
                "针对您的皮肤状况，我有专业的建议给您。",
                "让我们先了解您的皮肤问题，这样推荐会更精准。"
            ],
            "task_completed": [
                "这个信息我已经了解了，让我们继续下一步。",
                "好的，基于您提供的信息，我们可以进入下个环节了。",
                "感谢您的信息，让我为您进行下一步服务。"
            ]
        }
    
    async def process_user_message(self, user_id: str, user_message: str) -> str:
        """处理用户消息并生成智能回复"""
        try:
            # 获取对话状态
            conversation = self.conversation_manager.get_or_create_conversation(user_id)
            
            # 记录用户消息
            conversation.add_message(MessageType.USER, user_message)
            
            # 更新路由器状态
            self.advanced_sop_manager.router.update_from_conversation(conversation)
            
            # 分析用户意图
            intent = self.advanced_sop_manager.router.analyze_message_intent(user_message)
            self.logger.debug(f"用户意图: {intent}")
            
            # 获取当前任务
            current_task = None
            if conversation.current_task:
                current_task = self.advanced_sop_manager.get_task_by_id(
                    conversation.current_task.task_id
                )
            else:
                # 开始第一个任务
                current_task = self.advanced_sop_manager.get_first_task()
                if current_task:
                    conversation.start_task(current_task.id, current_task.get_timeout_seconds())
            
            if not current_task:
                return "抱歉，系统出现问题，请稍后再试。"
            
            # 检查当前任务是否需要执行
            should_execute = self.advanced_sop_manager.should_execute_task(
                current_task.id, user_message
            )
            
            if not should_execute:
                # 任务已完成或应跳过，智能跳转到下一个合适的任务
                return await self._handle_task_skip(user_id, current_task.id, user_message)
            
            # 获取建议的下一步行动
            suggestion = self.advanced_sop_manager.suggest_next_action(
                current_task.id, user_message
            )
            
            # 构建增强版生成上下文
            context = AdvancedGenerationContext(
                user_id=user_id,
                current_task=current_task,
                current_subtask=current_task.subtasks[conversation.current_task.subtask_index] 
                    if conversation.current_task.subtask_index < len(current_task.subtasks) else current_task.subtasks[0],
                subtask_index=conversation.current_task.subtask_index,
                conversation_history=conversation.get_conversation_context(),
                user_profile=conversation.user_profile.__dict__,
                extracted_data=intent.get("info_extracted", {}),
                response_strategy=suggestion.get("strategy", {}),
                jump_target=suggestion.get("next_task")
            )
            
            # 生成智能回复
            response = await self._generate_intelligent_response(context)
            
            # 更新对话状态
            if intent.get("info_extracted"):
                conversation.update_task_progress(extracted_data=intent["info_extracted"])
            
            # 智能推进流程
            await self._advance_task_intelligent(conversation, current_task, user_message)
            
            # 记录AI回复
            conversation.add_message(MessageType.ASSISTANT, response)
            await self.conversation_manager.save_conversation(user_id)
            
            return response
            
        except Exception as e:
            self.logger.error(f"处理用户消息失败: {e}")
            return "抱歉，我暂时无法处理您的消息，请稍后再试。"
    
    async def _handle_task_skip(self, user_id: str, current_task_id: str, 
                               user_message: str) -> str:
        """处理任务跳过的情况"""
        conversation = self.conversation_manager.get_or_create_conversation(user_id)
        
        # 获取下一个智能任务
        next_task = self.advanced_sop_manager.get_next_task_intelligent(
            current_task_id, user_message, conversation
        )
        
        if not next_task:
            # 没有更多任务，进入结束流程
            conversation.complete_task()
            return "感谢您的耐心！所有必要信息已收集完成。如有任何问题，随时告诉我。"
        
        # 检查跳转类型
        skip_type = self._determine_skip_type(current_task_id, next_task.id, user_message)
        
        # 生成跳转过渡语
        transition_message = self._generate_transition_message(skip_type, next_task)
        
        # 切换到新任务
        conversation.start_task(next_task.id, next_task.get_timeout_seconds())
        
        # 生成新任务的消息
        context = AdvancedGenerationContext(
            user_id=user_id,
            current_task=next_task,
            current_subtask=next_task.subtasks[0] if next_task.subtasks else None,
            subtask_index=0,
            conversation_history=conversation.get_conversation_context(),
            user_profile=conversation.user_profile.__dict__,
            extracted_data={},
            skip_reason=skip_type
        )
        
        task_message = await self._generate_intelligent_response(context)
        
        # 组合过渡语和任务消息
        if transition_message:
            return f"{transition_message}\n\n{task_message}"
        return task_message
    
    def _determine_skip_type(self, from_task: str, to_task: str, user_message: str) -> str:
        """判断跳转类型"""
        message_lower = user_message.lower()
        
        if any(word in message_lower for word in ["价格", "多少钱", "优惠"]):
            return "skip_to_price"
        elif any(word in message_lower for word in ["皮肤", "暗沉", "毛孔", "皱纹"]):
            return "skip_to_skin"
        elif any(word in message_lower for word in ["产品", "胶原蛋白", "虾青素"]):
            return "skip_to_product"
        elif self.advanced_sop_manager.router.check_goal_completion(from_task) == TaskGoalStatus.COMPLETED:
            return "task_completed"
        
        return "intelligent_jump"
    
    def _generate_transition_message(self, skip_type: str, next_task: Any) -> str:
        """生成跳转过渡消息"""
        if skip_type in self.jump_templates:
            import random
            return random.choice(self.jump_templates[skip_type])
        
        # 默认过渡语
        return f"好的，让我们聊聊{next_task.subject.split('：')[0]}。"
    
    async def _generate_intelligent_response(self, context: AdvancedGenerationContext) -> str:
        """生成智能响应"""
        # 根据响应策略调整生成模式
        strategy = context.response_strategy
        
        if strategy.get("approach") == "fast_track":
            # 快速通道模式，跳过冗余内容
            context.generation_mode = MessageGenerationMode.TEMPLATE_ONLY
            message = await self._generate_fast_track_message(context)
        elif strategy.get("approach") == "problem_solving":
            # 问题解决模式，提供针对性方案
            context.generation_mode = MessageGenerationMode.AI_ENHANCED
            message = await self._generate_problem_solving_message(context)
        elif strategy.get("approach") == "value_emphasis":
            # 价值强调模式，突出性价比
            message = await self._generate_value_emphasis_message(context)
        else:
            # 标准模式
            message = await self.generate_message(context)
        
        # 个性化处理
        if strategy.get("personalization"):
            message = self._personalize_message(message, strategy["personalization"])
        
        return message
    
    async def _generate_fast_track_message(self, context: AdvancedGenerationContext) -> str:
        """生成快速通道消息（老客户）"""
        templates = [
            "作为老客户，您一定了解我们的品质。这次给您推荐升级版产品，效果更好。",
            "欢迎回来！这次有什么特别想改善的皮肤问题吗？我给您定制方案。",
            "老朋友，直接说吧，这次想解决什么问题？我给您最优方案。"
        ]
        
        if context.current_subtask and context.current_subtask.templates:
            # 使用配置的模板
            return context.current_subtask.templates[0]
        
        import random
        return random.choice(templates)
    
    async def _generate_problem_solving_message(self, context: AdvancedGenerationContext) -> str:
        """生成问题解决型消息"""
        problems = context.user_profile.get("skin_problems", [])
        if not problems:
            return await self.generate_message(context)
        
        # 构建针对性解决方案
        solution_parts = [f"针对您提到的{', '.join(problems)}问题：\n"]
        
        problem_solutions = {
            "暗沉": "✅ 胶原蛋白肽+虾青素组合，内调外养，提亮肤色",
            "毛孔": "✅ 升级版胶原蛋白肽，收缩毛孔，改善肤质",
            "皱纹": "✅ 高浓度胶原蛋白，填充细纹，恢复弹性",
            "干燥": "✅ 含透明质酸的升级肽，深层补水锁水",
            "痘痘": "✅ 益生菌调节+胶原修复，内外兼治"
        }
        
        for problem in problems:
            if problem in problem_solutions:
                solution_parts.append(problem_solutions[problem])
        
        solution_parts.append("\n建议您选择针对性的产品组合，效果更佳。")
        
        return "\n".join(solution_parts)
    
    async def _generate_value_emphasis_message(self, context: AdvancedGenerationContext) -> str:
        """生成价值强调型消息"""
        templates = [
            "我理解您关心性价比。我们的产品虽然不是最便宜的，但效果和品质绝对值得。而且作为VIP客户，您可以享受20-40%的优惠。",
            "价格确实是重要考虑。但请想想，投资在皮肤健康上，比后期做医美划算太多了。而且我们有专属优惠价。",
            "让我算笔账：日常护肤品一套下来也要几千，效果还不确定。我们的产品有临床数据支持，性价比其实更高。"
        ]
        
        import random
        base_message = random.choice(templates)
        
        # 添加具体优惠信息
        if context.user_profile.get("customer_type") == "returning":
            base_message += "\n\n作为老客户，您还能享受额外的复购优惠！"
        
        return base_message
    
    def _personalize_message(self, message: str, personalization: Dict[str, Any]) -> str:
        """个性化消息"""
        # 替换代谢周期
        if "metabolism_cycle" in personalization:
            cycle = personalization["metabolism_cycle"]
            message = message.replace("代谢周期", f"{cycle}天的代谢周期")
        
        # 添加针对性内容
        if "targeted_solutions" in personalization:
            problems = personalization["targeted_solutions"]
            if problems and "皮肤问题" in message:
                message = message.replace("皮肤问题", f"您的{', '.join(problems)}问题")
        
        return message
    
    async def _advance_task_intelligent(self, conversation: Any, current_task: Any, 
                                       user_message: str) -> None:
        """智能推进任务进度"""
        try:
            # 获取下一个任务
            next_task = self.advanced_sop_manager.get_next_task_intelligent(
                current_task.id, user_message, conversation
            )
            
            if next_task:
                # 检查是否跳过了任务
                if int(next_task.id) > int(current_task.id) + 1:
                    self.logger.info(f"智能跳转: 从任务{current_task.id}跳到任务{next_task.id}")
                
                # 开始新任务
                conversation.start_task(next_task.id, next_task.get_timeout_seconds())
            else:
                # 没有更多任务
                conversation.complete_task()
                self.logger.info("所有任务已完成")
            
        except Exception as e:
            self.logger.error(f"推进任务进度失败: {e}")
    
    def get_flow_status(self, user_id: str) -> Dict[str, Any]:
        """获取流程执行状态"""
        conversation = self.conversation_manager.get_or_create_conversation(user_id)
        
        # 获取执行摘要
        execution_summary = self.advanced_sop_manager.get_execution_summary()
        
        # 获取当前状态
        current_status = {
            "current_task": conversation.current_task.task_id if conversation.current_task else None,
            "completed_goals": execution_summary["completed_goals"],
            "skipped_tasks": execution_summary["skipped_tasks"],
            "efficiency_rate": execution_summary["efficiency"]["efficiency_rate"],
            "collected_info": execution_summary["collected_info"]
        }
        
        # 获取建议
        if conversation.current_task:
            suggestion = self.advanced_sop_manager.suggest_next_action(
                conversation.current_task.task_id, ""
            )
            current_status["next_suggestion"] = suggestion
        
        return current_status