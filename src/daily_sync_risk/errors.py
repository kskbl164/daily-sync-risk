"""项目里所有面向用户的错误类型。"""


class DailySyncError(Exception):
    """命令行可以直接展示给用户的错误基类。"""


class ConfigError(DailySyncError):
    """配置文件缺失、格式错误或字段取值不合法。"""


class InputError(DailySyncError):
    """输入数据（日历/任务文件）无法读取或格式不支持。"""


class GitHubError(DailySyncError):
    """GitHub 只读 API 调用失败。"""
