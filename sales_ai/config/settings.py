"""
系统设置配置
"""
import os
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent

# 配置文件路径
CONFIG_DIR = PROJECT_ROOT / "config"
SOP_CONFIG_PATH = CONFIG_DIR / "sop.json"
LLM_CONFIG_PATH = CONFIG_DIR / "llm_config.yaml"

# 日志配置
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_FILE = PROJECT_ROOT / "logs" / "sales_ai.log"

# 对话配置
CONVERSATION_TIMEOUT = 300  # 默认超时时间（秒）
MAX_CONVERSATION_HISTORY = 50  # 最大对话历史条数
AUTO_SAVE_INTERVAL = 30  # 自动保存间隔（秒）

# 任务调度配置
SCHEDULER_CHECK_INTERVAL = 10  # 调度器检查间隔（秒）
DEFAULT_RETRY_TIMES = 3  # 默认重试次数

# 消息配置
MESSAGE_DELAY_MIN = 1  # 消息发送最小延迟（秒）
MESSAGE_DELAY_MAX = 3  # 消息发送最大延迟（秒）

# 数据存储配置
DATA_DIR = PROJECT_ROOT / "data"
CONVERSATION_DATA_DIR = DATA_DIR / "conversations"
USER_DATA_DIR = DATA_DIR / "users"

# 创建必要的目录
for dir_path in [PROJECT_ROOT / "logs", DATA_DIR, CONVERSATION_DATA_DIR, USER_DATA_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# 环境变量配置
def get_env_var(var_name: str, default: str = "") -> str:
    """获取环境变量"""
    return os.getenv(var_name, default)

# 常用环境变量
OPENAI_API_KEY = get_env_var("OPENAI_API_KEY")
CLAUDE_API_KEY = get_env_var("CLAUDE_API_KEY")
QWEN_API_KEY = get_env_var("QWEN_API_KEY")
ERNIE_API_KEY = get_env_var("ERNIE_API_KEY")
ERNIE_SECRET_KEY = get_env_var("ERNIE_SECRET_KEY")
ZHIPU_API_KEY = get_env_var("ZHIPU_API_KEY")
MOONSHOT_API_KEY = get_env_var("MOONSHOT_API_KEY")

# 用户界面配置
UI_CONFIG = {
    "welcome_message": "欢迎使用五个女博士销售数字人系统！",
    "prompt_prefix": "🤖 顾问",
    "user_prefix": "👤 客户",
    "system_prefix": "📋 系统",
    "colors": {
        "ai_message": "cyan",
        "user_message": "green",
        "system_message": "yellow",
        "error_message": "red",
        "success_message": "bright_green"
    }
}

# 调试配置
DEBUG_MODE = get_env_var("DEBUG", "false").lower() == "true"
VERBOSE_LOGGING = get_env_var("VERBOSE", "false").lower() == "true"