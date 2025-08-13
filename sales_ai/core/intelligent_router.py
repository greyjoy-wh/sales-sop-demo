"""
智能任务路由器 - 实现弱顺序跳转和任务目标检测
"""

import re
import logging
from typing import Dict, List, Optional, Set, Tuple, Any
from dataclasses import dataclass
from enum import Enum


class TaskGoalStatus(Enum):
    """任务目标状态"""
    NOT_STARTED = "not_started"     # 未开始
    IN_PROGRESS = "in_progress"     # 进行中
    COMPLETED = "completed"          # 已完成
    SKIPPED = "skipped"             # 已跳过
    NOT_REQUIRED = "not_required"   # 不需要执行


@dataclass
class TaskGoal:
    """任务目标定义"""
    goal_id: str                    # 目标ID
    description: str                 # 目标描述
    required_info: List[str]        # 需要收集的信息
    completion_keywords: List[str]   # 完成标志关键词
    validation_rule: Optional[str]   # 验证规则
    
    def is_completed(self, collected_info: Dict[str, Any]) -> bool:
        """检查目标是否已完成"""
        # 检查所有必需信息是否已收集
        for info in self.required_info:
            if info not in collected_info or not collected_info[info]:
                return False
        
        # 如果有验证规则，执行验证
        if self.validation_rule:
            try:
                # 这里可以实现更复杂的验证逻辑
                return eval(self.validation_rule, {"info": collected_info})
            except:
                return False
        
        return True


class IntelligentRouter:
    """智能任务路由器"""
    
    def __init__(self):
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 定义各任务的目标
        self.task_goals = {
            "1": TaskGoal(
                goal_id="welcome",
                description="获取客户基本信息和需求",
                required_info=["customer_type", "purchase_count"],
                completion_keywords=["第一次", "老客户", "复购", "新客户"],
                validation_rule=None
            ),
            "2": TaskGoal(
                goal_id="lottery",
                description="完成抽奖活动",
                required_info=["lottery_result"],
                completion_keywords=["抽中", "中奖", "益生菌", "胶原蛋白"],
                validation_rule=None
            ),
            "3": TaskGoal(
                goal_id="usage_guide",
                description="提供产品使用指导",
                required_info=["product_guided"],
                completion_keywords=["知道了", "明白", "了解"],
                validation_rule=None
            ),
            "4": TaskGoal(
                goal_id="metabolism_cycle",
                description="计算皮肤代谢周期",
                required_info=["age"],
                completion_keywords=["岁", "年龄"],
                validation_rule="'age' in info and info['age'] > 0"
            ),
            "5": TaskGoal(
                goal_id="skin_analysis",
                description="分析皮肤问题",
                required_info=["skin_problems"],
                completion_keywords=["暗沉", "毛孔", "皱纹", "干燥", "色斑", "痘痘"],
                validation_rule="'skin_problems' in info and len(info['skin_problems']) > 0"
            ),
            "6": TaskGoal(
                goal_id="urgency",
                description="建立购买紧迫感",
                required_info=["urgency_acknowledged"],
                completion_keywords=["知道", "明白", "了解", "嗯"],
                validation_rule=None
            ),
            "7": TaskGoal(
                goal_id="product_recommendation",
                description="推荐合适产品",
                required_info=["product_recommended"],
                completion_keywords=["经典肽", "升级肽", "虾青素", "胶原蛋白"],
                validation_rule=None
            ),
            "8": TaskGoal(
                goal_id="intention_confirm",
                description="确认购买意向",
                required_info=["purchase_intention"],
                completion_keywords=["想要", "考虑", "试试", "不需要", "再想想"],
                validation_rule=None
            ),
            "9": TaskGoal(
                goal_id="case_sharing",
                description="分享成功案例",
                required_info=["case_shared"],
                completion_keywords=["看到了", "不错", "效果"],
                validation_rule=None
            ),
            "10": TaskGoal(
                goal_id="pricing",
                description="说明价格和优惠",
                required_info=["price_informed"],
                completion_keywords=["多少钱", "价格", "优惠"],
                validation_rule=None
            )
        }
        
        # 任务依赖关系图
        self.task_dependencies = {
            "1": [],           # 入口任务，无依赖
            "2": [],           # 抽奖可独立执行
            "3": [],           # 使用指导可独立执行
            "4": [],           # 年龄可独立收集
            "5": [],           # 皮肤问题可独立收集
            "6": ["5"],        # 危机感需要先知道问题
            "7": ["5"],        # 推荐需要知道问题
            "8": ["7"],        # 确认意向需要先推荐
            "9": ["7"],        # 案例分享需要先推荐
            "10": []           # 价格可随时说明
        }
        
        # 跳转规则优先级
        self.jump_rules = [
            {
                "priority": 1,
                "keywords": ["多少钱", "价格", "贵不贵", "优惠", "便宜"],
                "target": "10",
                "description": "价格敏感直接跳到价格说明"
            },
            {
                "priority": 2,
                "keywords": ["老客户", "复购", "第二次", "又来了", "之前买过"],
                "target": "7",
                "description": "老客户直接跳到产品推荐"
            },
            {
                "priority": 3,
                "keywords": ["皮肤", "暗沉", "毛孔", "皱纹", "干燥", "色斑", "痘"],
                "target": "5",
                "description": "提及皮肤问题跳到分析"
            },
            {
                "priority": 4,
                "keywords": ["胶原蛋白", "虾青素", "升级肽", "经典肽", "产品"],
                "target": "7",
                "description": "询问产品跳到推荐"
            },
            {
                "priority": 5,
                "keywords": ["效果", "案例", "有用吗", "真的吗"],
                "target": "9",
                "description": "关心效果跳到案例分享"
            }
        ]
        
        # 已完成的任务目标缓存
        self.completed_goals: Set[str] = set()
        
        # 收集的信息
        self.collected_info: Dict[str, Any] = {}
    
    def analyze_message_intent(self, message: str) -> Dict[str, Any]:
        """分析消息意图和提取信息"""
        intent = {
            "keywords_matched": [],
            "info_extracted": {},
            "suggested_action": None,
            "confidence": 0.0
        }
        
        message_lower = message.lower()
        
        # 提取年龄信息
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
        
        # 识别产品相关
        products = ["胶原蛋白", "虾青素", "益生菌", "升级肽", "经典肽"]
        for product in products:
            if product in message:
                intent["keywords_matched"].append(product)
                if "products_mentioned" not in intent["info_extracted"]:
                    intent["info_extracted"]["products_mentioned"] = []
                intent["info_extracted"]["products_mentioned"].append(product)
        
        # 计算置信度
        intent["confidence"] = min(1.0, len(intent["keywords_matched"]) * 0.2 + 
                                  len(intent["info_extracted"]) * 0.3)
        
        return intent
    
    def check_goal_completion(self, task_id: str) -> TaskGoalStatus:
        """检查任务目标是否已完成"""
        if task_id not in self.task_goals:
            return TaskGoalStatus.NOT_REQUIRED
        
        goal = self.task_goals[task_id]
        
        # 检查是否已标记为完成
        if goal.goal_id in self.completed_goals:
            return TaskGoalStatus.COMPLETED
        
        # 检查是否满足完成条件
        if goal.is_completed(self.collected_info):
            self.completed_goals.add(goal.goal_id)
            return TaskGoalStatus.COMPLETED
        
        # 检查是否有部分进展
        partial_complete = False
        for info in goal.required_info:
            if info in self.collected_info:
                partial_complete = True
                break
        
        if partial_complete:
            return TaskGoalStatus.IN_PROGRESS
        
        return TaskGoalStatus.NOT_STARTED
    
    def should_skip_task(self, task_id: str, user_message: str = "") -> bool:
        """判断是否应该跳过任务"""
        # 检查任务目标是否已完成
        goal_status = self.check_goal_completion(task_id)
        if goal_status == TaskGoalStatus.COMPLETED:
            self.logger.info(f"任务 {task_id} 目标已完成，跳过执行")
            return True
        
        # 检查依赖任务是否满足
        dependencies = self.task_dependencies.get(task_id, [])
        for dep_task in dependencies:
            dep_status = self.check_goal_completion(dep_task)
            if dep_status not in [TaskGoalStatus.COMPLETED, TaskGoalStatus.NOT_REQUIRED]:
                self.logger.info(f"任务 {task_id} 的依赖任务 {dep_task} 未完成")
                # 依赖未满足，但不一定跳过，可能需要先执行依赖任务
                return False
        
        # 特定任务的跳过逻辑
        if task_id == "2":  # 抽奖活动
            if self.collected_info.get("customer_type") == "returning":
                self.logger.info("老客户跳过抽奖活动")
                return True
        
        if task_id == "3":  # 使用指导
            if self.collected_info.get("customer_type") == "returning":
                self.logger.info("老客户跳过使用指导")
                return True
        
        if task_id == "4":  # 年龄收集
            if "age" in self.collected_info:
                self.logger.info("已知年龄，跳过年龄收集")
                return True
        
        if task_id == "6":  # 危机感营造
            if user_message and any(word in user_message for word in ["知道", "了解", "明白", "着急"]):
                self.logger.info("客户已有认知，跳过危机感营造")
                return True
        
        return False
    
    def find_next_task(self, current_task_id: str, user_message: str, 
                       available_tasks: List[str]) -> Optional[str]:
        """智能寻找下一个应该执行的任务"""
        # 分析用户消息意图
        intent = self.analyze_message_intent(user_message)
        
        # 1. 检查是否有强制跳转规则触发
        for rule in self.jump_rules:
            if any(keyword in user_message.lower() for keyword in rule["keywords"]):
                target_task = rule["target"]
                if target_task in available_tasks:
                    # 检查目标任务是否已完成
                    if not self.should_skip_task(target_task, user_message):
                        self.logger.info(f"触发跳转规则: {rule['description']}")
                        return target_task
        
        # 2. 找出所有未完成的必要任务
        uncompleted_tasks = []
        for task_id in available_tasks:
            status = self.check_goal_completion(task_id)
            if status in [TaskGoalStatus.NOT_STARTED, TaskGoalStatus.IN_PROGRESS]:
                if not self.should_skip_task(task_id, user_message):
                    uncompleted_tasks.append(task_id)
        
        if not uncompleted_tasks:
            # 所有任务都完成了，跳到结束任务
            if "10" in available_tasks:
                return "10"
            return None
        
        # 3. 根据优先级选择任务
        # 优先处理已经开始的任务
        for task_id in uncompleted_tasks:
            if self.check_goal_completion(task_id) == TaskGoalStatus.IN_PROGRESS:
                return task_id
        
        # 4. 根据收集的信息智能选择
        # 如果已知皮肤问题，优先处理产品推荐
        if "skin_problems" in self.collected_info and "7" in uncompleted_tasks:
            return "7"
        
        # 如果是老客户，跳过前期任务
        if self.collected_info.get("customer_type") == "returning":
            # 优先推荐产品
            if "7" in uncompleted_tasks:
                return "7"
            # 或者直接价格
            if "10" in uncompleted_tasks:
                return "10"
        
        # 5. 默认选择列表中第一个未完成的任务
        return uncompleted_tasks[0] if uncompleted_tasks else None
    
    def get_task_completion_summary(self) -> Dict[str, Any]:
        """获取任务完成情况摘要"""
        summary = {
            "completed_goals": list(self.completed_goals),
            "collected_info": self.collected_info.copy(),
            "task_statuses": {}
        }
        
        for task_id, goal in self.task_goals.items():
            status = self.check_goal_completion(task_id)
            summary["task_statuses"][task_id] = {
                "goal": goal.description,
                "status": status.value,
                "required_info": goal.required_info,
                "has_info": [info for info in goal.required_info if info in self.collected_info]
            }
        
        return summary
    
    def update_from_conversation(self, conversation_state: Any) -> None:
        """从对话状态更新路由器信息"""
        # 更新收集的信息
        if hasattr(conversation_state, 'user_profile'):
            profile = conversation_state.user_profile
            if profile.age:
                self.collected_info["age"] = profile.age
            if profile.skin_problems:
                self.collected_info["skin_problems"] = profile.skin_problems
            if hasattr(profile, 'customer_type'):
                self.collected_info["customer_type"] = profile.customer_type
            if hasattr(profile, 'products_mentioned'):
                self.collected_info["products_mentioned"] = profile.products_mentioned
        
        # 更新已完成的目标
        if hasattr(conversation_state, 'completed_tasks'):
            for task_id in conversation_state.completed_tasks:
                if task_id in self.task_goals:
                    self.completed_goals.add(self.task_goals[task_id].goal_id)
    
    def suggest_response_strategy(self, task_id: str) -> Dict[str, Any]:
        """建议响应策略"""
        strategy = {
            "approach": "standard",
            "focus_points": [],
            "skip_sections": [],
            "personalization": {}
        }
        
        # 根据已收集信息调整策略
        if self.collected_info.get("customer_type") == "returning":
            strategy["approach"] = "fast_track"
            strategy["skip_sections"] = ["basic_intro", "lottery", "usage_guide"]
            strategy["focus_points"] = ["new_products", "upgrade_benefits"]
        
        if "age" in self.collected_info:
            age = self.collected_info["age"]
            strategy["personalization"]["metabolism_cycle"] = age + 10
            strategy["skip_sections"].append("age_collection")
        
        if "skin_problems" in self.collected_info:
            problems = self.collected_info["skin_problems"]
            strategy["focus_points"].extend(problems)
            strategy["personalization"]["targeted_solutions"] = problems
        
        # 根据任务调整
        if task_id == "7":  # 产品推荐
            if "skin_problems" in self.collected_info:
                strategy["approach"] = "problem_solving"
            else:
                strategy["approach"] = "general_benefits"
        
        if task_id == "10":  # 价格说明
            if self.collected_info.get("price_sensitive"):
                strategy["approach"] = "value_emphasis"
                strategy["focus_points"] = ["discounts", "cost_effectiveness"]
        
        return strategy