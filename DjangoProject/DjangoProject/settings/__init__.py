"""
Django Settings Package
根据环境变量自动加载对应配置
"""
import os

env = os.getenv('DJANGO_ENV', 'development')

if env == 'production':
    from .production import *
elif env == 'testing':
    from .testing import *
else:
    from .development import *





