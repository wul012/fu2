"""
DRF 序列化器
"""
from rest_framework import serializers
from .models import (
    DataSource, Indicator, TimeSeries, TimeSeriesData,
    ETLRun, FeatureSet, ModelRun, Prediction, Export
)

# Serializer 的作用可以理解为“模型对象和 JSON 之间的翻译器”：
# - 从数据库读出模型对象时，把它转成前端能接收的 JSON。
# - 接收前端请求时，也可以验证字段格式是否符合预期。


class DataSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DataSource
        fields = '__all__'


class IndicatorSerializer(serializers.ModelSerializer):
    # read_only 字段只用于输出，不要求前端提交；这里把外键 source 的名字一起返回。
    source_name = serializers.CharField(source='source.name', read_only=True)
    
    class Meta:
        model = Indicator
        fields = '__all__'


class TimeSeriesSerializer(serializers.ModelSerializer):
    indicator_name = serializers.CharField(source='indicator.name', read_only=True)
    indicator_code = serializers.CharField(source='indicator.code', read_only=True)
    
    class Meta:
        model = TimeSeries
        fields = '__all__'


class TimeSeriesDataSerializer(serializers.ModelSerializer):
    series_symbol = serializers.CharField(source='series.symbol', read_only=True)
    
    class Meta:
        model = TimeSeriesData
        fields = '__all__'


class TimeSeriesDataSimpleSerializer(serializers.ModelSerializer):
    """简化版序列化器，用于图表数据"""
    class Meta:
        model = TimeSeriesData
        fields = ['date', 'value', 'open_value', 'high_value', 'low_value', 'close_value', 'volume']


class ETLRunSerializer(serializers.ModelSerializer):
    # duration 不是数据库字段，而是根据 start_time/end_time 动态计算出来的字段。
    source_name = serializers.CharField(source='source.name', read_only=True, allow_null=True)
    duration = serializers.SerializerMethodField()
    
    class Meta:
        model = ETLRun
        fields = '__all__'
    
    def get_duration(self, obj):
        if obj.end_time and obj.start_time:
            return (obj.end_time - obj.start_time).total_seconds()
        return None


class FeatureSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = FeatureSet
        fields = '__all__'


class ModelRunSerializer(serializers.ModelSerializer):
    feature_set_name = serializers.CharField(source='feature_set.name', read_only=True, allow_null=True)
    duration = serializers.SerializerMethodField()
    
    class Meta:
        model = ModelRun
        fields = '__all__'
    
    def get_duration(self, obj):
        if obj.end_time and obj.start_time:
            return (obj.end_time - obj.start_time).total_seconds()
        return None


class PredictionSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source='model_run.name', read_only=True)
    
    class Meta:
        model = Prediction
        fields = '__all__'


class ExportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Export
        fields = '__all__'


# 数据采集请求序列化器
class CollectionRequestSerializer(serializers.Serializer):
    # 这是“纯请求参数”的序列化器，不绑定数据库模型。
    # 前端提交采集任务时，先用它校验 source_type 和 parameters。
    source_type = serializers.ChoiceField(choices=['yfinance', 'worldbank'])
    parameters = serializers.JSONField()


# 时序数据查询序列化器
class TimeSeriesQuerySerializer(serializers.Serializer):
    symbol = serializers.CharField(required=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)


# 相关性分析请求序列化器
class CorrelationRequestSerializer(serializers.Serializer):
    symbols = serializers.ListField(
        child=serializers.CharField(),
        min_length=2
    )
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
