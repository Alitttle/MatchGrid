"""统一错误：安全错误码 + 字段提示 + 追踪号，不返回物理路径或密钥。"""
from __future__ import annotations

import uuid


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}
        self.trace_id = uuid.uuid4().hex[:12]


def bad_request(message: str, fields: dict[str, str] | None = None) -> AppError:
    return AppError(422, "invalid_content", message, fields)


def unauthorized(message: str = "登录已失效，请重新登录") -> AppError:
    return AppError(401, "unauthorized", message)


def forbidden(message: str = "没有执行此操作的权限") -> AppError:
    return AppError(403, "forbidden", message)


def not_found(message: str = "记录不存在或不在可见范围内") -> AppError:
    return AppError(404, "not_found", message)


def conflict(message: str, fields: dict[str, str] | None = None) -> AppError:
    return AppError(409, "conflict", message, fields)


def too_large(message: str = "文件超过大小限制") -> AppError:
    return AppError(413, "too_large", message)


def unsupported(message: str = "仅支持 PDF 文件") -> AppError:
    return AppError(415, "unsupported_type", message)


def unavailable(message: str = "服务暂不可用，请稍后重试") -> AppError:
    return AppError(503, "unavailable", message)


def error_body(exc: AppError) -> dict:
    return {
        "error": {
            "code": exc.code,
            "message": exc.message,
            "fields": exc.fields,
            "trace_id": exc.trace_id,
        }
    }
