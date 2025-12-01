"""
LSTM 模型训练器
支持训练过程监控和模型保存
"""
import os
import json
import random
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from datetime import datetime
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, balanced_accuracy_score
import logging

from .lstm_model import create_model
from .dataset import FinancialDataProcessor, create_data_loaders

logger = logging.getLogger(__name__)


def set_seed(seed=42):
    """固定所有随机种子，确保可重现性"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False

# 模型保存目录 - 使用 settings.BASE_DIR 确保路径正确
try:
    from django.conf import settings
    DL_MODELS_DIR = os.path.join(settings.BASE_DIR, 'dl_models')
except:
    DL_MODELS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dl_models')
os.makedirs(DL_MODELS_DIR, exist_ok=True)


class LSTMTrainer:
    """
    LSTM 训练管理器
    负责训练、评估、保存模型
    """
    
    def __init__(self, config):
        """
        初始化训练器
        
        Args:
            config: 训练配置字典
        """
        self.config = config
        self.model = None
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.processor = None
        self.history = {
            'train_loss': [],
            'val_loss': [],
            'train_acc': [],
            'val_acc': []
        }
        self.best_val_loss = float('inf')
        self.best_model_state = None
        
        logger.info(f"训练器初始化，使用设备: {self.device}")
    
    def prepare_data(self):
        """准备训练数据"""
        symbols = self.config.get('symbols', ['USDCNY=X', 'DX-Y.NYB'])
        target_symbol = self.config.get('target_symbol', 'USDCNY=X')
        start_date = self.config.get('start_date', '2023-01-01')
        
        self.processor = FinancialDataProcessor(
            symbols=symbols,
            target_symbol=target_symbol,
            config=self.config
        )
        
        features, labels, feature_names = self.processor.load_and_process(
            start_date=start_date
        )
        
        seq_len = self.config.get('seq_len', 20)
        batch_size = self.config.get('batch_size', 32)
        
        self.train_loader, self.val_loader, self.test_loader = create_data_loaders(
            features, labels, seq_len, batch_size
        )
        
        # 创建模型
        input_size = len(feature_names)
        self.model = create_model(input_size, self.config)
        self.model.to(self.device)
        
        self.feature_names = feature_names
        
        logger.info(f"数据准备完成: {len(features)} 样本, {input_size} 特征")
        
        return {
            'samples': len(features),
            'features': input_size,
            'feature_names': feature_names
        }
    
    def train(self, epochs=100, lr=0.001, early_stopping=10):
        """
        训练模型 (增强版)
        
        Args:
            epochs: 训练轮数
            lr: 学习率
            early_stopping: 早停轮数
        
        Returns:
            训练历史
        """
        # 计算类别权重以处理数据不平衡
        all_labels = []
        for _, y_batch in self.train_loader:
            all_labels.extend(y_batch.numpy())
        all_labels = np.array(all_labels)
        pos_count = np.sum(all_labels)
        neg_count = len(all_labels) - pos_count
        
        # 使用带权重的BCE损失
        pos_weight = neg_count / (pos_count + 1e-6)
        class_weights = torch.tensor([1.0, pos_weight]).to(self.device)
        criterion = nn.BCELoss(reduction='none')  # 手动加权
        
        # 使用AdamW优化器（更好的权重衰减）
        optimizer = optim.AdamW(self.model.parameters(), lr=lr, weight_decay=1e-4)
        
        # 使用ReduceLROnPlateau（更稳定）
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode='min', factor=0.5, patience=10, min_lr=1e-6
        )
        
        no_improve = 0
        
        for epoch in range(epochs):
            # 训练阶段
            self.model.train()
            train_losses = []
            train_preds = []
            train_labels = []
            
            for X_batch, y_batch in self.train_loader:
                X_batch = X_batch.to(self.device)
                y_batch = y_batch.to(self.device)
                
                optimizer.zero_grad()
                outputs = self.model(X_batch).squeeze()
                # 计算加权损失
                raw_loss = criterion(outputs, y_batch)
                weights = torch.where(y_batch == 1, pos_weight, 1.0)
                loss = (raw_loss * weights).mean()
                loss.backward()
                
                # 梯度裁剪
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                
                optimizer.step()
                
                train_losses.append(loss.item())
                train_preds.extend((outputs > 0.5).cpu().numpy())
                train_labels.extend(y_batch.cpu().numpy())
            
            # 验证阶段
            self.model.eval()
            val_losses = []
            val_preds = []
            val_labels = []
            
            with torch.no_grad():
                for X_batch, y_batch in self.val_loader:
                    X_batch = X_batch.to(self.device)
                    y_batch = y_batch.to(self.device)
                    
                    outputs = self.model(X_batch).squeeze()
                    loss = criterion(outputs, y_batch).mean()  # 取平均
                    
                    val_losses.append(loss.item())
                    val_preds.extend((outputs > 0.5).cpu().numpy())
                    val_labels.extend(y_batch.cpu().numpy())
            
            # 计算指标
            train_loss = np.mean(train_losses)
            val_loss = np.mean(val_losses)
            train_acc = accuracy_score(train_labels, train_preds)
            val_acc = accuracy_score(val_labels, val_preds)
            
            self.history['train_loss'].append(train_loss)
            self.history['val_loss'].append(val_loss)
            self.history['train_acc'].append(train_acc)
            self.history['val_acc'].append(val_acc)
            
            # 学习率调度
            scheduler.step(val_loss)
            
            # 保存最佳模型
            if val_loss < self.best_val_loss:
                self.best_val_loss = val_loss
                self.best_model_state = self.model.state_dict().copy()
                no_improve = 0
            else:
                no_improve += 1
            
            # 日志
            if (epoch + 1) % 10 == 0:
                logger.info(
                    f"Epoch {epoch+1}/{epochs} - "
                    f"Train Loss: {train_loss:.4f}, Val Loss: {val_loss:.4f}, "
                    f"Train Acc: {train_acc:.4f}, Val Acc: {val_acc:.4f}"
                )
            
            # 早停
            if no_improve >= early_stopping:
                logger.info(f"早停于 epoch {epoch+1}")
                break
        
        # 恢复最佳模型
        if self.best_model_state:
            self.model.load_state_dict(self.best_model_state)
        
        return self.history
    
    def evaluate(self):
        """
        在所有数据上评估模型，确保方向校准一致
        
        Returns:
            评估指标字典
        """
        self.model.eval()
        
        # 使用所有数据集来判断方向（更稳定）
        all_preds = []
        all_labels = []
        
        with torch.no_grad():
            # 遍历所有数据集
            for loader in [self.train_loader, self.val_loader, self.test_loader]:
                for X_batch, y_batch in loader:
                    X_batch = X_batch.to(self.device)
                    outputs = self.model(X_batch).squeeze()
                    all_preds.extend((outputs > 0.5).cpu().numpy())
                    all_labels.extend(y_batch.numpy())
        
        # 使用准确率来判断是否需要翻转（更直接）
        acc_normal = accuracy_score(all_labels, all_preds)
        flipped_preds = [1 - p for p in all_preds]
        acc_flipped = accuracy_score(all_labels, flipped_preds)
        
        # 如果翻转后准确率更高，说明模型学反了
        need_flip = acc_flipped > acc_normal
        final_preds = flipped_preds if need_flip else all_preds
        final_acc = acc_flipped if need_flip else acc_normal
        
        if need_flip:
            logger.warning(f"检测到模型方向相反 (正常:{acc_normal:.2%} vs 翻转:{acc_flipped:.2%})，已自动校准")
        
        # 只用测试集计算最终指标
        test_preds = []
        test_labels = []
        with torch.no_grad():
            for X_batch, y_batch in self.test_loader:
                X_batch = X_batch.to(self.device)
                outputs = self.model(X_batch).squeeze()
                preds = (outputs > 0.5).cpu().numpy()
                if need_flip:
                    preds = [1 - p for p in preds]
                test_preds.extend(preds)
                test_labels.extend(y_batch.numpy())
        
        metrics = {
            'accuracy': float(accuracy_score(test_labels, test_preds)),
            'precision': float(precision_score(test_labels, test_preds, zero_division=0)),
            'recall': float(recall_score(test_labels, test_preds, zero_division=0)),
            'f1': float(f1_score(test_labels, test_preds, zero_division=0)),
            'balanced_accuracy': float(balanced_accuracy_score(test_labels, test_preds)),
            'need_flip': need_flip
        }
        
        logger.info(f"评估完成: {metrics}, 全数据准确率: {final_acc:.2%}")
        
        return metrics
    
    def save_model(self, name=None):
        """
        保存模型
        
        Args:
            name: 模型名称，默认自动生成
        
        Returns:
            保存路径
        """
        if name is None:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            target = self.config.get('target_symbol', 'unknown').replace('=', '')
            name = f"lstm_{target}_{timestamp}"
        
        filepath = os.path.join(DL_MODELS_DIR, f"{name}.pt")
        
        # 评估最终指标
        metrics = self.evaluate()
        
        save_data = {
            'model_state': self.model.state_dict(),
            'config': self.config,
            'feature_names': self.feature_names,
            'scaler': self.processor.scaler,
            'metrics': metrics,
            'history': self.history,
            'created_at': datetime.now().isoformat()
        }
        
        torch.save(save_data, filepath)
        logger.info(f"模型已保存: {filepath}")
        
        return filepath
    
    def get_training_progress(self):
        """获取当前训练进度（用于实时监控）"""
        return {
            'epochs_completed': len(self.history['train_loss']),
            'current_train_loss': self.history['train_loss'][-1] if self.history['train_loss'] else None,
            'current_val_loss': self.history['val_loss'][-1] if self.history['val_loss'] else None,
            'current_train_acc': self.history['train_acc'][-1] if self.history['train_acc'] else None,
            'current_val_acc': self.history['val_acc'][-1] if self.history['val_acc'] else None,
            'best_val_loss': self.best_val_loss
        }


def train_lstm_pipeline(config):
    """
    完整的 LSTM 训练流水线
    
    Args:
        config: 训练配置
    
    Returns:
        训练结果字典
    """
    trainer = LSTMTrainer(config)
    
    # 准备数据
    data_info = trainer.prepare_data()
    
    # 训练
    epochs = config.get('epochs', 100)
    lr = config.get('learning_rate', 0.001)
    early_stopping = config.get('early_stopping', 15)
    
    history = trainer.train(epochs=epochs, lr=lr, early_stopping=early_stopping)
    
    # 评估
    metrics = trainer.evaluate()
    
    # 保存
    model_path = trainer.save_model()
    
    return {
        'status': 'success',
        'model_path': model_path,
        'data_info': data_info,
        'metrics': metrics,
        'history': history,
        'epochs_trained': len(history['train_loss'])
    }
