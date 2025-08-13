#!/usr/bin/env python3
"""
销售数字人系统测试演示
不需要真实API密钥，使用模拟回复进行测试
"""

import asyncio
import sys
import json
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from core.sop_manager import SOPManager
from core.conversation_state import ConversationStateManager, MessageType
from config.settings import CONVERSATION_DATA_DIR
from pathlib import Path

SOP_CONFIG_PATH = Path(__file__).parent / "config" / "sop_simple.json"


class MockLLMInterface:
    """模拟大模型接口"""
    
    def __init__(self):
        self.call_count = 0
        
        # 预设的模拟回复
        self.mock_responses = [
            "感谢您的回复！根据您提供的信息，我为您推荐最适合的产品方案。",
            "很好！让我为您详细介绍一下这款产品的使用方法和注意事项。",
            "根据您的年龄和皮肤状况，我来为您计算最适合的护理周期。",
            "我了解了您的皮肤问题，这确实是很多客户关心的重点。让我为您解释一下形成原因和解决方案。",
            "非常好的选择！让我为您分享一些真实客户的使用案例和效果反馈。"
        ]
    
    async def initialize(self):
        return True
    
    async def chat(self, messages, **kwargs):
        """模拟聊天回复"""
        self.call_count += 1
        
        # 模拟API调用延迟
        await asyncio.sleep(0.5)
        
        # 返回模拟响应
        from core.llm_interface import LLMResponse, ModelProvider
        
        response_text = self.mock_responses[self.call_count % len(self.mock_responses)]
        
        return LLMResponse(
            content=response_text,
            model="mock-model",
            provider=ModelProvider.LOCAL,
            usage={"prompt_tokens": 100, "completion_tokens": 50},
            response_time=0.5,
            metadata={},
            success=True
        )
    
    def get_system_prompt(self, prompt_type="default"):
        return "你是一个专业的美肤顾问，请提供专业建议。"
    
    def get_available_providers(self):
        return ["mock"]


class MockMessageGenerator:
    """模拟消息生成器"""
    
    def __init__(self, sop_manager, conversation_manager):
        self.sop_manager = sop_manager
        self.conversation_manager = conversation_manager
        self.llm_interface = MockLLMInterface()
        
        # 预设的欢迎消息
        self.welcome_message = """欢迎加入五个女博士，开启更科学、更高端的专利级口服抗衰护肤之旅~
我是您的1对1专属美肤顾问--小美🎈伴您开始美丽修行👻～遇见更美的自己

辛苦您发下订单号核验后给您兑现新用户福利，请问您是第几次购买我们家产品？"""
    
    async def generate_initial_message(self, user_id):
        """生成初始欢迎消息"""
        # 获取第一个任务
        first_task = self.sop_manager.get_first_task()
        if first_task and first_task.subtasks:
            # 使用第一个子任务的模板
            templates = first_task.subtasks[0].templates
            if templates:
                return templates[0].replace('<newline>', '\n')
        
        return self.welcome_message
    
    async def process_user_message(self, user_id, user_message):
        """处理用户消息并生成回复"""
        # 获取对话状态
        conversation = self.conversation_manager.get_or_create_conversation(user_id)
        
        # 记录用户消息
        conversation.add_message(MessageType.USER, user_message)
        
        # 分析用户回复并提取信息
        extracted_info = self._extract_user_info(user_message)
        if extracted_info:
            conversation.update_task_progress(extracted_data=extracted_info)
        
        # 获取当前任务
        if not conversation.current_task:
            # 开始第一个任务
            first_task = self.sop_manager.get_first_task()
            if first_task:
                conversation.start_task(first_task.id, first_task.get_timeout_seconds())
        
        # 生成回复
        response = await self._generate_contextual_response(conversation, user_message)
        
        # 推进任务进度
        await self._advance_task_progress(conversation)
        
        # 记录AI回复
        conversation.add_message(MessageType.ASSISTANT, response)
        
        return response
    
    def _extract_user_info(self, message):
        """从用户消息中提取信息"""
        extracted = {}
        message_lower = message.lower()
        
        # 提取年龄
        import re
        age_patterns = [r'(\d{1,2})岁', r'(\d{1,2})周岁', r'今年(\d{1,2})', r'芳龄(\d{1,2})']
        for pattern in age_patterns:
            match = re.search(pattern, message)
            if match:
                age = int(match.group(1))
                if 10 <= age <= 100:
                    extracted['age'] = age
                    break
        
        # 提取皮肤问题
        skin_problems = ['暗沉', '色斑', '毛孔', '皱纹', '干燥', '痘痘']
        found_problems = [p for p in skin_problems if p in message]
        if found_problems:
            extracted['skin_problems'] = found_problems
        
        # 提取订单信息
        if any(word in message_lower for word in ['订单', '单号', '编号']):
            extracted['order_info'] = message
        
        return extracted
    
    async def _generate_contextual_response(self, conversation, user_message):
        """根据上下文生成回复"""
        current_task = None
        if conversation.current_task:
            current_task = self.sop_manager.get_task_by_id(conversation.current_task.task_id)
        
        if not current_task:
            return "感谢您的回复，让我为您提供专业的护肤建议。"
        
        # 获取当前子任务
        subtask_index = conversation.current_task.subtask_index
        if subtask_index < len(current_task.subtasks):
            subtask = current_task.subtasks[subtask_index]
            
            # 检查是否有合适的模板
            if subtask.templates:
                template = subtask.templates[0]
                
                # 替换变量
                response = template.replace('<newline>', '\n')
                
                # 基于用户信息个性化
                if conversation.user_profile.age:
                    cycle_days = conversation.user_profile.age + 10
                    response = response.replace('{{年龄}}', str(conversation.user_profile.age))
                    response = response.replace('{{代谢周期}}', str(cycle_days))
                
                return response
        
        # 根据任务阶段返回不同回复
        task_id = current_task.id
        if task_id == "1":
            return "好的，我已经记录了您的信息。接下来让我为您安排抽奖活动！"
        elif task_id == "2":
            return "恭喜您！现在让我为您介绍产品的使用方法。"
        elif task_id == "4":
            if conversation.user_profile.age:
                cycle = conversation.user_profile.age + 10
                return f"根据您{conversation.user_profile.age}岁的年龄，您的皮肤代谢周期大约是{cycle}天。"
            return "请告诉我您的年龄，我来帮您计算皮肤代谢周期。"
        elif task_id == "5":
            if conversation.user_profile.skin_problems:
                problems = ', '.join(conversation.user_profile.skin_problems)
                return f"我了解您的皮肤问题是{problems}，让我为您详细分析一下原因和解决方案。"
            return "请告诉我您主要想解决什么皮肤问题？"
        else:
            return "感谢您的耐心，让我继续为您介绍我们的专业护肤方案。"
    
    async def _advance_task_progress(self, conversation):
        """推进任务进度"""
        if not conversation.current_task:
            return
        
        current_task = self.sop_manager.get_task_by_id(conversation.current_task.task_id)
        if not current_task:
            return
        
        current_subtask_index = conversation.current_task.subtask_index
        
        # 检查是否还有更多子任务
        if current_subtask_index + 1 < len(current_task.subtasks):
            # 进入下一个子任务
            conversation.update_task_progress(subtask_index=current_subtask_index + 1)
        else:
            # 当前任务完成，检查是否有下一个任务
            next_task = self.sop_manager.get_next_task(current_task.id)
            if next_task:
                conversation.start_task(next_task.id, next_task.get_timeout_seconds())
            else:
                conversation.complete_task()


async def test_system():
    """测试系统功能"""
    print("🤖 五个女博士销售数字人系统测试")
    print("=" * 50)
    
    try:
        # 初始化组件
        print("📋 正在初始化系统组件...")
        
        sop_manager = SOPManager(SOP_CONFIG_PATH)
        await sop_manager.load_sop()
        print(f"✅ SOP配置加载成功: {sop_manager.sop_config.name}")
        
        conversation_manager = ConversationStateManager()
        print("✅ 对话状态管理器初始化完成")
        
        message_generator = MockMessageGenerator(sop_manager, conversation_manager)
        print("✅ 消息生成器初始化完成")
        
        # 开始模拟对话
        print("\n🎯 开始模拟对话测试...")
        print("-" * 30)
        
        user_id = "test_user"
        
        # 1. 生成欢迎消息
        welcome_msg = await message_generator.generate_initial_message(user_id)
        print(f"🤖 AI顾问: {welcome_msg}")
        
        # 2. 模拟用户回复订单号
        user_msg1 = "这是我第一次购买，订单号是ABC123456"
        print(f"\n👤 客户: {user_msg1}")
        ai_response1 = await message_generator.process_user_message(user_id, user_msg1)
        print(f"🤖 AI顾问: {ai_response1}")
        
        # 3. 模拟用户回复抽奖结果
        user_msg2 = "我抽中了益生菌"
        print(f"\n👤 客户: {user_msg2}")
        ai_response2 = await message_generator.process_user_message(user_id, user_msg2)
        print(f"🤖 AI顾问: {ai_response2}")
        
        # 4. 模拟用户提供年龄
        user_msg3 = "我今年28岁"
        print(f"\n👤 客户: {user_msg3}")
        ai_response3 = await message_generator.process_user_message(user_id, user_msg3)
        print(f"🤖 AI顾问: {ai_response3}")
        
        # 5. 模拟用户描述皮肤问题
        user_msg4 = "我的皮肤比较暗沉，毛孔也有点粗大"
        print(f"\n👤 客户: {user_msg4}")
        ai_response4 = await message_generator.process_user_message(user_id, user_msg4)
        print(f"🤖 AI顾问: {ai_response4}")
        
        # 6. 检查对话状态
        conversation = conversation_manager.get_or_create_conversation(user_id)
        summary = conversation.get_conversation_summary()
        
        print("\n📊 对话状态总结:")
        print("-" * 20)
        print(f"消息数量: {summary['message_count']}")
        print(f"当前任务: {summary['current_task']}")
        print(f"当前子任务: {summary['current_subtask']}")
        print(f"用户年龄: {summary['user_profile']['age']}岁")
        print(f"皮肤问题: {', '.join(summary['user_profile']['skin_problems'])}")
        
        # 7. 测试SOP流程信息
        flow_info = sop_manager.get_task_flow_info()
        print(f"\n📋 SOP流程信息:")
        print(f"总任务数: {flow_info['total_tasks']}")
        print(f"入口任务数: {len(flow_info['entry_points'])}")
        
        print("\n✅ 系统测试完成！所有功能正常运行。")
        
    except Exception as e:
        print(f"\n❌ 测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_system())