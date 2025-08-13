"""
对话状态管理器 - 负责管理用户对话状态和历史记录
"""

import json
import asyncio
import logging
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
import uuid


class ConversationStatus(Enum):
    """对话状态枚举"""
    ACTIVE = "active"           # 活跃中
    WAITING = "waiting"         # 等待客户回复
    TIMEOUT = "timeout"         # 超时
    COMPLETED = "completed"     # 已完成
    PAUSED = "paused"          # 暂停
    ERROR = "error"            # 错误状态


class MessageType(Enum):
    """消息类型枚举"""
    USER = "user"              # 用户消息
    ASSISTANT = "assistant"    # AI助手消息
    SYSTEM = "system"          # 系统消息
    EVENT = "event"           # 事件消息


@dataclass
class Message:
    """消息数据类"""
    id: str                    # 消息ID
    type: MessageType          # 消息类型
    content: str               # 消息内容
    timestamp: datetime        # 时间戳
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['type'] = self.type.value
        data['timestamp'] = self.timestamp.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Message':
        """从字典创建消息对象"""
        return cls(
            id=data['id'],
            type=MessageType(data['type']),
            content=data['content'],
            timestamp=datetime.fromisoformat(data['timestamp']),
            metadata=data.get('metadata', {})
        )


@dataclass
class TaskProgress:
    """任务进度数据类"""
    task_id: str               # 当前任务ID
    subtask_index: int         # 当前子任务索引
    status: ConversationStatus # 任务状态
    start_time: datetime       # 开始时间
    last_activity: datetime    # 最后活动时间
    timeout_at: Optional[datetime] = None  # 超时时间
    retry_count: int = 0       # 重试次数
    extracted_data: Dict[str, Any] = field(default_factory=dict)  # 提取的数据
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['status'] = self.status.value
        data['start_time'] = self.start_time.isoformat()
        data['last_activity'] = self.last_activity.isoformat()
        if self.timeout_at:
            data['timeout_at'] = self.timeout_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskProgress':
        """从字典创建任务进度对象"""
        timeout_at = None
        if data.get('timeout_at'):
            timeout_at = datetime.fromisoformat(data['timeout_at'])
        
        return cls(
            task_id=data['task_id'],
            subtask_index=data['subtask_index'],
            status=ConversationStatus(data['status']),
            start_time=datetime.fromisoformat(data['start_time']),
            last_activity=datetime.fromisoformat(data['last_activity']),
            timeout_at=timeout_at,
            retry_count=data.get('retry_count', 0),
            extracted_data=data.get('extracted_data', {})
        )


@dataclass
class UserProfile:
    """用户档案数据类"""
    user_id: str               # 用户ID
    name: str = ""             # 用户姓名
    age: Optional[int] = None  # 年龄
    phone: str = ""            # 手机号
    order_number: str = ""     # 订单号
    skin_problems: List[str] = field(default_factory=list)  # 皮肤问题
    product_preferences: List[str] = field(default_factory=list)  # 产品偏好
    purchase_history: List[str] = field(default_factory=list)  # 购买历史
    additional_info: Dict[str, Any] = field(default_factory=dict)  # 额外信息
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data['created_at'] = self.created_at.isoformat()
        data['updated_at'] = self.updated_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UserProfile':
        """从字典创建用户档案对象"""
        return cls(
            user_id=data['user_id'],
            name=data.get('name', ''),
            age=data.get('age'),
            phone=data.get('phone', ''),
            order_number=data.get('order_number', ''),
            skin_problems=data.get('skin_problems', []),
            product_preferences=data.get('product_preferences', []),
            purchase_history=data.get('purchase_history', []),
            additional_info=data.get('additional_info', {}),
            created_at=datetime.fromisoformat(data.get('created_at', datetime.now().isoformat())),
            updated_at=datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        )


class ConversationState:
    """单个对话状态"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.conversation_id = str(uuid.uuid4())
        self.messages: List[Message] = []
        self.user_profile = UserProfile(user_id=user_id)
        self.current_task: Optional[TaskProgress] = None
        self.task_history: List[TaskProgress] = []
        self.status = ConversationStatus.ACTIVE
        self.created_at = datetime.now()
        self.updated_at = datetime.now()
        self.metadata: Dict[str, Any] = {}
        
        self.logger = logging.getLogger(f"{self.__class__.__name__}_{user_id}")
    
    def add_message(self, message_type: MessageType, content: str, metadata: Dict[str, Any] = None) -> Message:
        """添加消息到对话历史"""
        message = Message(
            id=str(uuid.uuid4()),
            type=message_type,
            content=content,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )
        
        self.messages.append(message)
        self.updated_at = datetime.now()
        
        self.logger.debug(f"添加消息: {message_type.value} - {content[:50]}...")
        return message
    
    def get_recent_messages(self, count: int = 10) -> List[Message]:
        """获取最近的消息"""
        return self.messages[-count:] if self.messages else []
    
    def get_conversation_context(self, max_messages: int = 20) -> str:
        """获取对话上下文字符串"""
        recent_messages = self.get_recent_messages(max_messages)
        context_lines = []
        
        for message in recent_messages:
            if message.type == MessageType.USER:
                context_lines.append(f"客户: {message.content}")
            elif message.type == MessageType.ASSISTANT:
                context_lines.append(f"顾问: {message.content}")
            elif message.type == MessageType.SYSTEM:
                context_lines.append(f"系统: {message.content}")
        
        return "\n".join(context_lines)
    
    def start_task(self, task_id: str, timeout_seconds: Optional[int] = None) -> TaskProgress:
        """开始新任务"""
        now = datetime.now()
        timeout_at = None
        if timeout_seconds:
            timeout_at = now + timedelta(seconds=timeout_seconds)
        
        # 结束当前任务
        if self.current_task:
            self.current_task.status = ConversationStatus.COMPLETED
            self.task_history.append(self.current_task)
        
        # 开始新任务
        self.current_task = TaskProgress(
            task_id=task_id,
            subtask_index=0,
            status=ConversationStatus.ACTIVE,
            start_time=now,
            last_activity=now,
            timeout_at=timeout_at
        )
        
        self.status = ConversationStatus.ACTIVE
        self.updated_at = now
        
        self.logger.info(f"开始任务: {task_id}")
        return self.current_task
    
    def update_task_progress(self, subtask_index: Optional[int] = None, 
                           extracted_data: Dict[str, Any] = None,
                           status: Optional[ConversationStatus] = None) -> bool:
        """更新任务进度"""
        if not self.current_task:
            return False
        
        now = datetime.now()
        
        if subtask_index is not None:
            self.current_task.subtask_index = subtask_index
        
        if extracted_data:
            self.current_task.extracted_data.update(extracted_data)
            # 同时更新用户档案
            self.update_user_profile(extracted_data)
        
        if status:
            self.current_task.status = status
            self.status = status
        
        self.current_task.last_activity = now
        self.updated_at = now
        
        self.logger.debug(f"更新任务进度: {self.current_task.task_id} - 子任务 {self.current_task.subtask_index}")
        return True
    
    def complete_task(self) -> bool:
        """完成当前任务"""
        if not self.current_task:
            return False
        
        self.current_task.status = ConversationStatus.COMPLETED
        self.task_history.append(self.current_task)
        self.current_task = None
        self.status = ConversationStatus.ACTIVE
        self.updated_at = datetime.now()
        
        self.logger.info("任务已完成")
        return True
    
    def set_timeout(self) -> bool:
        """设置当前任务为超时状态"""
        if not self.current_task:
            return False
        
        self.current_task.status = ConversationStatus.TIMEOUT
        self.current_task.retry_count += 1
        self.status = ConversationStatus.TIMEOUT
        self.updated_at = datetime.now()
        
        self.logger.warning(f"任务超时: {self.current_task.task_id}")
        return True
    
    def update_user_profile(self, data: Dict[str, Any]) -> None:
        """更新用户档案"""
        profile_updated = False
        
        if 'age' in data and isinstance(data['age'], int):
            self.user_profile.age = data['age']
            profile_updated = True
        
        if 'order_info' in data:
            self.user_profile.order_number = str(data['order_info'])
            profile_updated = True
        
        if 'skin_problems' in data and isinstance(data['skin_problems'], list):
            for problem in data['skin_problems']:
                if problem not in self.user_profile.skin_problems:
                    self.user_profile.skin_problems.append(problem)
                    profile_updated = True
        
        if 'products' in data and isinstance(data['products'], list):
            for product in data['products']:
                if product not in self.user_profile.product_preferences:
                    self.user_profile.product_preferences.append(product)
                    profile_updated = True
        
        if 'phone' in data:
            self.user_profile.phone = str(data['phone'])
            profile_updated = True
        
        if 'name' in data:
            self.user_profile.name = str(data['name'])
            profile_updated = True
        
        if profile_updated:
            self.user_profile.updated_at = datetime.now()
            self.logger.debug("用户档案已更新")
    
    def is_timeout(self) -> bool:
        """检查当前任务是否超时"""
        if not self.current_task or not self.current_task.timeout_at:
            return False
        
        return datetime.now() > self.current_task.timeout_at
    
    def get_conversation_summary(self) -> Dict[str, Any]:
        """获取对话摘要"""
        return {
            "conversation_id": self.conversation_id,
            "user_id": self.user_id,
            "status": self.status.value,
            "message_count": len(self.messages),
            "current_task": self.current_task.task_id if self.current_task else None,
            "current_subtask": self.current_task.subtask_index if self.current_task else None,
            "task_history_count": len(self.task_history),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "user_profile": {
                "name": self.user_profile.name,
                "age": self.user_profile.age,
                "skin_problems": self.user_profile.skin_problems,
                "product_preferences": self.user_profile.product_preferences
            }
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典用于序列化"""
        return {
            "conversation_id": self.conversation_id,
            "user_id": self.user_id,
            "messages": [msg.to_dict() for msg in self.messages],
            "user_profile": self.user_profile.to_dict(),
            "current_task": self.current_task.to_dict() if self.current_task else None,
            "task_history": [task.to_dict() for task in self.task_history],
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationState':
        """从字典创建对话状态对象"""
        instance = cls(data['user_id'])
        instance.conversation_id = data['conversation_id']
        
        # 恢复消息
        instance.messages = [Message.from_dict(msg_data) for msg_data in data.get('messages', [])]
        
        # 恢复用户档案
        if 'user_profile' in data:
            instance.user_profile = UserProfile.from_dict(data['user_profile'])
        
        # 恢复当前任务
        if data.get('current_task'):
            instance.current_task = TaskProgress.from_dict(data['current_task'])
        
        # 恢复任务历史
        instance.task_history = [TaskProgress.from_dict(task_data) for task_data in data.get('task_history', [])]
        
        # 恢复其他属性
        instance.status = ConversationStatus(data.get('status', ConversationStatus.ACTIVE.value))
        instance.created_at = datetime.fromisoformat(data['created_at'])
        instance.updated_at = datetime.fromisoformat(data['updated_at'])
        instance.metadata = data.get('metadata', {})
        
        return instance


class ConversationStateManager:
    """对话状态管理器"""
    
    def __init__(self, data_dir: Optional[Path] = None):
        from config.settings import CONVERSATION_DATA_DIR
        self.data_dir = data_dir or CONVERSATION_DATA_DIR
        self.conversations: Dict[str, ConversationState] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 确保数据目录存在
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def get_or_create_conversation(self, user_id: str) -> ConversationState:
        """获取或创建对话状态"""
        if user_id not in self.conversations:
            # 尝试从文件恢复
            conversation_file = self.data_dir / f"{user_id}.json"
            if conversation_file.exists():
                try:
                    with open(conversation_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    self.conversations[user_id] = ConversationState.from_dict(data)
                    self.logger.info(f"恢复用户 {user_id} 的对话状态")
                except Exception as e:
                    self.logger.error(f"恢复对话状态失败: {e}")
                    self.conversations[user_id] = ConversationState(user_id)
            else:
                self.conversations[user_id] = ConversationState(user_id)
                self.logger.info(f"创建新的对话状态: {user_id}")
        
        return self.conversations[user_id]
    
    async def save_conversation(self, user_id: str) -> bool:
        """保存对话状态到文件"""
        if user_id not in self.conversations:
            return False
        
        try:
            conversation_file = self.data_dir / f"{user_id}.json"
            data = self.conversations[user_id].to_dict()
            
            with open(conversation_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            self.logger.debug(f"保存对话状态: {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"保存对话状态失败: {e}")
            return False
    
    async def save_all_conversations(self) -> int:
        """保存所有对话状态"""
        saved_count = 0
        for user_id in self.conversations:
            if await self.save_conversation(user_id):
                saved_count += 1
        
        self.logger.info(f"保存了 {saved_count} 个对话状态")
        return saved_count
    
    def get_active_conversations(self) -> List[ConversationState]:
        """获取所有活跃的对话"""
        return [conv for conv in self.conversations.values() 
                if conv.status == ConversationStatus.ACTIVE]
    
    def get_timeout_conversations(self) -> List[ConversationState]:
        """获取所有超时的对话"""
        timeout_conversations = []
        for conversation in self.conversations.values():
            if conversation.is_timeout():
                timeout_conversations.append(conversation)
        
        return timeout_conversations
    
    def cleanup_old_conversations(self, days: int = 7) -> int:
        """清理旧的对话记录"""
        cutoff_date = datetime.now() - timedelta(days=days)
        cleaned_count = 0
        
        to_remove = []
        for user_id, conversation in self.conversations.items():
            if conversation.updated_at < cutoff_date:
                to_remove.append(user_id)
        
        for user_id in to_remove:
            # 删除内存中的对话
            del self.conversations[user_id]
            
            # 删除文件
            conversation_file = self.data_dir / f"{user_id}.json"
            if conversation_file.exists():
                conversation_file.unlink()
            
            cleaned_count += 1
        
        self.logger.info(f"清理了 {cleaned_count} 个旧对话记录")
        return cleaned_count
    
    def get_manager_stats(self) -> Dict[str, Any]:
        """获取管理器统计信息"""
        stats = {
            "total_conversations": len(self.conversations),
            "active_conversations": len(self.get_active_conversations()),
            "timeout_conversations": len(self.get_timeout_conversations()),
            "data_directory": str(self.data_dir),
            "conversation_files": len(list(self.data_dir.glob("*.json")))
        }
        
        # 按状态分组统计
        status_counts = {}
        for conversation in self.conversations.values():
            status = conversation.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
        
        stats["status_distribution"] = status_counts
        return stats