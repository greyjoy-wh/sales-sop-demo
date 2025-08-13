"""
SOP管理器 - 负责解析和管理SOP流程
"""

import json
import asyncio
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re


@dataclass
class SubTask:
    """子任务数据类"""
    subject: str  # 子任务主题
    description: str  # 任务描述
    depends_on_reply: bool  # 依赖客户回复
    completion_criteria: str  # 完成标准
    message_generator: str  # 消息生成主体（TASK/SA）
    templates: List[str] = field(default_factory=list)  # 话术模板
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SubTask':
        """从字典创建子任务对象"""
        return cls(
            subject=data.get("子任务主题", ""),
            description=data.get("任务描述", ""),
            depends_on_reply=data.get("依赖客户回复", "") == "是",
            completion_criteria=data.get("完成标准", ""),
            message_generator=data.get("消息生成主体", "TASK"),
            templates=data.get("话术模板", [])
        )


@dataclass
class Task:
    """任务数据类"""
    id: str  # 任务ID
    trigger_type: str  # 触发类型（事件/顺序）
    trigger_condition: str  # 触发条件
    target_group: str  # 目标人群
    execution_time: str  # 执行时间
    subject: str  # 任务主题
    parent_task: str  # 父级任务
    depends_on_reply: bool  # 依赖客户回复
    max_wait_time: str  # 最长等待时间
    timeout_action: str  # 超时动作
    subtasks: List[SubTask] = field(default_factory=list)  # 子任务列表
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """从字典创建任务对象"""
        subtasks = []
        for subtask_data in data.get("子任务", []):
            subtasks.append(SubTask.from_dict(subtask_data))
        
        return cls(
            id=data.get("ID", ""),
            trigger_type=data.get("触发类型", ""),
            trigger_condition=data.get("触发条件", ""),
            target_group=data.get("目标人群", ""),
            execution_time=data.get("执行时间", ""),
            subject=data.get("任务主题", ""),
            parent_task=data.get("父级任务", ""),
            depends_on_reply=data.get("依赖客户回复", "") == "是",
            max_wait_time=data.get("最长等待时间", ""),
            timeout_action=data.get("超时动作", ""),
            subtasks=subtasks
        )
    
    def get_timeout_seconds(self) -> Optional[int]:
        """将等待时间字符串转换为秒数"""
        if not self.max_wait_time:
            return None
            
        time_str = self.max_wait_time.lower()
        
        # 解析各种时间格式
        patterns = {
            r'(\d+)天': lambda x: int(x) * 24 * 3600,
            r'(\d+)小时': lambda x: int(x) * 3600,
            r'(\d+)分钟': lambda x: int(x) * 60,
            r'(\d+)秒': lambda x: int(x),
            r'半天': lambda x: 12 * 3600,
            r'半小时': lambda x: 30 * 60,
            r'次日10点': lambda x: 24 * 3600  # 简化处理
        }
        
        for pattern, converter in patterns.items():
            match = re.search(pattern, time_str)
            if match:
                if match.groups():
                    return converter(match.group(1))
                else:
                    return converter(None)
        
        return None


@dataclass
class SOPConfig:
    """SOP配置数据类"""
    name: str  # SOP名称
    scope: Dict[str, Any]  # 适用范围
    valid_time: str  # 有效时间
    tasks: List[Task] = field(default_factory=list)  # 任务列表
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SOPConfig':
        """从字典创建SOP配置对象"""
        tasks = []
        for task_data in data.get("任务树", []):
            tasks.append(Task.from_dict(task_data))
        
        return cls(
            name=data.get("名称", ""),
            scope=data.get("适用范围", {}),
            valid_time=data.get("有效时间", ""),
            tasks=tasks
        )


class SOPManager:
    """SOP管理器"""
    
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.sop_config: Optional[SOPConfig] = None
        self.task_map: Dict[str, Task] = {}  # 任务ID到任务对象的映射
        self.logger = logging.getLogger(self.__class__.__name__)
    
    async def load_sop(self) -> bool:
        """加载SOP配置"""
        try:
            if not self.config_path.exists():
                self.logger.error(f"SOP配置文件不存在: {self.config_path}")
                return False
            
            with open(self.config_path, 'r', encoding='utf-8') as f:
                sop_data = json.load(f)
            
            self.sop_config = SOPConfig.from_dict(sop_data)
            
            # 构建任务映射
            self.task_map = {task.id: task for task in self.sop_config.tasks}
            
            self.logger.info(f"成功加载SOP配置: {self.sop_config.name}")
            self.logger.info(f"共加载 {len(self.sop_config.tasks)} 个任务")
            
            return True
            
        except Exception as e:
            self.logger.error(f"加载SOP配置失败: {e}")
            return False
    
    def get_task_by_id(self, task_id: str) -> Optional[Task]:
        """根据ID获取任务"""
        return self.task_map.get(task_id)
    
    def get_first_task(self) -> Optional[Task]:
        """获取第一个任务（通常是入口任务）"""
        if not self.sop_config or not self.sop_config.tasks:
            return None
        
        # 查找没有父级任务的任务作为第一个任务
        for task in self.sop_config.tasks:
            if not task.parent_task:
                return task
        
        # 如果所有任务都有父级，返回第一个任务
        return self.sop_config.tasks[0]
    
    def get_next_task(self, current_task_id: str) -> Optional[Task]:
        """获取下一个任务"""
        current_task = self.get_task_by_id(current_task_id)
        if not current_task:
            return None
        
        # 查找以当前任务为父级的任务
        for task in self.sop_config.tasks:
            if task.parent_task == current_task_id:
                return task
        
        return None
    
    def get_tasks_by_trigger(self, trigger_condition: str) -> List[Task]:
        """根据触发条件获取任务列表"""
        if not self.sop_config:
            return []
        
        matching_tasks = []
        for task in self.sop_config.tasks:
            if task.trigger_condition.lower() == trigger_condition.lower():
                matching_tasks.append(task)
        
        return matching_tasks
    
    def get_subtask_templates(self, task_id: str, subtask_index: int = 0) -> List[str]:
        """获取子任务的话术模板"""
        task = self.get_task_by_id(task_id)
        if not task or subtask_index >= len(task.subtasks):
            return []
        
        return task.subtasks[subtask_index].templates
    
    def analyze_customer_response(self, task_id: str, subtask_index: int, customer_message: str) -> Dict[str, Any]:
        """分析客户回复，判断是否满足任务完成条件"""
        task = self.get_task_by_id(task_id)
        if not task or subtask_index >= len(task.subtasks):
            return {"completed": False, "analysis": "任务或子任务不存在"}
        
        subtask = task.subtasks[subtask_index]
        analysis_result = {
            "completed": False,
            "analysis": "",
            "next_action": "continue",
            "extracted_info": {}
        }
        
        # 根据完成标准分析客户回复
        criteria = subtask.completion_criteria.lower()
        message_lower = customer_message.lower()
        
        if "订单号" in criteria and any(keyword in message_lower for keyword in ["订单", "单号", "编号"]):
            analysis_result["completed"] = True
            analysis_result["analysis"] = "客户提供了订单相关信息"
            analysis_result["extracted_info"]["order_info"] = customer_message
        
        elif "年龄" in criteria:
            # 提取年龄信息
            age_patterns = [r'(\d{1,2})岁', r'(\d{1,2})周岁', r'今年(\d{1,2})', r'芳龄(\d{1,2})']
            for pattern in age_patterns:
                match = re.search(pattern, customer_message)
                if match:
                    age = int(match.group(1))
                    if 10 <= age <= 100:  # 合理年龄范围
                        analysis_result["completed"] = True
                        analysis_result["analysis"] = f"客户提供了年龄信息: {age}岁"
                        analysis_result["extracted_info"]["age"] = age
                        break
        
        elif "皮肤问题" in criteria:
            skin_problems = ["暗沉", "暗黄", "色斑", "毛孔", "松弛", "皱纹", "痘坑", "痘印", "干燥", "缺水"]
            found_problems = [problem for problem in skin_problems if problem in customer_message]
            if found_problems:
                analysis_result["completed"] = True
                analysis_result["analysis"] = f"客户提到了皮肤问题: {', '.join(found_problems)}"
                analysis_result["extracted_info"]["skin_problems"] = found_problems
        
        elif "中奖商品" in criteria:
            products = ["益生菌", "胶原蛋白", "虾青素", "美白", "软糖"]
            found_products = [product for product in products if product in customer_message]
            if found_products:
                analysis_result["completed"] = True
                analysis_result["analysis"] = f"客户提到了产品: {', '.join(found_products)}"
                analysis_result["extracted_info"]["products"] = found_products
        
        # 如果没有明确的完成标准，且有客户回复，则认为基本完成
        if not analysis_result["completed"] and customer_message.strip():
            if subtask.depends_on_reply:
                analysis_result["completed"] = True
                analysis_result["analysis"] = "客户已回复，满足基本要求"
        
        return analysis_result
    
    def get_task_flow_info(self) -> Dict[str, Any]:
        """获取任务流程信息"""
        if not self.sop_config:
            return {}
        
        flow_info = {
            "total_tasks": len(self.sop_config.tasks),
            "task_tree": [],
            "entry_points": []
        }
        
        # 构建任务树结构
        for task in self.sop_config.tasks:
            task_info = {
                "id": task.id,
                "subject": task.subject,
                "trigger_type": task.trigger_type,
                "trigger_condition": task.trigger_condition,
                "parent_task": task.parent_task,
                "subtasks_count": len(task.subtasks),
                "depends_on_reply": task.depends_on_reply,
                "timeout_seconds": task.get_timeout_seconds()
            }
            flow_info["task_tree"].append(task_info)
            
            # 查找入口点任务
            if not task.parent_task or task.trigger_type == "事件":
                flow_info["entry_points"].append(task_info)
        
        return flow_info
    
    def validate_sop_config(self) -> List[str]:
        """验证SOP配置的完整性"""
        errors = []
        
        if not self.sop_config:
            errors.append("SOP配置未加载")
            return errors
        
        if not self.sop_config.tasks:
            errors.append("SOP配置中没有任务")
            return errors
        
        # 检查任务ID唯一性
        task_ids = [task.id for task in self.sop_config.tasks]
        if len(task_ids) != len(set(task_ids)):
            errors.append("存在重复的任务ID")
        
        # 检查父级任务引用
        for task in self.sop_config.tasks:
            if task.parent_task and task.parent_task not in task_ids:
                errors.append(f"任务 {task.id} 引用了不存在的父级任务 {task.parent_task}")
        
        # 检查入口任务
        entry_tasks = [task for task in self.sop_config.tasks if not task.parent_task]
        if not entry_tasks:
            errors.append("没有找到入口任务（无父级任务的任务）")
        
        # 检查子任务
        for task in self.sop_config.tasks:
            if not task.subtasks:
                errors.append(f"任务 {task.id} 没有子任务")
            
            for i, subtask in enumerate(task.subtasks):
                if not subtask.templates:
                    errors.append(f"任务 {task.id} 的子任务 {i+1} 没有话术模板")
        
        return errors