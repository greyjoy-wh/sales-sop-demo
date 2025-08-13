#!/usr/bin/env python3
"""
销售数字人系统交互演示
模拟真实的命令行交互体验
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, str(Path(__file__).parent))

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.table import Table
except ImportError:
    print("请安装 rich 库: pip install rich")
    sys.exit(1)

from test_demo import MockMessageGenerator, SOP_CONFIG_PATH
from core.sop_manager import SOPManager
from core.conversation_state import ConversationStateManager


class InteractiveDemo:
    """交互式演示"""
    
    def __init__(self):
        self.console = Console()
        self.sop_manager = None
        self.conversation_manager = None
        self.message_generator = None
        self.user_id = "demo_user"
        self.running = True
        
        # 命令处理器
        self.commands = {
            "/help": self._cmd_help,
            "/status": self._cmd_status,
            "/reset": self._cmd_reset,
            "/sop": self._cmd_sop_info,
            "/quit": self._cmd_quit,
            "/demo": self._cmd_auto_demo
        }
    
    async def start(self):
        """启动交互演示"""
        # 显示欢迎界面
        self._show_welcome()
        
        # 初始化系统
        if not await self._initialize_system():
            return
        
        # 开始对话
        await self._start_conversation()
        
        # 主循环
        await self._main_loop()
    
    def _show_welcome(self):
        """显示欢迎界面"""
        welcome_panel = Panel(
            Text.assemble(
                ("🤖 ", "bold blue"),
                ("五个女博士销售数字人系统", "bold cyan"),
                (" - 交互演示", "yellow"),
                ("\n\n", ""),
                ("这是一个模拟演示，无需真实API密钥", "green"),
                ("\n", ""),
                ("输入消息开始对话，输入 /help 查看命令", "yellow"),
                ("\n", ""),
                ("输入 /demo 查看自动演示", "magenta"),
                ("\n", ""),
                ("按 Ctrl+C 或输入 /quit 退出", "dim")
            ),
            title="🌟 演示系统 🌟",
            border_style="bright_blue",
            padding=(1, 2)
        )
        
        self.console.print(welcome_panel)
        self.console.print()
    
    async def _initialize_system(self):
        """初始化系统"""
        try:
            with self.console.status("[bold green]正在初始化系统..."):
                self.sop_manager = SOPManager(SOP_CONFIG_PATH)
                await self.sop_manager.load_sop()
                
                self.conversation_manager = ConversationStateManager()
                
                self.message_generator = MockMessageGenerator(
                    self.sop_manager, self.conversation_manager
                )
            
            self.console.print("[green]✅ 系统初始化成功![/green]")
            return True
            
        except Exception as e:
            self.console.print(f"[red]❌ 系统初始化失败: {e}[/red]")
            return False
    
    async def _start_conversation(self):
        """开始对话"""
        try:
            welcome_message = await self.message_generator.generate_initial_message(self.user_id)
            self._display_ai_message(welcome_message)
        except Exception as e:
            self.console.print(f"[red]启动对话失败: {e}[/red]")
    
    async def _main_loop(self):
        """主循环"""
        self.console.print("[dim]提示: 输入 /help 查看可用命令[/dim]\n")
        
        while self.running:
            try:
                # 获取用户输入
                user_input = Prompt.ask("👤 客户").strip()
                
                if not user_input:
                    continue
                
                # 检查是否是命令
                if user_input.startswith('/'):
                    await self._handle_command(user_input)
                else:
                    # 处理用户消息
                    await self._handle_user_message(user_input)
                
            except KeyboardInterrupt:
                self.console.print("\n[yellow]正在退出演示...[/yellow]")
                break
            except EOFError:
                break
            except Exception as e:
                self.console.print(f"[red]处理输入时发生错误: {e}[/red]")
    
    async def _handle_user_message(self, message):
        """处理用户消息"""
        try:
            with self.console.status("[bold green]AI正在思考回复..."):
                ai_response = await self.message_generator.process_user_message(
                    self.user_id, message
                )
            
            if ai_response:
                self._display_ai_message(ai_response)
            
        except Exception as e:
            self.console.print(f"[red]处理消息失败: {e}[/red]")
    
    async def _handle_command(self, command):
        """处理命令"""
        parts = command.split()
        cmd = parts[0].lower()
        args = parts[1:] if len(parts) > 1 else []
        
        if cmd in self.commands:
            try:
                await self.commands[cmd](args)
            except Exception as e:
                self.console.print(f"[red]执行命令失败: {e}[/red]")
        else:
            self.console.print(f"[red]未知命令: {cmd}[/red]")
            self.console.print("输入 /help 查看可用命令")
    
    def _display_ai_message(self, message):
        """显示AI消息"""
        ai_panel = Panel(
            Text(message, style="cyan"),
            title="🤖 美肤顾问",
            border_style="cyan",
            padding=(0, 1)
        )
        self.console.print(ai_panel)
        self.console.print()
    
    # 命令处理方法
    async def _cmd_help(self, args):
        """显示帮助信息"""
        help_table = Table(title="🔧 可用命令", show_header=True, header_style="bold magenta")
        help_table.add_column("命令", style="cyan", width=12)
        help_table.add_column("描述", style="white")
        
        help_table.add_row("/help", "显示此帮助信息")
        help_table.add_row("/status", "显示当前对话状态")
        help_table.add_row("/reset", "重置当前对话")
        help_table.add_row("/sop", "显示SOP流程信息")
        help_table.add_row("/demo", "运行自动演示")
        help_table.add_row("/quit", "退出演示系统")
        
        self.console.print(help_table)
        self.console.print()
    
    async def _cmd_status(self, args):
        """显示对话状态"""
        conversation = self.conversation_manager.get_or_create_conversation(self.user_id)
        summary = conversation.get_conversation_summary()
        
        status_table = Table(title="📊 对话状态", show_header=False)
        status_table.add_column("项目", style="cyan", width=15)
        status_table.add_column("值", style="white")
        
        status_table.add_row("对话状态", summary["status"])
        status_table.add_row("消息数量", str(summary["message_count"]))
        status_table.add_row("当前任务", summary["current_task"] or "无")
        status_table.add_row("当前子任务", str(summary["current_subtask"]) if summary["current_subtask"] is not None else "无")
        
        self.console.print(status_table)
        
        # 显示用户档案
        profile = summary["user_profile"]
        if any(profile.values()):
            profile_table = Table(title="👤 用户档案", show_header=False)
            profile_table.add_column("项目", style="cyan", width=15)
            profile_table.add_column("值", style="white")
            
            if profile["age"]:
                profile_table.add_row("年龄", f"{profile['age']}岁")
            if profile["skin_problems"]:
                profile_table.add_row("皮肤问题", ", ".join(profile["skin_problems"]))
            
            self.console.print(profile_table)
        
        self.console.print()
    
    async def _cmd_reset(self, args):
        """重置对话"""
        confirm = Prompt.ask("确定要重置当前对话吗？", choices=["y", "n"], default="n")
        
        if confirm == "y":
            if self.user_id in self.conversation_manager.conversations:
                del self.conversation_manager.conversations[self.user_id]
            
            self.console.print("[green]📋 对话已重置[/green]")
            await self._start_conversation()
        else:
            self.console.print("[yellow]📋 取消重置[/yellow]")
        
        self.console.print()
    
    async def _cmd_sop_info(self, args):
        """显示SOP信息"""
        flow_info = self.sop_manager.get_task_flow_info()
        
        sop_table = Table(title="📋 SOP流程信息", show_header=False)
        sop_table.add_column("项目", style="cyan", width=15)
        sop_table.add_column("值", style="white")
        
        sop_table.add_row("SOP名称", self.sop_manager.sop_config.name)
        sop_table.add_row("总任务数", str(flow_info["total_tasks"]))
        sop_table.add_row("入口任务数", str(len(flow_info["entry_points"])))
        
        self.console.print(sop_table)
        
        # 显示任务列表
        tasks_table = Table(title="📝 任务列表", show_header=True, header_style="bold magenta")
        tasks_table.add_column("ID", style="cyan", width=5)
        tasks_table.add_column("主题", style="white", width=25)
        tasks_table.add_column("触发类型", style="yellow", width=10)
        
        for task_info in flow_info["task_tree"]:
            tasks_table.add_row(
                task_info["id"],
                task_info["subject"][:23] + "..." if len(task_info["subject"]) > 25 else task_info["subject"],
                task_info["trigger_type"]
            )
        
        self.console.print(tasks_table)
        self.console.print()
    
    async def _cmd_auto_demo(self, args):
        """运行自动演示"""
        self.console.print("[bold yellow]🎬 开始自动演示...[/bold yellow]\n")
        
        demo_messages = [
            "这是我第一次购买，订单号是ABC123456",
            "我抽中了胶原蛋白肽",
            "我今年28岁",
            "我的皮肤比较暗沉，毛孔也有点粗大，有时候还会起痘痘"
        ]
        
        for i, message in enumerate(demo_messages, 1):
            self.console.print(f"[bold]第{i}轮对话:[/bold]")
            self.console.print(f"👤 客户: {message}")
            
            with self.console.status("[bold green]AI正在回复..."):
                await asyncio.sleep(1)  # 模拟思考时间
                ai_response = await self.message_generator.process_user_message(
                    self.user_id, message
                )
            
            self._display_ai_message(ai_response)
            await asyncio.sleep(1)  # 演示间隔
        
        self.console.print("[bold green]🎉 自动演示完成！[/bold green]")
        self.console.print("[dim]您可以继续手动对话或使用命令[/dim]\n")
    
    async def _cmd_quit(self, args):
        """退出系统"""
        self.console.print("[green]👋 感谢使用五个女博士销售数字人系统演示！[/green]")
        self.running = False


async def main():
    """主函数"""
    demo = InteractiveDemo()
    await demo.start()


if __name__ == "__main__":
    asyncio.run(main())