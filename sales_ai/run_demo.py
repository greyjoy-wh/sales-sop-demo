#!/usr/bin/env python3
"""
销售数字人完整运行示例
使用增强版组件和简化的LLM接口
"""

import asyncio
import sys
import logging
from pathlib import Path
from typing import Optional

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.live import Live
    from rich.spinner import Spinner
except ImportError:
    print("正在安装 rich 库...")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "rich"])
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.table import Table
    from rich.live import Live
    from rich.spinner import Spinner

from core.sop_manager_advanced import AdvancedSOPManager
from core.conversation_state import ConversationStateManager, MessageType
from core.message_generator_advanced import AdvancedMessageGenerator
from core.llm_interface_simple import SimpleLLMInterface

# 全局变量
console = Console()

class SalesAIDemo:
    """销售AI演示应用"""
    
    def __init__(self):
        self.console = Console()
        self.sop_manager = None
        self.conversation_manager = None
        self.message_generator = None
        self.llm_interface = None
        
        # 设置简单日志
        logging.basicConfig(
            level=logging.WARNING,  # 只显示警告和错误
            format='%(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)
    
    async def initialize(self):
        """初始化应用组件"""
        try:
            # 配置文件路径
            config_path = Path(__file__).parent / "config" / "sop_advanced.json"
            llm_config_path = Path(__file__).parent / "config" / "llm_config.yaml"
            
            # 初始化SOP管理器
            self.sop_manager = AdvancedSOPManager(config_path)
            success = await self.sop_manager.load_sop()
            if not success:
                self.console.print("⚠️  SOP配置加载失败，使用默认配置", style="yellow")
            
            # 初始化对话状态管理器
            self.conversation_manager = ConversationStateManager()
            
            # 初始化LLM接口
            self.llm_interface = SimpleLLMInterface(llm_config_path)
            await self.llm_interface.initialize()
            
            # 初始化消息生成器
            self.message_generator = AdvancedMessageGenerator(
                self.sop_manager, self.llm_interface, self.conversation_manager
            )
            
            return True
            
        except Exception as e:
            self.console.print(f"❌ 初始化失败: {e}", style="bold red")
            return False
    
    def show_welcome(self):
        """显示欢迎界面"""
        welcome_text = Text.assemble(
            ("🌟 五个女博士销售数字人系统", "bold magenta"),
            ("\n\n"),
            ("💡 智能功能:", "bold cyan"),
            ("\n"),
            ("  🎯 SOP流程智能引导", "green"),
            ("\n"),
            ("  🧠 弱顺序跳转优化 (70-90%效率提升)", "green"),
            ("\n"),
            ("  💬 多轮对话状态管理", "green"),
            ("\n"),
            ("  🎨 个性化回复生成", "green"),
            ("\n"),
            ("  📊 实时流程状态追踪", "green"),
            ("\n\n"),
            ("🗣️  开始对话:", "bold yellow"),
            ("\n"),
            ("  • 试试说: '你好，第一次购买'", "dim"),
            ("\n"),
            ("  • 或者: '我是老客户，想看新产品'", "dim"),
            ("\n"),
            ("  • 或者: '产品多少钱？'", "dim"),
            ("\n\n"),
            ("⚡ 快捷命令: exit(退出) | help(帮助) | status(状态) | reset(重置)", "dim")
        )
        
        panel = Panel(
            welcome_text,
            title="[bold blue]🎉 欢迎使用销售数字人[/bold blue]",
            border_style="blue",
            padding=(1, 2),
            width=80
        )
        
        self.console.print(panel)
    
    def show_help(self):
        """显示帮助信息"""
        help_table = Table(title="🆘 命令帮助", show_header=True, header_style="bold magenta")
        help_table.add_column("命令", style="bold yellow", width=15)
        help_table.add_column("说明", style="white", width=40)
        help_table.add_column("示例", style="dim", width=20)
        
        help_table.add_row("exit / quit", "退出程序", "exit")
        help_table.add_row("help", "显示帮助信息", "help")
        help_table.add_row("status", "查看当前对话状态", "status")
        help_table.add_row("reset", "重置当前对话", "reset")
        help_table.add_row("debug", "显示调试信息", "debug")
        
        self.console.print(help_table)
        
        # 显示示例对话
        example_panel = Panel(
            """💡 示例对话:
            
🧑‍💼 "你好，第一次购买" → 进入完整SOP流程
🧑‍💼 "我是老客户，想要升级产品" → 智能跳转到产品推荐 (跳过70%流程)
🧑‍💼 "多少钱？有优惠吗？" → 直接跳转到价格说明 (跳过80%流程)
🧑‍💼 "28岁，皮肤暗沉毛孔粗大，想买胶原蛋白" → 一步到位 (90%效率提升)""",
            title="[bold green]🎯 智能跳转示例[/bold green]",
            border_style="green"
        )
        self.console.print(example_panel)
    
    def show_status(self, user_id: str):
        """显示当前状态"""
        try:
            # 获取流程状态
            flow_status = self.message_generator.get_flow_status(user_id)
            
            status_table = Table(title=f"📊 对话状态 - {user_id}", show_header=True, header_style="bold green")
            status_table.add_column("项目", style="bold cyan", width=20)
            status_table.add_column("状态", style="white", width=30)
            status_table.add_column("详情", style="dim", width=25)
            
            current_task = flow_status.get("current_task", "无")
            task_name = ""
            if current_task and current_task != "无":
                task_obj = self.sop_manager.get_task_by_id(current_task)
                if task_obj:
                    task_name = task_obj.subject
            
            status_table.add_row("当前任务", f"任务{current_task}", task_name)
            status_table.add_row("完成目标", str(len(flow_status.get("completed_goals", []))), f"{len(flow_status.get('completed_goals', []))}/10")
            status_table.add_row("跳过任务", str(len(flow_status.get("skipped_tasks", []))), f"节省 {flow_status.get('efficiency_rate', '0%')}")
            
            # 显示收集的信息
            collected_info = flow_status.get("collected_info", {})
            if collected_info:
                info_items = []
                for k, v in collected_info.items():
                    if k == "age":
                        info_items.append(f"年龄: {v}岁")
                    elif k == "skin_problems":
                        info_items.append(f"皮肤问题: {', '.join(v)}")
                    elif k == "customer_type":
                        info_items.append(f"客户类型: {'老客户' if v == 'returning' else '新客户'}")
                    else:
                        info_items.append(f"{k}: {v}")
                
                status_table.add_row("收集信息", str(len(collected_info)), ", ".join(info_items))
            
            self.console.print(status_table)
            
        except Exception as e:
            self.console.print(f"❌ 获取状态失败: {e}", style="red")
    
    def show_debug_info(self, user_id: str):
        """显示调试信息"""
        try:
            # 获取SOP执行摘要
            summary = self.sop_manager.get_execution_summary()
            
            debug_table = Table(title="🔍 系统调试信息", show_header=True, header_style="bold yellow")
            debug_table.add_column("项目", style="bold", width=20)
            debug_table.add_column("数值", style="cyan", width=15)
            debug_table.add_column("详情", style="white", width=40)
            
            debug_table.add_row("执行模式", summary['execution_mode'], "弱顺序跳转模式")
            debug_table.add_row("已执行任务", str(len(summary['executed_tasks'])), f"路径: {' → '.join(summary['executed_tasks'])}")
            debug_table.add_row("跳过任务", str(len(summary['skipped_tasks'])), f"跳过: {', '.join(summary['skipped_tasks'])}")
            debug_table.add_row("效率提升", summary['efficiency']['efficiency_rate'], f"节省 {summary['efficiency']['skipped']} 个步骤")
            
            # 显示路由器状态
            router = self.sop_manager.router
            debug_table.add_row("路由器状态", f"{len(router.completed_goals)} 目标完成", f"收集信息: {len(router.collected_info)} 项")
            
            self.console.print(debug_table)
            
            # 显示任务完成状态
            task_status_text = []
            for i in range(1, 11):
                task_id = str(i)
                status = router.check_goal_completion(task_id)
                if status.value == "completed":
                    task_status_text.append(f"任务{task_id}:✅")
                elif status.value == "in_progress":
                    task_status_text.append(f"任务{task_id}:🔄")
                elif status.value == "skipped":
                    task_status_text.append(f"任务{task_id}:⏭️")
                else:
                    task_status_text.append(f"任务{task_id}:⭕")
            
            task_panel = Panel(
                " | ".join(task_status_text),
                title="[bold blue]任务进度图[/bold blue]",
                border_style="blue"
            )
            self.console.print(task_panel)
            
        except Exception as e:
            self.console.print(f"❌ 获取调试信息失败: {e}", style="red")
    
    async def chat_loop(self):
        """主聊天循环"""
        user_id = "demo_user"
        
        # AI自我介绍
        ai_intro = """您好！欢迎加入五个女博士！我是您的专属美肤顾问小美🎈

我会根据您的情况为您提供个性化的护肤建议和产品推荐。我们的系统支持智能对话跳转，可以根据您的需求快速定位到最相关的话题，大大提高沟通效率！

请问您是第几次购买我们家产品？是想了解护肤方案还是有特定的皮肤问题需要解决呢？💕"""
        
        ai_panel = Panel(
            ai_intro,
            title="[bold green]🤖 AI美肤顾问 小美[/bold green]",
            border_style="green",
            padding=(1, 1)
        )
        self.console.print(ai_panel)
        
        while True:
            try:
                # 获取用户输入
                user_input = Prompt.ask("\n[bold cyan]您[/bold cyan]", default="")
                
                # 处理特殊命令
                if user_input.lower() in ['exit', 'quit', '退出', 'bye']:
                    farewell_panel = Panel(
                        "谢谢您的使用！期待下次为您服务！👋\n如有任何问题，随时欢迎回来咨询~",
                        title="[bold blue]👋 再见[/bold blue]",
                        border_style="blue"
                    )
                    self.console.print(farewell_panel)
                    break
                
                elif user_input.lower() in ['help', '帮助', 'h']:
                    self.show_help()
                    continue
                
                elif user_input.lower() in ['status', '状态', 'st']:
                    self.show_status(user_id)
                    continue
                
                elif user_input.lower() in ['reset', '重置', 'r']:
                    # 重置对话状态
                    self.conversation_manager.conversations.pop(user_id, None)
                    self.sop_manager.execution_history.clear()
                    self.sop_manager.skipped_tasks.clear()
                    self.sop_manager.router.completed_goals.clear()
                    self.sop_manager.router.collected_info.clear()
                    
                    reset_panel = Panel(
                        "✅ 对话已重置，我们可以重新开始了！",
                        title="[bold green]🔄 重置成功[/bold green]",
                        border_style="green"
                    )
                    self.console.print(reset_panel)
                    continue
                
                elif user_input.lower() in ['debug', '调试', 'd']:
                    self.show_debug_info(user_id)
                    continue
                
                if not user_input.strip():
                    continue
                
                # 显示思考状态
                with console.status("🤔 AI顾问正在思考中...", spinner="dots12"):
                    # 处理用户消息
                    ai_response = await self.message_generator.process_user_message(
                        user_id, user_input
                    )
                
                # 显示AI回复
                ai_panel = Panel(
                    ai_response,
                    title="[bold green]🤖 AI美肤顾问 小美[/bold green]",
                    border_style="green",
                    padding=(1, 1)
                )
                self.console.print(ai_panel)
                
                # 显示简化的状态信息
                flow_status = self.message_generator.get_flow_status(user_id)
                efficiency = flow_status.get("efficiency_rate", "0%")
                if efficiency != "0%":
                    self.console.print(f"💡 智能跳转已为您节省 {efficiency} 的时间", style="dim green")
                
            except KeyboardInterrupt:
                self.console.print("\n👋 程序被用户中断，再见！", style="yellow")
                break
            except Exception as e:
                self.console.print(f"❌ 处理消息时出错: {e}", style="red")
                self.logger.exception("Chat loop error")
    
    async def run(self):
        """运行应用"""
        # 显示欢迎界面
        self.show_welcome()
        
        # 初始化系统
        with console.status("🚀 正在初始化销售数字人系统...", spinner="bouncingBar"):
            if not await self.initialize():
                return False
        
        self.console.print("✅ 系统初始化完成！开始对话吧~", style="bold green")
        
        try:
            # 开始聊天循环
            await self.chat_loop()
            
        except Exception as e:
            self.console.print(f"❌ 运行时错误: {e}", style="bold red")
            self.logger.exception("Runtime error")
            return False
        
        return True

async def main():
    """主函数"""
    demo = SalesAIDemo()
    try:
        success = await demo.run()
        return 0 if success else 1
    except Exception as e:
        console.print(f"❌ 程序启动失败: {e}", style="bold red")
        return 1

if __name__ == "__main__":
    try:
        # 检查Python版本
        if sys.version_info < (3.7):
            console.print("❌ 此程序需要Python 3.7或更高版本", style="bold red")
            sys.exit(1)
        
        # 运行主程序
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
        
    except KeyboardInterrupt:
        console.print("\n👋 程序被用户中断", style="yellow")
        sys.exit(0)
    except Exception as e:
        console.print(f"❌ 程序运行失败: {e}", style="bold red")
        sys.exit(1)