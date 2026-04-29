"""
URL configuration for DjangoProject project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    # Django 自带后台管理页面，主要用于直接查看/维护数据库记录。
    path('admin/', admin.site.urls),
    # 主业务 API，例如 /api/collect/、/api/timeseries/、/api/ml/train/。
    path('api/', include('api.urls')),
    # 深度学习 API 单独挂载，最终路径形如 /api/dl/train/。
    path('api/dl/', include('deep_learning.urls')),
]
