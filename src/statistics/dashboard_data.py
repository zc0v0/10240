# 大盘数据模块
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from collections import defaultdict

from ..core.models import Task, TaskStatus, Node, NodeStatus, Alert, AlertType
from .statistics_collector import StatisticsCollector
from .report_generator import ReportGenerator


class DashboardData:
    """大盘数据
    
    提供全局调度大盘的实时数据和历史趋势数据
    """
    
    def __init__(
        self,
        statistics_collector: StatisticsCollector = None,
        report_generator: ReportGenerator = None
    ):
        self.statistics_collector = statistics_collector or StatisticsCollector()
        self.report_generator = report_generator or ReportGenerator()
        
        # 任务数据引用
        self._tasks: Dict[str, Task] = {}
        self._nodes: Dict[str, Node] = {}
        self._alerts: List[Alert] = []
        
        # 线程锁
        self._lock = threading.RLock()
    
    def set_tasks(self, tasks: Dict[str, Task]):
        """
        设置任务数据引用
        
        Args:
            tasks: 任务字典 {task_id: Task}
        """
        with self._lock:
            self._tasks = tasks
    
    def set_nodes(self, nodes: Dict[str, Node]):
        """
        设置节点数据引用
        
        Args:
            nodes: 节点字典 {node_id: Node}
        """
        with self._lock:
            self._nodes = nodes
    
    def set_alerts(self, alerts: List[Alert]):
        """
        设置告警数据
        
        Args:
            alerts: 告警列表
        """
        with self._lock:
            self._alerts = alerts
    
    def get_dashboard_overview(self) -> Dict[str, Any]:
        """
        获取大盘概览数据
        
        Returns:
            大盘概览数据
        """
        with self._lock:
            # 任务统计
            task_stats = self._calculate_task_stats()
            
            # 节点统计
            node_stats = self._calculate_node_stats()
            
            # 告警统计
            alert_stats = self._calculate_alert_stats()
            
            # 系统状态
            system_status = self._determine_system_status(task_stats, node_stats, alert_stats)
            
            return {
                'timestamp': datetime.now().isoformat(),
                'system_status': system_status,
                'tasks': task_stats,
                'nodes': node_stats,
                'alerts': alert_stats
            }
    
    def _calculate_task_stats(self) -> Dict[str, Any]:
        """计算任务统计"""
        tasks = list(self._tasks.values())
        
        status_count = defaultdict(int)
        priority_count = defaultdict(int)
        
        for task in tasks:
            status_count[task.status.value] += 1
            priority_count[str(task.priority)] += 1
        
        # 计算成功率
        completed = status_count.get('completed', 0)
        failed = status_count.get('failed', 0) + status_count.get('timeout', 0)
        total_finished = completed + failed
        
        success_rate = 0.0
        if total_finished > 0:
            success_rate = (completed / total_finished) * 100
        
        return {
            'total': len(tasks),
            'by_status': dict(status_count),
            'by_priority': dict(priority_count),
            'pending': status_count.get('pending', 0) + status_count.get('retrying', 0),
            'running': status_count.get('running', 0),
            'completed': completed,
            'failed': failed,
            'success_rate_percent': round(success_rate, 2)
        }
    
    def _calculate_node_stats(self) -> Dict[str, Any]:
        """计算节点统计"""
        nodes = list(self._nodes.values())
        
        status_count = defaultdict(int)
        total_slots = 0
        used_slots = 0
        
        for node in nodes:
            status_count[node.status.value] += 1
            total_slots += node.max_concurrent_tasks
            used_slots += len(node.current_tasks)
        
        # 平均负载
        avg_load = 0.0
        if total_slots > 0:
            avg_load = (used_slots / total_slots) * 100
        
        # 在线节点
        online_count = sum(
            1 for n in nodes
            if n.status in [NodeStatus.ONLINE, NodeStatus.IDLE, NodeStatus.BUSY]
        )
        
        # 健康节点
        healthy_count = sum(
            1 for n in nodes
            if n.status in [NodeStatus.ONLINE, NodeStatus.IDLE]
        )
        
        return {
            'total': len(nodes),
            'by_status': dict(status_count),
            'online': online_count,
            'offline': status_count.get('offline', 0),
            'healthy': healthy_count,
            'total_slots': total_slots,
            'used_slots': used_slots,
            'average_load_percent': round(avg_load, 2)
        }
    
    def _calculate_alert_stats(self) -> Dict[str, Any]:
        """计算告警统计"""
        alerts = self._alerts
        
        type_count = defaultdict(int)
        severity_count = defaultdict(int)
        active_count = 0
        
        for alert in alerts:
            type_count[alert.alert_type.value] += 1
            severity_count[alert.severity] += 1
            if not alert.acknowledged:
                active_count += 1
        
        # 关键告警
        critical_count = severity_count.get('critical', 0)
        error_count = severity_count.get('error', 0)
        
        return {
            'total': len(alerts),
            'active': active_count,
            'by_type': dict(type_count),
            'by_severity': dict(severity_count),
            'critical_count': critical_count,
            'error_count': error_count
        }
    
    def _determine_system_status(
        self,
        task_stats: Dict[str, Any],
        node_stats: Dict[str, Any],
        alert_stats: Dict[str, Any]
    ) -> str:
        """
        确定系统状态
        
        Returns:
            系统状态: healthy, warning, error, critical
        """
        # 检查关键告警
        if alert_stats.get('critical_count', 0) > 0:
            return 'critical'
        
        # 检查错误告警
        if alert_stats.get('error_count', 0) > 0:
            return 'error'
        
        # 检查节点离线
        if node_stats.get('offline', 0) > 0:
            return 'warning'
        
        # 检查任务失败率
        success_rate = task_stats.get('success_rate_percent', 100)
        if success_rate < 80:
            return 'warning'
        
        # 检查负载
        avg_load = node_stats.get('average_load_percent', 0)
        if avg_load > 90:
            return 'warning'
        
        return 'healthy'
    
    def get_task_trend(self, last_hours: int = 24) -> Dict[str, Any]:
        """
        获取任务趋势数据
        
        Args:
            last_hours: 最近多少小时
        
        Returns:
            任务趋势数据
        """
        return self.statistics_collector.get_throughput_trend(last_hours)
    
    def get_node_load_distribution(self) -> Dict[str, Any]:
        """
        获取节点负载分布
        
        Returns:
            负载分布数据
        """
        with self._lock:
            nodes = list(self._nodes.values())
            
            # 按负载分组
            load_groups = {
                'low': [],      # 0-30%
                'medium': [],   # 30-70%
                'high': [],     # 70-90%
                'critical': []  # 90-100%
            }
            
            for node in nodes:
                load = node.current_load * 100
                
                if load < 30:
                    load_groups['low'].append(node.node_name)
                elif load < 70:
                    load_groups['medium'].append(node.node_name)
                elif load < 90:
                    load_groups['high'].append(node.node_name)
                else:
                    load_groups['critical'].append(node.node_name)
            
            # 节点详情
            node_details = []
            for node in nodes:
                node_details.append({
                    'node_id': node.node_id,
                    'node_name': node.node_name,
                    'status': node.status.value,
                    'load_percent': round(node.current_load * 100, 2),
                    'current_tasks': len(node.current_tasks),
                    'max_tasks': node.max_concurrent_tasks,
                    'cpu_usage_percent': round(node.cpu_usage * 100, 2),
                    'memory_usage_percent': round(node.memory_usage * 100, 2)
                })
            
            return {
                'timestamp': datetime.now().isoformat(),
                'load_groups': {k: len(v) for k, v in load_groups.items()},
                'load_group_nodes': load_groups,
                'node_details': node_details
            }
    
    def get_recent_alerts(self, limit: int = 20) -> Dict[str, Any]:
        """
        获取最近的告警
        
        Args:
            limit: 返回数量限制
        
        Returns:
            告警数据
        """
        with self._lock:
            alerts = self._alerts[:]
            
            # 按时间排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            
            recent_alerts = alerts[:limit]
            
            alert_list = []
            for alert in recent_alerts:
                alert_list.append({
                    'alert_id': alert.alert_id,
                    'alert_type': alert.alert_type.value,
                    'message': alert.message[:100] + '...' if len(alert.message) > 100 else alert.message,
                    'severity': alert.severity,
                    'related_id': alert.related_id,
                    'created_at': alert.created_at.isoformat(),
                    'acknowledged': alert.acknowledged
                })
            
            return {
                'timestamp': datetime.now().isoformat(),
                'total': len(alerts),
                'limit': limit,
                'alerts': alert_list
            }
    
    def get_active_tasks(self, limit: int = 50) -> Dict[str, Any]:
        """
        获取活跃任务（运行中）
        
        Args:
            limit: 返回数量限制
        
        Returns:
            任务数据
        """
        with self._lock:
            running_tasks = [
                task for task in self._tasks.values()
                if task.status == TaskStatus.RUNNING
            ]
            
            # 按开始时间排序
            running_tasks.sort(key=lambda t: t.started_at or datetime.min, reverse=True)
            
            task_list = []
            for task in running_tasks[:limit]:
                elapsed = 0
                if task.started_at:
                    elapsed = (datetime.now() - task.started_at).total_seconds()
                
                task_list.append({
                    'task_id': task.task_id,
                    'task_name': task.task_name,
                    'status': task.status.value,
                    'priority': task.priority,
                    'assigned_node': task.assigned_node,
                    'started_at': task.started_at.isoformat() if task.started_at else None,
                    'elapsed_seconds': round(elapsed, 2),
                    'timeout_seconds': task.timeout
                })
            
            return {
                'timestamp': datetime.now().isoformat(),
                'total_running': len(running_tasks),
                'limit': limit,
                'tasks': task_list
            }
    
    def get_pending_tasks(self, limit: int = 50) -> Dict[str, Any]:
        """
        获取等待中的任务
        
        Args:
            limit: 返回数量限制
        
        Returns:
            任务数据
        """
        with self._lock:
            pending_tasks = [
                task for task in self._tasks.values()
                if task.status in [TaskStatus.PENDING, TaskStatus.RETRYING]
            ]
            
            # 按优先级排序（高优先级在前）
            pending_tasks.sort(key=lambda t: (-t.priority, t.created_at))
            
            task_list = []
            for task in pending_tasks[:limit]:
                wait_time = 0
                if task.created_at:
                    wait_time = (datetime.now() - task.created_at).total_seconds()
                
                task_list.append({
                    'task_id': task.task_id,
                    'task_name': task.task_name,
                    'status': task.status.value,
                    'priority': task.priority,
                    'retry_count': task.retry_count,
                    'created_at': task.created_at.isoformat() if task.created_at else None,
                    'wait_time_seconds': round(wait_time, 2)
                })
            
            return {
                'timestamp': datetime.now().isoformat(),
                'total_pending': len(pending_tasks),
                'limit': limit,
                'tasks': task_list
            }
    
    def get_full_dashboard(self) -> Dict[str, Any]:
        """
        获取完整的大盘数据
        
        Returns:
            完整的大盘数据
        """
        return {
            'overview': self.get_dashboard_overview(),
            'task_trend_24h': self.get_task_trend(24),
            'node_load_distribution': self.get_node_load_distribution(),
            'recent_alerts': self.get_recent_alerts(20),
            'active_tasks': self.get_active_tasks(50),
            'pending_tasks': self.get_pending_tasks(50)
        }
    
    def export_dashboard_report(
        self,
        file_path: str,
        format: str = 'json'
    ) -> bool:
        """
        导出大盘报表
        
        Args:
            file_path: 文件路径
            format: 格式 (json, csv)
        
        Returns:
            是否导出成功
        """
        dashboard_data = self.get_full_dashboard()
        
        # 转换为报表格式
        report_data = {
            'report_type': 'dashboard',
            'generated_at': datetime.now().isoformat(),
            'data': dashboard_data
        }
        
        return self.report_generator.save_to_file(report_data, file_path, format)
