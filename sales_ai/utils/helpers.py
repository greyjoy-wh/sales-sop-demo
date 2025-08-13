"""
辅助函数模块
"""

import re
import random
import asyncio
from typing import Dict, Any, List, Optional, Union
from datetime import datetime, timedelta


def parse_time_string(time_str: str) -> Optional[int]:
    """
    解析时间字符串，返回秒数
    支持格式：1天、2小时、30分钟、半小时、次日10点等
    """
    if not time_str:
        return None
    
    time_str = time_str.lower().strip()
    
    # 定义时间模式和转换函数
    patterns = [
        (r'(\d+)天', lambda x: int(x) * 24 * 3600),
        (r'(\d+)小时', lambda x: int(x) * 3600),
        (r'(\d+)分钟', lambda x: int(x) * 60),
        (r'(\d+)秒', lambda x: int(x)),
        (r'半天', lambda: 12 * 3600),
        (r'半小时', lambda: 30 * 60),
        (r'次日10点', lambda: 24 * 3600),  # 简化处理为24小时
    ]
    
    for pattern, converter in patterns:
        match = re.search(pattern, time_str)
        if match:
            if match.groups():
                return converter(match.group(1))
            else:
                return converter()
    
    return None


def extract_age_from_text(text: str) -> Optional[int]:
    """从文本中提取年龄"""
    age_patterns = [
        r'(\d{1,2})岁',
        r'(\d{1,2})周岁',
        r'今年(\d{1,2})',
        r'芳龄(\d{1,2})',
        r'年龄[：:]\s*(\d{1,2})',
        r'我(\d{1,2})岁'
    ]
    
    for pattern in age_patterns:
        match = re.search(pattern, text)
        if match:
            age = int(match.group(1))
            if 10 <= age <= 100:  # 合理年龄范围
                return age
    
    return None


def extract_phone_from_text(text: str) -> Optional[str]:
    """从文本中提取手机号"""
    phone_patterns = [
        r'1[3-9]\d{9}',  # 中国手机号
        r'(\d{3}-\d{4}-\d{4})',  # 带横线的手机号
        r'(\d{3}\s\d{4}\s\d{4})',  # 带空格的手机号
    ]
    
    for pattern in phone_patterns:
        match = re.search(pattern, text)
        if match:
            return match.group().replace('-', '').replace(' ', '')
    
    return None


def extract_order_number_from_text(text: str) -> Optional[str]:
    """从文本中提取订单号"""
    order_patterns = [
        r'订单[号码编号][：:]?\s*([A-Z0-9]{6,20})',
        r'单号[：:]?\s*([A-Z0-9]{6,20})',
        r'编号[：:]?\s*([A-Z0-9]{6,20})',
        r'([A-Z0-9]{8,20})',  # 通用订单号格式
    ]
    
    for pattern in order_patterns:
        match = re.search(pattern, text.upper())
        if match:
            return match.group(1) if match.groups() else match.group()
    
    return None


def extract_skin_problems_from_text(text: str) -> List[str]:
    """从文本中提取皮肤问题"""
    skin_problems = {
        "暗沉": ["暗沉", "发暗", "暗黄", "肤色暗"],
        "色斑": ["色斑", "斑点", "雀斑", "黄褐斑", "老年斑"],
        "毛孔粗大": ["毛孔", "粗大", "毛孔大"],
        "皱纹": ["皱纹", "细纹", "干纹", "鱼尾纹", "法令纹"],
        "松弛": ["松弛", "下垂", "松垮"],
        "干燥": ["干燥", "缺水", "起皮", "脱皮"],
        "痘痘": ["痘痘", "痘印", "痘坑", "粉刺", "闭口"],
        "敏感": ["敏感", "过敏", "红血丝", "泛红"]
    }
    
    found_problems = []
    text_lower = text.lower()
    
    for problem, keywords in skin_problems.items():
        for keyword in keywords:
            if keyword in text_lower:
                if problem not in found_problems:
                    found_problems.append(problem)
                break
    
    return found_problems


def calculate_skin_cycle(age: int) -> int:
    """计算皮肤代谢周期（天数）"""
    if age < 18:
        return 28
    else:
        return age + 10


def replace_template_variables(template: str, variables: Dict[str, Any]) -> str:
    """替换模板中的变量"""
    result = template
    
    # 处理计算表达式 *cal*expression*cal*
    cal_pattern = r'\*cal\*(.*?)\*cal\*'
    
    def replace_calculation(match):
        expression = match.group(1)
        try:
            # 替换变量
            for var_name, var_value in variables.items():
                if f"{{{{{var_name}}}}}" in expression:
                    expression = expression.replace(f"{{{{{var_name}}}}}", str(var_value))
            
            # 安全计算（只允许基本数学运算）
            if re.match(r'^[\d\+\-\*/\(\)\s]+$', expression):
                result = str(eval(expression))
                return result
            else:
                return expression
        except:
            return expression
    
    result = re.sub(cal_pattern, replace_calculation, result)
    
    # 处理普通变量替换 {{variable}}
    for var_name, var_value in variables.items():
        placeholder = f"{{{{{var_name}}}}}"
        if placeholder in result:
            result = result.replace(placeholder, str(var_value))
    
    return result


def process_newline_tags(text: str) -> str:
    """处理换行标签"""
    return text.replace('<newline>', '\n')


def clean_message_content(content: str) -> str:
    """清理消息内容"""
    # 移除多余的空白字符
    content = re.sub(r'\s+', ' ', content)
    
    # 移除首尾空白
    content = content.strip()
    
    # 处理换行
    content = process_newline_tags(content)
    
    return content


def select_random_template(templates: List[str]) -> str:
    """随机选择一个模板"""
    if not templates:
        return ""
    return random.choice(templates)


def is_business_hours(hour: int = None) -> bool:
    """判断是否在营业时间（9:00-21:00）"""
    if hour is None:
        hour = datetime.now().hour
    return 9 <= hour <= 21


def add_delay_variation(base_delay: float, variation: float = 0.5) -> float:
    """添加延迟变化，使对话更自然"""
    variation_amount = base_delay * variation
    actual_delay = base_delay + random.uniform(-variation_amount, variation_amount)
    return max(0.1, actual_delay)  # 最小延迟0.1秒


async def simulate_typing_delay(text: str, wpm: int = 60) -> None:
    """模拟打字延迟"""
    words = len(text.split())
    typing_time = (words / wpm) * 60  # 转换为秒
    typing_time = min(typing_time, 5.0)  # 最大延迟5秒
    typing_time = max(typing_time, 0.5)  # 最小延迟0.5秒
    
    actual_delay = add_delay_variation(typing_time)
    await asyncio.sleep(actual_delay)


def validate_config_completeness(config: Dict[str, Any], required_fields: List[str]) -> List[str]:
    """验证配置完整性"""
    missing_fields = []
    
    for field in required_fields:
        if '.' in field:
            # 嵌套字段检查
            parts = field.split('.')
            current = config
            try:
                for part in parts:
                    current = current[part]
                if not current:
                    missing_fields.append(field)
            except (KeyError, TypeError):
                missing_fields.append(field)
        else:
            # 简单字段检查
            if field not in config or not config[field]:
                missing_fields.append(field)
    
    return missing_fields


def format_duration(seconds: int) -> str:
    """格式化时长为可读字符串"""
    if seconds < 60:
        return f"{seconds}秒"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes}分钟"
    elif seconds < 86400:
        hours = seconds // 3600
        return f"{hours}小时"
    else:
        days = seconds // 86400
        return f"{days}天"


def truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """截断文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def safe_get_nested_value(data: Dict[str, Any], path: str, default: Any = None) -> Any:
    """安全获取嵌套字典值"""
    try:
        keys = path.split('.')
        current = data
        for key in keys:
            current = current[key]
        return current
    except (KeyError, TypeError):
        return default


def merge_dicts_recursive(dict1: Dict[str, Any], dict2: Dict[str, Any]) -> Dict[str, Any]:
    """递归合并字典"""
    result = dict1.copy()
    
    for key, value in dict2.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_dicts_recursive(result[key], value)
        else:
            result[key] = value
    
    return result