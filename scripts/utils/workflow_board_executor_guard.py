"""
协作看板执行者与模型校验脚本
功能：供 VS Code Hooks 调用，阻止在协作看板中存在“执行者或模型名称与代理定义不一致”时直接结束会话或提交完成
"""
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


工作角色集合 = {
    "资深产品经理",
    "PRD审查员",
    "前端开发",
    "后端开发",
    "后端代码审查",
    "测试工程师",
    "验收产品",
}

角色模型文件映射 = {
    "项目协调员": "project-coordinator.agent.md",
    "资深产品经理": "product-manager.agent.md",
    "PRD审查员": "prd-reviewer.agent.md",
    "前端开发": "frontend-dev.agent.md",
    "后端开发": "backend-dev.agent.md",
    "后端代码审查": "backend-reviewer.agent.md",
    "测试工程师": "test-engineer.agent.md",
    "验收产品": "acceptance-pm.agent.md",
}

主对话_AGENT模型名称 = "GPT-5.4"
允许偏差标记 = "已登记偏差"
模型占位文本集合 = {"待按缺陷归属拆分"}
前言正则 = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)

可裁剪后缀集合 = (
    "子 Agent",
    "子Agent",
    "（子 Agent）",
    "（子Agent）",
    "(子 Agent)",
    "(子Agent)",
)


def 读取输入() -> dict:
    """
    读取 Hook 输入 JSON
    返回：
        dict: Hook 输入载荷
    """
    try:
        return json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}


def 规范化实际执行者(名称: str) -> str:
    """
    规范化实际执行者名称
    参数：
        名称 (str): 原始实际执行者名称
    返回：
        str: 规范化后的名称
    """
    文本 = 名称.strip()
    if not 文本 or 文本 == "-":
        return ""
    if 允许偏差标记 in 文本:
        if "主对话 Agent" in 文本:
            return "主对话 Agent"
        return 文本
    文本 = 文本.replace("（", "(").replace("）", ")")
    for 后缀 in 可裁剪后缀集合:
        if 文本.endswith(后缀):
            文本 = 文本[: -len(后缀)].strip()
            break
    return 文本


def 状态需要校验(状态: str) -> bool:
    """
    判断当前状态是否需要执行归属校验
    参数：
        状态 (str): 当前状态文本
    返回：
        bool: 是否需要校验
    """
    return any(状态.startswith(候选状态) for 候选状态 in ("执行中", "已完成"))


def 状态需要预填执行者(状态: str) -> bool:
    """
    判断当前状态是否要求预填实际执行者与模型名称
    参数：
        状态 (str): 当前状态文本
    返回：
        bool: 是否要求预填
    """
    return any(状态.startswith(候选状态) for 候选状态 in ("待执行", "执行中", "已完成"))


def 状态需要校验模型(状态: str) -> bool:
    """
    判断当前状态是否需要校验模型名称与代理定义一致性。
    除"跳过"外所有状态均需校验，防止建板时填入错误模型。
    参数：
        状态 (str): 当前状态文本
    返回：
        bool: 是否需要校验模型
    """
    return not 状态.startswith("跳过")


def 收集已入队角色(通知列表: list[dict[str, str]]) -> set[str]:
    """
    收集已进入通知队列的角色
    参数：
        通知列表 (list[dict[str, str]]): 通知队列
    返回：
        set[str]: 已入队角色集合
    """
    已入队角色: set[str] = set()
    for 通知 in 通知列表:
        目标角色 = (通知.get("目标角色") or "").strip()
        状态 = (通知.get("状态") or "").strip()
        if 目标角色 in 角色模型文件映射 and 状态需要预填执行者(状态):
            已入队角色.add(目标角色)
    return 已入队角色


def 定位最新看板(工作区根目录: Path) -> Path | None:
    """
    定位最近更新的协作看板
    参数：
        工作区根目录 (Path): 工作区目录
    返回：
        Path | None: 看板路径，未找到时返回空
    """
    看板目录 = 工作区根目录 / "artifacts" / "agent_workflow"
    if not 看板目录.exists():
        return None
    看板列表 = sorted(
        看板目录.glob("**/workflow_board.md"),
        key=lambda 文件: 文件.stat().st_mtime,
        reverse=True,
    )
    return 看板列表[0] if 看板列表 else None


def 拆分章节(文本行: list[str]) -> dict[str, list[str]]:
    """
    按二级标题拆分 Markdown 章节
    参数：
        文本行 (list[str]): 原始文本行
    返回：
        dict[str, list[str]]: 章节映射
    """
    结果: dict[str, list[str]] = {}
    当前标题 = ""
    缓冲区: list[str] = []
    for 行 in 文本行:
        if 行.startswith("## "):
            if 当前标题:
                结果[当前标题] = 缓冲区
            当前标题 = 行[3:].strip()
            缓冲区 = []
            continue
        if 当前标题:
            缓冲区.append(行.rstrip())
    if 当前标题:
        结果[当前标题] = 缓冲区
    return 结果


def 拆分表格行(文本: str) -> list[str]:
    """
    拆分 Markdown 表格行
    参数：
        文本 (str): 行文本
    返回：
        list[str]: 单元格列表
    """
    if not 文本.strip().startswith("|"):
        return []
    return [单元格.strip() for 单元格 in 文本.strip().strip("|").split("|")]


def 解析表格(文本行: list[str]) -> list[dict[str, str]]:
    """
    解析 Markdown 表格
    参数：
        文本行 (list[str]): 章节文本
    返回：
        list[dict[str, str]]: 表格记录
    """
    表格行 = [行.strip() for 行 in 文本行 if 行.strip().startswith("|")]
    if len(表格行) < 2:
        return []
    表头 = 拆分表格行(表格行[0])
    记录: list[dict[str, str]] = []
    for 行 in 表格行[2:]:
        单元格 = 拆分表格行(行)
        if not 单元格:
            continue
        记录.append({表头[索引]: 单元格[索引] if 索引 < len(单元格) else "" for 索引 in range(len(表头))})
    return 记录


def 提取前言(原文: str) -> dict:
    """
    提取代理文件 frontmatter
    参数：
        原文 (str): 文件全文
    返回：
        dict: frontmatter 字典
    """
    if yaml is None:
        return {}
    匹配 = 前言正则.search(原文)
    if not 匹配:
        return {}
    try:
        数据 = yaml.safe_load(匹配.group(1)) or {}
    except yaml.YAMLError:
        return {}
    return 数据 if isinstance(数据, dict) else {}


def 归一化模型配置(原始模型) -> tuple[str | None, list[str] | None]:
    """
    归一化模型配置
    参数：
        原始模型: frontmatter 中的 model 字段
    返回：
        tuple[str | None, list[str] | None]: 首选模型与候选列表
    """
    if 原始模型 in (None, ""):
        return None, None
    if isinstance(原始模型, list):
        候选 = [str(项).strip().strip('"') for 项 in 原始模型 if str(项).strip().strip('"')]
        if not 候选:
            return None, None
        return 候选[0], 候选
    模型名称 = str(原始模型).strip().strip('"')
    if not 模型名称:
        return None, None
    return 模型名称, [模型名称]


def 读取角色模型映射(工作区根目录: Path) -> dict[str, dict[str, list[str] | str | None]]:
    """
    读取角色模型定义
    参数：
        工作区根目录 (Path): 工作区目录
    返回：
        dict[str, dict[str, list[str] | str | None]]: 角色模型映射
    """
    结果: dict[str, dict[str, list[str] | str | None]] = {}
    代理目录 = 工作区根目录 / ".github" / "agents"
    for 角色名, 文件名 in 角色模型文件映射.items():
        文件路径 = 代理目录 / 文件名
        if not 文件路径.exists():
            continue
        前言 = 提取前言(文件路径.read_text(encoding="utf-8"))
        模型名称, 模型候选 = 归一化模型配置(前言.get("model"))
        结果[角色名] = {
            "model_name": 模型名称,
            "model_candidates": 模型候选,
        }
    return 结果


def 解析期望模型(
    角色模型映射: dict[str, dict[str, list[str] | str | None]],
    实际执行者: str,
    角色名: str = "",
) -> dict[str, list[str] | str | None] | None:
    """
    解析某一行的期望模型定义
    参数：
        角色模型映射 (dict[str, dict[str, list[str] | str | None]]): 角色模型映射
        实际执行者 (str): 实际执行者文本
        角色名 (str): 当前行角色名
    返回：
        dict[str, list[str] | str | None] | None: 期望模型信息
    """
    执行者 = 规范化实际执行者(实际执行者)
    if 执行者 == "主对话 Agent":
        return {
            "model_name": 主对话_AGENT模型名称,
            "model_candidates": [主对话_AGENT模型名称],
        }
    if 执行者 in 模型占位文本集合:
        return {"placeholder": 执行者}
    if 执行者 in 角色模型映射:
        return 角色模型映射[执行者]
    if 角色名 in 角色模型映射:
        return 角色模型映射[角色名]
    return None


def 模型名称匹配(填写值: str, 期望模型: dict[str, list[str] | str | None] | None) -> bool:
    """
    判断模型名称是否匹配代理定义
    参数：
        填写值 (str): 看板中的模型名称
        期望模型 (dict[str, list[str] | str | None] | None): 期望模型信息
    返回：
        bool: 是否匹配
    """
    文本 = 填写值.strip()
    if not 期望模型:
        return True
    占位 = str(期望模型.get("placeholder") or "").strip()
    if 占位:
        return 文本 == 占位
    候选 = {
        str(项).strip()
        for 项 in (期望模型.get("model_candidates") or [])
        if str(项).strip()
    }
    首选 = str(期望模型.get("model_name") or "").strip()
    if 首选:
        候选.add(首选)
    if not 候选:
        return 文本 in ("", "-")
    return 文本 in 候选


def 收集违规通知(
    通知列表: list[dict[str, str]],
    角色模型映射: dict[str, dict[str, list[str] | str | None]],
) -> list[str]:
    """
    收集通知队列中的执行者与模型违规
    参数：
        通知列表 (list[dict[str, str]]): 通知队列
        角色模型映射 (dict[str, dict[str, list[str] | str | None]]): 角色模型映射
    返回：
        list[str]: 违规说明列表
    """
    违规列表: list[str] = []
    for 通知 in 通知列表:
        目标角色 = (通知.get("目标角色") or "").strip()
        实际执行者 = (通知.get("实际执行者") or "").strip()
        模型名称 = (通知.get("模型名称") or "").strip()
        状态 = (通知.get("状态") or "").strip()
        编号 = (通知.get("编号") or "未知编号").strip()
        规范执行者 = 规范化实际执行者(实际执行者)
        if 目标角色 in 工作角色集合 and 状态需要预填执行者(状态):
            if not 实际执行者 or 实际执行者 == "-":
                违规列表.append(f"通知 {编号} 缺少实际执行者")
                continue
            if 状态.startswith("待执行"):
                if 允许偏差标记 in 实际执行者:
                    违规列表.append(f"通知 {编号} 处于待执行，不应登记偏差执行者={实际执行者}")
                    continue
                if 规范执行者 != 目标角色:
                    违规列表.append(f"通知 {编号} 待执行时目标角色={目标角色}，实际执行者={实际执行者}")
                    continue
            elif 允许偏差标记 not in 实际执行者 and 规范执行者 != 目标角色:
                违规列表.append(f"通知 {编号} 目标角色={目标角色}，实际执行者={实际执行者}")
                continue

        if not 状态需要预填执行者(状态):
            continue

        if not 模型名称 or 模型名称 == "-":
            违规列表.append(f"通知 {编号} 缺少模型名称")
            continue

        期望模型 = 解析期望模型(角色模型映射, 实际执行者, 规范执行者 or 目标角色)
        if not 模型名称匹配(模型名称, 期望模型):
            违规列表.append(f"通知 {编号} 模型名称={模型名称} 与执行者定义不一致")
    return 违规列表


def 收集违规角色状态(
    角色列表: list[dict[str, str]],
    已入队角色: set[str],
    角色模型映射: dict[str, dict[str, list[str] | str | None]],
) -> list[str]:
    """
    收集角色状态表中的执行者与模型违规
    参数：
        角色列表 (list[dict[str, str]]): 角色状态表记录
        已入队角色 (set[str]): 已进入通知队列的角色集合
        角色模型映射 (dict[str, dict[str, list[str] | str | None]]): 角色模型映射
    返回：
        list[str]: 违规说明列表
    """
    违规列表: list[str] = []
    for 角色状态 in 角色列表:
        角色名 = (角色状态.get("角色") or "").strip()
        实际执行者 = (角色状态.get("实际执行者") or "").strip()
        模型名称 = (角色状态.get("模型名称") or "").strip()
        状态 = ((角色状态.get("当前状态") or 角色状态.get("状态") or "")).strip()
        规范执行者 = 规范化实际执行者(实际执行者)

        if 角色名 in 工作角色集合:
            if 角色名 in 已入队角色:
                if not 实际执行者 or 实际执行者 == "-":
                    违规列表.append(f"角色状态 {角色名} 已入队但缺少实际执行者")
                    continue
                if 允许偏差标记 not in 实际执行者 and 规范执行者 != 角色名:
                    违规列表.append(f"角色状态 {角色名} 已入队但实际执行者={实际执行者}")
                    continue
            elif 状态需要校验(状态):
                if not 实际执行者 or 实际执行者 == "-":
                    违规列表.append(f"角色状态 {角色名} 缺少实际执行者")
                    continue
                if 允许偏差标记 not in 实际执行者 and 规范执行者 != 角色名:
                    违规列表.append(f"角色状态 {角色名} 实际执行者={实际执行者}")
                    continue

        if 角色名 not in 角色模型映射:
            continue
        # 原有逻辑：已入队或执行中/已完成时校验模型
        if 角色名 in 已入队角色 or 状态需要校验(状态):
            if not 模型名称 or 模型名称 == "-":
                违规列表.append(f"角色状态 {角色名} 缺少模型名称")
                continue
            期望模型 = 解析期望模型(角色模型映射, 实际执行者, 角色名)
            if not 模型名称匹配(模型名称, 期望模型):
                违规列表.append(f"角色状态 {角色名} 模型名称={模型名称} 与代理定义不一致")
        # 扩展校验：所有非"跳过"状态均校验模型与代理定义一致性
        elif 状态需要校验模型(状态) and 模型名称 and 模型名称 != "-":
            期望模型 = 解析期望模型(角色模型映射, 实际执行者, 角色名)
            if not 模型名称匹配(模型名称, 期望模型):
                违规列表.append(f"角色状态 {角色名} 模型名称={模型名称} 与代理定义不一致（状态={状态}）")
    return 违规列表


def 测试通知已完成(
    角色列表: list[dict[str, str]],
    通知列表: list[dict[str, str]],
    历史通知列表: list[dict[str, str]],
) -> bool:
    """
    判断测试阶段是否已被标记完成
    参数：
        角色列表 (list[dict[str, str]]): 角色状态表
        通知列表 (list[dict[str, str]]): 当前通知队列
        历史通知列表 (list[dict[str, str]]): 历史通知归档
    返回：
        bool: 测试工程师是否已完成本轮测试
    """
    for 角色状态 in 角色列表:
        if (角色状态.get("角色") or "").strip() != "测试工程师":
            continue
        状态 = ((角色状态.get("当前状态") or 角色状态.get("状态") or "")).strip()
        if 状态.startswith("已完成"):
            return True

    for 通知 in [*通知列表, *历史通知列表]:
        目标角色 = (通知.get("目标角色") or "").strip()
        实际执行者 = 规范化实际执行者(通知.get("实际执行者") or "")
        状态 = (通知.get("状态") or "").strip()
        if 状态.startswith("已完成") and (目标角色 == "测试工程师" or 实际执行者 == "测试工程师"):
            return True
    return False


def 角色参与本轮任务(角色列表: list[dict[str, str]], 角色名: str) -> bool:
    """
    判断某角色是否参与本轮任务
    参数：
        角色列表 (list[dict[str, str]]): 角色状态表
        角色名 (str): 目标角色名
    返回：
        bool: 是否参与
    """
    for 角色状态 in 角色列表:
        if (角色状态.get("角色") or "").strip() != 角色名:
            continue
        状态 = ((角色状态.get("当前状态") or 角色状态.get("状态") or "")).strip()
        return not 状态.startswith("跳过")
    return False


def 证据字段有效(值: str) -> bool:
    """
    判断测试证据字段是否有效
    参数：
        值 (str): 字段值
    返回：
        bool: 是否有效
    """
    文本 = str(值 or "").strip()
    return 文本 not in ("", "-")


def 存在有效测试证据(测试证据列表: list[dict[str, str]], 类型关键字集合: tuple[str, ...]) -> bool:
    """
    判断是否存在指定类型的完整测试证据
    参数：
        测试证据列表 (list[dict[str, str]]): 测试执行证据表
        类型关键字集合 (tuple[str, ...]): 类型关键字集合
    返回：
        bool: 是否存在完整记录
    """
    for 证据 in 测试证据列表:
        类型 = (证据.get("类型") or "").strip()
        if not any(关键字 in 类型 for 关键字 in 类型关键字集合):
            continue
        if all(
            证据字段有效(证据.get(字段名) or "")
            for 字段名 in ("执行命令/任务", "核心断言", "证据路径", "结果")
        ):
            return True
    return False


def 收集测试证据违规(
    角色列表: list[dict[str, str]],
    通知列表: list[dict[str, str]],
    历史通知列表: list[dict[str, str]],
    测试证据列表: list[dict[str, str]],
) -> list[str]:
    """
    收集测试阶段证据缺失违规
    参数：
        角色列表 (list[dict[str, str]]): 角色状态表
        通知列表 (list[dict[str, str]]): 当前通知队列
        历史通知列表 (list[dict[str, str]]): 历史通知归档
        测试证据列表 (list[dict[str, str]]): 测试执行证据表
    返回：
        list[str]: 违规说明列表
    """
    if not 测试通知已完成(角色列表, 通知列表, 历史通知列表):
        return []

    前端参与 = 角色参与本轮任务(角色列表, "前端开发")
    后端参与 = 角色参与本轮任务(角色列表, "后端开发") or 角色参与本轮任务(角色列表, "后端代码审查")
    违规列表: list[str] = []

    if not 测试证据列表:
        return ["测试工程师已完成，但看板缺少“测试执行证据”章节或记录"]

    if 后端参与 and not 存在有效测试证据(测试证据列表, ("接口协议测试", "接口测试")):
        违规列表.append("测试工程师已完成，但缺少完整的接口协议测试证据")
    if 前端参与 and not 存在有效测试证据(测试证据列表, ("UI自动化", "Playwright", "浏览器回归")):
        违规列表.append("测试工程师已完成，但缺少完整的 UI 自动化证据")
    if not 存在有效测试证据(测试证据列表, ("代码规范检查", "ESLint", "Ruff", "pytest", "构建校验")):
        违规列表.append("测试工程师已完成，但缺少完整的代码规范检查证据")
    return 违规列表


def 构造放行结果() -> dict:
    """
    构造放行结果
    返回：
        dict: Hook 输出
    """
    return {"continue": True}


def 构造阻断结果(事件名: str, 原因: str) -> dict:
    """
    构造阻断结果
    参数：
        事件名 (str): Hook 事件名
        原因 (str): 阻断原因
    返回：
        dict: Hook 输出
    """
    if 事件名 == "PreToolUse":
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": 原因,
            }
        }
    if 事件名 == "Stop":
        return {
            "hookSpecificOutput": {
                "hookEventName": "Stop",
                "decision": "block",
                "reason": 原因,
            }
        }
    return {"continue": False, "stopReason": 原因}


def 主函数() -> int:
    """
    执行 Hook 校验主流程
    返回：
        int: 进程退出码
    """
    输入 = 读取输入()
    事件名 = str(输入.get("hookEventName") or "")
    工具名 = str(输入.get("tool_name") or "")
    if 事件名 == "PreToolUse" and 工具名 != "task_complete":
        print(json.dumps(构造放行结果(), ensure_ascii=False))
        return 0
    if 事件名 == "Stop" and bool(输入.get("stop_hook_active")):
        print(json.dumps(构造放行结果(), ensure_ascii=False))
        return 0

    工作区根目录 = Path(str(输入.get("cwd") or ".")).resolve()
    看板路径 = 定位最新看板(工作区根目录)
    if 看板路径 is None:
        print(json.dumps(构造放行结果(), ensure_ascii=False))
        return 0

    文本行 = 看板路径.read_text(encoding="utf-8").splitlines()
    章节 = 拆分章节(文本行)
    角色列表 = 解析表格(章节.get("角色状态表", []))
    通知列表 = 解析表格(章节.get("审查与通知队列", []))
    历史通知列表 = 解析表格(章节.get("历史通知归档", []))
    测试证据列表 = 解析表格(章节.get("测试执行证据", []))
    角色模型映射 = 读取角色模型映射(工作区根目录)
    已入队角色 = 收集已入队角色(通知列表)
    违规列表 = (
        收集违规角色状态(角色列表, 已入队角色, 角色模型映射)
        + 收集违规通知(通知列表, 角色模型映射)
        + 收集测试证据违规(角色列表, 通知列表, 历史通知列表, 测试证据列表)
    )
    if not 违规列表:
        print(json.dumps(构造放行结果(), ensure_ascii=False))
        return 0

    原因 = f"协作看板存在执行约束违规：{'; '.join(违规列表[:5])}。请先修正看板中的实际执行者、模型名称、目标角色或测试执行证据。"
    print(json.dumps(构造阻断结果(事件名, 原因), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(主函数())