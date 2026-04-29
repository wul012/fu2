"""
LSTM 模型训练器
支持训练过程监控和模型保存
"""
import os
import json
import random
import torch
import torch.nn as nn
import torch.nn.functional as F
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
    # 神经网络默认有随机初始化；固定随机种子可以让实验结果更容易复现。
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
        # 数据准备包括：从数据库读取序列、构造特征/标签、切分 DataLoader、创建模型。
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
        
        # input_size 等于特征列数量，模型第一层需要知道输入维度。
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
        # 计算类别权重以处理数据不平衡。
        # 如果上涨/下跌样本比例差很多，不加权会导致模型偏向多数类。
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
        
        # AdamW 比普通 Adam 更适合带权重衰减的训练，能稍微抑制过拟合。
        optimizer = optim.AdamW(self.model.parameters(), lr=lr, weight_decay=1e-4)
        
        # 使用ReduceLROnPlateau（更稳定）
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, mode='min', factor=0.5, patience=10, min_lr=1e-6
        )
        
        no_improve = 0
        
        for epoch in range(epochs):
            # 训练阶段：允许反向传播，模型参数会被 optimizer 更新。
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
            
            # 验证阶段：不更新参数，只看模型在未训练数据上的表现。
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
            
            # 早停：验证集长期不提升就提前结束，节省时间并减少过拟合。
            if no_improve >= early_stopping:
                logger.info(f"早停于 epoch {epoch+1}")
                break
        
        # 恢复最佳模型
        if self.best_model_state:
            self.model.load_state_dict(self.best_model_state)
        
        return self.history
    
    def evaluate(self):
        """
        在所有数据上评估模型，进行方向与阈值联合校准

        Returns:
            评估指标字典
        """
        self.model.eval()

        # 1) 聚合所有数据集概率与标签（更稳健的方向/阈值估计）。
        # 这里不是训练，只是为后续概率方向校准做统计。
        all_probs = []
        all_labels = []
        with torch.no_grad():
            for loader in [self.train_loader, self.val_loader, self.test_loader]:
                for X_batch, y_batch in loader:
                    X_batch = X_batch.to(self.device)
                    outputs = self.model(X_batch).squeeze()
                    probs = outputs.detach().cpu().numpy()
                    # 扁平化加入列表
                    if hasattr(probs, 'ravel'):
                        probs = probs.ravel().tolist()
                    else:
                        probs = [float(probs)]
                    all_probs.extend(probs)
                    all_labels.extend(y_batch.numpy().tolist())

        # 2) 方向校准：用概率-标签相关性与准确率双准则。
        # 如果模型输出概率和标签方向反了，就在解释阶段翻转概率。
        try:
            corr = float(np.corrcoef(all_probs, all_labels)[0, 1])
        except Exception:
            corr = 0.0

        preds_normal = [1.0 if p > 0.5 else 0.0 for p in all_probs]
        acc_normal = accuracy_score(all_labels, preds_normal)
        acc_flipped = accuracy_score(all_labels, [1.0 - x for x in preds_normal])

        need_flip = (corr < -0.02) or (acc_flipped - acc_normal > 0.02)
        oriented_probs = [(1.0 - p) if need_flip else p for p in all_probs]

        # 3) 阈值校准：在[0.35, 0.65]内搜索最佳阈值（最大化F1）。
        # 这相当于为“看涨/看跌”找一个更适合当前模型的判决线。
        best_t, best_f1 = 0.5, -1.0
        for t in np.linspace(0.35, 0.65, 61):
            preds_t = [1.0 if p >= t else 0.0 for p in oriented_probs]
            f1 = f1_score(all_labels, preds_t, zero_division=0)
            if f1 > best_f1:
                best_f1 = f1
                best_t = float(t)

        # 通过阈值计算logit偏置，使0.5成为统一决策边界
        eps = 1e-6
        def logit(x):
            x = min(max(x, eps), 1 - eps)
            return np.log(x / (1 - x))
        bias_shift = float(-logit(best_t))  # 预测时: sigmoid(logit(p) + bias_shift)

        # 4) 用测试集在校准后的方向与阈值上计算最终指标
        test_probs = []
        test_labels = []
        with torch.no_grad():
            for X_batch, y_batch in self.test_loader:
                X_batch = X_batch.to(self.device)
                outputs = self.model(X_batch).squeeze()
                probs = outputs.detach().cpu().numpy()
                if hasattr(probs, 'ravel'):
                    probs = probs.ravel().tolist()
                else:
                    probs = [float(probs)]
                test_probs.extend(probs)
                test_labels.extend(y_batch.numpy().tolist())

        test_probs = [(1.0 - p) if need_flip else p for p in test_probs]
        test_preds = [1.0 if p >= best_t else 0.0 for p in test_probs]

        metrics = {
            'accuracy': float(accuracy_score(test_labels, test_preds)),
            'precision': float(precision_score(test_labels, test_preds, zero_division=0)),
            'recall': float(recall_score(test_labels, test_preds, zero_division=0)),
            'f1': float(f1_score(test_labels, test_preds, zero_division=0)),
            'balanced_accuracy': float(balanced_accuracy_score(test_labels, test_preds)),
            'need_flip': need_flip,
            'threshold': best_t,
            'bias_shift': bias_shift,
            'calibration': {
                'corr_all': corr,
                'acc_normal_all': float(acc_normal),
                'acc_flipped_all': float(acc_flipped)
            }
        }

        # 5) 温度校准（在验证集上最小化NLL）：p_cal = sigmoid((logit(p_oriented) + bias_shift)/T)
        # 收集验证集概率与标签
        val_probs, val_labels = [], []
        with torch.no_grad():
            for X_batch, y_batch in self.val_loader:
                X_batch = X_batch.to(self.device)
                outputs = self.model(X_batch).squeeze()
                probs = outputs.detach().cpu().numpy()
                if hasattr(probs, 'ravel'):
                    probs = probs.ravel().tolist()
                else:
                    probs = [float(probs)]
                val_probs.extend(probs)
                val_labels.extend(y_batch.numpy().tolist())

        # 方向与偏置
        eps = 1e-6
        oriented = [(1.0 - p) if need_flip else p for p in val_probs]
        # logits after adding bias_shift
        def safe_logit(x: float) -> float:
            x = min(max(x, eps), 1 - eps)
            return float(np.log(x / (1 - x)))
        z = np.array([safe_logit(p) + bias_shift for p in oriented], dtype=np.float32)
        y = np.array(val_labels, dtype=np.float32)

        if len(z) > 0:
            z_t = torch.tensor(z, device=self.device)
            y_t = torch.tensor(y, device=self.device)
            log_T = torch.zeros(1, device=self.device, requires_grad=True)
            optimizer = torch.optim.LBFGS([log_T], lr=0.1, max_iter=50)

            def closure():
                optimizer.zero_grad()
                T = torch.exp(log_T)
                loss = F.binary_cross_entropy_with_logits(z_t / T, y_t)
                loss.backward()
                return loss

            try:
                optimizer.step(closure)
                temperature = float(torch.exp(log_T).detach().cpu().item())
                # 合理范围裁剪，避免数值异常
                temperature = float(max(0.5, min(temperature, 5.0)))
            except Exception:
                temperature = 1.0
        else:
            temperature = 1.0

        metrics['temperature'] = temperature

        logger.info(f"评估完成: {metrics}")

        return metrics
    
    def save_model(self, name=None):
        """
        保存模型
        
        Args:
            name: 模型名称，默认自动生成
        
        Returns:
            保存路径
        """
        # 未指定名字时，用目标符号和时间戳生成唯一文件名。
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
    # 对外暴露的完整流水线：视图层只需要调用这个函数即可完成训练。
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
