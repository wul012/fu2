"""
深度学习模块 API 视图
提供 LSTM 训练、预测、解释的接口
"""
import os
import logging
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .trainer import train_lstm_pipeline, DL_MODELS_DIR
from .explainer import ModelExplainer, list_available_models, get_model_details

logger = logging.getLogger(__name__)


@api_view(['POST'])
def train_lstm(request):
    """
    训练 LSTM 模型
    
    POST /api/dl/train/
    {
        "symbols": ["USDCNY=X", "DX-Y.NYB", "GC=F"],
        "target_symbol": "USDCNY=X",
        "config": {
            "start_date": "2023-01-01",
            "seq_len": 20,
            "hidden_size": 64,
            "num_layers": 2,
            "dropout": 0.2,
            "epochs": 100,
            "learning_rate": 0.001,
            "batch_size": 32,
            "horizon": 5,
            "label_threshold": 0.001
        }
    }
    """
    try:
        # 深度学习训练参数来自前端“AI决策流”页面。
        # symbols 是输入序列，target_symbol 是要预测方向的目标。
        symbols = request.data.get('symbols', ['USDCNY=X', 'DX-Y.NYB'])
        target_symbol = request.data.get('target_symbol', 'USDCNY=X')
        user_config = request.data.get('config', {})
        
        if target_symbol not in symbols:
            symbols.append(target_symbol)
        
        # 使用更长的历史数据（10年）
        start_date = '2015-01-01'
            
        # 这里把前端传来的配置和后端推荐默认值合并成完整训练配置。
        config = {
            'symbols': symbols,
            'target_symbol': target_symbol,
            'start_date': start_date,
            'seq_len': user_config.get('seq_len', 40),  # 看2个月历史，捕捉中期趋势
            'hidden_size': user_config.get('hidden_size', 32),  # 简单模型避免学噪音
            'num_layers': user_config.get('num_layers', 1),  # 单层足够
            'dropout': user_config.get('dropout', 0.3),
            'epochs': user_config.get('epochs', 200),
            'learning_rate': user_config.get('learning_rate', 0.001),
            'batch_size': user_config.get('batch_size', 32),
            'early_stopping': user_config.get('early_stopping', 25),
            'horizon': user_config.get('horizon', 10),  # 预测2周后，适合趋势交易
            'label_threshold': user_config.get('label_threshold', 0.01),  # 只预测1%以上波动，过滤噪音
            'ret_lags': user_config.get('ret_lags', [1, 3, 5, 10, 20]),  # 中长期滞后
            'ret_ma_windows': user_config.get('ret_ma_windows', [10, 20, 60]),  # 中长期均线
            'use_technical_indicators': user_config.get('use_technical_indicators', True),
            'model_type': user_config.get('model_type', 'attention_lstm'),
            'ensemble_runs': user_config.get('ensemble_runs', 1)  # 集成训练次数
        }
        
        ensemble_runs = config.get('ensemble_runs', 1)
        logger.info(f"开始训练 LSTM: {target_symbol}, 集成次数: {ensemble_runs}")
        
        # 集成训练：多次训练取最优。
        # 神经网络训练带随机性，多跑几次再选 F1 最好的模型更稳定。
        best_result = None
        best_f1 = -1
        all_model_paths = []  # 记录所有模型路径
        
        for run in range(ensemble_runs):
            if ensemble_runs > 1:
                logger.info(f"集成训练 {run + 1}/{ensemble_runs}")
            
            # v5 风格：流水线不接收 seed，保持核心训练逻辑一致
            result = train_lstm_pipeline(config)
            
            # 记录模型路径
            model_path = result.get('model_path')
            if model_path:
                all_model_paths.append(model_path)
            
            # 获取 F1 分数
            f1 = result.get('metrics', {}).get('f1', 0)
            
            if f1 > best_f1:
                best_f1 = f1
                best_result = result
                logger.info(f"新的最佳模型: F1={f1:.4f}")
        
        # 删除非最优模型
        if ensemble_runs > 1 and best_result:
            best_path = best_result.get('model_path')
            for path in all_model_paths:
                if path and path != best_path and os.path.exists(path):
                    try:
                        os.remove(path)
                        logger.info(f"删除非最优模型: {path}")
                    except Exception as e:
                        logger.warning(f"删除模型失败: {e}")
            logger.info(f"集成训练完成，最佳 F1: {best_f1:.4f}")
        
        result = best_result
        
        return Response(result, status=status.HTTP_201_CREATED)
    
    except Exception as e:
        logger.error(f"LSTM 训练失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def list_models(request):
    """
    列出所有深度学习模型
    
    GET /api/dl/models/
    """
    try:
        # 调试信息会一起返回给前端，方便确认模型目录是否正确。
        import os
        debug_path = DL_MODELS_DIR
        debug_exists = os.path.exists(debug_path)
        debug_files = os.listdir(debug_path) if debug_exists else []
        
        models = list_available_models()
        return Response({
            'models': models,
            'count': len(models),
            '_debug': {
                'path': debug_path,
                'exists': debug_exists,
                'files': debug_files
            }
        })
    except Exception as e:
        logger.error(f"列出模型失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def model_detail(request, model_name):
    """
    获取模型详情
    
    GET /api/dl/models/<model_name>/
    """
    try:
        model_path = os.path.join(DL_MODELS_DIR, f"{model_name}.pt")
        details = get_model_details(model_path)
        return Response(details)
    except FileNotFoundError as e:
        return Response({
            'error': str(e)
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"获取模型详情失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['DELETE'])
def delete_model(request, model_name):
    """
    删除模型
    
    DELETE /api/dl/models/<model_name>/
    """
    try:
        model_path = os.path.join(DL_MODELS_DIR, f"{model_name}.pt")
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型不存在: {model_name}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        os.remove(model_path)
        logger.info(f"模型已删除: {model_name}")
        
        return Response({
            'status': 'success',
            'message': f'模型 {model_name} 已删除'
        })
    except Exception as e:
        logger.error(f"删除模型失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def predict(request):
    """
    使用模型进行预测
    
    POST /api/dl/predict/
    {
        "model_path": "dl_models/lstm_USDCNYX_20241126.pt"
    }
    """
    try:
        # model_path 是 .pt 文件路径，通常来自 /api/dl/models/ 返回的列表。
        model_path = request.data.get('model_path')
        
        if not model_path:
            return Response({
                'error': '缺少 model_path 参数'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型不存在: {model_path}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # ModelExplainer 负责加载 PyTorch 模型，并生成预测和可视化所需解释数据。
        explainer = ModelExplainer(model_path)
        result = explainer.predict_with_explanation()
        
        return Response(result)
    
    except Exception as e:
        logger.error(f"预测失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def explain(request):
    """
    获取模型决策解释（用于粒子流可视化）
    
    POST /api/dl/explain/
    {
        "model_path": "dl_models/lstm_USDCNYX_20241126.pt"
    }
    """
    try:
        # explain 和 predict 目前使用同一套底层逻辑，只是前端用于不同展示区域。
        model_path = request.data.get('model_path')
        
        if not model_path:
            return Response({
                'error': '缺少 model_path 参数'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型不存在: {model_path}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        explainer = ModelExplainer(model_path)
        result = explainer.predict_with_explanation()
        
        return Response(result)
    
    except Exception as e:
        logger.error(f"解释失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_network_structure(request, model_name):
    """
    获取网络结构（用于静态可视化）
    
    GET /api/dl/structure/<model_name>/
    """
    try:
        # 根据模型名拼出实际文件路径，再从保存文件中解析网络结构。
        model_path = os.path.join(DL_MODELS_DIR, f"{model_name}.pt")
        
        if not os.path.exists(model_path):
            return Response({
                'error': f'模型不存在: {model_name}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        explainer = ModelExplainer(model_path)
        result = explainer.predict_with_explanation()
        
        return Response({
            'network_structure': result['network_structure'],
            'model_info': result['model_info']
        })
    
    except Exception as e:
        logger.error(f"获取网络结构失败: {e}", exc_info=True)
        return Response({
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
