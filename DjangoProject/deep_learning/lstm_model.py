"""
LSTM 神经网络模型定义
用于金融时序预测（方向分类）
"""
import torch
import torch.nn as nn
import numpy as np


class LSTMPredictor(nn.Module):
    """
    LSTM 价格方向预测模型 (优化版)
    支持提取中间层激活值用于可视化
    """
    
    def __init__(self, input_size, hidden_size=64, num_layers=2, dropout=0.2):
        """
        初始化 LSTM 模型
        
        Args:
            input_size: 输入特征维度
            hidden_size: LSTM 隐藏层大小
            num_layers: LSTM 层数
            dropout: Dropout 比例
        """
        super().__init__()
        
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        # LSTM 层 (单向，更稳定)
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 全连接层 - 优化版
        self.fc = nn.Sequential(
            nn.LayerNorm(hidden_size),  # LayerNorm比BatchNorm更适合序列
            nn.Linear(hidden_size, hidden_size // 2),
            nn.GELU(),  # GELU激活函数
            nn.Dropout(dropout),
            nn.Linear(hidden_size // 2, 32),
            nn.GELU(),
            nn.Dropout(dropout * 0.5),
            nn.Linear(32, 1),
            nn.Sigmoid()  # 保持Sigmoid以兼容BCELoss
        )
        
        # 用于存储中间激活值
        self._activations = {}
        self._register_hooks()
    
    def _register_hooks(self):
        """注册钩子以捕获中间层激活值"""
        def get_activation(name):
            def hook(module, input, output):
                if isinstance(output, tuple):
                    self._activations[name] = output[0].detach()
                else:
                    self._activations[name] = output.detach()
            return hook
        
        self.lstm.register_forward_hook(get_activation('lstm'))
        for i, layer in enumerate(self.fc):
            if isinstance(layer, nn.Linear):
                layer.register_forward_hook(get_activation(f'fc_{i}'))
    
    def forward(self, x):
        """
        前向传播
        
        Args:
            x: 输入张量 (batch, seq_len, features)
        
        Returns:
            预测概率 (batch, 1)
        """
        # LSTM 编码
        lstm_out, (h_n, c_n) = self.lstm(x)
        
        # 取最后一个时间步的输出
        last_output = lstm_out[:, -1, :]
        
        # 全连接分类
        out = self.fc(last_output)
        
        return out
    
    def get_activations(self):
        """获取最近一次前向传播的中间激活值"""
        return self._activations.copy()
    
    def predict_with_explanation(self, x):
        """
        预测并返回解释信息
        
        Args:
            x: 输入张量
        
        Returns:
            dict: 包含预测结果和激活值的字典
        """
        self.eval()
        with torch.no_grad():
            prob = self.forward(x)  # 模型已包含Sigmoid，直接输出概率
            activations = self.get_activations()
        
        return {
            'probability': prob.cpu().numpy(),
            'activations': {k: v.cpu().numpy() for k, v in activations.items()}
        }


class AttentionLSTM(nn.Module):
    """
    带多头注意力机制的 LSTM (优化版)
    可以更好地解释哪些时间步更重要
    """
    
    def __init__(self, input_size, hidden_size=64, num_layers=2, dropout=0.2):
        super().__init__()
        
        self.hidden_size = hidden_size
        self.input_size = input_size
        
        # 输入投影层
        self.input_proj = nn.Linear(input_size, hidden_size)
        
        self.lstm = nn.LSTM(
            input_size=hidden_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 多头注意力层
        self.attention = nn.MultiheadAttention(
            embed_dim=hidden_size,
            num_heads=4,
            dropout=dropout,
            batch_first=True
        )
        
        # 层归一化
        self.layer_norm1 = nn.LayerNorm(hidden_size)
        self.layer_norm2 = nn.LayerNorm(hidden_size)
        
        # 前馈网络
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_size, 32),
            nn.GELU(),
            nn.Dropout(dropout * 0.5),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        
        self._attention_weights = None
        self._activations = {}  # 与LSTMPredictor兼容
        self._register_hooks()
    
    def _register_hooks(self):
        """注册钩子以捕获中间层激活值（与LSTMPredictor兼容）"""
        def get_activation(name):
            def hook(module, input, output):
                if isinstance(output, tuple):
                    self._activations[name] = output[0].detach()
                else:
                    self._activations[name] = output.detach()
            return hook
        
        self.lstm.register_forward_hook(get_activation('lstm'))
        for i, layer in enumerate(self.fc):
            if isinstance(layer, nn.Linear):
                layer.register_forward_hook(get_activation(f'fc_{i}'))
    
    def forward(self, x):
        # 输入投影
        x = self.input_proj(x)  # (batch, seq_len, hidden)
        
        # LSTM 编码
        lstm_out, _ = self.lstm(x)  # (batch, seq_len, hidden)
        lstm_out = self.layer_norm1(lstm_out)
        
        # 自注意力（查询=键=值=LSTM输出）
        attn_out, attn_weights = self.attention(
            lstm_out, lstm_out, lstm_out,
            need_weights=True
        )
        self._attention_weights = attn_weights.detach()
        
        # 残差连接
        context = lstm_out + attn_out
        context = self.layer_norm2(context)
        
        # 取最后时间步
        context = context[:, -1, :]  # (batch, hidden)
        
        # 分类
        out = self.fc(context)
        
        return out
    
    def get_attention_weights(self):
        """获取注意力权重（用于可视化）"""
        if self._attention_weights is not None:
            return self._attention_weights.cpu().numpy()
        return None
    
    def get_activations(self):
        """获取中间层激活值（与LSTMPredictor完全兼容）"""
        return self._activations.copy()
    
    def predict_with_explanation(self, x):
        """预测并返回解释信息"""
        self.eval()
        with torch.no_grad():
            prob = self.forward(x)
            activations = self.get_activations()
        
        return {
            'probability': prob.cpu().numpy(),
            'activations': {k: v.cpu().numpy() for k, v in activations.items()}
        }


def create_model(input_size, config=None):
    """
    工厂函数：创建模型实例
    
    Args:
        input_size: 输入特征维度
        config: 模型配置字典
    
    Returns:
        模型实例
    """
    if config is None:
        config = {}
    
    model_type = config.get('model_type', 'lstm')
    hidden_size = config.get('hidden_size', 64)
    num_layers = config.get('num_layers', 2)
    dropout = config.get('dropout', 0.2)
    
    if model_type == 'attention_lstm':
        return AttentionLSTM(input_size, hidden_size, num_layers, dropout)
    else:
        return LSTMPredictor(input_size, hidden_size, num_layers, dropout)
