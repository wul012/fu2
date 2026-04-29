<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Document, QuestionFilled } from '@element-plus/icons-vue'
import { trainModel, getModels, getModelInfo, getFeatureImportance, getSymbols, predictValue, deleteModel } from '../api'
import { useRouter, useRoute } from 'vue-router'
import * as echarts from 'echarts'

const activeTab = ref('list')
const loading = ref(false)
const symbols = ref([])
const models = ref([])
const selectedModel = ref(null)
const featureImportance = ref(null)
const predicting = ref(false)
const predictForm = reactive({ symbol: '' })
const predictResult = ref(null)
const deletingPath = ref('')
const deletingDetail = ref(false)

const router = useRouter()
const route = useRoute()

let importanceChart = null
const todayStr = new Date().toISOString().slice(0, 10)

const symbolNameMap = {
  'USDCNY=X': '美元/人民币',
  'DX-Y.NYB': '美元指数',
  'GC=F': '黄金期货',
  'CL=F': '原油期货',
  'EURUSD=X': '欧元/美元',
  'GBPUSD=X': '英镑/美元'
}
const getSymbolLabel = (s) => `${(s.name && s.name !== s.symbol ? s.name : (symbolNameMap[s.symbol] || s.symbol))} (${s.symbol})`
const getSymbolLabelBySym = (sym) => {
  const found = symbols.value.find(s => s.symbol === sym)
  return found ? getSymbolLabel(found) : `${symbolNameMap[sym] || sym} (${sym})`
}

// 训练表单
// 这个表单最终会原样组装为 /api/ml/train/ 的请求体。
const trainForm = reactive({
  symbols: ['USDCNY=X', 'DX-Y.NYB'],
  target_symbol: 'USDCNY=X',
  model_type: 'ridge',
  config: {
    start_date: '2024-01-01',
    end_date: todayStr,
    _dateRange: ['2024-01-01', todayStr],
    add_lags: true,
    lags: [1, 2, 3, 5, 7],
    add_rolling: true,
    windows: [5, 10, 20],
    rolling_features: ['mean', 'std'],
    add_pct_change: true,
    pct_periods: [1, 5, 10],
    add_technical: true,
    add_date: true,
    target_type: 'continuous',
    horizon: 1,
    label_threshold: 0.0015,
    ret_lags: [1, 2, 5],
    ret_ma_windows: [5, 10]
  }
})

// 模型类型选项
const modelTypes = [
  { value: 'ridge', label: 'Ridge 回归 (Ridge Regression)', desc: 'L2正则化线性回归' },
  { value: 'lasso', label: 'Lasso 回归 (Lasso Regression)', desc: 'L1正则化线性回归' },
  { value: 'elasticnet', label: 'ElasticNet (弹性网络)', desc: 'L1+L2混合正则化，综合Ridge和Lasso优点' },
  { value: 'rf', label: '随机森林 (Random Forest)', desc: '集成学习方法' },
  { value: 'xgboost', label: 'XGBoost (极端梯度提升)', desc: '高性能梯度提升树，通常表现最佳' }
]

// 加载数据
const loadSymbols = async () => {
  try {
    const data = await getSymbols()
    symbols.value = data.symbols || []
  } catch (error) {
    console.error('加载符号失败:', error)
  }
}

const loadModels = async () => {
  try {
    // 后端会扫描 DjangoProject/models 下的 .joblib 文件并返回元信息。
    const data = await getModels()
    models.value = data.models || []
  } catch (error) {
    console.error('加载模型失败:', error)
  }
}

// 返回列表并重置详情状态
const goBackToList = async (refresh = true) => {
  // 将 tab 写入路由，支持浏览器返回
  router.push({ name: 'Models', query: { tab: 'list' } })
  activeTab.value = 'list'
  selectedModel.value = null
  featureImportance.value = null
  predictResult.value = null
  predictForm.symbol = ''
  if (importanceChart) {
    importanceChart.dispose()
    importanceChart = null
  }
  if (refresh) await loadModels()
}

// 训练模型
const handleTrain = async () => {
  if (trainForm.symbols.length < 2) {
    ElMessage.warning('请至少选择2个数据符号')
    return
  }

  loading.value = true
  
  try {
    // Element Plus 输入框有时返回字符串，这里统一转成数字数组。
    const normalizeNumberList = (v) => {
      if (Array.isArray(v)) return v.map((n) => Number(n)).filter((n) => !Number.isNaN(n))
      if (typeof v === 'string') {
        return v
          .split(/[ ,，]+/)
          .map((s) => parseInt(s))
          .filter((n) => !Number.isNaN(n))
      }
      return []
    }

    const cfg = {
      ...trainForm.config,
      lags: normalizeNumberList(trainForm.config.lags),
      windows: normalizeNumberList(trainForm.config.windows),
      pct_periods: normalizeNumberList(trainForm.config.pct_periods),
      ret_lags: normalizeNumberList(trainForm.config.ret_lags),
      ret_ma_windows: normalizeNumberList(trainForm.config.ret_ma_windows)
    }
    // start_date 和 end_date 已经在 trainForm.config 中，无需额外处理

    // 目标变量也必须出现在特征数据中；Set 用来去重。
    const symbolsUnique = Array.from(new Set([...trainForm.symbols, trainForm.target_symbol]))
    const data = await trainModel({
      symbols: symbolsUnique,
      target_symbol: trainForm.target_symbol,
      model_type: trainForm.model_type,
      config: cfg
    })

    ElMessage.success('模型训练成功！')

    // 显示训练结果（兼容回归与分类）
    const m = data?.metrics?.test || {}
    const isCls = m?.f1 != null || m?.balanced_accuracy != null || String(data?.model_type||'').startsWith('direction_')
    const html = isCls
      ? `<div style="text-align: left;">
           <p><strong>模型类型:</strong> ${data.model_type}</p>
           <p><strong>特征数量:</strong> ${data.features}</p>
           <p><strong>训练样本:</strong> ${data.samples.train}</p>
           <p><strong>测试样本:</strong> ${data.samples.test}</p>
           <hr>
           <p><strong>准确率:</strong> ${(m.accuracy*100).toFixed(2)}%</p>
           <p><strong>召回率:</strong> ${(m.recall*100).toFixed(2)}%</p>
           <p><strong>F1:</strong> ${(m.f1*100).toFixed(2)}%</p>
           <p><strong>平衡准确率:</strong> ${(m.balanced_accuracy*100).toFixed(2)}%</p>
         </div>`
      : `<div style="text-align: left;">
           <p><strong>模型类型:</strong> ${data.model_type}</p>
           <p><strong>特征数量:</strong> ${data.features}</p>
           <p><strong>训练样本:</strong> ${data.samples.train}</p>
           <p><strong>测试样本:</strong> ${data.samples.test}</p>
           <hr>
           <p><strong>测试集 R²:</strong> ${m.r2?.toFixed(4)}</p>
           <p><strong>测试集 RMSE:</strong> ${m.rmse?.toFixed(4)}</p>
           <p><strong>测试集 MAE:</strong> ${m.mae?.toFixed(4)}</p>
         </div>`

    ElMessageBox.alert(
      html,
      '训练完成 (Training Complete)',
      {
        dangerouslyUseHTMLString: true,
        confirmButtonText: '查看模型'
      }
    ).then(() => {
      activeTab.value = 'list'
      loadModels()
    })
    
  } catch (error) {
    console.error('训练失败:', error)
    const resp = error.response?.data
    if (resp?.empty_symbols?.length) {
      ElMessage.error(`以下符号没有数据: ${resp.empty_symbols.join(', ')}`)
    } else if (resp?.error) {
      ElMessage.error(resp.error)
    } else {
      ElMessage.error('模型训练失败')
    }
  } finally {
    loading.value = false
  }
}

// 查看模型详情
const viewModelDetails = async (model) => {
  try {
    // 详情和特征重要性分两个接口取，详情负责模型元信息，重要性负责图表数据。
    const data = await getModelInfo(model.path)
    selectedModel.value = { ...model, ...data }
    
    // 加载特征重要性
    const importanceData = await getFeatureImportance(model.path)
    featureImportance.value = importanceData.feature_importance
    
    activeTab.value = 'details'
    // 将 details 状态写入路由，支持浏览器返回
    router.push({ name: 'Models', query: { tab: 'details', path: model.path } })
    
    // 等待DOM更新后渲染图表
    setTimeout(() => {
      renderImportanceChart()
    }, 100)
    
    // 初始化预测符号为模型的目标变量
    const targetSym = data.metadata?.target_symbol || (symbols.value[0]?.symbol || '')
    predictForm.symbol = targetSym
    predictResult.value = null
    
  } catch (error) {
    console.error('加载模型详情失败:', error)
    ElMessage.error('加载模型详情失败')
  }
}

// 预测
const handlePredict = async () => {
  if (!selectedModel.value) {
    ElMessage.warning('请先选择模型')
    return
  }
  if (!predictForm.symbol) {
    ElMessage.warning('请选择预测的符号 (Symbol)')
    return
  }
  predicting.value = true
  try {
    // 预测时只传 model_path；目标 symbol、特征列表等从模型 metadata 中读取。
    const res = await predictValue({ model_path: selectedModel.value.path })
    predictResult.value = res
    ElMessage.success('预测完成')
  } catch (error) {
    console.error('预测失败:', error)
    ElMessage.error(error.response?.data?.error || '预测失败')
  } finally {
    predicting.value = false
  }
}

// 删除模型（列表）
const handleDeleteModel = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除模型文件：${row.filename}？`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch (_) { return }

  deletingPath.value = row.path
  try {
    const res = await deleteModel({ path: row.path })
    if (res.failed && res.failed.length) {
      ElMessage.error(res.failed[0]?.reason || '删除失败')
    } else {
      ElMessage.success('删除成功')
      if (selectedModel.value?.path === row.path) {
        await goBackToList(false)
      }
      await loadModels()
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '删除失败')
  } finally {
    deletingPath.value = ''
  }
}

// 删除模型（详情）
const handleDeleteCurrent = async () => {
  if (!selectedModel.value) return
  try {
    await ElMessageBox.confirm(`确认删除当前模型：${selectedModel.value.filename}？`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning'
    })
  } catch (_) { return }

  deletingDetail.value = true
  try {
    const res = await deleteModel({ path: selectedModel.value.path })
    if (res.failed && res.failed.length) {
      ElMessage.error(res.failed[0]?.reason || '删除失败')
    } else {
      ElMessage.success('删除成功')
      await goBackToList()
    }
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '删除失败')
  } finally {
    deletingDetail.value = false
  }
}

// 渲染特征重要性图表
const renderImportanceChart = () => {
  if (!featureImportance.value) return
  
  const chartDom = document.getElementById('importanceChart')
  if (!chartDom) return
  
  if (importanceChart) {
    importanceChart.dispose()
  }
  
  importanceChart = echarts.init(chartDom)
  
  // 图表只展示前 20 个特征，避免标签过多挤在一起。
  const features = Object.keys(featureImportance.value).slice(0, 20)
  const values = features.map(f => featureImportance.value[f])
  
  const option = {
    title: {
      text: '特征重要性 Top 20 (Feature Importance)',
      left: 'center'
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow'
      }
    },
    grid: {
      left: '20%',
      right: '10%',
      bottom: '10%',
      top: '15%'
    },
    xAxis: {
      type: 'value',
      name: '重要性 (Importance)'
    },
    yAxis: {
      type: 'category',
      data: features.reverse(),
      axisLabel: {
        fontSize: 11
      }
    },
    series: [
      {
        type: 'bar',
        data: values.reverse(),
        itemStyle: {
          color: '#409EFF'
        },
        label: {
          show: true,
          position: 'right',
          formatter: '{c}',
          fontSize: 10
        }
      }
    ]
  }
  
  importanceChart.setOption(option)
}

// 格式化文件大小
const formatSize = (bytes) => {
  if (!bytes) return '-'
  const kb = bytes / 1024
  if (kb < 1024) return `${kb.toFixed(2)} KB`
  const mb = kb / 1024
  return `${mb.toFixed(2)} MB`
}

// 获取模型类型标签
const getModelTypeTag = (type) => {
  const map = {
    'ridge': { text: 'Ridge', type: 'primary' },
    'lasso': { text: 'Lasso', type: 'success' },
    'elasticnet': { text: 'ElasticNet', type: 'success' },
    'rf': { text: 'RandomForest', type: 'warning' },
    'xgboost': { text: 'XGBoost', type: 'danger' },
    'direction_logreg_calibrated': { text: 'LogReg (Cal)', type: 'primary' },
    'logreg': { text: 'LogReg', type: 'primary' },
    'logistic': { text: 'Logistic', type: 'primary' },
    'svm': { text: 'SVM', type: 'warning' },
    'gbm': { text: 'GBM', type: 'danger' }
  }
  return map[type] || { text: type, type: 'info' }
}

onMounted(() => {
  loadSymbols()
  loadModels().then(async () => {
    // 根据路由恢复 tab 与详情
    const qTab = route.query.tab || 'list'
    const qPath = route.query.path
    if (qTab === 'details' && qPath) {
      const row = models.value.find(m => m.path === qPath) || { path: qPath, filename: qPath.split('/').pop() }
      await viewModelDetails(row)
    } else {
      activeTab.value = 'list'
    }
  })
})

onBeforeUnmount(() => {
  if (importanceChart) {
    importanceChart.dispose()
    importanceChart = null
  }
})

// 监听路由变化，处理浏览器前进/后退
watch(() => [route.query.tab, route.query.path], async ([tab, path]) => {
  const t = tab || 'list'
  if (t === 'details' && path) {
    if (!selectedModel.value || selectedModel.value.path !== path) {
      const row = models.value.find(m => m.path === path) || { path, filename: String(path).split('/').pop() }
      await viewModelDetails(row)
    } else {
      activeTab.value = 'details'
    }
  } else {
    // 列表态
    activeTab.value = 'list'
    selectedModel.value = null
    featureImportance.value = null
    predictResult.value = null
    predictForm.symbol = ''
    if (importanceChart) {
      importanceChart.dispose()
      importanceChart = null
    }
  }
})
</script>

<template>
  <div class="models">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>机器学习模型 (Machine Learning)</span>
          <el-tag type="success">已完成 (Ready)</el-tag>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <!-- 已训练模型列表 -->
        <el-tab-pane label="模型列表 (Models)" name="list">
          <div v-if="models.length === 0" class="empty-state">
            <el-empty description="暂无已训练的模型">
              <el-button type="primary" @click="activeTab = 'train'">
                训练新模型 (Train New Model)
              </el-button>
            </el-empty>
          </div>

          <el-table v-else :data="models" style="width: 100%">
            <el-table-column prop="filename" label="模型文件 (Filename)" width="240" show-overflow-tooltip>
              <template #default="scope">
                <el-icon style="margin-right: 5px;"><Document /></el-icon>
                {{ scope.row.filename }}
              </template>
            </el-table-column>
            
            <el-table-column prop="model_type" label="类型 (Type)" width="150" align="center">
              <template #default="scope">
                <el-tag 
                  :type="getModelTypeTag(scope.row.model_type).type" 
                  effect="dark"
                  style="font-weight: 600; font-size: 13px; min-width: 100px;"
                >
                  {{ getModelTypeTag(scope.row.model_type).text }}
                </el-tag>
              </template>
            </el-table-column>
            
            <el-table-column prop="features" label="特征数" width="85" align="center" />
            
            <el-table-column label="性能指标 (Metrics)" width="240">
              <template #default="scope">
                <div v-if="scope.row.metrics" style="display: flex; gap: 8px;">
                  <el-tag size="small" type="success">R²: {{ scope.row.metrics.r2?.toFixed(4) || '-' }}</el-tag>
                  <el-tag size="small" type="info">
                    RMSE: {{ scope.row.metrics.rmse?.toFixed(4) || '-' }}
                  </el-tag>
                </div>
                <span v-else>-</span>
              </template>
            </el-table-column>
            
            <el-table-column prop="size" label="大小" width="90" align="center">
              <template #default="scope">
                {{ formatSize(scope.row.size) }}
              </template>
            </el-table-column>
            
            <el-table-column label="操作" width="200" fixed="right" align="center">
              <template #default="scope">
                <div style="display: flex; gap: 8px; justify-content: center;">
                  <el-button
                    type="primary"
                    size="small"
                    style="width: 80px;"
                    @click="viewModelDetails(scope.row)"
                  >
                    查看详情
                  </el-button>
                  <el-button
                    type="danger"
                    size="small"
                    plain
                    style="width: 80px;"
                    :loading="deletingPath === scope.row.path"
                    :disabled="deletingPath === scope.row.path"
                    @click="handleDeleteModel(scope.row)"
                  >
                    删除
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <!-- 训练新模型 -->
        <el-tab-pane label="训练模型 (Train)" name="train">
          <el-form :model="trainForm" label-width="140px" class="train-form">
            <h3 class="section-title">数据配置 (Data Configuration)</h3>
            
            <el-form-item label="目标变量">
              <el-select v-model="trainForm.target_symbol" placeholder="选择目标变量" style="width: 100%;">
                <el-option
                  v-for="symbol in symbols"
                  :key="symbol.symbol"
                  :label="getSymbolLabel(symbol)"
                  :value="symbol.symbol"
                />
              </el-select>
              <div class="form-tip">要预测的目标变量 (Target to predict)</div>
            </el-form-item>

            <el-form-item label="日期范围">
              <div class="date-range-container">
                <el-date-picker
                  v-model="trainForm.config.start_date"
                  type="date"
                  placeholder="开始日期"
                  value-format="YYYY-MM-DD"
                  style="width: 45%;"
                />
                <span class="date-separator">至</span>
                <el-date-picker
                  v-model="trainForm.config.end_date"
                  type="date"
                  placeholder="结束日期"
                  value-format="YYYY-MM-DD"
                  style="width: 45%;"
                />
              </div>
              <div class="form-tip">训练数据的时间范围 (Date range for training)</div>
            </el-form-item>

            <el-form-item>
              <template #label>
                训练任务
                <el-tooltip content="连续值回归(预测价格/指标的数值)；方向（二分类，预测未来h天是否上涨）。">
                  <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <el-radio-group v-model="trainForm.config.target_type">
                <el-radio label="continuous">连续值回归</el-radio>
                <el-radio label="direction">方向（二分类）</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item v-if="trainForm.config.target_type === 'direction'">
              <template #label>
                方向任务参数
                <el-tooltip content="h: 预测视界；标签阈值: 定义上涨/下跌需要超过的收益率门槛；滞后与均值窗口用于构造收益率特征。">
                  <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                </el-tooltip>
              </template>
              <div style="display:flex;gap:8px;flex-wrap:wrap;width:100%;">
                <el-input v-model.number="trainForm.config.horizon" style="width:160px;">
                  <template #prepend>horizon</template>
                </el-input>
                <el-input v-model.number="trainForm.config.label_threshold" style="width:200px;">
                  <template #prepend>标签阈值</template>
                </el-input>
                <el-input v-model="trainForm.config.ret_lags" style="width:220px;" placeholder="如: 1,2,5">
                  <template #prepend>ret_lags</template>
                </el-input>
                <el-input v-model="trainForm.config.ret_ma_windows" style="width:220px;" placeholder="如: 5,10">
                  <template #prepend>ret_ma</template>
                </el-input>
              </div>
              <div class="form-tip">方向任务会自动使用收益率特征，下面“特征工程”设置不会生效。</div>
            </el-form-item>

            <el-form-item label="特征数据">
              <el-select
                v-model="trainForm.symbols"
                multiple
                filterable
                placeholder="选择特征数据源"
                style="width: 100%;"
              >
                <el-option
                  v-for="symbol in symbols"
                  :key="symbol.symbol"
                  :label="`${symbol.name} (${symbol.symbol})`"
                  :value="symbol.symbol"
                />
              </el-select>
              <div class="form-tip">用于构建特征的数据源（至少2个）(Feature sources, at least 2)</div>
            </el-form-item>

            <template v-if="trainForm.config.target_type === 'continuous'">
              <el-divider />

              <h3 class="section-title">模型配置 (Model Configuration)</h3>

              <el-form-item>
                <template #label>
                  模型类型
                  <el-tooltip content="线性: Ridge(L2, 稳定), Lasso(L1, 稀疏/可做特征选择); 非线性: 随机森林(集成, 注意控制深度/叶子避免过拟合)。线性模型建议先标准化。">
                    <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                  </el-tooltip>
                </template>
                <el-radio-group v-model="trainForm.model_type" class="model-type-group">
                  <el-radio
                    v-for="type in modelTypes"
                    :key="type.value"
                    :label="type.value"
                    border
                    class="model-type-radio"
                  >
                    <div class="model-type-title">{{ type.label }}</div>
                    <div class="model-type-desc">{{ type.desc }}</div>
                  </el-radio>
                </el-radio-group>
              </el-form-item>

              <el-divider />

              <h3 class="section-title">特征工程 (Feature Engineering)</h3>

              <el-form-item>
                <template #label>
                  滞后特征
                  <el-tooltip content="使用过去 k 天的取值作为当前输入(如 lag1/2/5/7)，可捕捉动量/均值回归；仅使用已发生的数据，避免未来信息泄漏。">
                    <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                  </el-tooltip>
                </template>
                <el-checkbox v-model="trainForm.config.add_lags">启用滞后特征 (Lag Features)</el-checkbox>
                <el-input
                  v-if="trainForm.config.add_lags"
                  v-model="trainForm.config.lags"
                  placeholder="例如: 1,2,3,5,7"
                  style="margin-top: 8px;"
                >
                  <template #prepend>滞后期数</template>
                </el-input>
              </el-form-item>

              <el-form-item>
                <template #label>
                  滚动窗口
                  <el-tooltip content="在过去 N 天计算统计量(如均值/标准差)，用于平滑噪声与度量波动; 窗口过大可能产生滞后。">
                    <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                  </el-tooltip>
                </template>
                <el-checkbox v-model="trainForm.config.add_rolling">启用滚动窗口 (Rolling Window)</el-checkbox>
                <el-input
                  v-if="trainForm.config.add_rolling"
                  v-model="trainForm.config.windows"
                  placeholder="例如: 5,10,20"
                  style="margin-top: 8px;"
                >
                  <template #prepend>窗口大小</template>
                </el-input>
              </el-form-item>

              <el-form-item>
                <template #label>
                  技术指标
                  <el-tooltip content="启用 RSI/MACD/布林带等派生指标；可提供交易信号但易过拟合，建议与正则化/简洁特征配合并控制数量。">
                    <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                  </el-tooltip>
                </template>
                <el-checkbox v-model="trainForm.config.add_technical">
                  RSI, MACD, 布林带等 (Technical Indicators)
                </el-checkbox>
              </el-form-item>

              <el-form-item>
                <template #label>
                  日期特征
                  <el-tooltip content="星期、月份等周期性/季节性特征，可捕捉日历效应；对某些品种作用有限，适度使用。">
                    <el-icon style="margin-left:6px;color:#909399;cursor:help;"><QuestionFilled /></el-icon>
                  </el-tooltip>
                </template>
                <el-checkbox v-model="trainForm.config.add_date">
                  星期、月份等时间特征 (Date Features)
                </el-checkbox>
              </el-form-item>

            </template>

            <el-divider v-if="trainForm.config.target_type === 'continuous'" />

            <el-form-item>
              <el-button
                type="primary"
                @click="handleTrain"
                :loading="loading"
                size="large"
                icon="CircleCheck"
              >
                开始训练 (Start Training)
              </el-button>
              <el-button @click="goBackToList()" size="large">
                返回列表
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- 模型详情 -->
        <el-tab-pane label="模型详情 (Details)" name="details" v-if="selectedModel">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="模型类型 (Type)">
              <el-tag :type="getModelTypeTag(selectedModel.model_type).type" effect="dark">
                {{ getModelTypeTag(selectedModel.model_type).text }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="模型文件 (File)">
              {{ selectedModel.filename }}
            </el-descriptions-item>
            <el-descriptions-item label="特征数量 (Features)">
              {{ selectedModel.features?.count || selectedModel.features }}
            </el-descriptions-item>
            <el-descriptions-item label="文件大小 (Size)">
              {{ formatSize(selectedModel.size) }}
            </el-descriptions-item>
            <el-descriptions-item label="目标变量 (Target)">
              {{ selectedModel.metadata?.target_symbol ? getSymbolLabelBySym(selectedModel.metadata.target_symbol) : '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="预测视界 (Horizon)">
              {{ selectedModel.metadata?.horizon ?? '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="标签阈值 (Label Threshold)">
              {{ (selectedModel.metadata?.label_threshold ?? selectedModel.metadata?.label_value) ?? '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="决策阈值 (Decision Threshold)">
              {{ selectedModel.metadata?.decision_threshold ?? '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="起始日期 (Start)">
              {{ selectedModel.metadata?.start_date ?? '-' }}
            </el-descriptions-item>
          </el-descriptions>

          <h3 class="section-title">性能指标 (Performance Metrics)</h3>
          <!-- 回归指标，仅当存在 r2/rmse 时显示 -->
          <el-row :gutter="20" v-if="selectedModel.metrics && (selectedModel.metrics?.r2 != null || selectedModel.metrics?.rmse != null)">
            <el-col :span="6">
              <el-statistic title="R² 分数 (R² Score)" :value="selectedModel.metrics.r2?.toFixed(4) || '-'" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="RMSE" :value="selectedModel.metrics.rmse?.toFixed(4) || '-'" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="MAE" :value="selectedModel.metrics.mae?.toFixed(4) || '-'" />
            </el-col>
            <el-col :span="6">
              <el-statistic title="MSE" :value="selectedModel.metrics.mse?.toFixed(4) || '-'" />
            </el-col>
          </el-row>

          <!-- 分类指标，仅当存在 f1/accuracy 时显示 -->
          <el-row :gutter="20" v-if="selectedModel.metrics && (selectedModel.metrics?.f1 != null || selectedModel.metrics?.accuracy != null)">
            <el-col :span="6" v-if="selectedModel.metrics?.accuracy != null || selectedModel.metrics?.direction_accuracy != null">
              <el-statistic
                :title="selectedModel.metrics?.accuracy != null ? '准确率 (Accuracy)' : '方向准确率 (Direction Accuracy)'"
                :value="
                  selectedModel.metrics?.accuracy != null
                    ? (selectedModel.metrics.accuracy * 100).toFixed(2) + '%'
                    : (selectedModel.metrics?.direction_accuracy != null
                        ? (selectedModel.metrics.direction_accuracy * 100).toFixed(2) + '%'
                        : '-')
                "
              />
            </el-col>
            <el-col :span="6" v-if="selectedModel.metrics?.recall != null">
              <el-statistic title="召回率 (Recall)" :value="(selectedModel.metrics.recall * 100).toFixed(2) + '%'" />
            </el-col>
            <el-col :span="6" v-if="selectedModel.metrics?.f1 != null">
              <el-statistic title="F1" :value="(selectedModel.metrics.f1 * 100).toFixed(2) + '%'" />
            </el-col>
            <el-col :span="6" v-if="selectedModel.metrics?.balanced_accuracy != null">
              <el-statistic title="平衡准确率 (Balanced Acc)" :value="(selectedModel.metrics.balanced_accuracy * 100).toFixed(2) + '%'" />
            </el-col>
          </el-row>

          <h3 class="section-title">快速预测 (Quick Predict)</h3>
          <div style="font-size:12px;color:#909399;margin:-8px 0 8px 0;">
            注：若为方向模型，则返回 <strong>方向</strong>（1=看涨，0=看跌）与 <strong>P(up)</strong> 概率，并使用模型的 <strong>decision_threshold</strong> 判决。
          </div>
          <el-form :inline="true" style="margin-bottom: 10px;">
            <el-form-item label="目标变量 (Target)">
              <el-input :model-value="getSymbolLabelBySym(predictForm.symbol)" disabled style="width: 300px;" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="predicting" @click="handlePredict">
                预测 (Predict)
              </el-button>
            </el-form-item>
          </el-form>

          <el-descriptions v-if="predictResult" :column="3" border>
            <el-descriptions-item label="目标变量 (Target)">{{ getSymbolLabelBySym(predictResult.symbol) }}</el-descriptions-item>
            <el-descriptions-item label="特征日期 (Feature Date)">{{ predictResult.latest_feature_date }}</el-descriptions-item>
            <el-descriptions-item label="预测日期 (Predict Date)">{{ predictResult.predict_date }}</el-descriptions-item>
            <el-descriptions-item v-if="predictResult?.prob_up != null" label="方向 (Direction)">
              <el-tag :type="predictResult.prediction === 1 ? 'success' : 'danger'">
                {{ predictResult.prediction === 1 ? '看涨' : '看跌' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item v-if="predictResult?.prob_up != null" label="P(Up)">
              {{ (predictResult.prob_up * 100).toFixed(2) + '%' }}
            </el-descriptions-item>
            <el-descriptions-item v-if="predictResult?.threshold != null" label="阈值 (Threshold)">
              {{ predictResult.threshold }}
            </el-descriptions-item>
            <el-descriptions-item v-if="predictResult?.horizon != null" label="视界 (Horizon)">
              {{ predictResult.horizon }}
            </el-descriptions-item>
            <el-descriptions-item label="预测值 (Predicted)">{{ predictResult.prediction }}</el-descriptions-item>
          </el-descriptions>

          <h3 class="section-title">特征重要性 (Feature Importance)</h3>
          <div style="font-size:12px;color:#909399;margin-bottom:8px;">
            注：当前图为“扰动重要性（Permutation Importance）”，数值表示打乱该特征后 F1 的下降量。
            阈值：{{ selectedModel.metadata?.decision_threshold ?? '-' }}。
          </div>
          <div id="importanceChart" style="width: 100%; height: 600px;"></div>

          <div style="margin-top: 20px; text-align: right;">
            <el-button @click="goBackToList()">返回列表</el-button>
            <el-button type="danger" plain :loading="deletingDetail" @click="handleDeleteCurrent" style="margin-left: 8px;">删除模型</el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped>
.models {
  min-height: calc(100vh - 120px);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.empty-state {
  padding: 60px 0;
}

.section-title {
  margin: 24px 0 16px 0;
  font-size: 18px;
  color: #303133;
  font-weight: 600;
}

.train-form {
  max-width: 800px;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
  line-height: 1.5;
}

/* 模型类型单选项展示优化 */
.model-type-group {
  display: grid;
  grid-auto-rows: minmax(40px, auto);
  row-gap: 10px;
}

.model-type-radio {
  width: 100%;
}

.model-type-group :deep(.el-radio.is-bordered) {
  display: flex;
  align-items: flex-start;
  width: 100%;
  height: auto;
  line-height: 1.5;
  padding: 10px 12px;
}

.model-type-group :deep(.el-radio__label) {
  display: block;
  white-space: normal;
  margin-left: 8px;
}

.model-type-group :deep(.el-radio__inner) {
  margin-top: 4px;
}

.model-type-title {
  font-weight: 600;
  color: #303133;
}

.model-type-desc {
  font-size: 12px;
  color: #909399;
}

:deep(.el-statistic__head) {
  font-size: 14px;
  color: #606266;
}

:deep(.el-statistic__content) {
  font-size: 24px;
  font-weight: 600;
}

/* 日期范围容器样式 */
.date-range-container {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.date-separator {
  color: #909399;
  font-size: 14px;
}
</style>
