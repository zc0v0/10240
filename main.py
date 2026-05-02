#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分布式任务并发调度系统 - 主入口文件

功能特性:
- 自动接管集群任务
- 动态均衡负载
- 幂等执行控制
- 秒级节点状态感知
- 实时异常拦截
- 超时告警通知
- 全局调度大盘统计报表
"""

import threading
import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.models import Task, TaskStatus, Node, NodeStatus, Alert, AlertType
from src.core.logger import SchedulerLogger
from src.scheduler.scheduler_engine import SchedulerEngine
from src.statistics.dashboard_data import DashboardData
from src.statistics.report_generator import ReportGenerator
from src.statistics.statistics_collector import StatisticsCollector
from src.gui.main_window import SchedulerGUI


class DistributedTaskScheduler:
    """分布式任务调度系统主类"""
    
    def __init__(self):
        # 初始化日志
        self.logger = SchedulerLogger('main')
        
        # 初始化组件
        self.scheduler_engine = SchedulerEngine()
        self.statistics_collector = StatisticsCollector()
        self.report_generator = ReportGenerator()
        self.dashboard_data = DashboardData(
            statistics_collector=self.statistics_collector,
            report_generator=self.report_generator
        )
        
        # 告警列表
        self._alerts: List[Alert] = []
        
        # GUI
        self.gui: Optional[SchedulerGUI] = None
        
        # 运行状态
        self._running = False
        
        # 注册事件回调
        self._register_callbacks()
        
        self.logger.info("Distributed Task Scheduler initialized")
    
    def _register_callbacks(self):
        """注册事件回调"""
        self.scheduler_engine.register_callback('task_submitted', self._on_task_submitted)
        self.scheduler_engine.register_callback('task_started', self._on_task_started)
        self.scheduler_engine.register_callback('task_completed', self._on_task_completed)
        self.scheduler_engine.register_callback('task_failed', self._on_task_failed)
        self.scheduler_engine.register_callback('task_timeout', self._on_task_timeout)
        self.scheduler_engine.register_callback('node_registered', self._on_node_registered)
        self.scheduler_engine.register_callback('node_offline', self._on_node_offline)
        self.scheduler_engine.register_callback('alert_triggered', self._on_alert_triggered)
    
    def _on_task_submitted(self, task: Task):
        """任务提交回调"""
        self.logger.info(f"Task submitted: {task.task_name} ({task.task_id})")
        self.statistics_collector.record_task_submitted(task.task_id)
        self._update_gui_data()
    
    def _on_task_started(self, task: Task, node: Node):
        """任务开始回调"""
        self.logger.info(f"Task started: {task.task_id} on node {node.node_name}")
        self.statistics_collector.record_task_started(task.task_id)
        self._update_gui_data()
    
    def _on_task_completed(self, task: Task, result: Dict[str, Any]):
        """任务完成回调"""
        self.logger.info(f"Task completed: {task.task_id}")
        self.statistics_collector.record_task_completed(
            task.task_id,
            result.get('execution_time', 0)
        )
        self._update_gui_data()
    
    def _on_task_failed(self, task: Task, error_message: str):
        """任务失败回调"""
        self.logger.error(f"Task failed: {task.task_id} - {error_message}")
        self.statistics_collector.record_task_failed(task.task_id)
        self._update_gui_data()
    
    def _on_task_timeout(self, task: Task):
        """任务超时回调"""
        self.logger.warning(f"Task timeout: {task.task_id}")
        self.statistics_collector.record_task_failed(task.task_id)
        self._update_gui_data()
    
    def _on_node_registered(self, node: Node):
        """节点注册回调"""
        self.logger.info(f"Node registered: {node.node_name} ({node.node_id})")
        self._update_gui_data()
    
    def _on_node_offline(self, node: Node):
        """节点离线回调"""
        self.logger.warning(f"Node offline: {node.node_name} ({node.node_id})")
        self._update_gui_data()
    
    def _on_alert_triggered(self, alert: Alert):
        """告警触发回调"""
        self._alerts.append(alert)
        self.logger.warning(f"Alert triggered: {alert.message}")
        self._update_gui_data()
    
    def _update_gui_data(self):
        """更新GUI数据"""
        if self.gui:
            # 获取数据
            all_tasks = self.scheduler_engine.task_queue.get_all_tasks()
            tasks_dict = {t.task_id: t for t in all_tasks}
            
            nodes = self.scheduler_engine.get_all_nodes()
            nodes_dict = {n.node_id: n for n in nodes}
            
            # 设置GUI数据
            self.gui.set_data(
                tasks=tasks_dict,
                nodes=nodes_dict,
                alerts=self._alerts
            )
    
    def start(self):
        """启动调度系统"""
        if self._running:
            self.logger.warning("Scheduler is already running")
            return
        
        self._running = True
        
        # 启动调度引擎
        self.scheduler_engine.start()
        
        # 注册示例节点（演示用）
        self._register_example_nodes()
        
        self.logger.info("Distributed Task Scheduler started")
        
        # 启动GUI
        self._start_gui()
    
    def _register_example_nodes(self):
        """注册示例节点（演示用）"""
        # 注册3个示例节点
        for i in range(3):
            node_id = self.scheduler_engine.register_node(
                node_name=f"worker-node-{i+1}",
                node_host="localhost",
                node_port=8080 + i,
                max_concurrent_tasks=5
            )
            self.logger.info(f"Example node registered: {node_id}")
    
    def _start_gui(self):
        """启动GUI"""
        # 创建GUI
        self.gui = SchedulerGUI(
            title="分布式任务调度系统",
            width=1200,
            height=800,
            dashboard_data=self.dashboard_data,
            report_generator=self.report_generator
        )
        
        # 设置回调
        self.gui.set_callbacks(
            on_submit_task=self._submit_task_callback,
            on_cancel_task=self._cancel_task_callback,
            on_register_node=self._register_node_callback,
            on_unregister_node=self._unregister_node_callback,
            on_acknowledge_alert=self._acknowledge_alert_callback
        )
        
        # 初始化GUI数据
        self._update_gui_data()
        
        self.logger.info("GUI started")
        self.gui.run()
    
    def _submit_task_callback(
        self,
        task_name: str,
        task_data: Dict[str, Any],
        priority: int = 0,
        timeout: int = 300,
        max_retries: int = 3,
        idempotent_key: str = None
    ) -> Optional[str]:
        """
        提交任务回调（供GUI调用）
        
        Returns:
            任务ID
        """
        task_id = self.scheduler_engine.submit_task(
            task_name=task_name,
            task_data=task_data,
            priority=priority,
            timeout=timeout,
            max_retries=max_retries,
            idempotent_key=idempotent_key
        )
        return task_id
    
    def _cancel_task_callback(self, task_id: str) -> bool:
        """
        取消任务回调
        
        Returns:
            是否取消成功
        """
        return self.scheduler_engine.cancel_task(task_id, "User cancelled via GUI")
    
    def _register_node_callback(
        self,
        node_name: str,
        node_host: str,
        node_port: int,
        max_concurrent_tasks: int = 10,
        node_tags: Dict[str, Any] = None
    ) -> str:
        """
        注册节点回调
        
        Returns:
            节点ID
        """
        return self.scheduler_engine.register_node(
            node_name=node_name,
            node_host=node_host,
            node_port=node_port,
            max_concurrent_tasks=max_concurrent_tasks
        )
    
    def _unregister_node_callback(self, node_id: str) -> bool:
        """
        注销节点回调
        
        Returns:
            是否注销成功
        """
        # 简单实现：标记节点为离线
        node = None
        for n in self.scheduler_engine.get_all_nodes():
            if n.node_id == node_id:
                node = n
                break
        
        if node:
            node.status = NodeStatus.OFFLINE
            self._on_node_offline(node)
            return True
        return False
    
    def _acknowledge_alert_callback(self, alert_id: str) -> bool:
        """
        确认告警回调
        
        Returns:
            是否确认成功
        """
        for alert in self._alerts:
            if alert.alert_id == alert_id:
                alert.acknowledged = True
                alert.acknowledged_at = datetime.now()
                alert.acknowledged_by = "GUI User"
                self.logger.info(f"Alert acknowledged: {alert_id}")
                self._update_gui_data()
                return True
        return False
    
    def stop(self):
        """停止调度系统"""
        self._running = False
        self.scheduler_engine.stop()
        
        if self.gui:
            self.gui.stop()
        
        self.logger.info("Distributed Task Scheduler stopped")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计数据
        
        Returns:
            统计数据字典
        """
        return self.statistics_collector.get_realtime_stats()
    
    def export_report(self, report_type: str, file_path: str, format: str = 'json') -> bool:
        """
        导出报表
        
        Args:
            report_type: 报表类型 (task, node, alert, dashboard)
            file_path: 文件路径
            format: 格式 (json, csv)
        
        Returns:
            是否导出成功
        """
        tasks = self.scheduler_engine.task_queue.get_all_tasks()
        nodes = self.scheduler_engine.get_all_nodes()
        
        report_data = None
        
        if report_type == 'task':
            report_data = self.report_generator.generate_task_report(tasks)
        elif report_type == 'node':
            report_data = self.report_generator.generate_node_report(nodes)
        elif report_type == 'alert':
            report_data = self.report_generator.generate_alert_report(self._alerts)
        elif report_type == 'dashboard':
            task_stats = self.report_generator.generate_task_report(tasks)
            node_stats = self.report_generator.generate_node_report(nodes)
            alert_stats = self.report_generator.generate_alert_report(self._alerts)
            report_data = self.report_generator.generate_dashboard_report(
                task_stats, node_stats, alert_stats
            )
        
        if report_data:
            return self.report_generator.save_to_file(report_data, file_path, format)
        
        return False


def main():
    """主函数"""
    print("=" * 60)
    print("分布式任务并发调度系统")
    print("=" * 60)
    print()
    print("功能特性:")
    print("  - 自动接管集群任务")
    print("  - 动态均衡负载 (5种策略)")
    print("  - 幂等执行控制")
    print("  - 秒级节点状态感知")
    print("  - 实时异常拦截")
    print("  - 超时告警通知")
    print("  - 全局调度大盘统计报表")
    print()
    print("GUI功能模块:")
    print("  1. 调度大盘 - 系统状态概览")
    print("  2. 任务管理 - 提交/取消/查看任务")
    print("  3. 节点管理 - 注册/注销/查看节点")
    print("  4. 告警中心 - 查看/确认告警")
    print("  5. 统计报表 - 生成/导出报表")
    print()
    print("=" * 60)
    print("正在启动系统...")
    print()
    
    # 创建并启动调度系统
    scheduler = DistributedTaskScheduler()
    
    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\n收到停止信号，正在关闭系统...")
        scheduler.stop()
    except Exception as e:
        print(f"\n系统错误: {e}")
        import traceback
        traceback.print_exc()
        scheduler.stop()


if __name__ == "__main__":
    main()
