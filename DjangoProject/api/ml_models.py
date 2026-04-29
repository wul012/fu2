"""
机器学习模型模块
"""
import warnings
# 静默 sklearn 版本不一致警告
warnings.filterwarnings('ignore', category=UserWarning, module='sklearn')

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score, TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge, Lasso, ElasticNet
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
import joblib
import logging
import os
from django.utils import timezone
from .models import ModelRun, FeatureSet
import json

logger = logging.getLogger(__name__)

try:
    from xgboost import XGBRegressor
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False
    logger.warning("XGBoost not available, install with: pip install xgboost")


class MLModel:
    """机器学习模型基类"""
    
    def __init__(self, model_type='ridge', **kwargs):
        """
        初始化模型
        :param model_type: 模型类型 ('ridge', 'lasso', 'rf', 'xgboost')
        :param kwargs: 模型超参数
        """
        self.model_type = model_type
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = []
        self.metrics = {}
        self.kwargs = kwargs
        self.metadata = {}
        
        self._init_model()
    
    def _init_model(self):
        """初始化具体模型"""
        # 这里把字符串 model_type 映射到 sklearn/xgboost 的具体模型类。
        if self.model_type == 'ridge':
            alpha = self.kwargs.get('alpha', 1.0)
            self.model = Ridge(alpha=alpha, random_state=42)
        
        elif self.model_type == 'lasso':
            alpha = self.kwargs.get('alpha', 1.0)
            self.model = Lasso(alpha=alpha, random_state=42)
        
        elif self.model_type == 'elasticnet':
            alpha = self.kwargs.get('alpha', 1.0)
            l1_ratio = self.kwargs.get('l1_ratio', 0.5)  # 0=Ridge, 1=Lasso, 0.5=混合
            self.model = ElasticNet(alpha=alpha, l1_ratio=l1_ratio, random_state=42)
        
        elif self.model_type == 'rf':
            n_estimators = self.kwargs.get('n_estimators', 100)
            max_depth = self.kwargs.get('max_depth', None)
            self.model = RandomForestRegressor(
                n_estimators=n_estimators,
                max_depth=max_depth,
                random_state=42,
                n_jobs=1
            )
        
        elif self.model_type == 'xgboost':
            if not XGBOOST_AVAILABLE:
                raise ImportError("XGBoost not installed")
            
            n_estimators = self.kwargs.get('n_estimators', 100)
            max_depth = self.kwargs.get('max_depth', 6)
            learning_rate = self.kwargs.get('learning_rate', 0.1)
            
            self.model = XGBRegressor(
                n_estimators=n_estimators,
                max_depth=max_depth,
                learning_rate=learning_rate,
                random_state=42,
                n_jobs=1
            )
        
        else:
            raise ValueError(f"Unknown model type: {self.model_type}")
    
    def prepare_data(self, df: pd.DataFrame, target_col='target', test_size=0.2):
        """
        准备训练数据
        :param df: 特征数据框
        :param target_col: 目标列名
        :param test_size: 测试集比例
        :return: X_train, X_test, y_train, y_test
        """
        # 分离特征和目标：X 是输入变量，y 是模型要预测的答案。
        X = df.drop(columns=[target_col])
        y = df[target_col]
        
        self.feature_names = X.columns.tolist()
        
        # 时间序列不能随机打乱，因此 shuffle=False，保持历史在前、未来在后。
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42, shuffle=False
        )
        
        # 标准化只用训练集 fit，再 transform 测试集，避免测试信息泄漏。
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        return X_train_scaled, X_test_scaled, y_train, y_test
    
    def train(self, X_train, y_train):
        """训练模型"""
        logger.info(f"Training {self.model_type} model with {X_train.shape[0]} samples...")
        self.model.fit(X_train, y_train)
        logger.info("Training completed")
    
    def predict(self, X):
        """预测"""
        return self.model.predict(X)
    
    def evaluate(self, X_test, y_test):
        """评估模型"""
        y_pred = self.predict(X_test)
        
        mse = mean_squared_error(y_test, y_pred)
        rmse = np.sqrt(mse)
        mae = mean_absolute_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        
        # 方向准确率（对于价格预测）
        if len(y_test) > 1:
            y_test_diff = np.diff(y_test)
            y_pred_diff = np.diff(y_pred)
            direction_accuracy = np.mean(np.sign(y_test_diff) == np.sign(y_pred_diff))
        else:
            direction_accuracy = None
        
        self.metrics = {
            'mse': float(mse),
            'rmse': float(rmse),
            'mae': float(mae),
            'r2': float(r2),
            'direction_accuracy': (float(direction_accuracy) if direction_accuracy is not None else None)
        }
        
        logger.info(f"Model evaluation - RMSE: {rmse:.4f}, R²: {r2:.4f}, MAE: {mae:.4f}")
        
        return self.metrics
    
    def cross_validate(self, X, y, cv=5):
        """交叉验证（带异常保护）"""
        try:
            if X is None or y is None:
                return None
            n_samples = len(y)
            if n_samples < max(2, cv):
                logger.warning(f"Skip cross-validate: samples={n_samples} < cv={cv}")
                return None
            cv_scores = cross_val_score(
                self.model, X, y,
                cv=cv,
                scoring='neg_mean_squared_error',
                n_jobs=1  # Windows编码问题，使用单进程
            )
            cv_rmse = np.sqrt(-cv_scores)
            cv_metrics = {
                'cv_rmse_mean': float(cv_rmse.mean()),
                'cv_rmse_std': float(cv_rmse.std()),
                'cv_scores': cv_rmse.tolist()
            }
            logger.info(f"Cross-validation - RMSE: {cv_rmse.mean():.4f} ± {cv_rmse.std():.4f}")
            return cv_metrics
        except Exception as e:
            logger.warning(f"Cross-validation failed: {str(e)}")
            return None
    
    def get_feature_importance(self):
        """获取特征重要性"""
        if not self.feature_names:
            return {}
        
        importance = None
        try:
            if self.model_type in ['rf', 'xgboost'] and hasattr(self.model, 'feature_importances_'):
                importance = self.model.feature_importances_
            elif self.model_type in ['ridge', 'lasso', 'elasticnet'] and hasattr(self.model, 'coef_'):
                importance = np.abs(self.model.coef_)
        except Exception as e:
            logger.warning(f"Failed to get feature importance: {str(e)}")
        
        if importance is not None:
            feature_importance = dict(zip(self.feature_names, importance.tolist()))
            # 排序
            feature_importance = dict(sorted(
                feature_importance.items(), 
                key=lambda x: x[1], 
                reverse=True
            )[:20])  # 取前20个
            
            return feature_importance
        
        return {}
    
    def save_model(self, filepath, metadata=None):
        """保存模型，包含可选元信息"""
        # 确保保存目录存在
        dirpath = os.path.dirname(filepath)
        if dirpath and not os.path.exists(dirpath):
            os.makedirs(dirpath, exist_ok=True)

        if metadata is not None:
            self.metadata = metadata

        joblib.dump({
            'model': self.model,
            'scaler': self.scaler,
            'feature_names': self.feature_names,
            'metrics': self.metrics,
            'model_type': self.model_type,
            'metadata': self.metadata
        }, filepath)
        logger.info(f"Model saved to {filepath}")
    
    @classmethod
    def load_model(cls, filepath):
        """加载模型"""
        data = joblib.load(filepath)

        # 兼容自定义/分类模型：若 model_type 不在已知集合，先用 'ridge' 占位再覆盖属性
        saved_type = data.get('model_type', 'ridge')
        known = {'ridge', 'lasso', 'elasticnet', 'rf', 'xgboost'}
        init_type = saved_type if saved_type in known else 'ridge'
        instance = cls(model_type=init_type)
        instance.model = data.get('model', None)
        instance.scaler = data.get('scaler', StandardScaler())
        instance.feature_names = data.get('feature_names', [])
        instance.metrics = data.get('metrics', {})
        instance.metadata = data.get('metadata', {})
        instance.model_type = saved_type
        
        logger.info(f"Model loaded from {filepath}")
        return instance


def train_model_pipeline(feature_df: pd.DataFrame, config: dict) -> dict:
    """
    完整的模型训练流水线
    :param feature_df: 特征数据框
    :param config: 训练配置
    :return: 训练结果
    """
    model_type = config.get('model_type', 'ridge')
    target_col = config.get('target_col', 'target')
    test_size = config.get('test_size', 0.2)
    
    # 创建模型对象；后续流程固定为：准备数据 -> 调参 -> 训练 -> 评估 -> 保存。
    model_kwargs = config.get('model_params', {})
    model = MLModel(model_type=model_type, **model_kwargs)

    # 准备数据（已标准化）
    X_train, X_test, y_train, y_test = model.prepare_data(
        feature_df, 
        target_col=target_col,
        test_size=test_size
    )

    # ===== 简单超参搜索（基于 TimeSeriesSplit 的 CV）=====
    # TimeSeriesSplit 会按时间向前滚动验证，比普通 KFold 更适合时序任务。
    try:
        Xcv = X_train  # 已标准化
        ycv = y_train
        tscv = TimeSeriesSplit(n_splits=min(5, max(2, len(ycv)//20)))
        best_params = None
        best_score = float('inf')
        candidate_models = []
        if model_type == 'ridge':
            for a in [0.01, 0.1, 1.0, 10.0, 100.0]:
                candidate_models.append(('ridge', Ridge(alpha=a, random_state=42), {'alpha': a}))
        elif model_type == 'lasso':
            for a in [0.001, 0.01, 0.1, 1.0, 10.0]:
                candidate_models.append(('lasso', Lasso(alpha=a, random_state=42), {'alpha': a}))
        elif model_type == 'elasticnet':
            for a in [0.01, 0.1, 1.0, 10.0]:
                for l1 in [0.2, 0.5, 0.8]:  # L1比例：0.2偏Ridge，0.8偏Lasso
                    candidate_models.append(('elasticnet', ElasticNet(alpha=a, l1_ratio=l1, random_state=42), {'alpha': a, 'l1_ratio': l1}))
        elif model_type == 'xgboost' and XGBOOST_AVAILABLE:
            from xgboost import XGBRegressor
            for n in [100, 200]:
                for md in [3, 6]:
                    for lr in [0.05, 0.1]:
                        est = XGBRegressor(n_estimators=n, max_depth=md, learning_rate=lr, random_state=42, n_jobs=1)
                        candidate_models.append(('xgboost', est, {'n_estimators': n, 'max_depth': md, 'learning_rate': lr}))
        elif model_type == 'rf':
            for n in [200, 400]:
                for md in [None, 6, 10]:
                    for leaf in [1, 3]:
                        est = RandomForestRegressor(n_estimators=n, max_depth=md, min_samples_leaf=leaf, random_state=42, n_jobs=1)
                        candidate_models.append(('rf', est, {'n_estimators': n, 'max_depth': md, 'min_samples_leaf': leaf}))
        else:
            candidate_models = [(model_type, model.model, model.kwargs)]

        for _, est, params in candidate_models:
            try:
                scores = cross_val_score(est, Xcv, ycv, cv=tscv, scoring='neg_mean_squared_error', n_jobs=1)
                rmse = np.sqrt(-scores.mean())
                if rmse < best_score:
                    best_score = rmse
                    best_params = params
                    model.model = est
            except Exception:
                continue
        # 将选中的参数合并回 kwargs 便于保存
        if isinstance(model.kwargs, dict) and best_params:
            model.kwargs.update(best_params)
    except Exception:
        # 回退到默认模型
        logger.warning('Hyperparameter CV search failed, using default params', exc_info=True)

    # 训练
    model.train(X_train, y_train)
    
    # 评估
    train_metrics = model.evaluate(X_train, y_train)
    test_metrics = model.evaluate(X_test, y_test)
    
    # 交叉验证
    cv_metrics = None
    if config.get('cross_validate', False):
        X_all = np.vstack([X_train, X_test])
        y_all = pd.concat([y_train, y_test])
        cv_metrics = model.cross_validate(X_all, y_all, cv=config.get('cv_folds', 5))
    
    # 特征重要性
    feature_importance = model.get_feature_importance()
    
    # 保存模型时同时保存 scaler、feature_names、metadata，这样预测时能复用同样流程。
    model_path = config.get('model_path', f'/tmp/model_{model_type}.joblib')
    model.save_model(model_path, metadata=config.get('meta'))
    
    result = {
        'model_type': model_type,
        'model_path': model_path,
        'train_metrics': train_metrics,
        'test_metrics': test_metrics,
        'cv_metrics': cv_metrics,
        'feature_importance': feature_importance,
        'feature_count': len(model.feature_names),
        'train_samples': len(y_train),
        'test_samples': len(y_test),
        'model_params': getattr(model, 'kwargs', {})
    }
    
    logger.info(f"Training pipeline completed for {model_type}")
    
    return result


def compare_models(feature_df: pd.DataFrame, model_types=['ridge', 'lasso', 'rf']) -> pd.DataFrame:
    """
    比较多个模型
    :param feature_df: 特征数据框
    :param model_types: 要比较的模型类型列表
    :return: 比较结果 DataFrame
    """
    results = []
    
    for model_type in model_types:
        try:
            logger.info(f"Training {model_type}...")
            
            config = {
                'model_type': model_type,
                'test_size': 0.2,
                'cross_validate': True
            }
            
            result = train_model_pipeline(feature_df, config)
            
            results.append({
                'model': model_type,
                'train_r2': result['train_metrics']['r2'],
                'test_r2': result['test_metrics']['r2'],
                'train_rmse': result['train_metrics']['rmse'],
                'test_rmse': result['test_metrics']['rmse'],
                'cv_rmse': result['cv_metrics']['cv_rmse_mean'] if result['cv_metrics'] else None
            })
            
        except Exception as e:
            logger.error(f"Failed to train {model_type}: {str(e)}")
            results.append({
                'model': model_type,
                'error': str(e)
            })
    
    comparison_df = pd.DataFrame(results)
    logger.info("Model comparison completed")
    
    return comparison_df
