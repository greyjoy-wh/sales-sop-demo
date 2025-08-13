#!/usr/bin/env python3
"""
销售数字人SOP系统 - 主程序入口
"""

import asyncio
import sys
import signal
import logging
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import *
from utils.logger import setup_logger
from interfaces.cli_interface import CLIInterface
from core.sop_manager import SOPManager
from core.conversation_state import ConversationStateManager
from core.llm_interface import LLMInterface
from core.message_generator import MessageGenerator
from core.task_scheduler import TaskScheduler


class SalesAISystem:
    """销售AI系统主类"""
    
    def __init__(self):
        self.logger = setup_logger("SalesAI", LOG_LEVEL)
        self.sop_manager = None
        self.conversation_manager = None
        self.llm_interface = None
        self.message_generator = None
        self.task_scheduler = None
        self.cli_interface = None
        self.running = False
        
    async def initialize(self):
        """初始化系统组件"""
        try:
            self.logger.info("正在初始化销售AI系统...")
            
            # 初始化SOP管理器
            self.sop_manager = SOPManager(SOP_CONFIG_PATH)
            await self.sop_manager.load_sop()
            self.logger.info("SOP管理器初始化完成")
            
            # 初始化大模型接口
            self.llm_interface = LLMInterface(LLM_CONFIG_PATH)
            await self.llm_interface.initialize()
            self.logger.info("大模型接口初始化完成")
            
            # 初始化对话状态管理器
            self.conversation_manager = ConversationStateManager()
            self.logger.info("对话状态管理器初始化完成")
            
            # 初始化消息生成器
            self.message_generator = MessageGenerator(
                self.sop_manager, 
                self.llm_interface,
                self.conversation_manager
            )
            self.logger.info("消息生成器初始化完成")
            
            # 初始化任务调度器
            self.task_scheduler = TaskScheduler(
                self.sop_manager,
                self.conversation_manager,
                self.message_generator
            )
            await self.task_scheduler.start()
            self.logger.info("任务调度器初始化完成")
            
            # 初始化CLI界面
            self.cli_interface = CLIInterface(
                self.sop_manager,
                self.conversation_manager,
                self.message_generator,
                self.task_scheduler
            )
            self.logger.info("CLI界面初始化完成")
            
            self.logger.info("销售AI系统初始化完成！")
            return True
            
        except Exception as e:
            self.logger.error(f"系统初始化失败: {e}")
            return False
    
    async def start(self):
        """启动系统"""
        if not await self.initialize():
            self.logger.error("系统初始化失败，程序退出")
            return False
            
        self.running = True
        
        # 设置信号处理
        def signal_handler(signum, frame):
            self.logger.info("接收到退出信号，正在关闭系统...")
            asyncio.create_task(self.shutdown())
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        try:
            # 启动CLI界面
            await self.cli_interface.start()
            
        except KeyboardInterrupt:
            self.logger.info("用户中断程序")
        except Exception as e:
            self.logger.error(f"系统运行异常: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """关闭系统"""
        if not self.running:
            return
            
        self.running = False
        self.logger.info("正在关闭销售AI系统...")
        
        try:
            if self.task_scheduler:
                await self.task_scheduler.stop()
                
            if self.conversation_manager:
                await self.conversation_manager.save_all_conversations()
                
            self.logger.info("销售AI系统已安全关闭")
            
        except Exception as e:
            self.logger.error(f"系统关闭时发生错误: {e}")


async def main():
    """主函数"""
    system = SalesAISystem()
    await system.start()


if __name__ == "__main__":
    # 检查Python版本
    if sys.version_info < (3, 8):
        print("错误：此程序需要Python 3.8或更高版本")
        sys.exit(1)
    
    # 运行主程序
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n程序被用户中断")
    except Exception as e:
        print(f"程序运行失败: {e}")
        sys.exit(1)