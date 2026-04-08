import json
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Union


def parse_ids_field(value) -> List[int]:
    """
    将多选ID字段值解析为整数列表。
    兼容以下输入格式：
      - None / '' → []
      - JSON 字符串 '[1, 2, 3]' → [1, 2, 3]
      - Python 列表 [1, 2, 3] → [1, 2, 3]
      - 单个整数 5 → [5]
    参数：
        value : 多选ID字段的原始值
    返回：
        List[int]: 整数ID列表
    """
    if value is None or value == '':
        return []
    if isinstance(value, list):
        return [int(v) for v in value if v is not None]
    if isinstance(value, (int, float)):
        return [int(value)]
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [int(v) for v in parsed if v is not None]
            return [int(parsed)]
        except (json.JSONDecodeError, ValueError, TypeError):
            return []
    return []


def serialize_ids_field(value) -> Optional[str]:
    """
    将多选ID值序列化为 JSON 字符串存入数据库。
    兼容以下输入格式：
      - None / [] → None
      - [1, 2, 3] → '[1, 2, 3]'
      - 单个整数 5 → '[5]'
    参数：
        value : 前端提交的多选ID值
    返回：
        Optional[str]: JSON 字符串或 None
    """
    if value is None:
        return None
    if isinstance(value, list):
        if not value:
            return None
        return json.dumps([int(v) for v in value if v is not None])
    if isinstance(value, (int, float)):
        return json.dumps([int(value)])
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                if not parsed:
                    return None
                return json.dumps([int(v) for v in parsed if v is not None])
            return json.dumps([int(parsed)])
        except (json.JSONDecodeError, ValueError, TypeError):
            return None
    return None


def sync_ids_to_single(ids_value) -> Optional[int]:
    """
    从多选ID值中提取第一个ID，用于向下兼容单选字段。
    参数：
        ids_value : 多选ID字段值
    返回：
        Optional[int]: 首个ID或 None
    """
    parsed = parse_ids_field(ids_value)
    return parsed[0] if parsed else None


def fix_last_comment_time(comments_json_str):
    """
    检查并修复评论数据中最后一条评论的时间，强制重写为北京时间。
    兼容入参是 JSON 字符串 或 Python List/Dict。
    """
    if not comments_json_str:
        return comments_json_str
    
    # 1. 兼容性处理：判断传进来的是字符串还是已经解析好的对象
    is_string_input = isinstance(comments_json_str, str)
    
    try:
        # 如果是字符串，尝试解析；如果已经是 list，直接拿来用
        comments = json.loads(comments_json_str) if is_string_input else comments_json_str
        
        # 2. 核心逻辑校验
        if isinstance(comments, list) and len(comments) > 0:
            last_comment = comments[-1]
            
            if isinstance(last_comment, dict) and 'create_time' in last_comment:
                
                # 🌟 修复时区：永远基于绝对的 UTC 时间来加 8 小时，不受服务器本地系统时区干扰！
                # Python 3 推荐的 timezone 写法
                beijing_tz = timezone(timedelta(hours=8))
                beijing_time = datetime.now(beijing_tz).strftime('%Y-%m-%d %H:%M:%S')
                
                # 覆盖时间
                last_comment['create_time'] = beijing_time
                
                # 3. 按原路返回：传进来字符串就返回字符串，传进来列表就返回列表
                if is_string_input:
                    return json.dumps(comments, ensure_ascii=False)
                else:
                    return comments
                    
    except Exception as e:
        print(f"【时间修复失败】解析或处理评论出错: {e}")
        
    # 如果上面任何一步失败了，返回原本的数据兜底
    return comments_json_str