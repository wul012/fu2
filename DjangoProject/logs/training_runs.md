# Training Runs

## 2025-11-14 (manual backfill)
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.003
- ret_lags: 1,2,5,10
- ret_ma: 5,10
- features: 36
- samples: train 158, test 34
- metrics: Acc 0.6176, Rec 0.8000, F1 0.3810, BalAcc 0.6931

## 2025-11-14 14:34:04
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.0035
- C: 0.1
- decision_threshold: 0.58
- features: 36
- samples: train 136, val 29, test 30
- metrics: Acc 0.4000, Rec 0.7500, F1 0.2500, BalAcc 0.5481

## 2025-11-14 14:34:36
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.0032
- C: 0.1
- decision_threshold: 0.65
- features: 36
- samples: train 150, val 32, test 33
- metrics: Acc 0.8182, Rec 0.0000, F1 0.0000, BalAcc 0.4821

## 2025-11-14 14:35:18
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.0035
- C: 5.0
- decision_threshold: 0.45
- features: 36
- samples: train 134, val 29, test 29
- metrics: Acc 0.1724, Rec 1.0000, F1 0.2500, BalAcc 0.5200

## 2025-11-14 14:40:32
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.003
- C: 0.1
- decision_threshold: 0.62
- features: 42
- samples: train 158, val 34, test 34
- metrics: Acc 0.7647, Rec 0.4000, F1 0.3333, BalAcc 0.6138

## 2025-11-14 14:40:58
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 7
- label_threshold: 0.003
- C: 0.1
- decision_threshold: 0.54
- features: 36
- samples: train 123, val 27, test 27
- metrics: Acc 0.4074, Rec 0.3750, F1 0.2727, BalAcc 0.3980

## 2025-11-14 14:41:45
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.0032
- C: 1.0
- decision_threshold: 0.63
- features: 42
- samples: train 150, val 32, test 33
- metrics: Acc 0.7273, Rec 0.2000, F1 0.1818, BalAcc 0.5107

## 2025-11-14 14:49:31
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.47
- features: 30
- samples: train 86, val 19, test 19
- metrics: Acc 0.4737, Rec 0.7143, F1 0.5000, BalAcc 0.5238

## 2025-11-14 15:01:41
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.003
- C: 0.1
- decision_threshold: 0.60
- features: 36
- samples: train 158, val 34, test 34
- metrics: Acc 0.6176, Rec 0.8000, F1 0.3810, BalAcc 0.6931

## 2025-11-14 15:04:00
- task: regression
- model: lasso
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.845364818925127, RMSE 0.011318690976096528, MAE 0.006990808178071231

## 2025-11-14 15:04:37
- task: regression
- model: lasso
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.845364818925127, RMSE 0.011318690976096528, MAE 0.006990808178071231

## 2025-11-14 15:05:59
- task: regression
- model: rf
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.7156557746381864, RMSE 0.01534844052647849, MAE 0.011790104445718886

## 2025-11-15 02:03:35
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 10
- label_threshold: 0.003
- C: 0.1
- decision_threshold: 0.60
- features: 36
- samples: train 158, val 34, test 34
- metrics: Acc 0.6176, Rec 0.8000, F1 0.3810, BalAcc 0.6931

## 2025-11-15 02:04:00
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 10
- features: 108
- samples: train 366, test 92
- metrics: R2 -1.3819898814171818, RMSE 0.04450866856250884, MAE 0.03891323169869135

## 2025-11-15 02:16:37
- task: regression
- model: lasso
- target: USDCNY=X
- horizon: 1
- features: 108
- samples: train 373, test 94
- metrics: R2 0.8479118771332588, RMSE 0.011225086572972737, MAE 0.0070629374465608

## 2025-11-20 12:39:19
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.8244737151116539, RMSE 0.012059050940715467, MAE 0.0085946593936769

## 2025-11-20 14:44:35
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 86, val 19, test 19
- metrics: Acc 0.4211, Rec 1.0000, F1 0.5600, BalAcc 0.5417

## 2025-11-20 14:44:51
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 86, val 19, test 19
- metrics: Acc 0.4211, Rec 1.0000, F1 0.5600, BalAcc 0.5417

## 2025-11-20 15:00:30
- task: regression
- model: lasso
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.845364818925127, RMSE 0.011318690976096528, MAE 0.006990808178071231

## 2025-11-26 11:21:13
- task: regression
- model: lasso
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.845364818925127, RMSE 0.011318690976096528, MAE 0.006990808178071231

## 2025-11-27 08:11:49
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.8244737151116539, RMSE 0.012059050940715467, MAE 0.0085946593936769

## 2025-11-27 08:14:10
- task: regression
- model: rf
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.7156557746381864, RMSE 0.01534844052647849, MAE 0.011790104445718886

## 2025-11-27 08:23:44
- task: regression
- model: elasticnet
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.8490927155161099, RMSE 0.01118142490582605, MAE 0.00706322416324107

## 2025-11-27 08:28:17
- task: regression
- model: xgboost
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 373, test 94
- metrics: R2 0.7152669773342963, RMSE 0.01535893026614766, MAE 0.011618498262445988

## 2025-11-27 09:09:15
- task: classification
- model: direction_logreg_calibrated
- target: EURUSD=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.5
- decision_threshold: 0.45
- features: 20
- samples: train 221, val 48, test 48
- metrics: Acc 0.9167, Rec 0.8333, F1 0.9091, BalAcc 0.9167

