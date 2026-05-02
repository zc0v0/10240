#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分布式任务并发调度系统
"""

import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.models import Task, Node, NodeStatus, Alert, TaskStatus
from src.core.logger import SchedulerLogger
from src.scheduler.scheduler_engine import SchedulerEngine
from src.statistics.dashboard_data import DashboardData
from src.statistics.report_generator import ReportGenerator
from src.statistics.statistics_collector import StatisticsCollector
from src.gui.main_window import SchedulerGUI


class DistributedTaskScheduler:
    """分布式任务调度系统主类"""
    
    def __init__(self):
        self.logger = SchedulerLogger('main')
        self.scheduler_engine = SchedulerEngine()
        self.statistics_collector = StatisticsCollector()
        self.report_generator = ReportGenerator()
        self.dashboard_data = DashboardData(
            statistics_collector=self.statistics_collector,
            report_generator=self.report_generator
        )
        
        self._alerts: List[Alert] = []
        self.gui: Optional[SchedulerGUI] = None
        self._running = False
        
        self._register_callbacks()
        self.logger.info("Distributed Task Scheduler initialized")
    
    def _register_callbacks(self):
        self.scheduler_engine.register_callback('task_submitted', self._on_task_submitted)
        self.scheduler_engine.register_callback('task_started', self._on_task_started)
        self.scheduler_engine.register_callback('task_completed', self._on_task_completed)
        self.scheduler_engine.register_callback('task_failed', self._on_task_failed)
        self.scheduler_engine.register_callback('task_timeout', self._on_task_timeout)
        self.scheduler_engine.register_callback('node_registered', self._on_node_registered)
        self.scheduler_engine.register_callback('node_offline', self._on_node_offline)
        self.scheduler_engine.register_callback('alert_triggered', self._on_alert_triggered)
    
    def _on_task_submitted(self, task: Task):
        self.logger.info(f"Task submitted: {task.task_name} ({task.task_id})")
        self.statistics_collector.record_task_submitted(task.task_id)
        self._update_gui_data()
    
    def _on_task_started(self, task: Task, node: Node):
        self.logger.info(f"Task started: {task.task_id} on node {node.node_name}")
        self.statistics_collector.record_task_started(task.task_id)
        self._update_gui_data()
    
    def _on_task_completed(self, task: Task, result: Dict[str, Any]):
        self.logger.info(f"Task completed: {task.task_id}")
        self.statistics_collector.record_task_completed(
            task.task_id,
            result.get('execution_time', 0)
        )
        self._update_gui_data()
    
    def _on_task_failed(self, task: Task, error_message: str):
        self.logger.error(f"Task failed: {task.task_id} - {error_message}")
        self.statistics_collector.record_task_failed(task.task_id)
        self._update_gui_data()
    
    def _on_task_timeout(self, task: Task):
        self.logger.warning(f"Task timeout: {task.task_id}")
        self.statistics_collector.record_task_failed(task.task_id)
        self._update_gui_data()
    
    def _on_node_registered(self, node: Node):
        self.logger.info(f"Node registered: {node.node_name} ({node.node_id})")
        self._update_gui_data()
    
    def _on_node_offline(self, node: Node):
        self.logger.warning(f"Node offline: {node.node_name} ({node.node_id})")
        self._update_gui_data()
    
    def _on_alert_triggered(self, alert: Alert):
        self._alerts.append(alert)
        self.logger.warning(f"Alert triggered: {alert.message}")
        self._update_gui_data()
    
    def _update_gui_data(self):
        if self.gui:
            all_tasks = self.scheduler_engine.task_queue.get_all_tasks()
            tasks_dict = {t.task_id: t for t in all_tasks}
            
            nodes = self.scheduler_engine.get_all_nodes()
            nodes_dict = {n.node_id: n for n in nodes}
            
            self.gui.set_data(
                tasks=tasks_dict,
                nodes=nodes_dict,
                alerts=self._alerts
            )
    
    def start(self):
        if self._running:
            self.logger.warning("Scheduler is already running")
            return
        
        self._running = True
        self.scheduler_engine.start()
        self._register_example_nodes()
        self.logger.info("Distributed Task Scheduler started")
        self._start_gui()
    
    def _register_example_nodes(self):
        for i in range(3):
            node_id = self.scheduler_engine.register_node(
                node_name=f"worker-node-{i+1}",
                node_host="localhost",
                node_port=8080 + i,
                max_concurrent_tasks=5
            )
            self.logger.info(f"Example node registered: {node_id}")
    
    def _start_gui(self):
        self.gui = SchedulerGUI(
            title="分布式任务调度系统",
            width=1200,
            height=800,
            dashboard_data=self.dashboard_data,
            report_generator=self.report_generator
        )
        
        self.gui.set_callbacks(
            on_submit_task=self._submit_task_callback,
            on_cancel_task=self._cancel_task_callback,
            on_register_node=self._register_node_callback,
            on_unregister_node=self._unregister_node_callback,
            on_acknowledge_alert=self._acknowledge_alert_callback
        )
        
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
        return self.scheduler_engine.submit_task(
            task_name=task_name,
            task_data=task_data,
            priority=priority,
            timeout=timeout,
            max_retries=max_retries,
            idempotent_key=idempotent_key
        )
    
    def _cancel_task_callback(self, task_id: str) -> bool:
        return self.scheduler_engine.cancel_task(task_id, "User cancelled via GUI")
    
    def _register_node_callback(
        self,
        node_name: str,
        node_host: str,
        node_port: int,
        max_concurrent_tasks: int = 10,
        node_tags: Dict[str, Any] = None
    ) -> str:
        return self.scheduler_engine.register_node(
            node_name=node_name,
            node_host=node_host,
            node_port=node_port,
            max_concurrent_tasks=max_concurrent_tasks
        )
    
    def _unregister_node_callback(self, node_id: str) -> bool:
        for n in self.scheduler_engine.get_all_nodes():
            if n.node_id == node_id:
                n.status = NodeStatus.OFFLINE
                self._on_node_offline(n)
                return True
        return False
    
    def _acknowledge_alert_callback(self, alert_id: str) -> bool:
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
        self._running = False
        self.scheduler_engine.stop()
        
        if self.gui:
            self.gui.stop()
        
        self.logger.info("Distributed Task Scheduler stopped")


def main():
    scheduler = DistributedTaskScheduler()
    
    try:
        scheduler.start()
    except KeyboardInterrupt:
        scheduler.stop()
    except Exception as e:
        print(f"System error: {e}")
        import traceback
        traceback.print_exc()
        scheduler.stop()


if __name__ == "__main__":
    main()
