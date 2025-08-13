#!/usr/bin/env python3
"""
销售数字人简化演示版本
直接运行，不依赖复杂的模块导入
"""

import asyncio
import sys
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

# 安装并导入rich
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.table import Table
except ImportError:
    print("正在安装 rich 库...")
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "rich"])
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.prompt import Prompt
    from rich.table import Table

console = Console()

class TaskGoalStatus(Enum):
    """任务目标状态"""
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress" 
    COMPLETED = "completed"
    SKIPPED = "skipped"

@dataclass
class TaskGoal:
    """任务目标定义"""
    goal_id: str
    description: str
    required_info: List[str]
    completion_keywords: List[str]
    
    def is_completed(self, collected_info: Dict[str, Any]) -> bool:
        """检查目标是否已完成"""
        for info in self.required_info:
            if info not in collected_info or not collected_info[info]:
                return False
        return True

class SimpleIntelligentRouter:
    """简化的智能路由器"""
    
    def __init__(self):
        # 定义各任务的目标
        self.task_goals = {
            "1": TaskGoal("welcome", "获取客户基本信息和需求", ["customer_type"], ["第一次", "老客户", "复购"]),
            "2": TaskGoal("lottery", "完成抽奖活动", ["lottery_result"], ["抽中", "中奖", "益生菌", "胶原蛋白"]),
            "3": TaskGoal("usage_guide", "提供产品使用指导", ["product_guided"], ["知道了", "明白", "了解"]),
            "4": TaskGoal("metabolism_cycle", "计算皮肤代谢周期", ["age"], ["岁", "年龄"]),
            "5": TaskGoal("skin_analysis", "分析皮肤问题", ["skin_problems"], ["暗沉", "毛孔", "皱纹", "干燥"]),
            "6": TaskGoal("urgency", "建立购买紧迫感", ["urgency_acknowledged"], ["知道", "明白", "了解"]),
            "7": TaskGoal("product_recommendation", "推荐合适产品", ["product_recommended"], ["经典肽", "升级肽", "虾青素"]),
            "8": TaskGoal("intention_confirm", "确认购买意向", ["purchase_intention"], ["想要", "考虑", "试试"]),
            "9": TaskGoal("case_sharing", "分享成功案例", ["case_shared"], ["看到了", "不错", "效果"]),
            "10": TaskGoal("pricing", "说明价格和优惠", ["price_informed"], ["多少钱", "价格", "优惠"])
        }
        
        # 跳转规则
        self.jump_rules = [
            {"priority": 1, "keywords": ["多少钱", "价格", "贵不贵", "优惠", "便宜"], "target": "10", "description": "价格敏感直接跳到价格说明"},
            {"priority": 2, "keywords": ["老客户", "复购", "第二次", "又来了", "之前买过"], "target": "7", "description": "老客户直接跳到产品推荐"},
            {"priority": 3, "keywords": ["皮肤", "暗沉", "毛孔", "皱纹", "干燥", "色斑", "痘"], "target": "5", "description": "提及皮肤问题跳到分析"},
            {"priority": 4, "keywords": ["胶原蛋白", "虾青素", "升级肽", "经典肽", "产品"], "target": "7", "description": "询问产品跳到推荐"},
        ]
        
        # 状态
        self.completed_goals = set()
        self.collected_info = {}
    
    def analyze_message_intent(self, message: str) -> Dict[str, Any]:
        """分析消息意图和提取信息"""
        intent = {"keywords_matched": [], "info_extracted": {}, "confidence": 0.0}
        
        message_lower = message.lower()
        
        # 提取年龄信息
        import re
        age_patterns = [r'(\d{1,2})岁', r'今年(\d{1,2})', r'芳龄(\d{1,2})']
        for pattern in age_patterns:
            match = re.search(pattern, message)
            if match:
                age = int(match.group(1))
                if 10 <= age <= 100:
                    intent["info_extracted"]["age"] = age
                    self.collected_info["age"] = age
                    break
        
        # 提取皮肤问题
        skin_problems = ["暗沉", "色斑", "毛孔", "皱纹", "干燥", "痘痘", "敏感", "油腻"]
        found_problems = []
        for problem in skin_problems:
            if problem in message:
                found_problems.append(problem)
                intent["keywords_matched"].append(problem)
        
        if found_problems:
            intent["info_extracted"]["skin_problems"] = found_problems
            self.collected_info["skin_problems"] = found_problems
        
        # 识别客户类型
        if any(word in message_lower for word in ["第一次", "新客户", "刚买"]):
            intent["info_extracted"]["customer_type"] = "new"
            self.collected_info["customer_type"] = "new"
        elif any(word in message_lower for word in ["老客户", "复购", "又来了", "之前买过"]):
            intent["info_extracted"]["customer_type"] = "returning"
            self.collected_info["customer_type"] = "returning"
        
        # 计算置信度
        intent["confidence"] = min(1.0, len(intent["keywords_matched"]) * 0.2 + len(intent["info_extracted"]) * 0.3)
        
        return intent
    
    def check_goal_completion(self, task_id: str) -> TaskGoalStatus:
        """检查任务目标是否已完成"""
        if task_id not in self.task_goals:
            return TaskGoalStatus.NOT_STARTED
        
        goal = self.task_goals[task_id]
        
        if goal.goal_id in self.completed_goals:
            return TaskGoalStatus.COMPLETED
        
        if goal.is_completed(self.collected_info):
            self.completed_goals.add(goal.goal_id)
            return TaskGoalStatus.COMPLETED
        
        # 检查是否有部分进展
        for info in goal.required_info:
            if info in self.collected_info:
                return TaskGoalStatus.IN_PROGRESS
        
        return TaskGoalStatus.NOT_STARTED
    
    def find_next_task(self, current_task_id: str, user_message: str) -> Optional[str]:
        """智能寻找下一个应该执行的任务"""
        # 检查跳转规则
        for rule in self.jump_rules:
            if any(keyword in user_message.lower() for keyword in rule["keywords"]):
                target_task = rule["target"]
                if self.check_goal_completion(target_task) != TaskGoalStatus.COMPLETED:
                    console.print(f"🎯 触发跳转: {rule['description']}", style="dim green")
                    return target_task
        
        # 找出所有未完成的必要任务
        for task_id in ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]:
            status = self.check_goal_completion(task_id)
            if status in [TaskGoalStatus.NOT_STARTED, TaskGoalStatus.IN_PROGRESS]:
                if not self.should_skip_task(task_id, user_message):
                    return task_id
        
        return "10"  # 默认跳到价格说明
    
    def should_skip_task(self, task_id: str, user_message: str = "") -> bool:
        """判断是否应该跳过任务"""
        # 检查任务目标是否已完成
        if self.check_goal_completion(task_id) == TaskGoalStatus.COMPLETED:
            return True
        
        # 特定任务的跳过逻辑
        if task_id == "2" and self.collected_info.get("customer_type") == "returning":  # 老客户跳过抽奖
            return True
        if task_id == "3" and self.collected_info.get("customer_type") == "returning":  # 老客户跳过使用指导
            return True
        if task_id == "4" and "age" in self.collected_info:  # 已知年龄跳过收集
            return True
        
        return False

class SimpleLLMGenerator:
    """简化的消息生成器"""
    
    def __init__(self, router: SimpleIntelligentRouter):
        self.router = router
        
        # 任务话术模板
        self.task_templates = {
            "1": [
                "您好！欢迎来到五个女博士！我是您的专属美肤顾问小美🎈 很高兴为您服务！请问您是第几次购买我们家产品呢？",
                "欢迎加入五个女博士！我是专业美肤顾问✨ 请问您想了解护肤方案还是有特定的皮肤问题需要解决呢？"
            ],
            "2": [
                "太好了！作为新客户，您可以参与我们的100%中奖活动！🎁 扫码即可抽取专属福利，有胶原蛋白肽和益生菌等好礼等您~",
                "恭喜您！新客户专享抽奖活动开始啦！🎉 100%中奖率，快来试试手气吧~"
            ],
            "3": [
                "让我为您详细介绍产品的正确使用方法，确保您获得最佳效果💫 我们的胶原蛋白肽最好在空腹时服用，这样吸收效果更好~",
                "使用方法很重要哦！建议每天早上空腹服用1-2包，配合温水，坚持使用效果会越来越明显的💕"
            ],
            "4": [
                "为了给您更精准的护肤建议，方便告诉我您的年龄吗？我来帮您计算皮肤代谢周期📊",
                "年龄信息有助于我为您定制个性化方案，能告诉我您多大了吗？不同年龄段的护理重点不一样呢~"
            ],
            "5": [
                "我了解您提到的皮肤问题💙 让我为您详细分析原因和解决方案。您的皮肤问题主要是胶原蛋白流失导致的~",
                "针对您的皮肤状况，我有专业的建议给您🌟 这些问题其实很常见，通过科学的护理是可以改善的！"
            ],
            "6": [
                "要告诉您一个重要信息：25岁后胶原蛋白每年流失1-1.5%，40岁后流失得更快⚡ 所以及时补充很关键！",
                "时间不等人呢！皮肤的黄金修复期有限，错过了想恢复会更困难。现在开始护理还来得及💪"
            ],
            "7": [
                "根据您的情况，我推荐您使用升级版胶原蛋白肽✨ 它的分子更小，吸收率比普通版本提高30%，特别适合您这个年龄段！",
                "我为您精选了最适合的产品组合：胶原蛋白肽+虾青素🌺 内调外养，解决您的皮肤问题效果最佳！"
            ],
            "8": [
                "您对我推荐的产品感兴趣吗？需要我详细介绍一下功效和使用方法吗？💭",
                "根据您的情况，这套方案真的很适合您！要不要先试一个周期看看效果？"
            ],
            "9": [
                "给您分享一个真实案例：我有位客户和您情况相似，使用3个月后皮肤明显提亮了，毛孔也变小了！📸 她现在特别感谢当时的选择~",
                "很多客户都反馈效果很好呢！有位28岁的客户用了2个月，同事都说她变年轻了💕 坚持使用真的会有惊喜！"
            ],
            "10": [
                "关于价格，作为VIP客户您可以享受专属优惠💰 比平台便宜20-40%！现在下单还有额外赠品，性价比超高的~",
                "我来为您计算一下：日常护肤品一套也要几千，但效果有限。我们的产品有临床验证，性价比其实更高！而且现在有优惠活动~"
            ]
        }
    
    def generate_response(self, task_id: str, user_message: str) -> str:
        """生成任务响应"""
        import random
        
        # 获取任务模板
        if task_id in self.task_templates:
            base_response = random.choice(self.task_templates[task_id])
        else:
            base_response = "我明白您的意思😊 让我为您详细解答一下~"
        
        # 根据收集的信息个性化回复
        if "age" in self.router.collected_info:
            age = self.router.collected_info["age"]
            base_response = base_response.replace("您这个年龄段", f"您{age}岁这个年龄段")
            if "代谢周期" in base_response:
                cycle = age + 10
                base_response += f"\n\n根据您{age}岁的年龄，皮肤代谢周期大约是{cycle}天，建议连续使用{cycle}天以上看效果哦！"
        
        if "skin_problems" in self.router.collected_info:
            problems = self.router.collected_info["skin_problems"]
            if problems and task_id in ["5", "7"]:
                base_response += f"\n\n针对您的{', '.join(problems)}问题，我的专业建议是要内调外养，补充胶原蛋白是最有效的方法！"
        
        if self.router.collected_info.get("customer_type") == "returning" and task_id == "7":
            base_response = "欢迎老客户回来！😊 这次我给您推荐升级版产品，效果比之前的更好，而且有老客户专属优惠！"
        
        return base_response

class SalesAISimpleDemo:
    """简化版销售AI演示"""
    
    def __init__(self):
        self.console = Console()
        self.router = SimpleIntelligentRouter()
        self.generator = SimpleLLMGenerator(self.router)
        self.current_task = "1"
        self.execution_history = []
        self.skipped_tasks = []
        
        # 设置日志
        logging.basicConfig(level=logging.WARNING, format='%(levelname)s - %(message)s')
    
    def show_welcome(self):
        """显示欢迎界面"""
        welcome_text = Text.assemble(
            ("🌟 五个女博士销售数字人 - 简化演示版", "bold magenta"),
            ("\n\n"),
            ("💡 核心功能:", "bold cyan"),
            ("\n"),
            ("  🎯 智能SOP流程引导", "green"),
            ("\n"),
            ("  🧠 弱顺序跳转优化", "green"),
            ("\n"),
            ("  💬 智能对话管理", "green"),
            ("\n"),
            ("  🎨 个性化回复生成", "green"),
            ("\n\n"),
            ("🗣️  试试这些对话:", "bold yellow"),
            ("\n"),
            ("  • '你好，第一次购买'", "dim"),
            ("\n"),
            ("  • '我是老客户，想看新产品'", "dim"),
            ("\n"),
            ("  • '产品多少钱？有优惠吗？'", "dim"),
            ("\n"),
            ("  • '我28岁，皮肤暗沉毛孔粗大'", "dim"),
            ("\n\n"),
            ("⚡ 命令: help(帮助) | status(状态) | reset(重置) | exit(退出)", "dim")
        )
        
        panel = Panel(
            welcome_text,
            title="[bold blue]🎉 销售数字人演示[/bold blue]",
            border_style="blue",
            padding=(1, 2)
        )
        
        self.console.print(panel)
    
    def show_status(self):
        """显示当前状态"""
        status_table = Table(title="📊 系统状态", show_header=True, header_style="bold green")
        status_table.add_column("项目", style="bold cyan", width=20)
        status_table.add_column("状态", style="white", width=30)
        
        status_table.add_row("当前任务", f"任务{self.current_task}")
        status_table.add_row("完成目标", f"{len(self.router.completed_goals)}/10")
        status_table.add_row("已执行任务", f"{len(self.execution_history)} 个")
        status_table.add_row("跳过任务", f"{len(self.skipped_tasks)} 个")
        
        if self.skipped_tasks:
            efficiency = len(self.skipped_tasks) / 10 * 100
            status_table.add_row("效率提升", f"{efficiency:.0f}%")
        
        # 显示收集信息
        if self.router.collected_info:
            info_items = []
            for k, v in self.router.collected_info.items():
                if k == "age":
                    info_items.append(f"年龄: {v}岁")
                elif k == "skin_problems":
                    info_items.append(f"皮肤问题: {', '.join(v)}")
                elif k == "customer_type":
                    info_items.append(f"客户类型: {'老客户' if v == 'returning' else '新客户'}")
            
            if info_items:
                status_table.add_row("收集信息", " | ".join(info_items))
        
        self.console.print(status_table)
        
        # 显示任务进度
        task_status = []
        for i in range(1, 11):
            task_id = str(i)
            status = self.router.check_goal_completion(task_id)
            if task_id in self.execution_history:
                task_status.append(f"{task_id}✅")
            elif task_id in self.skipped_tasks:
                task_status.append(f"{task_id}⏭️")
            elif task_id == self.current_task:
                task_status.append(f"{task_id}🔄")
            else:
                task_status.append(f"{task_id}⭕")
        
        progress_panel = Panel(
            " → ".join(task_status),
            title="[bold blue]任务进度[/bold blue]",
            border_style="blue"
        )
        self.console.print(progress_panel)
    
    async def process_message(self, user_message: str) -> str:
        """处理用户消息"""
        # 分析用户意图
        intent = self.router.analyze_message_intent(user_message)
        
        # 检查当前任务是否应该跳过
        if self.router.should_skip_task(self.current_task, user_message):
            self.skipped_tasks.append(self.current_task)
            console.print(f"⏭️  跳过任务{self.current_task}", style="dim yellow")
        
        # 查找下一个任务
        next_task = self.router.find_next_task(self.current_task, user_message)
        
        if next_task and next_task != self.current_task:
            # 检查是否跳过了中间任务
            current_num = int(self.current_task)
            next_num = int(next_task)
            if next_num > current_num + 1:
                for i in range(current_num + 1, next_num):
                    skip_task = str(i)
                    if skip_task not in self.skipped_tasks:
                        self.skipped_tasks.append(skip_task)
                        console.print(f"⏭️  智能跳过任务{skip_task}", style="dim yellow")
            
            self.current_task = next_task
            if self.current_task not in self.execution_history:
                self.execution_history.append(self.current_task)
        
        # 生成回复
        response = self.generator.generate_response(self.current_task, user_message)
        
        return response
    
    async def chat_loop(self):
        """聊天主循环"""
        # AI 自我介绍
        intro = """您好！欢迎来到五个女博士！我是您的专属美肤顾问小美🎈

我会根据您的情况智能调整对话流程，为您提供最高效的服务体验！

请问您是第几次购买我们家产品？想了解哪方面的信息呢？💕"""
        
        ai_panel = Panel(
            intro,
            title="[bold green]🤖 AI美肤顾问 小美[/bold green]",
            border_style="green",
            padding=(1, 1)
        )
        self.console.print(ai_panel)
        
        while True:
            try:
                # 获取用户输入
                user_input = Prompt.ask("\n[bold cyan]您[/bold cyan]", default="")
                
                # 处理命令
                if user_input.lower() in ['exit', 'quit', '退出']:
                    self.console.print("👋 谢谢使用，再见！", style="bold blue")
                    break
                elif user_input.lower() in ['help', '帮助']:
                    self.console.print("💡 试试说：'你好' | '我是老客户' | '多少钱' | '皮肤暗沉'", style="cyan")
                    continue
                elif user_input.lower() in ['status', '状态']:
                    self.show_status()
                    continue
                elif user_input.lower() in ['reset', '重置']:
                    self.__init__()
                    self.console.print("✅ 对话已重置", style="green")
                    continue
                
                if not user_input.strip():
                    continue
                
                # 处理消息
                with console.status("🤔 AI思考中...", spinner="dots"):
                    response = await self.process_message(user_input)
                
                # 显示AI回复
                ai_panel = Panel(
                    response,
                    title="[bold green]🤖 AI美肤顾问 小美[/bold green]",
                    border_style="green",
                    padding=(1, 1)
                )
                self.console.print(ai_panel)
                
                # 显示效率提升信息
                if self.skipped_tasks:
                    efficiency = len(self.skipped_tasks) / 10 * 100
                    if efficiency > 0:
                        self.console.print(f"💡 智能跳转为您节省了 {efficiency:.0f}% 的时间！", style="dim green")
                
            except KeyboardInterrupt:
                self.console.print("\n👋 程序被用户中断，再见！", style="yellow")
                break
            except Exception as e:
                self.console.print(f"❌ 处理消息出错: {e}", style="red")
    
    async def run(self):
        """运行演示"""
        self.show_welcome()
        await self.chat_loop()

async def main():
    """主函数"""
    demo = SalesAISimpleDemo()
    await demo.run()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n👋 程序被用户中断", style="yellow")
    except Exception as e:
        console.print(f"❌ 程序运行失败: {e}", style="bold red")