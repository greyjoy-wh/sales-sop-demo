"""
增强版SOP管理器 - 支持弱顺序跳转和智能路由
"""

import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime

from .sop_manager import SOPManager, Task, SubTask, SOPConfig
from .intelligent_router import IntelligentRouter, TaskGoalStatus


@dataclass
class AdvancedTask(Task):
    """增强版任务类"""
    可选执行: bool = True                           # 是否可选执行
    跳转条件: Dict[str, Any] = field(default_factory=dict)  # 跳转条件配置
    触发类型: str = "顺序"                          # 触发类型：顺序/条件/核心/结束
    
    def is_optional(self) -> bool:
        """判断任务是否可选"""
        return self.可选执行
    
    def is_core_task(self) -> bool:
        """判断是否为核心任务（必须执行）"""
        return self.触发类型 in ["核心", "结束"] or not self.可选执行
    
    def get_allowed_jumps(self) -> List[str]:
        """获取允许跳转的目标节点"""
        if not self.跳转条件:
            return []
        return self.跳转条件.get("目标节点", [])
    
    def should_skip(self, conditions: Dict[str, Any]) -> bool:
        """根据条件判断是否应该跳过"""
        if not self.跳转条件:
            return False
        
        skip_conditions = self.跳转条件.get("跳过条件", [])
        if not skip_conditions:
            return False
        
        # 检查跳过条件
        for condition in skip_conditions:
            if isinstance(condition, str):
                # 简单字符串匹配
                if condition in str(conditions.get("user_message", "")):
                    return True
                if condition == conditions.get("customer_type"):
                    return True
            elif isinstance(condition, dict):
                # 复杂条件判断
                # 这里可以实现更复杂的条件逻辑
                pass
        
        return False


class AdvancedSOPManager(SOPManager):
    """增强版SOP管理器"""
    
    def __init__(self, config_path: Path):
        super().__init__(config_path)
        self.router = IntelligentRouter()
        self.execution_history: List[str] = []  # 执行历史
        self.skipped_tasks: List[str] = []      # 跳过的任务
        
    async def load_sop(self) -> bool:
        """加载增强版SOP配置"""
        try:
            if not self.config_path.exists():
                self.logger.error(f"SOP配置文件不存在: {self.config_path}")
                return False
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                sop_data = json.load(f)
            
            # 解析增强版配置
            self.sop_config = self._parse_advanced_config(sop_data)
            
            # 构建任务映射
            self.task_map = {task.id: task for task in self.sop_config.tasks}
            
            # 初始化路由器
            self._initialize_router(sop_data)
            
            self.logger.info(f"成功加载增强版SOP配置: {self.sop_config.name}")
            self.logger.info(f"共加载 {len(self.sop_config.tasks)} 个任务")
            self.logger.info(f"流程模式: {sop_data.get('流程配置', {}).get('执行模式', '顺序')}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"加载增强版SOP配置失败: {e}")
            return False
    
    def _parse_advanced_config(self, data: Dict[str, Any]) -> SOPConfig:
        """解析增强版配置"""
        tasks = []
        for task_data in data.get("任务树", []):
            # 解析子任务
            subtasks = []
            for subtask_data in task_data.get("子任务", []):
                subtasks.append(SubTask.from_dict(subtask_data))
            
            # 创建增强版任务
            task = AdvancedTask(
                id=task_data.get("ID", ""),
                trigger_type=task_data.get("触发类型", "顺序"),
                trigger_condition=task_data.get("触发条件", ""),
                target_group=task_data.get("目标人群", ""),
                execution_time=task_data.get("执行时间", ""),
                subject=task_data.get("任务主题", ""),
                parent_task=task_data.get("父级任务", ""),
                depends_on_reply=task_data.get("依赖客户回复", "") == "是",
                max_wait_time=task_data.get("最长等待时间", ""),
                timeout_action=task_data.get("超时动作", ""),
                subtasks=subtasks,
                可选执行=task_data.get("可选执行", True),
                跳转条件=task_data.get("跳转条件", {})
            )
            tasks.append(task)
        
        return SOPConfig(
            name=data.get("名称", ""),
            scope=data.get("适用范围", {}),
            valid_time=data.get("有效时间", ""),
            tasks=tasks
        )
    
    def _initialize_router(self, sop_data: Dict[str, Any]) -> None:
        """初始化路由器"""
        # 设置流程配置
        flow_config = sop_data.get("流程配置", {})
        self.execution_mode = flow_config.get("执行模式", "顺序")
        self.allow_jumps = flow_config.get("允许跳转", False)
        self.smart_routing = flow_config.get("智能路由", False)
        self.minimum_required_tasks = flow_config.get("最小必要节点", [])
        
        # 加载跳转规则
        jump_rules = sop_data.get("跳转规则", [])
        if jump_rules:
            self.router.jump_rules = []
            for rule in jump_rules:
                self.router.jump_rules.append({
                    "priority": len(self.router.jump_rules) + 1,
                    "keywords": rule.get("条件", {}).get("触发词", []),
                    "target": rule.get("条件", {}).get("到节点", ""),
                    "description": rule.get("描述", "")
                })
    
    def get_next_task_intelligent(self, current_task_id: str, 
                                 user_message: str = "",
                                 conversation_state: Any = None) -> Optional[Task]:
        """智能获取下一个任务（支持弱顺序跳转）"""
        
        # 更新路由器状态
        if conversation_state:
            self.router.update_from_conversation(conversation_state)
        
        # 分析用户消息
        if user_message:
            intent = self.router.analyze_message_intent(user_message)
            self.logger.debug(f"消息意图分析: {intent}")
        
        # 获取可用任务列表
        available_tasks = self._get_available_tasks(current_task_id)
        
        # 如果不支持跳转，使用传统顺序模式
        if not self.allow_jumps:
            return self.get_next_task(current_task_id)
        
        # 智能路由选择下一个任务
        next_task_id = self.router.find_next_task(
            current_task_id, 
            user_message, 
            available_tasks
        )
        
        if next_task_id:
            # 记录执行历史
            self.execution_history.append(next_task_id)
            
            # 检查是否跳过了中间任务
            self._check_skipped_tasks(current_task_id, next_task_id)
            
            return self.get_task_by_id(next_task_id)
        
        return None
    
    def _get_available_tasks(self, current_task_id: str) -> List[str]:
        """获取当前可用的任务列表"""
        available = []
        
        # 1. 添加直接子任务
        for task in self.sop_config.tasks:
            if task.parent_task == current_task_id:
                available.append(task.id)
        
        # 2. 添加可跳转的任务
        current_task = self.get_task_by_id(current_task_id)
        if current_task and isinstance(current_task, AdvancedTask):
            jump_targets = current_task.get_allowed_jumps()
            available.extend(jump_targets)
        
        # 3. 添加条件触发的任务
        for task in self.sop_config.tasks:
            if isinstance(task, AdvancedTask):
                if task.触发类型 == "条件":
                    # 检查触发条件是否满足
                    if self._check_trigger_condition(task):
                        available.append(task.id)
        
        # 4. 添加核心任务和结束任务
        for task in self.sop_config.tasks:
            if isinstance(task, AdvancedTask):
                if task.is_core_task() and task.id not in available:
                    available.append(task.id)
        
        # 去重并排序
        available = list(set(available))
        available.sort(key=lambda x: int(x) if x.isdigit() else 999)
        
        return available
    
    def _check_trigger_condition(self, task: AdvancedTask) -> bool:
        """检查任务触发条件是否满足"""
        if not task.trigger_condition:
            return False
        
        # 这里可以实现更复杂的条件检查逻辑
        # 例如检查是否提到了特定关键词
        condition = task.trigger_condition.lower()
        
        # 检查路由器中收集的信息
        if "皮肤问题" in condition and "skin_problems" in self.router.collected_info:
            return True
        
        if "老客户" in condition and self.router.collected_info.get("customer_type") == "returning":
            return True
        
        return False
    
    def _check_skipped_tasks(self, from_task: str, to_task: str) -> None:
        """检查并记录跳过的任务"""
        try:
            from_idx = int(from_task) if from_task else 0
            to_idx = int(to_task)
            
            # 记录跳过的任务
            if to_idx > from_idx + 1:
                for i in range(from_idx + 1, to_idx):
                    task_id = str(i)
                    if task_id not in self.skipped_tasks:
                        task = self.get_task_by_id(task_id)
                        if task:
                            # 检查是否真的应该跳过
                            if self.router.should_skip_task(task_id):
                                self.skipped_tasks.append(task_id)
                                self.logger.info(f"跳过任务 {task_id}: {task.subject}")
                            elif isinstance(task, AdvancedTask) and task.is_optional():
                                self.skipped_tasks.append(task_id)
                                self.logger.info(f"跳过可选任务 {task_id}: {task.subject}")
        except ValueError:
            # 任务ID不是数字，无法判断顺序
            pass
    
    def should_execute_task(self, task_id: str, user_message: str = "") -> bool:
        """判断任务是否应该执行"""
        task = self.get_task_by_id(task_id)
        if not task:
            return False
        
        # 检查任务目标是否已完成
        goal_status = self.router.check_goal_completion(task_id)
        if goal_status == TaskGoalStatus.COMPLETED:
            self.logger.info(f"任务 {task_id} 目标已完成，无需执行")
            return False
        
        # 检查是否应该跳过
        if self.router.should_skip_task(task_id, user_message):
            return False
        
        # 检查是否为核心任务
        if isinstance(task, AdvancedTask):
            if task.is_core_task():
                return True  # 核心任务必须执行
            
            # 检查跳过条件
            conditions = {
                "user_message": user_message,
                "customer_type": self.router.collected_info.get("customer_type")
            }
            if task.should_skip(conditions):
                return False
        
        return True
    
    def get_execution_summary(self) -> Dict[str, Any]:
        """获取执行摘要"""
        summary = {
            "execution_mode": self.execution_mode,
            "executed_tasks": self.execution_history,
            "skipped_tasks": self.skipped_tasks,
            "task_completion": self.router.get_task_completion_summary(),
            "collected_info": self.router.collected_info,
            "completed_goals": list(self.router.completed_goals)
        }
        
        # 计算执行效率
        total_tasks = len(self.sop_config.tasks)
        executed = len(self.execution_history)
        skipped = len(self.skipped_tasks)
        
        summary["efficiency"] = {
            "total_tasks": total_tasks,
            "executed": executed,
            "skipped": skipped,
            "efficiency_rate": f"{(skipped / total_tasks * 100):.1f}%" if total_tasks > 0 else "0%"
        }
        
        return summary
    
    def suggest_next_action(self, current_task_id: str, user_message: str) -> Dict[str, Any]:
        """建议下一步行动"""
        suggestion = {
            "next_task": None,
            "reason": "",
            "strategy": {},
            "alternative_paths": []
        }
        
        # 获取下一个任务
        next_task = self.get_next_task_intelligent(current_task_id, user_message)
        
        if next_task:
            suggestion["next_task"] = next_task.id
            
            # 判断跳转原因
            if next_task.id in self.skipped_tasks:
                suggestion["reason"] = "智能跳转到更合适的任务"
            elif int(next_task.id) > int(current_task_id) + 1:
                suggestion["reason"] = f"跳过了 {int(next_task.id) - int(current_task_id) - 1} 个任务"
            else:
                suggestion["reason"] = "正常流程推进"
            
            # 获取响应策略
            suggestion["strategy"] = self.router.suggest_response_strategy(next_task.id)
            
            # 提供替代路径
            available_tasks = self._get_available_tasks(current_task_id)
            for task_id in available_tasks[:3]:  # 最多提供3个替代选项
                if task_id != next_task.id:
                    task = self.get_task_by_id(task_id)
                    if task:
                        suggestion["alternative_paths"].append({
                            "task_id": task_id,
                            "subject": task.subject,
                            "reason": self._get_task_selection_reason(task_id)
                        })
        
        return suggestion
    
    def _get_task_selection_reason(self, task_id: str) -> str:
        """获取选择任务的原因"""
        goal_status = self.router.check_goal_completion(task_id)
        
        if goal_status == TaskGoalStatus.COMPLETED:
            return "目标已完成"
        elif goal_status == TaskGoalStatus.IN_PROGRESS:
            return "正在进行中"
        elif goal_status == TaskGoalStatus.NOT_STARTED:
            return "尚未开始"
        
        task = self.get_task_by_id(task_id)
        if task and isinstance(task, AdvancedTask):
            if task.is_core_task():
                return "核心任务"
            elif task.is_optional():
                return "可选任务"
        
        return "常规任务"