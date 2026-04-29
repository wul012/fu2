from django.db import models
from django.contrib.auth.models import User


# 新手阅读提示：
# 这个文件只描述“数据长什么样、表之间怎么关联”，不直接处理业务逻辑。
# 最核心的数据链路是：
# DataSource(数据源) -> Indicator(指标定义) -> TimeSeries(某个具体符号的序列)
# -> TimeSeriesData(每天/每期的数据点)。


class DataSource(models.Model):
    """数据源定义"""
    name = models.CharField(max_length=100, unique=True, verbose_name="数据源名称")
    source_type = models.CharField(
        max_length=50,
        choices=[
            ('yfinance', 'Yahoo Finance'),
            ('fred', 'FRED'),
            ('worldbank', 'World Bank'),
            ('manual', 'Manual'),
        ],
        verbose_name="数据源类型"
    )
    base_url = models.URLField(blank=True, null=True, verbose_name="基础URL")
    api_key_required = models.BooleanField(default=False, verbose_name="需要API密钥")
    description = models.TextField(blank=True, verbose_name="描述")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'data_sources'
        verbose_name = '数据源'
        verbose_name_plural = '数据源'

    def __str__(self):
        return self.name


class Indicator(models.Model):
    """指标元数据"""
    # source 是外键：每个指标都来自一个数据源，例如 Yahoo Finance 或 World Bank。
    code = models.CharField(max_length=100, unique=True, verbose_name="指标代码")
    name = models.CharField(max_length=200, verbose_name="指标名称")
    source = models.ForeignKey(DataSource, on_delete=models.CASCADE, related_name='indicators')
    category = models.CharField(
        max_length=50,
        choices=[
            ('macro', '宏观经济'),
            ('fx', '外汇'),
            ('commodity', '大宗商品'),
            ('rate', '利率'),
            ('index', '指数'),
        ],
        verbose_name="指标类别"
    )
    frequency = models.CharField(
        max_length=20,
        choices=[
            ('daily', '日度'),
            ('weekly', '周度'),
            ('monthly', '月度'),
            ('quarterly', '季度'),
            ('yearly', '年度'),
        ],
        default='daily',
        verbose_name="频率"
    )
    unit = models.CharField(max_length=50, blank=True, verbose_name="单位")
    description = models.TextField(blank=True, verbose_name="描述")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'indicators'
        verbose_name = '指标'
        verbose_name_plural = '指标'

    def __str__(self):
        return f"{self.code} - {self.name}"


class TimeSeries(models.Model):
    """时间序列（具体的数据系列）"""
    # 同一个 Indicator 下可以有多个具体序列；例如“汇率”指标下可能有多个货币对。
    indicator = models.ForeignKey(Indicator, on_delete=models.CASCADE, related_name='series')
    symbol = models.CharField(max_length=100, verbose_name="符号/代码")
    name = models.CharField(max_length=200, verbose_name="系列名称")
    start_date = models.DateField(blank=True, null=True, verbose_name="起始日期")
    end_date = models.DateField(blank=True, null=True, verbose_name="结束日期")
    data_count = models.IntegerField(default=0, verbose_name="数据点数量")
    last_updated = models.DateTimeField(blank=True, null=True, verbose_name="最后更新时间")
    is_active = models.BooleanField(default=True, verbose_name="是否启用")
    metadata = models.JSONField(blank=True, null=True, verbose_name="元数据")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'time_series'
        verbose_name = '时间序列'
        verbose_name_plural = '时间序列'
        # 避免同一指标下重复创建相同 symbol 的时间序列。
        unique_together = [['indicator', 'symbol']]
        indexes = [
            # symbol 和 last_updated 是常用过滤字段，加索引可以加快查询。
            models.Index(fields=['symbol']),
            models.Index(fields=['last_updated']),
        ]

    def __str__(self):
        return f"{self.symbol} - {self.name}"


class TimeSeriesData(models.Model):
    """时序数据点"""
    # 每一行代表某个时间序列在某一天/某期的数值。
    series = models.ForeignKey(TimeSeries, on_delete=models.CASCADE, related_name='data_points')
    date = models.DateField(verbose_name="日期")
    value = models.DecimalField(max_digits=20, decimal_places=6, verbose_name="值")
    open_value = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="开盘价")
    high_value = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="最高价")
    low_value = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="最低价")
    close_value = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="收盘价")
    volume = models.BigIntegerField(blank=True, null=True, verbose_name="成交量")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'time_series_data'
        verbose_name = '时序数据点'
        verbose_name_plural = '时序数据点'
        # 同一个序列同一天只能有一条记录；采集时用 update_or_create 更新旧数据。
        unique_together = [['series', 'date']]
        indexes = [
            models.Index(fields=['date']),
            models.Index(fields=['series', 'date']),
        ]
        ordering = ['-date']

    def __str__(self):
        return f"{self.series.symbol} @ {self.date}: {self.value}"


class ETLRun(models.Model):
    """数据采集/清洗任务记录"""
    # ETLRun 用来记录一次采集或清洗任务的状态，方便前端展示历史和错误。
    task_type = models.CharField(
        max_length=50,
        choices=[
            ('collect', '数据采集'),
            ('clean', '数据清洗'),
            ('feature', '特征工程'),
        ],
        verbose_name="任务类型"
    )
    source = models.ForeignKey(DataSource, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '等待中'),
            ('running', '运行中'),
            ('success', '成功'),
            ('failed', '失败'),
        ],
        default='pending',
        verbose_name="状态"
    )
    start_time = models.DateTimeField(verbose_name="开始时间")
    end_time = models.DateTimeField(blank=True, null=True, verbose_name="结束时间")
    records_processed = models.IntegerField(default=0, verbose_name="处理记录数")
    error_message = models.TextField(blank=True, verbose_name="错误信息")
    log = models.TextField(blank=True, verbose_name="日志")
    parameters = models.JSONField(blank=True, null=True, verbose_name="参数")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'etl_runs'
        verbose_name = 'ETL任务'
        verbose_name_plural = 'ETL任务'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_task_type_display()} - {self.status} @ {self.start_time}"


class FeatureSet(models.Model):
    """特征集版本"""
    # FeatureSet 用于保存“这次训练用了哪些特征列”，便于复现实验。
    name = models.CharField(max_length=200, verbose_name="特征集名称")
    version = models.CharField(max_length=50, verbose_name="版本")
    description = models.TextField(blank=True, verbose_name="描述")
    feature_columns = models.JSONField(verbose_name="特征列定义")
    target_column = models.CharField(max_length=100, blank=True, verbose_name="目标列")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'feature_sets'
        verbose_name = '特征集'
        verbose_name_plural = '特征集'
        unique_together = [['name', 'version']]

    def __str__(self):
        return f"{self.name} v{self.version}"


class ModelRun(models.Model):
    """模型训练任务"""
    # ModelRun 记录模型训练过程和指标；真正的模型文件保存在 model_path。
    name = models.CharField(max_length=200, verbose_name="模型名称")
    algorithm = models.CharField(
        max_length=50,
        choices=[
            ('ridge', 'Ridge回归'),
            ('lasso', 'Lasso回归'),
            ('rf', '随机森林'),
            ('xgboost', 'XGBoost'),
            ('lightgbm', 'LightGBM'),
            ('logistic', 'Logistic回归'),
            ('kmeans', 'KMeans聚类'),
            ('gmm', 'GMM聚类'),
            ('prophet', 'Prophet'),
            ('arima', 'ARIMA'),
        ],
        verbose_name="算法"
    )
    task_type = models.CharField(
        max_length=20,
        choices=[
            ('regression', '回归'),
            ('classification', '分类'),
            ('clustering', '聚类'),
            ('timeseries', '时序预测'),
        ],
        verbose_name="任务类型"
    )
    feature_set = models.ForeignKey(FeatureSet, on_delete=models.SET_NULL, null=True, blank=True)
    parameters = models.JSONField(verbose_name="超参数")
    metrics = models.JSONField(blank=True, null=True, verbose_name="评估指标")
    model_path = models.CharField(max_length=500, blank=True, verbose_name="模型文件路径")
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '等待中'),
            ('training', '训练中'),
            ('completed', '已完成'),
            ('failed', '失败'),
        ],
        default='pending',
        verbose_name="状态"
    )
    start_time = models.DateTimeField(blank=True, null=True, verbose_name="开始时间")
    end_time = models.DateTimeField(blank=True, null=True, verbose_name="结束时间")
    error_message = models.TextField(blank=True, verbose_name="错误信息")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'model_runs'
        verbose_name = '模型训练'
        verbose_name_plural = '模型训练'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.get_algorithm_display()}"


class Prediction(models.Model):
    """预测结果"""
    # Prediction 关联某次训练得到的模型，并保存该模型对某个日期的预测值。
    model_run = models.ForeignKey(ModelRun, on_delete=models.CASCADE, related_name='predictions')
    target_date = models.DateField(verbose_name="预测日期")
    predicted_value = models.DecimalField(max_digits=20, decimal_places=6, verbose_name="预测值")
    actual_value = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="实际值")
    confidence_lower = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="置信区间下限")
    confidence_upper = models.DecimalField(max_digits=20, decimal_places=6, blank=True, null=True, verbose_name="置信区间上限")
    metadata = models.JSONField(blank=True, null=True, verbose_name="元数据")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'predictions'
        verbose_name = '预测结果'
        verbose_name_plural = '预测结果'
        unique_together = [['model_run', 'target_date']]
        ordering = ['-target_date']

    def __str__(self):
        return f"{self.model_run.name} @ {self.target_date}: {self.predicted_value}"


class Export(models.Model):
    """导出任务"""
    # Export 记录已经生成的 CSV/XLSX/PDF 文件，方便前端列出、下载和删除。
    export_type = models.CharField(
        max_length=50,
        choices=[
            ('csv', 'CSV'),
            ('xlsx', 'Excel'),
            ('json', 'JSON'),
            ('png', 'PNG图表'),
            ('pdf', 'PDF报告'),
        ],
        verbose_name="导出类型"
    )
    file_name = models.CharField(max_length=500, verbose_name="文件名")
    file_path = models.CharField(max_length=1000, verbose_name="文件路径")
    file_size = models.BigIntegerField(default=0, verbose_name="文件大小(字节)")
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', '等待中'),
            ('processing', '处理中'),
            ('completed', '已完成'),
            ('failed', '失败'),
        ],
        default='pending',
        verbose_name="状态"
    )
    parameters = models.JSONField(blank=True, null=True, verbose_name="参数")
    error_message = models.TextField(blank=True, verbose_name="错误信息")
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'exports'
        verbose_name = '导出任务'
        verbose_name_plural = '导出任务'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_export_type_display()} - {self.file_name}"
