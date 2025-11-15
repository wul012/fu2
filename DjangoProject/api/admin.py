from django.contrib import admin
from .models import (
    DataSource, Indicator, TimeSeries, TimeSeriesData,
    ETLRun, FeatureSet, ModelRun, Prediction, Export
)


@admin.register(DataSource)
class DataSourceAdmin(admin.ModelAdmin):
    list_display = ['name', 'source_type', 'is_active', 'created_at']
    list_filter = ['source_type', 'is_active']
    search_fields = ['name', 'description']


@admin.register(Indicator)
class IndicatorAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'source', 'category', 'frequency', 'is_active']
    list_filter = ['source', 'category', 'frequency', 'is_active']
    search_fields = ['code', 'name']


@admin.register(TimeSeries)
class TimeSeriesAdmin(admin.ModelAdmin):
    list_display = ['symbol', 'name', 'indicator', 'data_count', 'start_date', 'end_date', 'last_updated']
    list_filter = ['indicator__category', 'is_active']
    search_fields = ['symbol', 'name']
    readonly_fields = ['data_count', 'last_updated']


@admin.register(TimeSeriesData)
class TimeSeriesDataAdmin(admin.ModelAdmin):
    list_display = ['series', 'date', 'value', 'volume']
    list_filter = ['series']
    date_hierarchy = 'date'
    search_fields = ['series__symbol']


@admin.register(ETLRun)
class ETLRunAdmin(admin.ModelAdmin):
    list_display = ['id', 'task_type', 'source', 'status', 'records_processed', 'start_time', 'end_time']
    list_filter = ['task_type', 'status', 'source']
    search_fields = ['log', 'error_message']
    readonly_fields = ['start_time', 'end_time', 'created_at']
    date_hierarchy = 'created_at'


@admin.register(FeatureSet)
class FeatureSetAdmin(admin.ModelAdmin):
    list_display = ['name', 'version', 'created_at']
    search_fields = ['name', 'description']


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ['name', 'algorithm', 'task_type', 'status', 'start_time', 'end_time']
    list_filter = ['algorithm', 'task_type', 'status']
    search_fields = ['name', 'error_message']
    readonly_fields = ['start_time', 'end_time', 'created_at', 'updated_at']


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ['model_run', 'target_date', 'predicted_value', 'actual_value']
    list_filter = ['model_run']
    date_hierarchy = 'target_date'


@admin.register(Export)
class ExportAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'export_type', 'status', 'file_size', 'created_at']
    list_filter = ['export_type', 'status']
    search_fields = ['file_name', 'file_path']
    readonly_fields = ['created_at', 'updated_at']
