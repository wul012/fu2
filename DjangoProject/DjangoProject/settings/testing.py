"""
Django Testing Settings
用于自动化测试环境
"""
import os
from .base import *

SECRET_KEY = 'django-testing-secret-key-not-for-production'

DEBUG = False

ALLOWED_HOSTS = ['*']


# Database - 使用 SQLite 进行快速测试
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


# CORS
CORS_ALLOW_ALL_ORIGINS = True


# 禁用密码哈希以加速测试
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]


# 禁用限流
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
    'DEFAULT_THROTTLE_CLASSES': [],
    'DEFAULT_THROTTLE_RATES': {},
}


# 使用本地内存缓存
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
    }
}


# 简化日志
LOGGING = {
    'version': 1,
    'disable_existing_loggers': True,
    'handlers': {
        'null': {
            'class': 'logging.NullHandler',
        },
    },
    'root': {
        'handlers': ['null'],
        'level': 'CRITICAL',
    },
}


# Email
EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'


print("🧪 Using TESTING settings")





