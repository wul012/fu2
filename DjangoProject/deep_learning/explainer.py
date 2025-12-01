"""
模型解释器
提取神经网络决策过程的可视化数据
"""
import os
import torch
import numpy as np
from datetime import datetime
import logging

from .lstm_model import LSTMPredictor, AttentionLSTM
from .dataset import FinancialDataProcessor

logger = logging.getLogger(__name__)

# 使用 settings.BASE_DIR 确保路径正确
try:
    from django.conf import settings
    DL_MODELS_DIR = os.path.join(str(settings.BASE_DIR), 'dl_models')
except:
    DL_MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dl_models')

# 调试日志
logger.info(f"DL_MODELS_DIR = {DL_MODELS_DIR}, exists = {os.path.exists(DL_MODELS_DIR)}")


class ModelExplainer:
    """
    模型解释器
    提取激活值、计算特征重要性、生成可视化数据
    """
    
    def __init__(self, model_path):
        """
        初始化解释器
        
        Args:
            model_path: 模型文件路径
        """
        self.model_path = model_path
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # 加载模型
        self._load_model()
    
    def _load_model(self):
        """加载模型和相关数据"""
        checkpoint = torch.load(self.model_path, map_location=self.device, weights_only=False)
        
        self.config = checkpoint.get('config', {})
        self.feature_names = checkpoint.get('feature_names', [])
        self.scaler = checkpoint.get('scaler')
        self.metrics = checkpoint.get('metrics', {})
        self.history = checkpoint.get('history', {})
        
        # 重建模型 - 根据model_type选择正确的模型类
        input_size = len(self.feature_names)
        hidden_size = self.config.get('hidden_size', 64)
        num_layers = self.config.get('num_layers', 2)
        dropout = self.config.get('dropout', 0.2)
        model_type = self.config.get('model_type', 'lstm')
        
        if model_type == 'attention_lstm':
            self.model = AttentionLSTM(input_size, hidden_size, num_layers, dropout)
        else:
            self.model = LSTMPredictor(input_size, hidden_size, num_layers, dropout)
        
        self.model.load_state_dict(checkpoint['model_state'])
        self.model.to(self.device)
        self.model.eval()
        
        logger.info(f"模型加载成功: {self.model_path}, 类型: {model_type}")
    
    def predict_with_explanation(self, input_data=None):
        """
        预测并生成解释数据
        
        Args:
            input_data: 输入数据，如果为 None 则使用最新数据
        
        Returns:
            解释结果字典
        """
        # 如果没有提供数据，加载最新数据
        if input_data is None:
            processor = FinancialDataProcessor(
                symbols=self.config.get('symbols', ['USDCNY=X', 'DX-Y.NYB']),
                target_symbol=self.config.get('target_symbol', 'USDCNY=X'),
                config=self.config
            )
            processor.scaler = self.scaler
            processor.feature_names = self.feature_names
            
            seq_len = self.config.get('seq_len', 20)
            input_data = processor.prepare_latest(seq_len)
        
        # 转换为张量
        if not isinstance(input_data, torch.Tensor):
            input_data = torch.tensor(input_data, dtype=torch.float32)
        
        input_data = input_data.to(self.device)
        
        # 预测
        with torch.no_grad():
            output = self.model(input_data)
            raw_probability = float(output.cpu().numpy()[0, 0])
            activations = self.model.get_activations()
        
        # 检查是否需要翻转预测方向（训练时检测到的）
        need_flip = self.metrics.get('need_flip', False)
        if need_flip:
            probability = 1.0 - raw_probability  # 翻转概率
        else:
            probability = raw_probability
        
        # 计算特征重要性（使用梯度方法）
        feature_importance = self._compute_feature_importance(input_data)
        
        # 生成网络结构数据
        network_structure = self._get_network_structure(activations)
        
        # 生成粒子流数据
        particle_flow = self._generate_particle_flow(
            input_data, activations, probability
        )
        
        return {
            'prediction': {
                'probability': probability,
                'direction': 'up' if probability >= 0.5 else 'down',
                'confidence': abs(probability - 0.5) * 2,
                'threshold': 0.5,
                'calibrated': need_flip  # 标记是否经过校准
            },
            'feature_importance': feature_importance,
            'network_structure': network_structure,
            'particle_flow': particle_flow,
            'history': self.history,  # 训练历史
            'model_info': {
                'path': self.model_path,
                'metrics': self.metrics,
                'feature_count': len(self.feature_names),
                'hidden_size': self.config.get('hidden_size', 64),
                'num_layers': self.config.get('num_layers', 2)
            }
        }
    
    def _compute_feature_importance(self, input_data):
        """
        计算特征重要性（使用积分梯度简化版）
        
        Returns:
            特征重要性字典
        """
        input_data.requires_grad_(True)
        
        output = self.model(input_data)
        output.backward()
        
        if input_data.grad is not None:
            # 取最后一个时间步的梯度绝对值均值
            gradients = input_data.grad.detach().abs().mean(dim=1).squeeze().cpu().numpy()
            
            # 归一化
            if gradients.sum() > 0:
                gradients = gradients / gradients.sum()
            
            importance = {}
            for i, name in enumerate(self.feature_names):
                if i < len(gradients):
                    importance[name] = float(gradients[i])
            
            # 排序
            importance = dict(sorted(
                importance.items(),
                key=lambda x: x[1],
                reverse=True
            ))
            
            return importance
        
        return {}
    
    def _get_network_structure(self, activations):
        """
        获取网络结构信息用于可视化
        
        Returns:
            网络结构字典
        """
        layers = []
        
        # 输入层
        layers.append({
            'name': 'input',
            'type': 'input',
            'size': len(self.feature_names),
            'labels': self.feature_names[:10]  # 只取前10个作为标签
        })
        
        # LSTM 层
        if 'lstm' in activations:
            lstm_act = activations['lstm']
            # lstm_act shape: (batch, seq_len, hidden_size)
            hidden_size = lstm_act.shape[-1] if len(lstm_act.shape) > 2 else lstm_act.shape[-1]
            
            # 取最后一个时间步的激活值
            if len(lstm_act.shape) == 3:
                act_values = lstm_act[0, -1, :].cpu().numpy()
            else:
                act_values = lstm_act[0, :].cpu().numpy()
            
            layers.append({
                'name': 'lstm',
                'type': 'lstm',
                'size': int(hidden_size),
                'activations': act_values[:32].tolist()  # 只取前32个用于可视化
            })
        
        # 全连接层
        fc_keys = sorted([k for k in activations.keys() if k.startswith('fc_')])
        for key in fc_keys:
            act = activations[key]
            if len(act.shape) > 1:
                act_values = act[0, :].cpu().numpy()
            else:
                act_values = act.cpu().numpy()
            
            layers.append({
                'name': key,
                'type': 'dense',
                'size': len(act_values),
                'activations': act_values.tolist()
            })
        
        # 输出层
        layers.append({
            'name': 'output',
            'type': 'output',
            'size': 2,
            'labels': ['看跌', '看涨']
        })
        
        return {
            'layers': layers,
            'connections': self._generate_connections(layers)
        }
    
    def _generate_connections(self, layers):
        """生成层间连接信息"""
        connections = []
        
        for i in range(len(layers) - 1):
            source = layers[i]
            target = layers[i + 1]
            
            # 简化：只生成部分连接用于可视化
            source_indices = list(range(min(source['size'], 10)))
            target_indices = list(range(min(target['size'], 10)))
            
            for s in source_indices:
                for t in target_indices:
                    # 随机权重（实际应该从模型中提取）
                    connections.append({
                        'source_layer': i,
                        'source_node': s,
                        'target_layer': i + 1,
                        'target_node': t,
                        'weight': float(np.random.uniform(0.1, 1.0))
                    })
        
        return connections
    
    def _generate_particle_flow(self, input_data, activations, probability):
        """
        生成粒子流动画数据
        
        Returns:
            粒子流数据列表
        """
        particles = []
        num_particles = 50
        
        # 输入特征的重要性决定粒子密度
        input_values = input_data[0, -1, :].detach().cpu().numpy()  # 最后一个时间步
        input_importance = np.abs(input_values)
        if input_importance.sum() > 0:
            input_importance = input_importance / input_importance.sum()
        
        for i in range(num_particles):
            # 选择一个特征作为起点（按重要性加权）
            if len(input_importance) > 0:
                feature_idx = np.random.choice(
                    len(input_importance),
                    p=input_importance
                )
            else:
                feature_idx = 0
            
            # 生成粒子轨迹
            particle = {
                'id': i,
                'start_feature': self.feature_names[feature_idx] if feature_idx < len(self.feature_names) else f'feature_{feature_idx}',
                'start_value': float(input_values[feature_idx]) if feature_idx < len(input_values) else 0,
                'end_direction': 'up' if probability >= 0.5 else 'down',
                'path': self._generate_particle_path(feature_idx, probability),
                'speed': float(np.random.uniform(0.5, 1.5)),
                'size': float(np.random.uniform(2, 6)),
                'color_start': self._value_to_color(float(input_values[feature_idx]) if feature_idx < len(input_values) else 0),
                'color_end': '#22c55e' if probability >= 0.5 else '#ef4444'
            }
            particles.append(particle)
        
        return {
            'particles': particles,
            'duration': 3000,  # 动画持续时间（毫秒）
            'loop': True
        }
    
    def _generate_particle_path(self, feature_idx, probability):
        """生成单个粒子的路径"""
        # 简化的路径生成：从左到右的曲线
        path = []
        steps = 20
        
        for i in range(steps):
            t = i / (steps - 1)
            x = t  # 0 到 1
            # 添加一些随机波动
            y = 0.5 + np.sin(t * np.pi * 2 + feature_idx) * 0.2 + np.random.uniform(-0.05, 0.05)
            # 最后收敛到目标
            if t > 0.8:
                target_y = 0.3 if probability >= 0.5 else 0.7
                y = y * (1 - (t - 0.8) / 0.2) + target_y * ((t - 0.8) / 0.2)
            
            path.append({'x': float(x), 'y': float(y)})
        
        return path
    
    def _value_to_color(self, value):
        """将数值转换为颜色"""
        # 归一化到 -1 到 1
        norm_value = np.clip(value, -1, 1)
        
        if norm_value >= 0:
            # 正值：蓝色到紫色
            r = int(100 + norm_value * 55)
            g = int(100 + norm_value * 2)
            b = int(200 + norm_value * 55)
        else:
            # 负值：蓝色到青色
            r = int(100 + abs(norm_value) * 2)
            g = int(100 + abs(norm_value) * 100)
            b = int(200 + abs(norm_value) * 55)
        
        return f'#{r:02x}{g:02x}{b:02x}'


def _clean_nan_values(obj):
    """递归清理字典/列表中的NaN值"""
    import math
    if isinstance(obj, dict):
        return {k: _clean_nan_values(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_clean_nan_values(v) for v in obj]
    elif isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    return obj


def list_available_models():
    """
    列出所有可用的深度学习模型
    
    Returns:
        模型信息列表
    """
    models = []
    
    logger.info(f"[list_available_models] DL_MODELS_DIR = {DL_MODELS_DIR}")
    logger.info(f"[list_available_models] exists = {os.path.exists(DL_MODELS_DIR)}")
    
    if not os.path.exists(DL_MODELS_DIR):
        logger.warning(f"[list_available_models] 目录不存在!")
        return models
    
    files = os.listdir(DL_MODELS_DIR)
    logger.info(f"[list_available_models] files = {files}")
    
    for filename in files:
        if filename.endswith('.pt'):
            filepath = os.path.join(DL_MODELS_DIR, filename)
            logger.info(f"[list_available_models] 尝试加载: {filepath}")
            
            try:
                checkpoint = torch.load(filepath, map_location='cpu', weights_only=False)
                logger.info(f"[list_available_models] 加载成功: {filename}, keys={list(checkpoint.keys())}")
                
                # 清理NaN值防止JSON序列化错误
                models.append({
                    'name': filename[:-3],  # 去掉 .pt
                    'path': filepath,
                    'created_at': checkpoint.get('created_at'),
                    'metrics': _clean_nan_values(checkpoint.get('metrics', {})),
                    'config': _clean_nan_values(checkpoint.get('config', {})),
                    'feature_count': len(checkpoint.get('feature_names', []))
                })
            except Exception as e:
                logger.error(f"无法加载模型 {filename}: {e}", exc_info=True)
    
    return models


def get_model_details(model_path):
    """
    获取模型详细信息
    
    Args:
        model_path: 模型路径
    
    Returns:
        模型详情字典
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"模型不存在: {model_path}")
    
    checkpoint = torch.load(model_path, map_location='cpu', weights_only=False)
    
    return {
        'path': model_path,
        'created_at': checkpoint.get('created_at'),
        'config': _clean_nan_values(checkpoint.get('config', {})),
        'feature_names': checkpoint.get('feature_names', []),
        'metrics': _clean_nan_values(checkpoint.get('metrics', {})),
        'history': _clean_nan_values(checkpoint.get('history', {}))
    }
