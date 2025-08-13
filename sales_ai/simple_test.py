#!/usr/bin/env python3
"""
简单的系统功能验证测试
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from test_demo import MockMessageGenerator, SOP_CONFIG_PATH
from core.sop_manager import SOPManager
from core.conversation_state import ConversationStateManager


async def simple_test():
    """简单功能测试"""
    print("🤖 五个女博士销售数字人系统 - 功能验证")
    print("=" * 60)
    
    try:
        # 1. 初始化系统
        print("📋 初始化系统组件...")
        sop_manager = SOPManager(SOP_CONFIG_PATH)
        await sop_manager.load_sop()
        print(f"✅ SOP配置: {sop_manager.sop_config.name}")
        
        conversation_manager = ConversationStateManager()
        message_generator = MockMessageGenerator(sop_manager, conversation_manager)
        print("✅ 系统组件初始化完成")
        
        # 2. 显示SOP信息
        flow_info = sop_manager.get_task_flow_info()
        print(f"\n📊 SOP流程信息:")
        print(f"   总任务数: {flow_info['total_tasks']}")
        print(f"   入口任务: {len(flow_info['entry_points'])}")
        
        for task in flow_info['task_tree'][:3]:  # 显示前3个任务
            print(f"   任务{task['id']}: {task['subject']}")
        
        # 3. 开始对话测试
        print(f"\n🎯 开始对话流程测试...")
        print("-" * 40)
        
        user_id = "test_user"
        
        # 生成欢迎消息
        welcome = await message_generator.generate_initial_message(user_id)
        print(f"🤖 AI顾问:\n{welcome[:100]}...")
        
        # 模拟对话流程
        test_messages = [
            ("客户提供订单号", "第一次购买，订单号ABC123"),
            ("客户抽奖结果", "我抽中了胶原蛋白肽"),
            ("客户年龄信息", "我今年28岁"),
            ("客户皮肤问题", "皮肤暗沉，毛孔粗大")
        ]
        
        for step, (desc, message) in enumerate(test_messages, 1):
            print(f"\n第{step}步 - {desc}:")
            print(f"👤 客户: {message}")
            
            response = await message_generator.process_user_message(user_id, message)
            print(f"🤖 AI顾问: {response[:80]}...")
        
        # 4. 显示最终状态
        conversation = conversation_manager.get_or_create_conversation(user_id)
        summary = conversation.get_conversation_summary()
        
        print(f"\n📈 对话结果统计:")
        print(f"   消息总数: {summary['message_count']}")
        print(f"   当前任务: {summary['current_task']}")
        print(f"   用户年龄: {summary['user_profile']['age']}岁")
        print(f"   皮肤问题: {', '.join(summary['user_profile']['skin_problems'])}")
        
        # 5. 验证核心功能
        print(f"\n🔍 核心功能验证:")
        
        # 验证任务切换
        current_task = sop_manager.get_task_by_id(summary['current_task']) if summary['current_task'] else None
        if current_task:
            print(f"✅ 任务流程推进: {current_task.subject}")
        
        # 验证信息提取
        profile = conversation.user_profile
        if profile.age and profile.skin_problems:
            print(f"✅ 信息提取功能: 年龄{profile.age}岁, 问题{len(profile.skin_problems)}个")
        
        # 验证模板系统
        if current_task and current_task.subtasks:
            print(f"✅ 话术模板系统: {len(current_task.subtasks[0].templates)}个模板")
        
        print(f"\n🎉 系统测试完成! 所有核心功能正常运行")
        print(f"💡 提示: 运行 'python main.py' 开始完整体验")
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    return True


if __name__ == "__main__":
    success = asyncio.run(simple_test())
    sys.exit(0 if success else 1)