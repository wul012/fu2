"""
统一异常处理模块
提供标准化的 API 错误响应
"""
import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404

logger = logging.getLogger(__name__)


class APIError(Exception):
    """自定义 API 错误基类"""
    
    def __init__(self, message, code=None, status_code=status.HTTP_400_BAD_REQUEST, details=None):
        self.message = message
        self.code = code or 'error'
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(APIError):
    """资源不存在错误"""
    
    def __init__(self, message="Resource not found", resource=None):
        super().__init__(
            message=message,
            code='not_found',
            status_code=status.HTTP_404_NOT_FOUND,
            details={'resource': resource} if resource else {}
        )


class ValidationError(APIError):
    """验证错误"""
    
    def __init__(self, message="Validation failed", errors=None):
        super().__init__(
            message=message,
            code='validation_error',
            status_code=status.HTTP_400_BAD_REQUEST,
            details={'errors': errors} if errors else {}
        )


class AuthenticationError(APIError):
    """认证错误"""
    
    def __init__(self, message="Authentication required"):
        super().__init__(
            message=message,
            code='authentication_error',
            status_code=status.HTTP_401_UNAUTHORIZED
        )


class PermissionError(APIError):
    """权限错误"""
    
    def __init__(self, message="Permission denied"):
        super().__init__(
            message=message,
            code='permission_denied',
            status_code=status.HTTP_403_FORBIDDEN
        )


class RateLimitError(APIError):
    """速率限制错误"""
    
    def __init__(self, message="Rate limit exceeded", retry_after=None):
        super().__init__(
            message=message,
            code='rate_limit_exceeded',
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            details={'retry_after': retry_after} if retry_after else {}
        )


class ExternalServiceError(APIError):
    """外部服务错误"""
    
    def __init__(self, message="External service error", service=None):
        super().__init__(
            message=message,
            code='external_service_error',
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details={'service': service} if service else {}
        )


def custom_exception_handler(exc, context):
    """
    自定义异常处理器
    统一 API 错误响应格式
    """
    # 首先调用 REST framework 的默认异常处理
    response = exception_handler(exc, context)
    
    # 获取请求信息用于日志
    request = context.get('request')
    view = context.get('view')
    
    # 处理自定义 API 错误
    if isinstance(exc, APIError):
        logger.warning(
            f"API Error: {exc.code} - {exc.message}",
            extra={
                'status_code': exc.status_code,
                'path': getattr(request, 'path', 'unknown'),
                'method': getattr(request, 'method', 'unknown'),
                'details': exc.details,
            }
        )
        return Response(
            {
                'success': False,
                'error': {
                    'code': exc.code,
                    'message': exc.message,
                    **exc.details
                }
            },
            status=exc.status_code
        )
    
    # 处理 Django 404
    if isinstance(exc, Http404):
        return Response(
            {
                'success': False,
                'error': {
                    'code': 'not_found',
                    'message': str(exc) or 'Resource not found'
                }
            },
            status=status.HTTP_404_NOT_FOUND
        )
    
    # 处理 Django 验证错误
    if isinstance(exc, DjangoValidationError):
        return Response(
            {
                'success': False,
                'error': {
                    'code': 'validation_error',
                    'message': 'Validation failed',
                    'errors': exc.messages if hasattr(exc, 'messages') else [str(exc)]
                }
            },
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # 如果是其他异常，记录错误日志
    if response is None:
        logger.exception(
            f"Unhandled exception in {view.__class__.__name__ if view else 'unknown'}",
            extra={
                'path': getattr(request, 'path', 'unknown'),
                'method': getattr(request, 'method', 'unknown'),
            }
        )
        return Response(
            {
                'success': False,
                'error': {
                    'code': 'internal_error',
                    'message': 'An unexpected error occurred'
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    
    # 标准化 DRF 错误响应
    if response is not None:
        original_data = response.data
        response.data = {
            'success': False,
            'error': {
                'code': 'request_error',
                'message': 'Request failed',
                'details': original_data
            }
        }
    
    return response




