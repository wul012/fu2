"""
Django Development Settings
用于本地开发环境
"""
import os
from .base import *

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv(
    'DJANGO_SECRET_KEY',
    'django-insecure-dev-only-key-do-not-use-in-production-12345'
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '[::1]']


# Database - Development
# 本地开发默认连接本机 MySQL。若你使用 Docker Compose，MYSQL_HOST 会被设置为 db。
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('MYSQL_DATABASE', 'finlab'),
        'USER': os.getenv('MYSQL_USER', 'root'),
        'PASSWORD': os.getenv('MYSQL_PASSWORD', '123456'),
        'HOST': os.getenv('MYSQL_HOST', '127.0.0.1'),
        'PORT': os.getenv('MYSQL_PORT', '3306'),
        'OPTIONS': {
            'charset': 'utf8mb4',
        },
    }
}


# CORS - 开发环境允许所有源
# 前端 Vite 默认跑在 5173，后端跑在 8000；开发阶段允许跨域可减少调试阻碍。
CORS_ALLOW_ALL_ORIGINS = True

# 开发环境禁用 HTTPS 要求
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False


# REST Framework - 开发环境放宽限制
# 这里覆盖 base.py 的默认权限，让本地页面无需登录也能访问 API。
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',  # 开发环境允许所有请求
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '1000/hour',
        'user': '10000/hour',
    },
}


# Debug Toolbar - 禁用以避免 URL 配置问题
# 如需启用，需要在 urls.py 中添加: path('__debug__/', include('debug_toolbar.urls'))
# try:
#     import debug_toolbar
#     INSTALLED_APPS += ['debug_toolbar']
#     MIDDLEWARE.insert(0, 'debug_toolbar.middleware.DebugToolbarMiddleware')
#     INTERNAL_IPS = ['127.0.0.1']
# except ImportError:
#     pass


# Email Backend - 开发环境使用控制台输出
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'


# 开发环境禁用 WhiteNoise 静态文件压缩
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'

# 开发环境移除 WhiteNoise 中间件（Django runserver 自动处理静态文件）
MIDDLEWARE = [m for m in MIDDLEWARE if m != 'whitenoise.middleware.WhiteNoiseMiddleware']


# 开发环境简化日志 - 只用控制台输出
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'simple': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'api': {
            'handlers': ['console'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}


print("[DEV] Using DEVELOPMENT settings")
