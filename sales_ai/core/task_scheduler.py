"""
任务调度器 - 负责处理超时检查、任务触发和系统调度
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from .sop_manager import SOPManager
from .conversation_state import ConversationStateManager, ConversationState, ConversationStatus
from .message_generator import MessageGenerator


class SchedulerTaskType(Enum):
    """调度器任务类型"""
    TIMEOUT_CHECK = "timeout_check"           # 超时检查
    CONVERSATION_CLEANUP = "conversation_cleanup"  # 对话清理
    DATA_BACKUP = "data_backup"               # 数据备份
    SYSTEM_MAINTENANCE = "system_maintenance" # 系统维护
    CUSTOM = "custom"                         # 自定义任务


@dataclass
class ScheduledTask:
    """调度任务"""
    task_id: str
    task_type: SchedulerTaskType
    interval_seconds: int
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    enabled: bool = True
    handler: Optional[Callable] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.next_run is None:
            self.next_run = datetime.now() + timedelta(seconds=self.interval_seconds)
    
    def should_run(self) -> bool:
        """检查是否应该运行"""
        if not self.enabled:
            return False
        return datetime.now() >= self.next_run
    
    def mark_run(self) -> None:
        """标记任务已运行"""
        now = datetime.now()
        self.last_run = now
        self.next_run = now + timedelta(seconds=self.interval_seconds)


class TaskScheduler:
    """任务调度器"""
    
    def __init__(self, sop_manager: SOPManager, conversation_manager: ConversationStateManager,
                 message_generator: MessageGenerator):
        self.sop_manager = sop_manager
        self.conversation_manager = conversation_manager
        self.message_generator = message_generator
        self.logger = logging.getLogger(self.__class__.__name__)
        
        # 调度器状态
        self.running = False
        self.tasks: Dict[str, ScheduledTask] = {}
        self.scheduler_task: Optional[asyncio.Task] = None
        
        # 回调函数
        self.timeout_callbacks: List[Callable[[str, str], None]] = []
        
        # 统计信息
        self.stats = {
            "total_timeouts_handled": 0,
            "total_conversations_cleaned": 0,
            "total_scheduled_runs": 0,
            "last_maintenance": None
        }
        
        # 初始化默认任务
        self._setup_default_tasks()
    
    def _setup_default_tasks(self) -> None:
        """设置默认调度任务"""
        # 超时检查任务 - 每30秒检查一次
        self.add_task(
            task_id="timeout_check",
            task_type=SchedulerTaskType.TIMEOUT_CHECK,
            interval_seconds=30,
            handler=self._handle_timeout_check
        )
        
        # 对话清理任务 - 每小时清理一次
        self.add_task(
            task_id="conversation_cleanup",
            task_type=SchedulerTaskType.CONVERSATION_CLEANUP,
            interval_seconds=3600,  # 1小时
            handler=self._handle_conversation_cleanup
        )
        
        # 数据备份任务 - 每6小时备份一次
        self.add_task(
            task_id="data_backup",
            task_type=SchedulerTaskType.DATA_BACKUP,
            interval_seconds=21600,  # 6小时
            handler=self._handle_data_backup
        )
        
        # 系统维护任务 - 每天运行一次
        self.add_task(
            task_id="system_maintenance",
            task_type=SchedulerTaskType.SYSTEM_MAINTENANCE,
            interval_seconds=86400,  # 24小时
            handler=self._handle_system_maintenance
        )
    
    def add_task(self, task_id: str, task_type: SchedulerTaskType, interval_seconds: int,
                 handler: Optional[Callable] = None, enabled: bool = True, **metadata) -> None:
        """添加调度任务"""
        task = ScheduledTask(
            task_id=task_id,
            task_type=task_type,
            interval_seconds=interval_seconds,
            handler=handler,
            enabled=enabled,
            metadata=metadata
        )
        
        self.tasks[task_id] = task
        self.logger.info(f"添加调度任务: {task_id} (间隔: {interval_seconds}秒)")
    
    def remove_task(self, task_id: str) -> bool:
        """移除调度任务"""
        if task_id in self.tasks:
            del self.tasks[task_id]
            self.logger.info(f"移除调度任务: {task_id}")
            return True
        return False
    
    def enable_task(self, task_id: str) -> bool:
        """启用任务"""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = True
            return True
        return False
    
    def disable_task(self, task_id: str) -> bool:
        """禁用任务"""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = False
            return True
        return False
    
    async def start(self) -> None:
        """启动调度器"""
        if self.running:
            self.logger.warning("调度器已经在运行")
            return
        
        self.running = True
        self.scheduler_task = asyncio.create_task(self._scheduler_loop())
        self.logger.info("任务调度器已启动")
    
    async def stop(self) -> None:
        """停止调度器"""
        if not self.running:
            return
        
        self.running = False
        
        if self.scheduler_task:
            self.scheduler_task.cancel()
            try:
                await self.scheduler_task
            except asyncio.CancelledError:
                pass
        
        self.logger.info("任务调度器已停止")
    
    async def _scheduler_loop(self) -> None:
        """调度器主循环"""
        self.logger.info("调度器主循环已启动")
        
        while self.running:
            try:
                await self._check_and_run_tasks()
                await asyncio.sleep(10)  # 每10秒检查一次
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"调度器循环异常: {e}")
                await asyncio.sleep(30)  # 异常时等待30秒
    
    async def _check_and_run_tasks(self) -> None:
        """检查并运行应该执行的任务"""
        for task in self.tasks.values():
            if task.should_run():
                try:
                    self.logger.debug(f"执行调度任务: {task.task_id}")
                    await self._run_task(task)
                    task.mark_run()
                    self.stats["total_scheduled_runs"] += 1
                    
                except Exception as e:
                    self.logger.error(f"执行任务失败 {task.task_id}: {e}")
    
    async def _run_task(self, task: ScheduledTask) -> None:
        """运行单个任务"""
        if task.handler:
            if asyncio.iscoroutinefunction(task.handler):
                await task.handler()
            else:
                task.handler()
        else:
            self.logger.warning(f"任务 {task.task_id} 没有处理器")
    
    async def _handle_timeout_check(self) -> None:
        """处理超时检查"""
        try:
            timeout_conversations = self.conversation_manager.get_timeout_conversations()
            
            for conversation in timeout_conversations:
                await self._process_timeout_conversation(conversation)
            
            if timeout_conversations:
                self.logger.info(f"处理了 {len(timeout_conversations)} 个超时对话")
                
        except Exception as e:
            self.logger.error(f"超时检查失败: {e}")
    
    async def _process_timeout_conversation(self, conversation: ConversationState) -> None:
        """处理单个超时对话"""
        try:
            # 生成超时跟进消息
            timeout_message = await self.message_generator.handle_timeout(conversation.user_id)
            
            if timeout_message:
                # 调用回调函数通知UI或其他组件
                for callback in self.timeout_callbacks:
                    try:
                        callback(conversation.user_id, timeout_message)
                    except Exception as e:
                        self.logger.error(f"超时回调失败: {e}")
                
                self.stats["total_timeouts_handled"] += 1
                self.logger.debug(f"处理用户超时: {conversation.user_id}")
            
        except Exception as e:
            self.logger.error(f"处理超时对话失败 {conversation.user_id}: {e}")
    
    async def _handle_conversation_cleanup(self) -> None:
        """处理对话清理"""
        try:
            # 清理7天前的旧对话
            cleaned_count = self.conversation_manager.cleanup_old_conversations(days=7)
            
            if cleaned_count > 0:
                self.stats["total_conversations_cleaned"] += cleaned_count
                self.logger.info(f"清理了 {cleaned_count} 个旧对话记录")
                
        except Exception as e:
            self.logger.error(f"对话清理失败: {e}")
    
    async def _handle_data_backup(self) -> None:
        """处理数据备份"""
        try:
            # 保存所有对话状态
            saved_count = await self.conversation_manager.save_all_conversations()
            self.logger.info(f"备份了 {saved_count} 个对话状态")
            
        except Exception as e:
            self.logger.error(f"数据备份失败: {e}")
    
    async def _handle_system_maintenance(self) -> None:
        """处理系统维护"""
        try:
            # 更新统计信息
            self.stats["last_maintenance"] = datetime.now()
            
            # 检查系统健康状态
            health_status = await self._check_system_health()
            
            if not health_status["healthy"]:
                self.logger.warning(f"系统健康检查发现问题: {health_status['issues']}")
            
            self.logger.info("系统维护完成")
            
        except Exception as e:
            self.logger.error(f"系统维护失败: {e}")
    
    async def _check_system_health(self) -> Dict[str, Any]:
        """检查系统健康状态"""
        health_status = {
            "healthy": True,
            "issues": [],
            "checks": {}
        }
        
        try:
            # 检查SOP配置
            if not self.sop_manager.sop_config:
                health_status["healthy"] = False
                health_status["issues"].append("SOP配置未加载")
            else:
                errors = self.sop_manager.validate_sop_config()
                if errors:
                    health_status["healthy"] = False
                    health_status["issues"].extend(errors)
            
            # 检查大模型接口
            if not self.message_generator.llm_interface.providers:
                health_status["healthy"] = False
                health_status["issues"].append("没有可用的大模型提供商")
            
            # 检查对话管理器
            stats = self.conversation_manager.get_manager_stats()
            health_status["checks"]["conversation_manager"] = stats
            
            # 检查调度器任务
            enabled_tasks = sum(1 for task in self.tasks.values() if task.enabled)
            health_status["checks"]["scheduler_tasks"] = {
                "total_tasks": len(self.tasks),
                "enabled_tasks": enabled_tasks,
                "running": self.running
            }
            
        except Exception as e:
            health_status["healthy"] = False
            health_status["issues"].append(f"健康检查异常: {str(e)}")
        
        return health_status
    
    def add_timeout_callback(self, callback: Callable[[str, str], None]) -> None:
        """添加超时回调函数"""
        self.timeout_callbacks.append(callback)
    
    def remove_timeout_callback(self, callback: Callable[[str, str], None]) -> None:
        """移除超时回调函数"""
        if callback in self.timeout_callbacks:
            self.timeout_callbacks.remove(callback)
    
    async def trigger_task_immediately(self, task_id: str) -> bool:
        """立即触发指定任务"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        if not task.enabled:
            return False
        
        try:
            await self._run_task(task)
            task.mark_run()
            self.logger.info(f"手动触发任务完成: {task_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"手动触发任务失败 {task_id}: {e}")
            return False
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        if task_id not in self.tasks:
            return None
        
        task = self.tasks[task_id]
        return {
            "task_id": task.task_id,
            "task_type": task.task_type.value,
            "interval_seconds": task.interval_seconds,
            "enabled": task.enabled,
            "last_run": task.last_run.isoformat() if task.last_run else None,
            "next_run": task.next_run.isoformat() if task.next_run else None,
            "metadata": task.metadata
        }
    
    def get_all_tasks_status(self) -> List[Dict[str, Any]]:
        """获取所有任务状态"""
        return [self.get_task_status(task_id) for task_id in self.tasks.keys()]
    
    def get_scheduler_stats(self) -> Dict[str, Any]:
        """获取调度器统计信息"""
        return {
            "running": self.running,
            "total_tasks": len(self.tasks),
            "enabled_tasks": sum(1 for task in self.tasks.values() if task.enabled),
            "stats": self.stats,
            "uptime_seconds": (datetime.now() - self.stats.get("start_time", datetime.now())).total_seconds() if self.running else 0
        }
    
    async def force_timeout_check(self) -> Dict[str, Any]:
        """强制执行超时检查"""
        result = {
            "processed_timeouts": 0,
            "errors": []
        }
        
        try:
            timeout_conversations = self.conversation_manager.get_timeout_conversations()
            
            for conversation in timeout_conversations:
                try:
                    await self._process_timeout_conversation(conversation)
                    result["processed_timeouts"] += 1
                except Exception as e:
                    result["errors"].append(f"用户 {conversation.user_id}: {str(e)}")
            
            self.logger.info(f"强制超时检查完成，处理了 {result['processed_timeouts']} 个超时对话")
            
        except Exception as e:
            result["errors"].append(f"强制超时检查失败: {str(e)}")
        
        return result
    
    async def emergency_stop(self) -> None:
        """紧急停止调度器"""
        self.logger.warning("执行紧急停止")
        self.running = False
        
        if self.scheduler_task:
            self.scheduler_task.cancel()
        
        # 保存所有对话状态
        try:
            await self.conversation_manager.save_all_conversations()
            self.logger.info("紧急停止时已保存所有对话状态")
        except Exception as e:
            self.logger.error(f"紧急停止时保存对话状态失败: {e}")
    
    def update_task_interval(self, task_id: str, new_interval_seconds: int) -> bool:
        """更新任务执行间隔"""
        if task_id not in self.tasks:
            return False
        
        task = self.tasks[task_id]
        task.interval_seconds = new_interval_seconds
        
        # 重新计算下次运行时间
        if task.last_run:
            task.next_run = task.last_run + timedelta(seconds=new_interval_seconds)
        else:
            task.next_run = datetime.now() + timedelta(seconds=new_interval_seconds)
        
        self.logger.info(f"更新任务 {task_id} 执行间隔为 {new_interval_seconds} 秒")
        return True