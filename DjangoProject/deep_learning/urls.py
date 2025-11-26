"""
深度学习模块 URL 配置
"""
from django.urls import path
from . import views

urlpatterns = [
    # 模型训练
    path('train/', views.train_lstm, name='dl_train'),
    
    # 模型列表
    path('models/', views.list_models, name='dl_list_models'),
    
    # 模型详情
    path('models/<str:model_name>/', views.model_detail, name='dl_model_detail'),
    
    # 删除模型
    path('models/<str:model_name>/delete/', views.delete_model, name='dl_delete_model'),
    
    # 预测
    path('predict/', views.predict, name='dl_predict'),
    
    # 决策解释（粒子流）
    path('explain/', views.explain, name='dl_explain'),
    
    # 网络结构
    path('structure/<str:model_name>/', views.get_network_structure, name='dl_structure'),
]
