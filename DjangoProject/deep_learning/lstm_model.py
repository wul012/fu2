"""
LSTM 神经网络模型定义
用于金融时序预测（方向分类）
"""
import torch
import torch.nn as nn
import numpy as np


class LSTMPredictor(nn.Module):
    """
    LSTM 价格方向预测模型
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
        
        # LSTM 层
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 全连接层
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 32),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
            nn.Sigmoid()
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
            prob = self.forward(x)
            activations = self.get_activations()
        
        return {
            'probability': prob.cpu().numpy(),
            'activations': {k: v.cpu().numpy() for k, v in activations.items()}
        }


class AttentionLSTM(nn.Module):
    """
    带注意力机制的 LSTM (可选升级)
    可以更好地解释哪些时间步更重要
    """
    
    def __init__(self, input_size, hidden_size=64, num_layers=2, dropout=0.2):
        super().__init__()
        
        self.hidden_size = hidden_size
        
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0
        )
        
        # 注意力层
        self.attention = nn.Sequential(
            nn.Linear(hidden_size, hidden_size // 2),
            nn.Tanh(),
            nn.Linear(hidden_size // 2, 1)
        )
        
        self.fc = nn.Sequential(
            nn.Linear(hidden_size, 32),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(32, 1),
            nn.Sigmoid()
        )
        
        self._attention_weights = None
    
    def forward(self, x):
        # LSTM 编码
        lstm_out, _ = self.lstm(x)  # (batch, seq_len, hidden)
        
        # 计算注意力权重
        attn_scores = self.attention(lstm_out)  # (batch, seq_len, 1)
        attn_weights = torch.softmax(attn_scores, dim=1)
        self._attention_weights = attn_weights.detach()
        
        # 加权求和
        context = torch.sum(lstm_out * attn_weights, dim=1)  # (batch, hidden)
        
        # 分类
        out = self.fc(context)
        
        return out
    
    def get_attention_weights(self):
        """获取注意力权重（用于可视化）"""
        if self._attention_weights is not None:
            return self._attention_weights.cpu().numpy()
        return None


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
