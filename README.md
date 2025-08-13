# 五个女博士销售数字人SOP系统

基于SOP流程的智能销售数字人系统，能够严格按照预设的销售流程与客户进行对话，支持多种大模型API，提供完整的状态管理和超时处理机制。

## 🌟 功能特性

### 核心功能
- **SOP流程驱动**：严格按照预设的销售流程执行对话
- **多模型支持**：支持OpenAI、Claude、通义千问、文心一言、智谱AI、月之暗面等
- **智能状态管理**：完整的对话状态跟踪和用户档案管理
- **超时处理**：自动检测客户超时并执行相应的跟进策略
- **话术模板引擎**：支持模板变量替换和智能生成
- **命令行界面**：美观友好的交互体验

### 高级特性
- **任务调度器**：自动化的超时检查和系统维护
- **对话记录**：完整的对话历史保存和恢复
- **用户画像**：自动提取和维护客户信息
- **个性化回复**：基于用户信息生成针对性回复
- **系统监控**：实时统计和健康检查

## 🚀 快速开始

### 环境要求
- Python 3.8+
- Windows/Linux/macOS

### 安装依赖

```bash
cd sales_ai
pip install -r requirements.txt
```

### 配置设置

1. **配置大模型API**

编辑 `config/llm_config.yaml`，填入你的API密钥：

```yaml
# OpenAI配置示例
openai:
  api_key: "your-openai-api-key"
  base_url: "https://api.openai.com/v1"
  model: "gpt-3.5-turbo"
  temperature: 0.7
  max_tokens: 1000
```

2. **环境变量配置（可选）**

```bash
# 设置环境变量
export OPENAI_API_KEY="your-openai-api-key"
export CLAUDE_API_KEY="your-claude-api-key"
```

3. **SOP流程配置**

SOP配置文件位于 `config/sop.json`，已包含完整的护肤品销售流程。

### 运行系统

```bash
python main.py
```

## 📖 使用指南

### 基本对话

启动系统后，AI顾问会主动发送欢迎消息，你可以：

1. 直接输入消息进行对话
2. 系统会根据SOP流程自动推进对话
3. AI会提取关键信息（年龄、皮肤问题、产品偏好等）
4. 根据客户情况提供个性化建议

### 命令系统

系统提供了丰富的命令来管理对话：

| 命令 | 功能 |
|------|------|
| `/help` | 显示帮助信息 |
| `/status` | 查看当前对话状态 |
| `/stats` | 显示系统统计信息 |
| `/reset` | 重置当前对话 |
| `/user` | 查看用户档案信息 |
| `/sop` | 显示SOP流程信息 |
| `/model` | 查看大模型配置 |
| `/save` | 保存当前对话 |
| `/quit` | 退出系统 |

### SOP流程说明

系统包含10个主要任务节点：

1. **欢迎语**：询问订单号，确认购买次数
2. **抽奖引导**：引导客户参与抽奖活动
3. **使用指导**：提供虾青素使用方法
4. **代谢周期计算**：根据年龄计算皮肤代谢周期
5. **皮肤问题挖掘**：了解客户具体皮肤问题
6. **流失率教育**：胶原蛋白流失危机感营造
7. **产品介绍**：介绍胶原蛋白肽产品
8. **意向确认**：确认客户产品偏好
9. **案例分享**：分享真实客户使用案例
10. **价格铺垫**：引导优惠价格和后续购买

## 🛠️ 系统架构

### 核心模块

```
sales_ai/
├── main.py                    # 主程序入口
├── config/                    # 配置文件
│   ├── sop.json              # SOP流程配置
│   ├── llm_config.yaml       # 大模型配置
│   └── settings.py           # 系统设置
├── core/                      # 核心模块
│   ├── sop_manager.py        # SOP管理器
│   ├── conversation_state.py  # 对话状态管理
│   ├── llm_interface.py      # 大模型接口
│   ├── message_generator.py  # 消息生成器
│   └── task_scheduler.py     # 任务调度器
├── interfaces/                # 交互界面
│   └── cli_interface.py      # 命令行界面
├── utils/                     # 工具模块
│   ├── logger.py             # 日志工具
│   └── helpers.py            # 辅助函数
└── data/                      # 数据存储
    └── conversations/         # 对话记录
```

### 工作流程

1. **系统初始化**：加载SOP配置，初始化大模型接口
2. **对话启动**：创建用户会话，发送欢迎消息
3. **消息处理**：接收用户输入，分析意图，提取信息
4. **状态更新**：更新对话状态，推进SOP流程
5. **回复生成**：基于当前任务和用户信息生成回复
6. **超时监控**：后台监控对话超时，自动发送跟进消息

## 🔧 高级配置

### 自定义SOP流程

1. 编辑 `config/sop.json`
2. 定义任务树结构
3. 设置触发条件和超时规则
4. 配置话术模板

### 添加新的大模型

1. 在 `core/llm_interface.py` 中创建新的Provider类
2. 实现 `chat_completion` 方法
3. 在配置文件中添加相应配置

### 消息生成模式

系统支持4种消息生成模式：

- **TEMPLATE_ONLY**：仅使用预设模板
- **AI_ENHANCED**：AI增强的模板消息
- **AI_GENERATED**：完全AI生成
- **HYBRID**：智能混合模式（推荐）

## 📊 监控和调试

### 系统统计

使用 `/stats` 命令查看：
- 对话数量统计
- 调度器运行状态
- 大模型调用统计
- 系统健康状态

### 调试模式

使用 `/debug` 命令开启调试模式，可以看到：
- 详细的系统日志
- 任务状态变化
- API调用信息

### 日志文件

系统日志保存在 `logs/sales_ai.log`，包含：
- 系统启动和关闭日志
- 错误和异常信息
- 调试信息

## 🚀 部署建议

### 生产环境

1. **使用虚拟环境**
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows
```

2. **配置环境变量**
```bash
export OPENAI_API_KEY="your-key"
export LOG_LEVEL="INFO"
export DEBUG="false"
```

3. **设置定时任务**
```bash
# 定期备份对话数据
0 2 * * * cd /path/to/sales_ai && python -c "import asyncio; from core.conversation_state import ConversationStateManager; asyncio.run(ConversationStateManager().save_all_conversations())"
```

### 性能优化

1. **调整超时时间**：根据业务需求修改任务超时配置
2. **优化模板**：精简话术模板，提高响应速度
3. **缓存配置**：启用大模型响应缓存
4. **批量处理**：对于高并发场景，考虑批量处理消息

## 🤝 贡献指南

1. Fork 项目
2. 创建功能分支
3. 提交更改
4. 创建 Pull Request

## 📄 许可证

MIT License

## 💬 支持和反馈

如果你在使用过程中遇到问题或有改进建议，请：

1. 查看日志文件获取错误详情
2. 使用 `/status` 和 `/stats` 命令检查系统状态
3. 提交 Issue 或联系开发团队

---

**注意**：本系统仅用于演示和学习目的，商业使用请确保遵守相关法律法规和平台使用条款。