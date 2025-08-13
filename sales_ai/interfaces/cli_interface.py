"""
命令行交互界面 - 提供用户友好的命令行聊天体验
"""

import asyncio
import sys
from typing import Dict, List, Optional, Any
from datetime import datetime
import signal
import os

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.table import Table
    from rich.prompt import Prompt
    from rich.live import Live
    from rich.layout import Layout
    from rich.align import Align
    from rich.markdown import Markdown
except ImportError:
    print("请安装 rich 库: pip install rich")
    sys.exit(1)

from ..core.sop_manager import SOPManager
from ..core.conversation_state import ConversationStateManager, MessageType
from ..core.message_generator import MessageGenerator
from ..core.task_scheduler import TaskScheduler
from ..config.settings import UI_CONFIG


class CLIInterface:
    """命令行交互界面"""
    
    def __init__(self, sop_manager: SOPManager, conversation_manager: ConversationStateManager,
                 message_generator: MessageGenerator, task_scheduler: TaskScheduler):
        self.sop_manager = sop_manager
        self.conversation_manager = conversation_manager
        self.message_generator = message_generator
        self.task_scheduler = task_scheduler
        
        # Rich控制台
        self.console = Console()
        
        # 界面状态
        self.current_user_id = "demo_user"  # 演示用户ID
        self.running = False
        self.show_system_info = False
        
        # 消息颜色配置
        self.colors = UI_CONFIG.get("colors", {})
        
        # 注册超时回调
        self.task_scheduler.add_timeout_callback(self._on_timeout_message)
        
        # 命令处理器
        self.commands = {
            "/help": self._cmd_help,
            "/status": self._cmd_status,
            "/stats": self._cmd_stats,
            "/reset": self._cmd_reset,
            "/user": self._cmd_user_info,
            "/sop": self._cmd_sop_info,
            "/debug": self._cmd_debug,
            "/quit": self._cmd_quit,
            "/clear": self._cmd_clear,
            "/save": self._cmd_save,
            "/model": self._cmd_model_info,
            "/timeout": self._cmd_force_timeout
        }
    
    async def start(self) -> None:
        """启动CLI界面"""
        self.running = True
        
        # 显示欢迎界面
        self._show_welcome()
        
        # 开始对话
        await self._start_conversation()
        
        # 主循环
        await self._main_loop()
    
    def _show_welcome(self) -> None:
        """显示欢迎界面"""
        welcome_panel = Panel(
            Text.assemble(
                ("🤖 ", "bold blue"),
                ("五个女博士销售数字人系统", "bold cyan"),
                ("\n\n", ""),
                ("欢迎使用智能销售助手！", "green"),
                ("\n", ""),
                ("输入消息开始对话，输入 /help 查看命令帮助", "yellow"),
                ("\n", ""),
                ("按 Ctrl+C 退出系统", "dim")
            ),
            title="🌟 欢迎 🌟",
            border_style="bright_blue",
            padding=(1, 2)
        )
        
        self.console.print(welcome_panel)
        self.console.print()
    
    async def _start_conversation(self) -> None:
        """开始对话"""
        try:
            # 生成初始欢迎消息
            welcome_message = await self.message_generator.generate_initial_message(self.current_user_id)
            self._display_ai_message(welcome_message)
            
        except Exception as e:
            self.console.print(f"[red]启动对话失败: {e}[/red]")
    
    async def _main_loop(self) -> None:
        """主循环"""
        while self.running:
            try:
                # 获取用户输入
                user_input = await self._get_user_input()
                
                if not user_input:
                    continue
                
                # 检查是否是命令
                if user_input.startswith('/'):
                    await self._handle_command(user_input)
                else:
                    # 处理用户消息
                    await self._handle_user_message(user_input)
                
            except KeyboardInterrupt:
                self.console.print("\n[yellow]正在退出...[/yellow]")
                break
            except EOFError:
                break
            except Exception as e:
                self.console.print(f"[red]处理输入时发生错误: {e}[/red]")
    
    async def _get_user_input(self) -> str:
        """获取用户输入"""
        try:
            # 使用异步方式获取输入（简化版本）
            loop = asyncio.get_event_loop()
            user_input = await loop.run_in_executor(
                None, 
                lambda: input(f"👤 {UI_CONFIG.get('user_prefix', '客户')}: ")
            )
            return user_input.strip()
        except (EOFError, KeyboardInterrupt):
            return ""
    
    async def _handle_user_message(self, message: str) -> None:
        """处理用户消息"""
        try:
            # 显示用户消息
            self._display_user_message(message)
            
            # 显示思考中...
            with self.console.status("[bold green]正在思考回复..."):
                # 处理消息并生成回复
                ai_response = await self.message_generator.process_user_message(
                    self.current_user_id, message
                )
            
            # 显示AI回复
            if ai_response:
                self._display_ai_message(ai_response)
            
        except Exception as e:
            self.console.print(f"[red]处理消息失败: {e}[/red]")
    
    async def _handle_command(self, command: str) -> None:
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
    
    def _display_user_message(self, message: str) -> None:
        """显示用户消息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        user_panel = Panel(
            Text(message, style=self.colors.get("user_message", "green")),
            title=f"👤 客户 [{timestamp}]",
            border_style="green",
            padding=(0, 1)
        )
        
        self.console.print(user_panel)
        self.console.print()
    
    def _display_ai_message(self, message: str) -> None:
        """显示AI消息"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        ai_panel = Panel(
            Text(message, style=self.colors.get("ai_message", "cyan")),
            title=f"🤖 美肤顾问 [{timestamp}]",
            border_style="cyan",
            padding=(0, 1)
        )
        
        self.console.print(ai_panel)
        self.console.print()
    
    def _display_system_message(self, message: str, style: str = "yellow") -> None:
        """显示系统消息"""
        self.console.print(f"[{style}]📋 系统: {message}[/{style}]")
        self.console.print()
    
    def _on_timeout_message(self, user_id: str, message: str) -> None:
        """超时消息回调"""
        if user_id == self.current_user_id:
            self.console.print("\n[yellow]⏰ 检测到超时，发送跟进消息...[/yellow]")
            self._display_ai_message(message)
    
    # 命令处理方法
    async def _cmd_help(self, args: List[str]) -> None:
        """显示帮助信息"""
        help_table = Table(title="🔧 可用命令", show_header=True, header_style="bold magenta")
        help_table.add_column("命令", style="cyan", width=15)
        help_table.add_column("描述", style="white")
        
        help_table.add_row("/help", "显示此帮助信息")
        help_table.add_row("/status", "显示当前对话状态")
        help_table.add_row("/stats", "显示系统统计信息")
        help_table.add_row("/reset", "重置当前对话")
        help_table.add_row("/user", "显示用户档案信息")
        help_table.add_row("/sop", "显示SOP流程信息")
        help_table.add_row("/model", "显示大模型配置信息")
        help_table.add_row("/debug", "切换调试模式")
        help_table.add_row("/clear", "清屏")
        help_table.add_row("/save", "保存当前对话")
        help_table.add_row("/timeout", "强制触发超时检查")
        help_table.add_row("/quit", "退出系统")
        
        self.console.print(help_table)
        self.console.print()
    
    async def _cmd_status(self, args: List[str]) -> None:
        """显示对话状态"""
        conversation = self.conversation_manager.get_or_create_conversation(self.current_user_id)
        summary = conversation.get_conversation_summary()
        
        status_table = Table(title="📊 对话状态", show_header=False)
        status_table.add_column("项目", style="cyan", width=20)
        status_table.add_column("值", style="white")
        
        status_table.add_row("用户ID", summary["user_id"])
        status_table.add_row("对话状态", summary["status"])
        status_table.add_row("消息数量", str(summary["message_count"]))
        status_table.add_row("当前任务", summary["current_task"] or "无")
        status_table.add_row("当前子任务", str(summary["current_subtask"]) if summary["current_subtask"] is not None else "无")
        status_table.add_row("创建时间", summary["created_at"])
        status_table.add_row("更新时间", summary["updated_at"])
        
        self.console.print(status_table)
        
        # 显示用户档案
        profile = summary["user_profile"]
        if any(profile.values()):
            profile_table = Table(title="👤 用户档案", show_header=False)
            profile_table.add_column("项目", style="cyan", width=20)
            profile_table.add_column("值", style="white")
            
            if profile["name"]:
                profile_table.add_row("姓名", profile["name"])
            if profile["age"]:
                profile_table.add_row("年龄", f"{profile['age']}岁")
            if profile["skin_problems"]:
                profile_table.add_row("皮肤问题", ", ".join(profile["skin_problems"]))
            if profile["product_preferences"]:
                profile_table.add_row("产品偏好", ", ".join(profile["product_preferences"]))
            
            self.console.print(profile_table)
        
        self.console.print()
    
    async def _cmd_stats(self, args: List[str]) -> None:
        """显示统计信息"""
        # 对话管理器统计
        conv_stats = self.conversation_manager.get_manager_stats()
        
        stats_table = Table(title="📈 系统统计", show_header=False)
        stats_table.add_column("项目", style="cyan", width=25)
        stats_table.add_column("值", style="white")
        
        stats_table.add_row("总对话数", str(conv_stats["total_conversations"]))
        stats_table.add_row("活跃对话数", str(conv_stats["active_conversations"]))
        stats_table.add_row("超时对话数", str(conv_stats["timeout_conversations"]))
        stats_table.add_row("对话文件数", str(conv_stats["conversation_files"]))
        
        # 调度器统计
        scheduler_stats = self.task_scheduler.get_scheduler_stats()
        stats_table.add_row("调度器状态", "运行中" if scheduler_stats["running"] else "已停止")
        stats_table.add_row("调度任务数", str(scheduler_stats["total_tasks"]))
        stats_table.add_row("启用任务数", str(scheduler_stats["enabled_tasks"]))
        
        # 大模型统计
        available_providers = self.message_generator.llm_interface.get_available_providers()
        stats_table.add_row("可用模型数", str(len(available_providers)))
        
        self.console.print(stats_table)
        self.console.print()
    
    async def _cmd_reset(self, args: List[str]) -> None:
        """重置对话"""
        confirm = Prompt.ask("确定要重置当前对话吗？", choices=["y", "n"], default="n")
        
        if confirm == "y":
            # 创建新的对话状态
            if self.current_user_id in self.conversation_manager.conversations:
                del self.conversation_manager.conversations[self.current_user_id]
            
            self._display_system_message("对话已重置", "green")
            
            # 重新开始对话
            await self._start_conversation()
        else:
            self._display_system_message("取消重置")
    
    async def _cmd_user_info(self, args: List[str]) -> None:
        """显示用户信息"""
        conversation = self.conversation_manager.get_or_create_conversation(self.current_user_id)
        profile = conversation.user_profile
        
        user_table = Table(title="👤 详细用户档案", show_header=False)
        user_table.add_column("项目", style="cyan", width=20)
        user_table.add_column("值", style="white")
        
        user_table.add_row("用户ID", profile.user_id)
        user_table.add_row("姓名", profile.name or "未设置")
        user_table.add_row("年龄", f"{profile.age}岁" if profile.age else "未设置")
        user_table.add_row("手机号", profile.phone or "未设置")
        user_table.add_row("订单号", profile.order_number or "未设置")
        user_table.add_row("皮肤问题", ", ".join(profile.skin_problems) if profile.skin_problems else "无")
        user_table.add_row("产品偏好", ", ".join(profile.product_preferences) if profile.product_preferences else "无")
        user_table.add_row("购买历史", ", ".join(profile.purchase_history) if profile.purchase_history else "无")
        user_table.add_row("创建时间", profile.created_at.strftime("%Y-%m-%d %H:%M:%S"))
        user_table.add_row("更新时间", profile.updated_at.strftime("%Y-%m-%d %H:%M:%S"))
        
        self.console.print(user_table)
        self.console.print()
    
    async def _cmd_sop_info(self, args: List[str]) -> None:
        """显示SOP信息"""
        if not self.sop_manager.sop_config:
            self._display_system_message("SOP配置未加载", "red")
            return
        
        flow_info = self.sop_manager.get_task_flow_info()
        
        sop_table = Table(title="📋 SOP流程信息", show_header=False)
        sop_table.add_column("项目", style="cyan", width=20)
        sop_table.add_column("值", style="white")
        
        sop_table.add_row("SOP名称", self.sop_manager.sop_config.name)
        sop_table.add_row("有效时间", self.sop_manager.sop_config.valid_time)
        sop_table.add_row("总任务数", str(flow_info["total_tasks"]))
        sop_table.add_row("入口任务数", str(len(flow_info["entry_points"])))
        
        self.console.print(sop_table)
        
        # 显示任务列表
        if args and args[0] == "tasks":
            tasks_table = Table(title="📝 任务列表", show_header=True, header_style="bold magenta")
            tasks_table.add_column("ID", style="cyan", width=5)
            tasks_table.add_column("主题", style="white", width=30)
            tasks_table.add_column("触发类型", style="yellow", width=10)
            tasks_table.add_column("子任务数", style="green", width=10)
            
            for task_info in flow_info["task_tree"]:
                tasks_table.add_row(
                    task_info["id"],
                    task_info["subject"][:28] + "..." if len(task_info["subject"]) > 30 else task_info["subject"],
                    task_info["trigger_type"],
                    str(task_info["subtasks_count"])
                )
            
            self.console.print(tasks_table)
        
        self.console.print()
    
    async def _cmd_model_info(self, args: List[str]) -> None:
        """显示大模型信息"""
        providers = self.message_generator.llm_interface.get_available_providers()
        
        if not providers:
            self._display_system_message("没有可用的大模型提供商", "red")
            return
        
        model_table = Table(title="🤖 大模型配置", show_header=True, header_style="bold magenta")
        model_table.add_column("提供商", style="cyan", width=15)
        model_table.add_column("模型", style="white", width=20)
        model_table.add_column("状态", style="green", width=10)
        model_table.add_column("配置", style="yellow")
        
        for provider_name in providers:
            info = self.message_generator.llm_interface.get_provider_info(provider_name)
            if info:
                status = "可用" if info.get("model") else "配置错误"
                config_info = f"温度:{info.get('temperature', 'N/A')} 最大令牌:{info.get('max_tokens', 'N/A')}"
                
                model_table.add_row(
                    provider_name,
                    info.get("model", "未配置"),
                    status,
                    config_info
                )
        
        self.console.print(model_table)
        self.console.print()
    
    async def _cmd_debug(self, args: List[str]) -> None:
        """切换调试模式"""
        self.show_system_info = not self.show_system_info
        status = "开启" if self.show_system_info else "关闭"
        self._display_system_message(f"调试模式已{status}", "green")
    
    async def _cmd_clear(self, args: List[str]) -> None:
        """清屏"""
        os.system('cls' if os.name == 'nt' else 'clear')
        self._show_welcome()
    
    async def _cmd_save(self, args: List[str]) -> None:
        """保存对话"""
        saved = await self.conversation_manager.save_conversation(self.current_user_id)
        if saved:
            self._display_system_message("对话已保存", "green")
        else:
            self._display_system_message("保存失败", "red")
    
    async def _cmd_force_timeout(self, args: List[str]) -> None:
        """强制触发超时检查"""
        result = await self.task_scheduler.force_timeout_check()
        
        if result["processed_timeouts"] > 0:
            self._display_system_message(f"处理了 {result['processed_timeouts']} 个超时对话", "green")
        else:
            self._display_system_message("没有发现超时对话", "yellow")
        
        if result["errors"]:
            for error in result["errors"]:
                self._display_system_message(f"错误: {error}", "red")
    
    async def _cmd_quit(self, args: List[str]) -> None:
        """退出系统"""
        self._display_system_message("正在保存数据并退出...")
        
        # 保存当前对话
        await self.conversation_manager.save_conversation(self.current_user_id)
        
        self.running = False
        self.console.print("[green]再见！感谢使用五个女博士销售数字人系统！[/green]")
    
    def handle_exit_signal(self, signum, frame):
        """处理退出信号"""
        self.console.print("\n[yellow]接收到退出信号，正在安全关闭...[/yellow]")
        self.running = False