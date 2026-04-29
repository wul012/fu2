"""
机器学习相关的API视图
"""
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
import os
import json
import logging
import os
import pandas as pd
import numpy as np
from sklearn.metrics import f1_score, balanced_accuracy_score, accuracy_score, precision_score, recall_score
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
import joblib
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
from django.utils import timezone
from .models import ModelRun, Prediction
from .ml_models import MLModel, train_model_pipeline
from .feature_engineering import build_feature_set
from .data_cleaning import DataCleaner, align_multiple_series
import logging

logger = logging.getLogger(__name__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.path.join(BASE_DIR, 'logs')


@api_view(['POST'])
def train_ml_model(request):
    """
    训练机器学习模型
    POST /api/ml/train/
    {
        "symbols": ["USDCNY=X", "DX-Y.NYB"],
        "target_symbol": "USDCNY=X",
        "model_type": "ridge",
        "config": {
            "start_date": "2024-01-01",
            "add_lags": true,
            "lags": [1, 2, 3, 5, 7],
            "add_rolling": true,
            "windows": [5, 10, 20]
        }
    }
    """
    try:
        # 解析参数：
        # symbols 是参与建模的全部序列，target_symbol 是其中“要预测”的目标。
        symbols = request.data.get('symbols', [])
        target_symbol = request.data.get('target_symbol')
        model_type = request.data.get('model_type', 'ridge')
        feature_config = request.data.get('config', {})
        
        if not symbols or not target_symbol:
            return Response({
                'error': '缺少必要参数: symbols 和 target_symbol'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 设置默认配置。前端没传的选项会在这里补齐，保证训练流程有完整参数。
        feature_config.setdefault('add_lags', True)
        feature_config.setdefault('lags', [1, 2, 3, 5, 7])
        feature_config.setdefault('add_rolling', True)
        feature_config.setdefault('windows', [5, 10, 20])
        feature_config.setdefault('add_technical', True)
        feature_config.setdefault('target_type', 'continuous')
        feature_config.setdefault('horizon', 1)
        feature_config.setdefault('label_threshold', 0.0015)
        feature_config.setdefault('ret_lags', [1, 2, 5])
        feature_config.setdefault('ret_ma_windows', [5, 10])
        
        logger.info(f"Training {model_type} model for {target_symbol}")
        
        # 确保目标符号包含在符号列表中
        if target_symbol not in symbols:
            symbols.append(target_symbol)

        # 预检查各符号数据可用性，提前给前端友好错误，而不是在训练中途崩溃。
        missing = []
        empty = []
        for s in symbols:
            df = DataCleaner(s).load_data()
            if df is None or df.empty:
                empty.append(s)
        if empty:
            return Response({
                'error': '以下符号没有数据，请先在数据采集页面拉取或更换符号',
                'empty_symbols': empty
            }, status=status.HTTP_400_BAD_REQUEST)

        # 若为方向任务，走分类训练分支：
        # 输出不是具体价格，而是未来 horizon 天后是否“上涨/看涨”。
        if feature_config.get('target_type') == 'direction':
            # 对齐数据：把多个 symbol 合并为同一日期索引的表格。
            start_date = feature_config.get('start_date')
            aligned = align_multiple_series(symbols, start_date=start_date, end_date=feature_config.get('end_date'))
            if aligned.empty or target_symbol not in aligned.columns:
                return Response({'error': '无法构建特征：对齐数据为空或缺失目标列'}, status=status.HTTP_400_BAD_REQUEST)

            # 收益率矩阵：方向预测通常更关注涨跌幅，而不是绝对价格。
            ret = aligned.pct_change()
            X = pd.DataFrame(index=aligned.index)
            # 特征：ret_lag, ret_ma
            for sym in symbols:
                if sym not in ret.columns:
                    continue
                for l in feature_config.get('ret_lags', [1,2,5]):
                    X[f'{sym}_ret_lag{l}'] = ret[sym].shift(int(l))
                for w in feature_config.get('ret_ma_windows', [5,10]):
                    X[f'{sym}_ret_ma{w}'] = ret[sym].rolling(int(w)).mean()

            # 目标标签：
            # fut_ret > threshold 标记为 1；fut_ret < -threshold 标记为 0；
            # 中间小波动会保持 NaN，后面 dropna 去掉，减少噪声标签。
            horizon = int(feature_config.get('horizon', 10) or 10)
            thr = float(feature_config.get('label_threshold', 0.0015))
            fut = aligned[target_symbol].shift(-horizon)
            fut_ret = fut / aligned[target_symbol] - 1.0
            y = pd.Series(np.nan, index=aligned.index)
            y[fut_ret > thr] = 1
            y[fut_ret < -thr] = 0

            df = X.copy()
            df['target'] = y
            df = df.dropna()
            if df.empty or df.shape[0] < 100:
                return Response({'error': f'样本量不足以训练分类模型（{df.shape[0]} 条），请扩大日期范围'}, status=status.HTTP_400_BAD_REQUEST)

            feature_names = [c for c in df.columns if c != 'target']
            n = len(df)
            i_train = int(n * 0.7)
            i_val = int(n * 0.85)
            X_train, y_train = df.iloc[:i_train][feature_names].values, df.iloc[:i_train]['target'].astype(int).values
            X_val, y_val = df.iloc[i_train:i_val][feature_names].values, df.iloc[i_train:i_val]['target'].astype(int).values
            X_test, y_test = df.iloc[i_val:][feature_names].values, df.iloc[i_val:]['target'].astype(int).values

            # 标准化：逻辑回归对特征尺度敏感，因此先做 StandardScaler。
            scaler = StandardScaler()
            X_train_s = scaler.fit_transform(X_train)
            X_val_s = scaler.transform(X_val)
            X_test_s = scaler.transform(X_test)

            # 简单超参扫描 (C)：
            # C 越小正则越强，越能防止过拟合；这里用验证集挑一个折中值。
            best_est = None
            best_val_f1 = -1
            best_C = None
            for C in [0.1, 0.5, 1.0, 2.0, 5.0]:
                lr = LogisticRegression(max_iter=1000, class_weight='balanced', C=C, solver='lbfgs')
                lr.fit(X_train_s, y_train)
                # 概率校准
                try:
                    clf = CalibratedClassifierCV(lr, method='sigmoid', cv=3)
                except TypeError:
                    clf = CalibratedClassifierCV(estimator=lr, method='sigmoid', cv=3)
                clf.fit(X_train_s, y_train)
                proba_val = clf.predict_proba(X_val_s)[:,1]
                # 阈值微调：扩大范围 + 平衡性约束，优先 F1 其次 Balanced Acc。
                # 金融方向预测中，单纯 0.5 阈值不一定是最合适的交易判断点。
                thr_candidates = np.round(np.arange(0.45, 0.91, 0.01), 2)
                chosen_thr = 0.5
                chosen_f1 = -1
                chosen_recall = -1
                chosen_bal = -1
                cands = []
                for t in thr_candidates:
                    yv = (proba_val >= t).astype(int)
                    rec_pos = recall_score(y_val, yv, zero_division=0)
                    rec_neg = recall_score(y_val, yv, pos_label=0, zero_division=0)
                    f1 = f1_score(y_val, yv, zero_division=0)
                    bal = balanced_accuracy_score(y_val, yv)
                    pos_rate = float(np.mean(yv)) if len(yv) > 0 else 0.0
                    # 平衡性约束：避免“全阳性”或“几乎全阳性”
                    valid_balance = (pos_rate >= 0.10 and pos_rate <= 0.90) and (rec_neg >= 0.30)
                    cands.append((t, rec_pos, f1, bal, pos_rate, rec_neg, valid_balance))

                # 选择策略：先 recall 阶梯（0.7/0.6/0.5）且满足平衡，再退化到平衡最大
                tiers = [0.7, 0.6, 0.5]
                picked = None
                for req in tiers:
                    subset = [c for c in cands if c[1] >= req and c[6]]
                    if subset:
                        picked = max(subset, key=lambda c: (c[2], c[3]))
                        break
                if picked is None:
                    subset = [c for c in cands if c[6]]
                    if subset:
                        picked = max(subset, key=lambda c: c[3])
                    else:
                        picked = max(cands, key=lambda c: c[3])

                chosen_thr, chosen_recall, chosen_f1, chosen_bal = picked[0], picked[1], picked[2], picked[3]
                if chosen_f1 > best_val_f1:
                    best_val_f1 = chosen_f1
                    best_est = (clf, chosen_thr)
                    best_C = C

            clf, decision_threshold = best_est

            # 测试集评估：训练和验证都不能再参与最终打分，避免自我感觉过好。
            proba_test = clf.predict_proba(X_test_s)[:,1]
            y_pred_t = (proba_test >= decision_threshold).astype(int)
            metrics_test = {
                'accuracy': float(accuracy_score(y_test, y_pred_t)),
                'precision': float(precision_score(y_test, y_pred_t, zero_division=0)),
                'recall': float(recall_score(y_test, y_pred_t, zero_division=0)),
                'f1': float(f1_score(y_test, y_pred_t, zero_division=0)),
                'balanced_accuracy': float(balanced_accuracy_score(y_test, y_pred_t))
            }

            # 保存模型：把分类器、标准化器、特征名和训练元信息打包到 joblib。
            model_path = f"models/direction_{target_symbol.replace('=', '')}.joblib"
            os.makedirs(os.path.dirname(model_path), exist_ok=True)
            payload = {
                'model': clf,
                'scaler': scaler,
                'feature_names': feature_names,
                'metrics': metrics_test,
                'model_type': 'direction_logreg_calibrated',
                'metadata': {
                    'target_symbol': target_symbol,
                    'feature_symbols': symbols,
                    'start_date': feature_config.get('start_date'),
                    'horizon': horizon,
                    'label_threshold': thr,
                    'decision_threshold': float(decision_threshold),
                    'C': best_C,
                    'ret_lags': feature_config.get('ret_lags'),
                    'ret_ma_windows': feature_config.get('ret_ma_windows')
                }
            }
            joblib.dump(payload, model_path)

            # 追加到本地日志文件（JSON Lines）
            try:
                os.makedirs(LOGS_DIR, exist_ok=True)
                log_entry = {
                    'timestamp': timezone.now().isoformat(),
                    'task_type': 'classification',
                    'model_type': 'direction_logreg_calibrated',
                    'model_path': model_path,
                    'target_symbol': target_symbol,
                    'feature_symbols': symbols,
                    'date_range': {
                        'start': feature_config.get('start_date'),
                        'end': feature_config.get('end_date')
                    },
                    'horizon': horizon,
                    'label_threshold': thr,
                    'decision_threshold': float(decision_threshold),
                    'C': best_C,
                    'ret_lags': feature_config.get('ret_lags'),
                    'ret_ma_windows': feature_config.get('ret_ma_windows'),
                    'samples': {
                        'train': int(i_train),
                        'val': int(i_val - i_train),
                        'test': int(n - i_val)
                    },
                    'features': len(feature_names),
                    'metrics': metrics_test
                }
                with open(os.path.join(LOGS_DIR, 'training_runs.jsonl'), 'a', encoding='utf-8') as f:
                    f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
            except Exception:
                logger.warning('Failed to write training log file', exc_info=True)

            # 附加可读型 Markdown 日志
            try:
                os.makedirs('logs', exist_ok=True)
                md_lines = []
                md_lines.append(f"## {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                md_lines.append(f"- task: classification\n")
                md_lines.append(f"- model: direction_logreg_calibrated\n")
                md_lines.append(f"- target: {target_symbol}\n")
                md_lines.append(f"- horizon: {horizon}\n")
                md_lines.append(f"- label_threshold: {thr}\n")
                md_lines.append(f"- C: {best_C}\n")
                md_lines.append(f"- decision_threshold: {float(decision_threshold):.2f}\n")
                md_lines.append(f"- features: {len(feature_names)}\n")
                md_lines.append(f"- samples: train {int(i_train)}, val {int(i_val - i_train)}, test {int(n - i_val)}\n")
                md_lines.append(
                    f"- metrics: Acc {metrics_test['accuracy']:.4f}, Rec {metrics_test['recall']:.4f}, F1 {metrics_test['f1']:.4f}, BalAcc {metrics_test['balanced_accuracy']:.4f}\n\n"
                )
                with open(os.path.join(LOGS_DIR, 'training_runs.md'), 'a', encoding='utf-8') as f:
                    f.writelines(md_lines)
            except Exception:
                logger.warning('Failed to write markdown training log', exc_info=True)

            # 记录运行
            try:
                defaults = {
                    'name': f"direction_{target_symbol}",
                    'algorithm': 'logreg_calibrated',
                    'task_type': 'classification',
                    'parameters': {'feature_config': feature_config},
                    'metrics': {'test': metrics_test, 'threshold': decision_threshold},
                    'model_path': model_path,
                    'status': 'completed',
                    'start_time': timezone.now(),
                    'end_time': timezone.now(),
                }
                ModelRun.objects.update_or_create(model_path=model_path, defaults=defaults)
            except Exception:
                logger.warning('Failed to persist ModelRun for classification', exc_info=True)

            return Response({
                'status': 'success',
                'model_type': 'direction_logreg_calibrated',
                'model_path': model_path,
                'metrics': {
                    'train': None,
                    'test': metrics_test,
                    'cv': None
                },
                'feature_importance': {},
                'samples': {
                    'train': int(i_train),
                    'test': int(n - i_val)
                },
                'features': len(feature_names)
            }, status=status.HTTP_201_CREATED)

        # ===== 回归任务分支（原逻辑） =====
        # 构建特征集：会调用 feature_engineering.py 生成 lag/rolling/技术指标等列。
        feature_df = build_feature_set(symbols, target_symbol, feature_config)
        
        if feature_df.empty:
            return Response({
                'error': '特征集为空，请检查日期范围、符号是否有重叠数据'
            }, status=status.HTTP_400_BAD_REQUEST)
        # 最小样本与特征检查
        if feature_df.shape[0] < 20:
            return Response({
                'error': f'样本量不足（{feature_df.shape[0]} 条），请扩大日期范围或选择更多符号（至少20条样本）'
            }, status=status.HTTP_400_BAD_REQUEST)
        if feature_df.shape[1] <= 1:
            return Response({
                'error': '没有可用特征列，请启用特征工程或添加更多数据源'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 训练配置会跟模型一起保存，预测时需要它来重建相同的特征列。
        train_config = {
            'model_type': model_type,
            'model_params': request.data.get('model_params', {}),
            'test_size': 0.2,
            'cross_validate': True,
            'model_path': f'models/{model_type}_{target_symbol.replace("=", "")}.joblib',
            'meta': {
                'target_symbol': target_symbol,
                'feature_symbols': symbols,
                'feature_config': feature_config,
                'horizon': feature_config.get('horizon', 1),
                'date_range': {
                    'start': feature_config.get('start_date'),
                    'end': feature_config.get('end_date')
                }
            }
        }
        
        # 训练模型：核心 sklearn 流程在 ml_models.train_model_pipeline 中。
        result = train_model_pipeline(feature_df, train_config)

        # 落库模型运行信息（便于后续预测记录关联）
        try:
            algo = model_type
            task_type = 'regression' if feature_config.get('target_type', 'continuous') == 'continuous' else 'classification'
            run_name = f"{model_type}_{target_symbol}"
            defaults = {
                'name': run_name,
                'algorithm': algo,
                'task_type': task_type,
                'parameters': train_config,
                'metrics': {
                    'train': result.get('train_metrics'),
                    'test': result.get('test_metrics'),
                    'cv': result.get('cv_metrics'),
                },
                'model_path': result.get('model_path'),
                'status': 'completed',
                'start_time': timezone.now(),
                'end_time': timezone.now(),
            }
            ModelRun.objects.update_or_create(model_path=result.get('model_path'), defaults=defaults)
        except Exception as _:
            logger.warning("Failed to persist ModelRun record", exc_info=True)

        # 追加到本地日志文件（回归训练）
        try:
            os.makedirs('logs', exist_ok=True)
            log_entry = {
                'timestamp': timezone.now().isoformat(),
                'task_type': 'regression',
                'model_type': result.get('model_type'),
                'model_path': result.get('model_path'),
                'target_symbol': target_symbol,
                'feature_symbols': symbols,
                'date_range': {
                    'start': feature_config.get('start_date'),
                    'end': feature_config.get('end_date')
                },
                'horizon': feature_config.get('horizon', 1),
                'metrics': result.get('test_metrics'),
                'cv_metrics': result.get('cv_metrics'),
                'samples': {
                    'train': result.get('train_samples'),
                    'test': result.get('test_samples')
                },
                'features': result.get('feature_count'),
                'model_params': train_config.get('model_params', {})
            }
            with open(os.path.join(LOGS_DIR, 'training_runs.jsonl'), 'a', encoding='utf-8') as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
        except Exception:
            logger.warning('Failed to write training log file (regression)', exc_info=True)

        # 附加可读型 Markdown 日志（回归）
        try:
            os.makedirs('logs', exist_ok=True)
            md_lines = []
            md_lines.append(f"## {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            md_lines.append(f"- task: regression\n")
            md_lines.append(f"- model: {result.get('model_type')}\n")
            md_lines.append(f"- target: {target_symbol}\n")
            md_lines.append(f"- horizon: {feature_config.get('horizon', 1)}\n")
            md_lines.append(f"- features: {result.get('feature_count')}\n")
            md_lines.append(f"- samples: train {result.get('train_samples')}, test {result.get('test_samples')}\n")
            tm = result.get('test_metrics') or {}
            md_lines.append(
                f"- metrics: R2 {tm.get('r2')}, RMSE {tm.get('rmse')}, MAE {tm.get('mae')}\n\n"
            )
            with open(os.path.join(LOGS_DIR, 'training_runs.md'), 'a', encoding='utf-8') as f:
                f.writelines(md_lines)
        except Exception:
            logger.warning('Failed to write markdown training log (regression)', exc_info=True)

        return Response({
            'status': 'success',
            'model_type': result['model_type'],
            'model_path': result['model_path'],
            'metrics': {
                'train': result['train_metrics'],
                'test': result['test_metrics'],
                'cv': result['cv_metrics']
            },
            'feature_importance': result['feature_importance'],
            'samples': {
                'train': result['train_samples'],
                'test': result['test_samples']
            },
            'features': result['feature_count']
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Training failed: {str(e)}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def delete_model(request):
    """
    删除已保存的模型文件
    POST /api/ml/delete-model/
    {
        "path": "models/ridge_USDCNYX.joblib"
    }
    或批量：{"paths": ["models/a.joblib", "models/b.joblib"]}
    """
    try:
        payload = request.data or {}
        paths = []
        if 'path' in payload:
            paths = [payload.get('path')]
        elif 'paths' in payload and isinstance(payload.get('paths'), list):
            paths = payload.get('paths')
        else:
            return Response({'error': '缺少必要参数 path 或 paths'}, status=status.HTTP_400_BAD_REQUEST)

        deleted = []
        failed = []
        for p in paths:
            if not p:
                failed.append({'path': p, 'reason': '空路径'})
                continue
            norm = os.path.normpath(p).replace('\\', '/')
            if not norm.startswith('models/'):
                failed.append({'path': p, 'reason': '仅允许删除 models/ 目录下的文件'})
                continue
            if not os.path.exists(p):
                failed.append({'path': p, 'reason': '文件不存在'})
                continue
            try:
                os.remove(p)
                deleted.append(p)
            except Exception as ex:
                failed.append({'path': p, 'reason': str(ex)})

        return Response({'deleted': deleted, 'failed': failed})

    except Exception as e:
        logger.error(f"Delete model failed: {str(e)}", exc_info=True)
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def predict_next_value(request):
    """
    使用训练好的模型进行真实预测
    POST /api/ml/predict/
    {
        "model_path": "models/ridge_USDCNYX.joblib"
    }
    """
    try:
        model_path = request.data.get('model_path')
        user_symbol = request.data.get('symbol')  # 兼容旧参数
        
        if not model_path:
            return Response({
                'error': '缺少必要参数: model_path'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型文件不存在: {model_path}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # 加载模型文件，同时取出训练时保存的 metadata。
        model = MLModel.load_model(model_path)
        meta = getattr(model, 'metadata', {}) or {}
        target_symbol = meta.get('target_symbol')
        feature_symbols = meta.get('feature_symbols') or []
        feature_config = meta.get('feature_config') or {}
        horizon = int(meta.get('horizon', feature_config.get('horizon', 1) or 1))
        
        if not target_symbol or not feature_symbols:
            return Response({
                'error': '模型缺少元信息，请使用最新版本重新训练模型（需要包含 target_symbol 和 feature_symbols）'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 如传了 symbol，必须与目标变量一致
        if user_symbol and user_symbol != target_symbol:
            return Response({
                'error': '预测符号必须与模型的目标变量一致',
                'expected': target_symbol,
                'got': user_symbol
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 生成与训练一致的特征（最后一行）。
        # 预测时最重要的是特征顺序和训练时一致，否则模型会“看错列”。
        from .feature_engineering import FeatureEngineer
        # 预测应使用最新数据：保留训练的 start_date 以保证窗口可用，但忽略 end_date
        # 统一选择开始日期：优先 metadata.start_date 其后 meta.date_range.start，再到 feature_config.start_date
        start_date = meta.get('start_date') or (meta.get('date_range') or {}).get('start') or feature_config.get('start_date')
        aligned_df = align_multiple_series(
            feature_symbols,
            start_date=start_date,
            end_date=None
        )
        if aligned_df.empty:
            return Response({'error': '无法对齐最新数据，请检查各符号是否有最新数据'}, status=status.HTTP_400_BAD_REQUEST)

        feature_names = getattr(model, 'feature_names', []) or []
        # 判断是否为方向（二分类）模型：依据元信息与特征命名。
        # 这是为了兼容不同历史版本保存下来的模型文件。
        is_direction = bool(
            (meta.get('decision_threshold') is not None) or
            (meta.get('label_threshold') is not None or meta.get('label_value') is not None) or
            any(('_ret_' in str(n)) or str(n).startswith('spread_') for n in feature_names)
        )

        if is_direction:
            # 构建与训练一致的“收益率派生特征”矩阵，仅保留模型使用的列。
            ret = aligned_df.pct_change()
            X = pd.DataFrame(index=aligned_df.index)
            for name in feature_names:
                try:
                    if '_ret_lag' in name:
                        sym, lag = name.rsplit('_ret_lag', 1)
                        X[name] = ret[sym].shift(int(lag))
                    elif '_ret_ma' in name:
                        sym, w = name.rsplit('_ret_ma', 1)
                        X[name] = ret[sym].rolling(int(w)).mean()
                    elif name.startswith('spread_ma') and 'DX-Y.NYB' in ret.columns and target_symbol in ret.columns:
                        w = int(name.replace('spread_ma', ''))
                        X[name] = (ret[target_symbol] - ret['DX-Y.NYB']).rolling(w).mean()
                    elif name.startswith('spread_ewm') and 'DX-Y.NYB' in ret.columns and target_symbol in ret.columns:
                        s = int(name.replace('spread_ewm', ''))
                        X[name] = (ret[target_symbol] - ret['DX-Y.NYB']).ewm(span=s, adjust=False).mean()
                    else:
                        X[name] = np.nan
                except Exception:
                    X[name] = np.nan

            # 取最近一条“完整特征”记录（不再以 0 填充，避免失真）。
            Xf = X[feature_names]
            Xf_complete = Xf.dropna()
            if Xf_complete.empty:
                return Response({'error': '最新一行特征尚不完整，请等待更多数据或减小窗口大小'}, status=status.HTTP_400_BAD_REQUEST)

            latest_row = Xf_complete.iloc[-1]
            latest_idx = Xf_complete.index[-1]
            latest_feature_date = latest_idx.strftime('%Y-%m-%d')

            try:
                X_scaled = model.scaler.transform(np.array([latest_row.values]))
            except Exception:
                X_scaled = np.array([latest_row.values])

            clf = model.model
            if hasattr(clf, 'predict_proba'):
                prob_up = float(clf.predict_proba(X_scaled)[:, 1][0])
            elif hasattr(clf, 'decision_function'):
                from scipy.special import expit
                prob_up = float(expit(clf.decision_function(X_scaled))[0])
            else:
                # 回退：将预测值映射到[0,1]
                raw = float(clf.predict(X_scaled)[0])
                prob_up = float(1.0 / (1.0 + np.exp(-raw)))

            thr = float(meta.get('decision_threshold', 0.5))
            decision = int(prob_up >= thr)

            # 预测日期（按 horizon 推进）
            from datetime import timedelta
            predict_ts = latest_idx + timedelta(days=horizon)
            predict_date = predict_ts.strftime('%Y-%m-%d')
            y_hat = decision  # 为兼容前端旧字段
        else:
            # 回归模型：沿用原通用特征工程流水线，构造当前最新一行输入。
            engineer = FeatureEngineer(aligned_df)
            if feature_config.get('add_lags', True):
                engineer.add_lag_features(lags=feature_config.get('lags', [1, 2, 3, 5, 7]))
            if feature_config.get('add_rolling', True):
                engineer.add_rolling_features(windows=feature_config.get('windows', [5, 10, 20]),
                                              features=feature_config.get('rolling_features', ['mean', 'std']))
            if feature_config.get('add_pct_change', True):
                engineer.add_pct_change_features(periods=feature_config.get('pct_periods', [1, 5, 10]))
            if feature_config.get('add_technical', True):
                temp_df = pd.DataFrame({target_symbol: aligned_df[target_symbol]})
                temp_engineer = FeatureEngineer(temp_df)
                temp_engineer.add_technical_indicators(price_col=target_symbol)
                engineer.feature_df = pd.concat([engineer.feature_df, temp_engineer.feature_df.drop(columns=[target_symbol])], axis=1)
            if feature_config.get('add_date', True):
                engineer.add_date_features()

            feature_df = engineer.get_features(drop_na=True)
            if feature_df.empty:
                return Response({'error': '最新特征行为空，可能是窗口期过大或数据不足'}, status=status.HTTP_400_BAD_REQUEST)

            latest_row = feature_df.iloc[-1]
            latest_feature_date = feature_df.index[-1].strftime('%Y-%m-%d')

            # 按训练时的特征顺序对齐
            x = latest_row.reindex(model.feature_names)
            x = x.fillna(0.0)  # 缺失特征置0以保证推断不中断
            X_scaled = model.scaler.transform(np.array([x.values]))
            y_hat = float(model.predict(X_scaled)[0])

            # 预测日期（粗略按天加 horizon）
            from datetime import timedelta
            predict_ts = feature_df.index[-1] + timedelta(days=horizon)
            predict_date = predict_ts.strftime('%Y-%m-%d')

        # 落库预测记录，方便之后在后台或接口中追溯模型预测历史。
        db_saved = False
        try:
            # 查找对应的 ModelRun
            run = ModelRun.objects.filter(model_path=model_path).order_by('-created_at').first()
            if not run:
                # 若无记录，创建一个简要的
                run = ModelRun.objects.create(
                    name=f"{model.model_type}_{target_symbol}",
                    algorithm=model.model_type,
                    task_type=('classification' if is_direction else 'regression'),
                    parameters={'metadata': meta},
                    metrics=model.metrics,
                    model_path=model_path,
                    status='completed',
                    start_time=timezone.now(),
                    end_time=timezone.now(),
                )
            # 量化预测值到 6 位小数，避免数据库精度错误
            pred_dec = Decimal(str(y_hat)).quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)

            Prediction.objects.update_or_create(
                model_run=run,
                target_date=predict_ts.date(),
                defaults={
                    'predicted_value': pred_dec,
                    'metadata': {
                        'latest_feature_date': latest_feature_date,
                        'horizon': horizon,
                        'target_symbol': target_symbol,
                        'feature_symbols': feature_symbols,
                        **({'prob_up': prob_up, 'threshold': thr} if is_direction else {}),
                    }
                }
            )
            db_saved = True
        except Exception:
            logger.warning("Failed to persist prediction record", exc_info=True)

        return Response({
            'status': 'success',
            'symbol': target_symbol,
            'latest_feature_date': latest_feature_date,
            'predict_date': predict_date,
            'prediction': y_hat,
            **({'prob_up': prob_up, 'threshold': thr, 'horizon': horizon, 'task': 'classification'} if is_direction else {}),
            'db_saved': db_saved,
            'model_info': {
                'type': model.model_type,
                'features': len(model.feature_names),
                'r2': model.metrics.get('r2')
            }
        })
        
    except Exception as e:
        logger.error(f"Prediction failed: {str(e)}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def list_models(request):
    """
    列出所有已训练的模型
    GET /api/ml/models/
    """
    try:
        # 模型文件统一保存在 DjangoProject/models 下，后缀为 .joblib。
        models_dir = 'models'
        
        if not os.path.exists(models_dir):
            return Response({
                'models': []
            })
        
        models = []
        for filename in os.listdir(models_dir):
            if filename.endswith('.joblib'):
                filepath = os.path.join(models_dir, filename)
                file_size = os.path.getsize(filepath)
                
                try:
                    # 尝试加载模型获取元信息
                    model = MLModel.load_model(filepath)
                    models.append({
                        'filename': filename,
                        'path': filepath,
                        'size': file_size,
                        'model_type': model.model_type,
                        'features': len(model.feature_names),
                        'metrics': model.metrics
                    })
                except:
                    # 如果加载失败，只返回基本信息
                    models.append({
                        'filename': filename,
                        'path': filepath,
                        'size': file_size
                    })
        
        return Response({
            'models': models,
            'count': len(models)
        })
        
    except Exception as e:
        logger.error(f"List models failed: {str(e)}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def model_info(request):
    """
    获取模型详细信息
    GET /api/ml/model-info/?path=models/ridge_USDCNYX.joblib
    """
    try:
        model_path = request.query_params.get('path')
        
        if not model_path:
            return Response({
                'error': '缺少参数: path'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型文件不存在: {model_path}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # 加载模型
        model = MLModel.load_model(model_path)
        
        return Response({
            'path': model_path,
            'model_type': model.model_type,
            'features': {
                'count': len(model.feature_names),
                'names': model.feature_names[:20]  # 只返回前20个
            },
            'metrics': model.metrics,
            'metadata': getattr(model, 'metadata', {})
        })
        
    except Exception as e:
        logger.error(f"Get model info failed: {str(e)}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def feature_importance(request):
    """
    获取模型的特征重要性
    GET /api/ml/feature-importance/?path=models/ridge_USDCNYX.joblib
    """
    try:
        model_path = request.query_params.get('path')
        
        if not model_path:
            return Response({
                'error': '缺少参数: path'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型文件不存在: {model_path}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # 加载模型
        model = MLModel.load_model(model_path)

        importance = model.get_feature_importance()

        if not importance:
            meta = getattr(model, 'metadata', {}) or {}
            feature_names = getattr(model, 'feature_names', []) or []
            target_symbol = meta.get('target_symbol')
            feature_symbols = meta.get('feature_symbols') or []
            start_date = meta.get('start_date')
            horizon = int(meta.get('horizon', 1))
            label_thr = meta.get('label_threshold') or meta.get('label_value')
            if target_symbol and feature_symbols and label_thr is not None and feature_names:
                aligned = align_multiple_series(feature_symbols, start_date=start_date)
                if not aligned.empty and target_symbol in aligned.columns:
                    ret = aligned.pct_change()
                    X = pd.DataFrame(index=aligned.index)
                    for name in feature_names:
                        if '_ret_lag' in name:
                            sym, lag = name.split('_ret_lag')
                            try:
                                X[name] = ret[sym].shift(int(lag))
                            except Exception:
                                X[name] = np.nan
                        elif '_ret_ma' in name:
                            sym, w = name.split('_ret_ma')
                            try:
                                X[name] = ret[sym].rolling(int(w)).mean()
                            except Exception:
                                X[name] = np.nan
                        elif name.startswith('spread_ma') and 'DX-Y.NYB' in ret.columns and target_symbol in ret.columns:
                            try:
                                w = int(name.replace('spread_ma', ''))
                                X[name] = (ret[target_symbol] - ret['DX-Y.NYB']).rolling(w).mean()
                            except Exception:
                                X[name] = np.nan
                        elif name.startswith('spread_ewm') and 'DX-Y.NYB' in ret.columns and target_symbol in ret.columns:
                            try:
                                s = int(name.replace('spread_ewm', ''))
                                X[name] = (ret[target_symbol] - ret['DX-Y.NYB']).ewm(span=s, adjust=False).mean()
                            except Exception:
                                X[name] = np.nan
                        else:
                            X[name] = np.nan

                    future = aligned[target_symbol].shift(-horizon)
                    fut_ret = future / aligned[target_symbol] - 1.0
                    y = pd.Series(np.nan, index=aligned.index)
                    y[fut_ret > float(label_thr)] = 1
                    y[fut_ret < -float(label_thr)] = 0

                    df = X.copy()
                    df['target'] = y
                    df = df.dropna()
                    if not df.empty:
                        Xf = df[feature_names]
                        yf = df['target'].astype(int)
                        # 加快计算：仅取最近最多400条
                        if len(Xf) > 400:
                            Xf = Xf.iloc[-400:]
                            yf = yf.iloc[-400:]
                        try:
                            Xs = model.scaler.transform(Xf.values)
                        except Exception:
                            Xs = Xf.values

                        clf = model.model
                        if hasattr(clf, 'predict_proba'):
                            proba = clf.predict_proba(Xs)[:, 1]
                        elif hasattr(clf, 'decision_function'):
                            from scipy.special import expit
                            proba = expit(clf.decision_function(Xs))
                        else:
                            proba = clf.predict(Xs)

                        thr = float(meta.get('decision_threshold', 0.5))
                        y_pred = (proba >= thr).astype(int)
                        base = f1_score(yf, y_pred, zero_division=0)

                        drops = {}
                        Xtmp = Xf.copy()
                        rng = np.random.default_rng(42)
                        for col in feature_names:
                            backup = Xtmp[col].copy()
                            Xtmp[col] = rng.permutation(Xtmp[col].values)
                            try:
                                Xs2 = model.scaler.transform(Xtmp.values)
                            except Exception:
                                Xs2 = Xtmp.values
                            if hasattr(clf, 'predict_proba'):
                                p2 = clf.predict_proba(Xs2)[:, 1]
                            elif hasattr(clf, 'decision_function'):
                                from scipy.special import expit
                                p2 = expit(clf.decision_function(Xs2))
                            else:
                                p2 = clf.predict(Xs2)
                            y2 = (p2 >= thr).astype(int)
                            m2 = f1_score(yf, y2, zero_division=0)
                            drops[col] = float(max(0.0, base - m2))
                            Xtmp[col] = backup

                        importance = dict(sorted(drops.items(), key=lambda kv: kv[1], reverse=True)[:20])

        return Response({
            'model_type': model.model_type,
            'feature_importance': importance
        })
        
    except Exception as e:
        logger.error(f"Get feature importance failed: {str(e)}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
