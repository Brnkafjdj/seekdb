"""业务异常。统一由上层捕获并转为友好提示。"""
from __future__ import annotations


class CourseKBError(Exception):
    """业务异常基类。"""


class AuthError(CourseKBError):
    """登录失败或无权限。"""


class DuplicateEnrollError(CourseKBError):
    """重复选课。"""


class CourseFullError(CourseKBError):
    """课程容量不足。"""


class NotEnrolledError(CourseKBError):
    """未选课却尝试访问受限内容。"""


class InvalidFileError(CourseKBError):
    """文件类型或大小不合规。"""


class UploadFailedError(CourseKBError):
    """上传过程失败。"""