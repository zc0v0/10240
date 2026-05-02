# 统计报表模块初始化
from .statistics_collector import StatisticsCollector
from .report_generator import ReportGenerator
from .dashboard_data import DashboardData

__all__ = ['StatisticsCollector', 'ReportGenerator', 'DashboardData']
