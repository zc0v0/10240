# 报表生成器
import csv
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from io import StringIO

from ..core.models import Task, TaskStatus, Node, NodeStatus, Alert, AlertType


class ReportGenerator:
    """报表生成器
    
    生成各种格式的统计报表，支持CSV、JSON等格式导出
    """
    
    def __init__(self):
        pass
    
    def generate_task_report(
        self,
        tasks: List[Task],
        report_type: str = "summary"
    ) -> Dict[str, Any]:
        """
        生成任务报表
        
        Args:
            tasks: 任务列表
            report_type: 报表类型 (summary, detailed)
        
        Returns:
            报表数据字典
        """
        if report_type == "summary":
            return self._generate_task_summary(tasks)
        else:
            return self._generate_task_detailed(tasks)
    
    def _generate_task_summary(self, tasks: List[Task]) -> Dict[str, Any]:
        """生成任务汇总报表"""
        if not tasks:
            return {
                'total_tasks': 0,
                'by_status': {},
                'by_priority': {},
                'summary': 'No tasks available'
            }
        
        # 按状态统计
        status_count = {}
        for task in tasks:
            status = task.status.value
            if status not in status_count:
                status_count[status] = 0
            status_count[status] += 1
        
        # 按优先级统计
        priority_count = {}
        for task in tasks:
            priority = str(task.priority)
            if priority not in priority_count:
                priority_count[priority] = 0
            priority_count[priority] += 1
        
        # 计算成功率
        completed_count = status_count.get('completed', 0)
        failed_count = status_count.get('failed', 0) + status_count.get('timeout', 0)
        total_finished = completed_count + failed_count
        
        success_rate = 0.0
        if total_finished > 0:
            success_rate = (completed_count / total_finished) * 100
        
        # 计算平均执行时间
        execution_times = []
        for task in tasks:
            if task.started_at and (task.completed_at or task.failed_at):
                end_time = task.completed_at or task.failed_at
                execution_times.append((end_time - task.started_at).total_seconds())
        
        avg_execution_time = 0.0
        if execution_times:
            avg_execution_time = sum(execution_times) / len(execution_times)
        
        return {
            'report_type': 'task_summary',
            'generated_at': datetime.now().isoformat(),
            'total_tasks': len(tasks),
            'by_status': status_count,
            'by_priority': priority_count,
            'success_rate_percent': round(success_rate, 2),
            'average_execution_time_seconds': round(avg_execution_time, 2),
            'completed_count': completed_count,
            'failed_count': failed_count,
            'pending_count': status_count.get('pending', 0) + status_count.get('retrying', 0),
            'running_count': status_count.get('running', 0)
        }
    
    def _generate_task_detailed(self, tasks: List[Task]) -> Dict[str, Any]:
        """生成任务详细报表"""
        task_list = []
        
        for task in tasks:
            task_info = {
                'task_id': task.task_id,
                'task_name': task.task_name,
                'status': task.status.value,
                'priority': task.priority,
                'timeout_seconds': task.timeout,
                'max_retries': task.max_retries,
                'retry_count': task.retry_count,
                'assigned_node': task.assigned_node,
                'created_at': task.created_at.isoformat() if task.created_at else None,
                'started_at': task.started_at.isoformat() if task.started_at else None,
                'completed_at': task.completed_at.isoformat() if task.completed_at else None,
                'failed_at': task.failed_at.isoformat() if task.failed_at else None,
                'error_message': task.error_message,
                'idempotent_key': task.idempotent_key
            }
            task_list.append(task_info)
        
        return {
            'report_type': 'task_detailed',
            'generated_at': datetime.now().isoformat(),
            'total_tasks': len(tasks),
            'tasks': task_list
        }
    
    def generate_node_report(
        self,
        nodes: List[Node],
        report_type: str = "summary"
    ) -> Dict[str, Any]:
        """
        生成节点报表
        
        Args:
            nodes: 节点列表
            report_type: 报表类型 (summary, detailed)
        
        Returns:
            报表数据字典
        """
        if report_type == "summary":
            return self._generate_node_summary(nodes)
        else:
            return self._generate_node_detailed(nodes)
    
    def _generate_node_summary(self, nodes: List[Node]) -> Dict[str, Any]:
        """生成节点汇总报表"""
        if not nodes:
            return {
                'total_nodes': 0,
                'by_status': {},
                'summary': 'No nodes available'
            }
        
        # 按状态统计
        status_count = {}
        for node in nodes:
            status = node.status.value
            if status not in status_count:
                status_count[status] = 0
            status_count[status] += 1
        
        # 计算总负载
        total_slots = sum(n.max_concurrent_tasks for n in nodes)
        used_slots = sum(len(n.current_tasks) for n in nodes)
        
        # 平均负载
        avg_load = 0.0
        if total_slots > 0:
            avg_load = (used_slots / total_slots) * 100
        
        # 平均CPU和内存使用
        cpu_usages = [n.cpu_usage for n in nodes if n.cpu_usage > 0]
        memory_usages = [n.memory_usage for n in nodes if n.memory_usage > 0]
        
        avg_cpu = (sum(cpu_usages) / len(cpu_usages) * 100) if cpu_usages else 0.0
        avg_memory = (sum(memory_usages) / len(memory_usages) * 100) if memory_usages else 0.0
        
        # 任务统计
        total_completed = sum(n.task_completed_count for n in nodes)
        total_failed = sum(n.task_failed_count for n in nodes)
        
        return {
            'report_type': 'node_summary',
            'generated_at': datetime.now().isoformat(),
            'total_nodes': len(nodes),
            'by_status': status_count,
            'total_slots': total_slots,
            'used_slots': used_slots,
            'average_load_percent': round(avg_load, 2),
            'average_cpu_percent': round(avg_cpu, 2),
            'average_memory_percent': round(avg_memory, 2),
            'total_tasks_completed': total_completed,
            'total_tasks_failed': total_failed
        }
    
    def _generate_node_detailed(self, nodes: List[Node]) -> Dict[str, Any]:
        """生成节点详细报表"""
        node_list = []
        
        for node in nodes:
            node_info = {
                'node_id': node.node_id,
                'node_name': node.node_name,
                'node_host': node.node_host,
                'node_port': node.node_port,
                'status': node.status.value,
                'max_concurrent_tasks': node.max_concurrent_tasks,
                'current_tasks_count': len(node.current_tasks),
                'current_tasks': node.current_tasks,
                'current_load_percent': round(node.current_load * 100, 2),
                'available_slots': node.available_slots,
                'cpu_usage_percent': round(node.cpu_usage * 100, 2),
                'memory_usage_percent': round(node.memory_usage * 100, 2),
                'last_heartbeat': node.last_heartbeat.isoformat() if node.last_heartbeat else None,
                'failure_count': node.failure_count,
                'registered_at': node.registered_at.isoformat() if node.registered_at else None,
                'tasks_completed_count': node.task_completed_count,
                'tasks_failed_count': node.task_failed_count
            }
            node_list.append(node_info)
        
        return {
            'report_type': 'node_detailed',
            'generated_at': datetime.now().isoformat(),
            'total_nodes': len(nodes),
            'nodes': node_list
        }
    
    def generate_alert_report(
        self,
        alerts: List[Alert],
        report_type: str = "summary"
    ) -> Dict[str, Any]:
        """
        生成告警报表
        
        Args:
            alerts: 告警列表
            report_type: 报表类型 (summary, detailed)
        
        Returns:
            报表数据字典
        """
        if report_type == "summary":
            return self._generate_alert_summary(alerts)
        else:
            return self._generate_alert_detailed(alerts)
    
    def _generate_alert_summary(self, alerts: List[Alert]) -> Dict[str, Any]:
        """生成告警汇总报表"""
        if not alerts:
            return {
                'total_alerts': 0,
                'by_type': {},
                'by_severity': {},
                'summary': 'No alerts available'
            }
        
        # 按类型统计
        type_count = {}
        for alert in alerts:
            alert_type = alert.alert_type.value
            if alert_type not in type_count:
                type_count[alert_type] = 0
            type_count[alert_type] += 1
        
        # 按严重程度统计
        severity_count = {}
        for alert in alerts:
            severity = alert.severity
            if severity not in severity_count:
                severity_count[severity] = 0
            severity_count[severity] += 1
        
        # 活跃告警统计
        active_alerts = [a for a in alerts if not a.acknowledged]
        
        return {
            'report_type': 'alert_summary',
            'generated_at': datetime.now().isoformat(),
            'total_alerts': len(alerts),
            'active_alerts': len(active_alerts),
            'by_type': type_count,
            'by_severity': severity_count,
            'acknowledged_count': len(alerts) - len(active_alerts)
        }
    
    def _generate_alert_detailed(self, alerts: List[Alert]) -> Dict[str, Any]:
        """生成告警详细报表"""
        alert_list = []
        
        for alert in alerts:
            alert_info = {
                'alert_id': alert.alert_id,
                'alert_type': alert.alert_type.value,
                'message': alert.message,
                'severity': alert.severity,
                'related_id': alert.related_id,
                'created_at': alert.created_at.isoformat() if alert.created_at else None,
                'acknowledged': alert.acknowledged,
                'acknowledged_at': alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                'acknowledged_by': alert.acknowledged_by
            }
            alert_list.append(alert_info)
        
        return {
            'report_type': 'alert_detailed',
            'generated_at': datetime.now().isoformat(),
            'total_alerts': len(alerts),
            'alerts': alert_list
        }
    
    def generate_dashboard_report(
        self,
        task_stats: Dict[str, Any],
        node_stats: Dict[str, Any],
        alert_stats: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        生成调度大盘报表
        
        Args:
            task_stats: 任务统计
            node_stats: 节点统计
            alert_stats: 告警统计
        
        Returns:
            大盘报表数据
        """
        return {
            'report_type': 'dashboard',
            'generated_at': datetime.now().isoformat(),
            'tasks': task_stats,
            'nodes': node_stats,
            'alerts': alert_stats
        }
    
    def export_to_csv(self, report_data: Dict[str, Any]) -> str:
        """
        将报表导出为CSV格式
        
        Args:
            report_data: 报表数据
        
        Returns:
            CSV格式字符串
        """
        output = StringIO()
        writer = csv.writer(output)
        
        # 写入标题
        writer.writerow([
            f"Report Type: {report_data.get('report_type', 'unknown')}",
            f"Generated At: {report_data.get('generated_at', '')}"
        ])
        writer.writerow([])  # 空行
        
        # 根据报表类型处理
        report_type = report_data.get('report_type', '')
        
        if report_type == 'task_detailed' and 'tasks' in report_data:
            # 详细任务报表
            if report_data['tasks']:
                # 写入表头
                headers = list(report_data['tasks'][0].keys())
                writer.writerow(headers)
                
                # 写入数据
                for task in report_data['tasks']:
                    writer.writerow([task.get(h, '') for h in headers])
        
        elif report_type == 'node_detailed' and 'nodes' in report_data:
            # 详细节点报表
            if report_data['nodes']:
                headers = list(report_data['nodes'][0].keys())
                writer.writerow(headers)
                
                for node in report_data['nodes']:
                    writer.writerow([node.get(h, '') for h in headers])
        
        elif report_type == 'alert_detailed' and 'alerts' in report_data:
            # 详细告警报表
            if report_data['alerts']:
                headers = list(report_data['alerts'][0].keys())
                writer.writerow(headers)
                
                for alert in report_data['alerts']:
                    writer.writerow([alert.get(h, '') for h in headers])
        
        else:
            # 汇总报表 - 键值对形式
            for key, value in report_data.items():
                if key not in ['report_type', 'generated_at', 'tasks', 'nodes', 'alerts']:
                    writer.writerow([key, str(value)])
        
        return output.getvalue()
    
    def export_to_json(self, report_data: Dict[str, Any], indent: int = 2) -> str:
        """
        将报表导出为JSON格式
        
        Args:
            report_data: 报表数据
            indent: 缩进空格数
        
        Returns:
            JSON格式字符串
        """
        return json.dumps(report_data, indent=indent, default=str)
    
    def save_to_file(
        self,
        report_data: Dict[str, Any],
        file_path: str,
        format: str = 'json'
    ) -> bool:
        """
        保存报表到文件
        
        Args:
            report_data: 报表数据
            file_path: 文件路径
            format: 格式 (json, csv)
        
        Returns:
            是否保存成功
        """
        try:
            if format.lower() == 'csv':
                content = self.export_to_csv(report_data)
            else:
                content = self.export_to_json(report_data)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return True
        except Exception as e:
            print(f"Error saving report: {e}")
            return False
