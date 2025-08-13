"""
SOP管理器测试
"""

import pytest
import asyncio
import json
import tempfile
from pathlib import Path

from sales_ai.core.sop_manager import SOPManager, Task, SubTask, SOPConfig


@pytest.fixture
def sample_sop_data():
    """测试用的SOP数据"""
    return {
        "名称": "测试SOP",
        "适用范围": {
            "是否适用所有销售": "否",
            "适用销售范围": ["test_user"]
        },
        "有效时间": "3天",
        "任务树": [
            {
                "ID": "1",
                "触发类型": "事件",
                "触发条件": "添加好友",
                "任务主题": "欢迎语测试",
                "父级任务": "",
                "依赖客户回复": "是",
                "最长等待时间": "1小时",
                "超时动作": "继续",
                "子任务": [
                    {
                        "子任务主题": "发送欢迎消息",
                        "任务描述": "发送欢迎消息给新客户",
                        "依赖客户回复": "是",
                        "完成标准": "客户回复任意消息",
                        "消息生成主体": "TASK",
                        "话术模板": ["欢迎您！请问有什么可以帮助您的吗？"]
                    }
                ]
            },
            {
                "ID": "2",
                "触发类型": "顺序",
                "触发条件": "",
                "任务主题": "产品介绍",
                "父级任务": "1",
                "依赖客户回复": "否",
                "最长等待时间": "",
                "超时动作": "",
                "子任务": [
                    {
                        "子任务主题": "介绍产品特点",
                        "任务描述": "介绍主要产品特点",
                        "依赖客户回复": "否",
                        "完成标准": "",
                        "消息生成主体": "TASK",
                        "话术模板": ["我们的产品具有以下特点..."]
                    }
                ]
            }
        ]
    }


@pytest.fixture
async def sop_manager(sample_sop_data):
    """创建SOP管理器实例"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(sample_sop_data, f, ensure_ascii=False, indent=2)
        config_path = Path(f.name)
    
    manager = SOPManager(config_path)
    await manager.load_sop()
    
    yield manager
    
    # 清理
    config_path.unlink()


class TestSOPManager:
    """SOP管理器测试类"""
    
    @pytest.mark.asyncio
    async def test_load_sop_success(self, sop_manager):
        """测试成功加载SOP配置"""
        assert sop_manager.sop_config is not None
        assert sop_manager.sop_config.name == "测试SOP"
        assert len(sop_manager.sop_config.tasks) == 2
        assert len(sop_manager.task_map) == 2
    
    @pytest.mark.asyncio
    async def test_load_sop_file_not_exists(self):
        """测试加载不存在的SOP文件"""
        manager = SOPManager(Path("nonexistent.json"))
        result = await manager.load_sop()
        assert result is False
        assert manager.sop_config is None
    
    def test_get_task_by_id(self, sop_manager):
        """测试根据ID获取任务"""
        task = sop_manager.get_task_by_id("1")
        assert task is not None
        assert task.id == "1"
        assert task.subject == "欢迎语测试"
        
        # 测试不存在的任务
        task = sop_manager.get_task_by_id("999")
        assert task is None
    
    def test_get_first_task(self, sop_manager):
        """测试获取第一个任务"""
        first_task = sop_manager.get_first_task()
        assert first_task is not None
        assert first_task.id == "1"
        assert first_task.parent_task == ""
    
    def test_get_next_task(self, sop_manager):
        """测试获取下一个任务"""
        next_task = sop_manager.get_next_task("1")
        assert next_task is not None
        assert next_task.id == "2"
        assert next_task.parent_task == "1"
        
        # 测试没有下一个任务的情况
        next_task = sop_manager.get_next_task("2")
        assert next_task is None
    
    def test_get_subtask_templates(self, sop_manager):
        """测试获取子任务模板"""
        templates = sop_manager.get_subtask_templates("1", 0)
        assert len(templates) == 1
        assert templates[0] == "欢迎您！请问有什么可以帮助您的吗？"
        
        # 测试无效的任务ID
        templates = sop_manager.get_subtask_templates("999", 0)
        assert len(templates) == 0
    
    def test_analyze_customer_response(self, sop_manager):
        """测试分析客户回复"""
        # 测试基本回复
        analysis = sop_manager.analyze_customer_response("1", 0, "你好")
        assert analysis["completed"] is True
        assert "客户已回复" in analysis["analysis"]
        
        # 测试空回复
        analysis = sop_manager.analyze_customer_response("1", 0, "")
        assert analysis["completed"] is False
    
    def test_get_task_flow_info(self, sop_manager):
        """测试获取任务流程信息"""
        flow_info = sop_manager.get_task_flow_info()
        assert flow_info["total_tasks"] == 2
        assert len(flow_info["task_tree"]) == 2
        assert len(flow_info["entry_points"]) == 1
        assert flow_info["entry_points"][0]["id"] == "1"
    
    def test_validate_sop_config(self, sop_manager):
        """测试验证SOP配置"""
        errors = sop_manager.validate_sop_config()
        assert len(errors) == 0  # 应该没有错误
    
    def test_task_timeout_parsing(self, sop_manager):
        """测试任务超时时间解析"""
        task = sop_manager.get_task_by_id("1")
        timeout_seconds = task.get_timeout_seconds()
        assert timeout_seconds == 3600  # 1小时 = 3600秒


class TestTaskDataClasses:
    """测试任务数据类"""
    
    def test_subtask_from_dict(self):
        """测试从字典创建子任务"""
        subtask_data = {
            "子任务主题": "测试子任务",
            "任务描述": "这是一个测试子任务",
            "依赖客户回复": "是",
            "完成标准": "客户回复",
            "消息生成主体": "TASK",
            "话术模板": ["模板1", "模板2"]
        }
        
        subtask = SubTask.from_dict(subtask_data)
        assert subtask.subject == "测试子任务"
        assert subtask.depends_on_reply is True
        assert len(subtask.templates) == 2
    
    def test_task_from_dict(self):
        """测试从字典创建任务"""
        task_data = {
            "ID": "test_1",
            "触发类型": "事件",
            "触发条件": "测试触发",
            "任务主题": "测试任务",
            "父级任务": "",
            "依赖客户回复": "是",
            "最长等待时间": "30分钟",
            "超时动作": "继续",
            "子任务": [
                {
                    "子任务主题": "子任务1",
                    "任务描述": "描述1",
                    "依赖客户回复": "否",
                    "完成标准": "",
                    "消息生成主体": "TASK",
                    "话术模板": ["模板"]
                }
            ]
        }
        
        task = Task.from_dict(task_data)
        assert task.id == "test_1"
        assert task.trigger_type == "事件"
        assert task.depends_on_reply is True
        assert len(task.subtasks) == 1
        assert task.get_timeout_seconds() == 1800  # 30分钟
    
    def test_sop_config_from_dict(self, sample_sop_data):
        """测试从字典创建SOP配置"""
        config = SOPConfig.from_dict(sample_sop_data)
        assert config.name == "测试SOP"
        assert config.valid_time == "3天"
        assert len(config.tasks) == 2


if __name__ == "__main__":
    pytest.main([__file__])