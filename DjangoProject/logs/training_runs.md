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

## 2025-12-01 12:10:39
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.49
- features: 20
- samples: train 88, val 19, test 19
- metrics: Acc 0.6316, Rec 0.8333, F1 0.5882, BalAcc 0.6859

## 2025-12-01 12:16:10
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 382, test 96
- metrics: R2 0.8396667573927299, RMSE 0.012191897301548127, MAE 0.008764030146099952

## 2025-12-01 12:22:28
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 88, val 19, test 19
- metrics: Acc 0.3684, Rec 1.0000, F1 0.5000, BalAcc 0.5385

## 2025-12-01 12:24:44
- task: regression
- model: elasticnet
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 382, test 96
- metrics: R2 0.8522764894278183, RMSE 0.011702652728810143, MAE 0.007764234514426298

## 2025-12-01 12:58:30
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 88, val 19, test 19
- metrics: Acc 0.3684, Rec 1.0000, F1 0.5000, BalAcc 0.5385

## 2025-12-01 13:00:35
- task: regression
- model: xgboost
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 382, test 96
- metrics: R2 0.7747410098603357, RMSE 0.01445108894812722, MAE 0.011037075432141635

## 2025-12-01 13:02:00
- task: regression
- model: rf
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 382, test 96
- metrics: R2 0.4196613066338807, RMSE 0.02319531482970383, MAE 0.0185641305352341

## 2025-12-01 13:04:07
- task: classification
- model: direction_logreg_calibrated
- target: GC=F
- horizon: 1
- label_threshold: 0.0015
- C: 0.5
- decision_threshold: 0.61
- features: 15
- samples: train 283, val 61, test 61
- metrics: Acc 0.6230, Rec 0.8000, F1 0.7356, BalAcc 0.5429

## 2025-12-01 13:08:33
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 1.0
- decision_threshold: 0.47
- features: 10
- samples: train 97, val 21, test 21
- metrics: Acc 0.5238, Rec 0.8571, F1 0.5455, BalAcc 0.6071

## 2025-12-01 13:09:06
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.63
- features: 10
- samples: train 302, val 65, test 65
- metrics: Acc 0.5846, Rec 0.4138, F1 0.4706, BalAcc 0.5680

## 2025-12-01 13:09:38
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 88, val 19, test 19
- metrics: Acc 0.3684, Rec 1.0000, F1 0.5000, BalAcc 0.5385

## 2025-12-01 13:10:04
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.64
- features: 10
- samples: train 294, val 63, test 64
- metrics: Acc 0.5938, Rec 0.4286, F1 0.4800, BalAcc 0.5754

## 2025-12-01 13:10:23
- task: regression
- model: elasticnet
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 816, test 205
- metrics: R2 0.9404375896180337, RMSE 0.015276563918739942, MAE 0.01156091309865112

## 2025-12-02 02:43:25
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 0.1
- decision_threshold: 0.45
- features: 10
- samples: train 763, val 163, test 164
- metrics: Acc 0.6707, Rec 0.8000, F1 0.6897, BalAcc 0.6809

## 2025-12-02 06:24:33
- task: classification
- model: direction_logreg_calibrated
- target: USDCNY=X
- horizon: 1
- label_threshold: 0.0015
- C: 2.0
- decision_threshold: 0.45
- features: 10
- samples: train 769, val 165, test 165
- metrics: Acc 0.6606, Rec 0.7733, F1 0.6744, BalAcc 0.6700

## 2025-12-04 05:54:47
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 383, test 96
- metrics: R2 0.8421897210292915, RMSE 0.012192860947028298, MAE 0.008773754468007636

## 2025-12-04 06:10:56
- task: regression
- model: xgboost
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 383, test 96
- metrics: R2 0.7820944280929015, RMSE 0.014327556998642544, MAE 0.01091964058081312

## 2025-12-04 14:32:09
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 384, test 97
- metrics: R2 0.8459822330934804, RMSE 0.012386296791638843, MAE 0.009037923964734606

## 2025-12-04 14:33:41
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 384, test 97
- metrics: R2 0.8459822330934804, RMSE 0.012386296791638843, MAE 0.009037923964734606

## 2025-12-18 07:36:52
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 384, test 97
- metrics: R2 0.8459822330934804, RMSE 0.012386296791638843, MAE 0.009037923964734606

## 2025-12-18 08:01:31
- task: regression
- model: ridge
- target: USDCNY=X
- horizon: 1
- features: 48
- samples: train 384, test 97
- metrics: R2 0.8459822330934804, RMSE 0.012386296791638843, MAE 0.009037923964734606

