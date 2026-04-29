#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys


def main():
    """Run administrative tasks."""
    # Django 通过 DJANGO_SETTINGS_MODULE 找到配置入口。
    # 这里指向 DjangoProject.settings，而 settings/__init__.py 会再按 DJANGO_ENV
    # 自动选择 development / testing / production 配置。
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'DjangoProject.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    # execute_from_command_line 会解析命令行参数，例如：
    # python manage.py runserver / migrate / createsuperuser / check
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
