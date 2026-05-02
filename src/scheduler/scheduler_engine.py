# 调度引擎核心
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable
from queue import Queue

from ..core.models import Task, TaskStatus, Node, NodeStatus, Alert, AlertType, SchedulerStatistics
from ..core.logger import SchedulerLogger
from .task_queue import TaskQueue
from .load_balancer import LoadBalancer
from .idempotent_manager import IdempotentManager


class SchedulerEngine:
    """调度引擎核心类
    
    整合任务队列、负载均衡器和幂等管理器，实现完整的分布式任务调度
    """
    
    def __init__(
        self,
        config: Dict[str, Any] = None,
        logger: SchedulerLogger = None
    ):
        # 默认配置
        self.default_config = {
            'max_concurrent_tasks': 100,
            'task_timeout_seconds': 300,
            'heartbeat_interval_seconds': 1,
            'load_balance_strategy': 'least_connections',
            'idempotent_check_enabled': True,
            'idempotent_ttl_seconds': 86400
        }
        
        # 合并配置
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # 初始化组件
        self.task_queue = TaskQueue(max_size=10000)
        self.load_balancer = LoadBalancer(
            strategy=self.config['load_balance_strategy']
        )
        self.idempotent_manager = IdempotentManager(
            ttl_seconds=self.config['idempotent_ttl_seconds']
        )
        
        # 日志
        self.logger = logger or SchedulerLogger('scheduler_engine')
        
        # 节点管理
        self._nodes: Dict[str, Node] = {}
        self._nodes_lock = threading.RLock()
        
        # 运行状态
        self._running = False
        self._scheduler_thread: Optional[threading.Thread] = None
        self._monitor_thread: Optional[threading.Thread] = None
        self._timeout_monitor_thread: Optional[threading.Thread] = None
        
        # 事件回调
        self._callbacks: Dict[str, List[Callable]] = {
            'task_submitted': [],
            'task_started': [],
            'task_completed': [],
            'task_failed': [],
            'task_timeout': [],
            'node_registered': [],
            'node_offline': [],
            'alert_triggered': []
        }
        
        # 统计数据
        self._statistics = SchedulerStatistics()
        
        # 任务执行器（模拟实际执行，实际应该发送到节点）
        self._task_executors: Dict[str, Any] = {}
        
        # 内部消息队列
        self._message_queue = Queue()
    
    def start(self):
        """启动调度引擎"""
        if self._running:
            self.logger.warning("Scheduler engine is already running")
            return
        
        self._running = True
        
        # 启动调度线程
        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop,
            daemon=True,
            name="SchedulerLoop"
        )
        self._scheduler_thread.start()
        
        # 启动监控线程
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="MonitorLoop"
        )
        self._monitor_thread.start()
        
        # 启动超时监控线程
        self._timeout_monitor_thread = threading.Thread(
            target=self._timeout_monitor_loop,
            daemon=True,
            name="TimeoutMonitor"
        )
        self._timeout_monitor_thread.start()
        
        self.logger.info("Scheduler engine started successfully")
    
    def stop(self):
        """停止调度引擎"""
        self._running = False
        self.logger.info("Scheduler engine stopping...")
    
    def submit_task(
        self,
        task_name: str,
        task_data: Dict[str, Any],
        priority: int = 0,
        timeout: int = None,
        max_retries: int = 3,
        idempotent_key: str = None
    ) -> Optional[str]:
        """
        提交任务
        
        Args:
            task_name: 任务名称
            task_data: 任务数据
            priority: 优先级
            timeout: 超时时间（秒）
            max_retries: 最大重试次数
            idempotent_key: 幂等键
        
        Returns:
            任务ID，如果提交失败则返回None
        """
        timeout = timeout or self.config['task_timeout_seconds']
        
        # 创建任务对象
        task = Task(
            task_name=task_name,
            task_data=task_data,
            priority=priority,
            timeout=timeout,
            max_retries=max_retries,
            idempotent_key=idempotent_key
        )
        
        # 幂等检查
        if self.config['idempotent_check_enabled']:
            can_execute, existing_task_id = self.idempotent_manager.check_and_register(
                task.idempotent_key,
                task.task_id
            )
            if not can_execute:
                if existing_task_id:
                    self.logger.warning(
                        f"Task submission rejected - same idempotent key already running. "
                        f"Existing task: {existing_task_id}"
                    )
                else:
                    self.logger.warning(
                        f"Task submission rejected - same idempotent key already completed."
                    )
                return None
        
        # 添加到任务队列
        if self.task_queue.add_task(task):
            self.logger.task_log(task.task_id, f"Task submitted: {task_name}")
            self._trigger_callback('task_submitted', task)
            self._statistics.tasks_total += 1
            return task.task_id
        else:
            self.logger.error(f"Failed to add task to queue: {task.task_id}")
            return None
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
        
        Returns:
            任务状态信息
        """
        task = self.task_queue.get_task_by_id(task_id)
        if task:
            return task.to_dict()
        return None
    
    def cancel_task(self, task_id: str, reason: str = None) -> bool:
        """
        取消任务
        
        Args:
            task_id: 任务ID
            reason: 取消原因
        
        Returns:
            是否取消成功
        """
        task = self.task_queue.get_task_by_id(task_id)
        if not task:
            return False
        
        if task.status == TaskStatus.RUNNING:
            # 运行中的任务需要特殊处理
            self.logger.task_log(task_id, "Cancelling running task", 'warning')
            # 实际实现中应该发送取消信号到执行节点
        
        result = self.task_queue.cancel_task(task_id, reason)
        if result:
            self.logger.task_log(task_id, f"Task cancelled: {reason or 'User request'}")
        
        return result
    
    def register_node(
        self,
        node_name: str,
        node_host: str,
        node_port: int,
        max_concurrent_tasks: int = 10
    ) -> str:
        """
        注册节点
        
        Args:
            node_name: 节点名称
            node_host: 节点主机地址
            node_port: 节点端口
            max_concurrent_tasks: 最大并发任务数
        
        Returns:
            节点ID
        """
        with self._nodes_lock:
            # 检查是否已存在同名节点
            for node_id, node in self._nodes.items():
                if node.node_name == node_name:
                    # 更新已有节点
                    node.node_host = node_host
                    node.node_port = node_port
                    node.max_concurrent_tasks = max_concurrent_tasks
                    node.status = NodeStatus.ONLINE
                    node.last_heartbeat = datetime.now()
                    self.logger.node_log(node_id, f"Node re-registered: {node_name}")
                    self._trigger_callback('node_registered', node)
                    return node_id
            
            # 创建新节点
            node = Node(
                node_name=node_name,
                node_host=node_host,
                node_port=node_port,
                max_concurrent_tasks=max_concurrent_tasks
            )
            node.status = NodeStatus.ONLINE
            
            self._nodes[node.node_id] = node
            self.logger.node_log(node.node_id, f"New node registered: {node_name}")
            self._trigger_callback('node_registered', node)
            self._statistics.nodes_total += 1
            self._statistics.nodes_online += 1
            
            return node.node_id
    
    def update_node_heartbeat(
        self,
        node_id: str,
        cpu_usage: float = 0.0,
        memory_usage: float = 0.0,
        current_tasks: List[str] = None
    ) -> bool:
        """
        更新节点心跳
        
        Args:
            node_id: 节点ID
            cpu_usage: CPU使用率
            memory_usage: 内存使用率
            current_tasks: 当前任务列表
        
        Returns:
            是否更新成功
        """
        with self._nodes_lock:
            node = self._nodes.get(node_id)
            if not node:
                return False
            
            node.last_heartbeat = datetime.now()
            node.cpu_usage = cpu_usage
            node.memory_usage = memory_usage
            
            if current_tasks is not None:
                node.current_tasks = current_tasks
            
            # 更新节点状态
            if node.current_load > 0.8:
                node.status = NodeStatus.BUSY
            else:
                node.status = NodeStatus.ONLINE
            
            # 重置失败计数
            node.failure_count = 0
            
            return True
    
    def get_available_nodes(self) -> List[Node]:
        """
        获取所有可用节点
        
        Returns:
            可用节点列表
        """
        with self._nodes_lock:
            return [
                node for node in self._nodes.values()
                if node.is_available()
            ]
    
    def get_all_nodes(self) -> List[Node]:
        """
        获取所有节点
        
        Returns:
            所有节点列表
        """
        with self._nodes_lock:
            return list(self._nodes.values())
    
    def register_callback(self, event_type: str, callback: Callable):
        """
        注册事件回调
        
        Args:
            event_type: 事件类型
            callback: 回调函数
        """
        if event_type in self._callbacks:
            self._callbacks[event_type].append(callback)
    
    def _trigger_callback(self, event_type: str, *args, **kwargs):
        """触发事件回调"""
        if event_type in self._callbacks:
            for callback in self._callbacks[event_type]:
                try:
                    callback(*args, **kwargs)
                except Exception as e:
                    self.logger.error(f"Callback error for {event_type}: {e}")
    
    def _scheduler_loop(self):
        """调度主循环"""
        self.logger.info("Scheduler loop started")
        
        while self._running:
            try:
                # 检查是否有可用节点
                available_nodes = self.get_available_nodes()
                if not available_nodes:
                    time.sleep(0.1)
                    continue
                
                # 获取下一个任务
                task = self.task_queue.get_task(timeout=0.1)
                if not task:
                    continue
                
                # 使用负载均衡器选择节点
                selected_node = self.load_balancer.select_node(
                    available_nodes,
                    task.task_data
                )
                
                if selected_node:
                    # 分配任务到节点
                    self._assign_task_to_node(task, selected_node)
                else:
                    # 没有可用节点，将任务放回队列
                    self.logger.task_log(
                        task.task_id, 
                        "No available nodes, task will remain in queue",
                        'warning'
                    )
                    # 重新加入队列
                    priority = task.priority
                    if priority not in self.task_queue.priority_queues:
                        self.task_queue.priority_queues[priority] = Queue()
                    self.task_queue.priority_queues[priority].put(task)
                
            except Exception as e:
                self.logger.error(f"Scheduler loop error: {e}")
                time.sleep(0.1)
        
        self.logger.info("Scheduler loop stopped")
    
    def _assign_task_to_node(self, task: Task, node: Node):
        """
        分配任务到节点
        
        Args:
            task: 任务对象
            node: 节点对象
        """
        with self._nodes_lock:
            # 更新任务状态
            task.assigned_node = node.node_id
            self.task_queue.update_task_status(task.task_id, TaskStatus.RUNNING)
            
            # 更新节点状态
            node.current_tasks.append(task.task_id)
            
            # 模拟任务执行（实际应该通过网络发送到节点）
            self._simulate_task_execution(task, node)
            
            self.logger.task_log(
                task.task_id,
                f"Assigned to node {node.node_name} ({node.node_id})"
            )
            self._trigger_callback('task_started', task, node)
            
            # 更新统计
            self._statistics.tasks_running += 1
            if self._statistics.tasks_pending > 0:
                self._statistics.tasks_pending -= 1
    
    def _simulate_task_execution(self, task: Task, node: Node):
        """
        模拟任务执行（实际项目中应该通过网络发送到实际节点）
        
        Args:
            task: 任务对象
            node: 节点对象
        """
        # 创建模拟执行器线程
        def execute():
            try:
                # 模拟执行时间（1-5秒）
                import random
                execution_time = random.uniform(1, 5)
                time.sleep(execution_time)
                
                # 随机决定成功或失败（90%成功率）
                if random.random() < 0.9:
                    # 任务成功
                    self._complete_task(task.task_id, {'result': 'success', 'execution_time': execution_time})
                else:
                    # 任务失败
                    raise Exception(f"Simulated task failure for testing")
                    
            except Exception as e:
                self._fail_task(task.task_id, str(e))
        
        # 启动执行线程
        executor_thread = threading.Thread(
            target=execute,
            daemon=True,
            name=f"TaskExecutor-{task.task_id[:8]}"
        )
        self._task_executors[task.task_id] = executor_thread
        executor_thread.start()
    
    def _complete_task(self, task_id: str, result: Dict[str, Any]):
        """
        任务完成处理
        
        Args:
            task_id: 任务ID
            result: 执行结果
        """
        task = self.task_queue.get_task_by_id(task_id)
        if not task:
            return
        
        # 更新任务状态
        self.task_queue.update_task_status(task_id, TaskStatus.COMPLETED, result=result)
        
        # 更新幂等状态
        if self.config['idempotent_check_enabled']:
            self.idempotent_manager.update_status(task.idempotent_key, 'completed', task_id)
        
        # 更新节点状态
        if task.assigned_node:
            with self._nodes_lock:
                node = self._nodes.get(task.assigned_node)
                if node and task_id in node.current_tasks:
                    node.current_tasks.remove(task_id)
                    node.task_completed_count += 1
        
        self.logger.task_log(task_id, f"Task completed successfully")
        self._trigger_callback('task_completed', task, result)
        
        # 更新统计
        self._statistics.tasks_running -= 1
        self._statistics.tasks_completed += 1
    
    def _fail_task(self, task_id: str, error_message: str):
        """
        任务失败处理
        
        Args:
            task_id: 任务ID
            error_message: 错误信息
        """
        task = self.task_queue.get_task_by_id(task_id)
        if not task:
            return
        
        # 检查是否可以重试
        if task.can_retry():
            self.logger.task_log(
                task_id,
                f"Task failed, retrying ({task.retry_count + 1}/{task.max_retries}): {error_message}",
                'warning'
            )
            
            # 更新幂等状态（允许重试）
            if self.config['idempotent_check_enabled']:
                self.idempotent_manager.update_status(task.idempotent_key, 'failed', task_id)
                # 移除幂等键以便重试
                self.idempotent_manager.remove_key(task.idempotent_key)
            
            # 重试任务
            if self.task_queue.retry_task(task_id):
                self._trigger_callback('task_retry', task)
                return
        
        # 无法重试，标记为失败
        self.task_queue.update_task_status(
            task_id, 
            TaskStatus.FAILED, 
            error_message=error_message
        )
        
        # 更新幂等状态
        if self.config['idempotent_check_enabled']:
            self.idempotent_manager.update_status(task.idempotent_key, 'failed', task_id)
        
        # 更新节点状态
        if task.assigned_node:
            with self._nodes_lock:
                node = self._nodes.get(task.assigned_node)
                if node and task_id in node.current_tasks:
                    node.current_tasks.remove(task_id)
                    node.task_failed_count += 1
        
        self.logger.task_log(task_id, f"Task failed: {error_message}", 'error')
        self._trigger_callback('task_failed', task, error_message)
        
        # 触发告警
        self._trigger_alert(AlertType.TASK_FAILED, f"Task {task_id} failed: {error_message}", task_id)
        
        # 更新统计
        self._statistics.tasks_running -= 1
        self._statistics.tasks_failed += 1
    
    def _monitor_loop(self):
        """监控循环"""
        self.logger.info("Monitor loop started")
        heartbeat_interval = self.config['heartbeat_interval_seconds']
        
        while self._running:
            try:
                current_time = datetime.now()
                
                with self._nodes_lock:
                    for node_id, node in list(self._nodes.items()):
                        # 检查心跳超时
                        heartbeat_age = (current_time - node.last_heartbeat).total_seconds()
                        timeout_threshold = self.config.get('node_heartbeat_timeout_seconds', 5)
                        
                        if heartbeat_age > timeout_threshold:
                            if node.status != NodeStatus.OFFLINE:
                                node.failure_count += 1
                                
                                max_failures = self.config.get('max_node_failures', 3)
                                if node.failure_count >= max_failures:
                                    # 标记节点为离线
                                    node.status = NodeStatus.OFFLINE
                                    self.logger.node_log(
                                        node_id,
                                        f"Node marked as offline (heartbeat timeout: {heartbeat_age:.1f}s)",
                                        'error'
                                    )
                                    self._trigger_callback('node_offline', node)
                                    self._trigger_alert(
                                        AlertType.NODE_OFFLINE,
                                        f"Node {node.node_name} is offline",
                                        node_id
                                    )
                                    
                                    # 更新统计
                                    self._statistics.nodes_online -= 1
                                    self._statistics.nodes_offline += 1
                                else:
                                    node.status = NodeStatus.UNRESPONSIVE
                                    self.logger.node_log(
                                        node_id,
                                        f"Node unresponsive (failure {node.failure_count}/{max_failures})",
                                        'warning'
                                    )
                
                # 更新统计
                self._update_statistics()
                
            except Exception as e:
                self.logger.error(f"Monitor loop error: {e}")
            
            time.sleep(heartbeat_interval)
        
        self.logger.info("Monitor loop stopped")
    
    def _timeout_monitor_loop(self):
        """超时监控循环"""
        self.logger.info("Timeout monitor loop started")
        
        while self._running:
            try:
                current_time = datetime.now()
                
                # 获取所有运行中的任务
                running_tasks = self.task_queue.get_running_tasks()
                
                for task in running_tasks:
                    if task.started_at:
                        elapsed = (current_time - task.started_at).total_seconds()
                        
                        if elapsed > task.timeout:
                            # 任务超时
                            self.logger.task_log(
                                task.task_id,
                                f"Task timeout after {elapsed:.1f}s (limit: {task.timeout}s)",
                                'error'
                            )
                            
                            # 检查是否可以重试
                            if task.can_retry():
                                self.task_queue.update_task_status(
                                    task.task_id,
                                    TaskStatus.TIMEOUT,
                                    error_message=f"Timeout after {elapsed:.1f}s"
                                )
                                
                                # 更新节点状态
                                if task.assigned_node:
                                    with self._nodes_lock:
                                        node = self._nodes.get(task.assigned_node)
                                        if node and task.task_id in node.current_tasks:
                                            node.current_tasks.remove(task.task_id)
                                
                                # 重试
                                if self.task_queue.retry_task(task.task_id):
                                    self._trigger_callback('task_retry', task)
                                    self._trigger_alert(
                                        AlertType.TASK_TIMEOUT,
                                        f"Task {task.task_id} timeout, retrying",
                                        task.task_id
                                    )
                            else:
                                # 无法重试，标记为超时失败
                                self.task_queue.update_task_status(
                                    task.task_id,
                                    TaskStatus.TIMEOUT,
                                    error_message=f"Timeout after {elapsed:.1f}s, max retries exceeded"
                                )
                                
                                # 更新节点状态
                                if task.assigned_node:
                                    with self._nodes_lock:
                                        node = self._nodes.get(task.assigned_node)
                                        if node and task.task_id in node.current_tasks:
                                            node.current_tasks.remove(task.task_id)
                                
                                self._trigger_callback('task_timeout', task)
                                self._trigger_alert(
                                    AlertType.TASK_TIMEOUT,
                                    f"Task {task.task_id} timeout and failed",
                                    task.task_id
                                )
                                
                                # 更新统计
                                self._statistics.tasks_running -= 1
                                self._statistics.tasks_timeout += 1
                
            except Exception as e:
                self.logger.error(f"Timeout monitor loop error: {e}")
            
            time.sleep(1)  # 每秒检查一次
        
        self.logger.info("Timeout monitor loop stopped")
    
    def _trigger_alert(self, alert_type: AlertType, message: str, related_id: str = None):
        """
        触发告警
        
        Args:
            alert_type: 告警类型
            message: 告警消息
            related_id: 关联ID
        """
        alert = Alert(
            alert_type=alert_type,
            message=message,
            related_id=related_id
        )
        
        self.logger.alert_log(alert_type.value, message, 'warning')
        self._trigger_callback('alert_triggered', alert)
        
        # 更新统计
        self._statistics.alerts_active += 1
        self._statistics.alerts_total += 1
    
    def _update_statistics(self):
        """更新统计数据"""
        queue_stats = self.task_queue.get_statistics()
        
        self._statistics.tasks_pending = queue_stats['pending_tasks']
        self._statistics.tasks_running = queue_stats['running_tasks']
        
        with self._nodes_lock:
            self._statistics.nodes_total = len(self._nodes)
            self._statistics.nodes_online = len(
                [n for n in self._nodes.values() 
                 if n.status in [NodeStatus.ONLINE, NodeStatus.IDLE, NodeStatus.BUSY]]
            )
            self._statistics.nodes_offline = len(
                [n for n in self._nodes.values() if n.status == NodeStatus.OFFLINE]
            )
            self._statistics.nodes_busy = len(
                [n for n in self._nodes.values() if n.status == NodeStatus.BUSY]
            )
            self._statistics.nodes_idle = len(
                [n for n in self._nodes.values() if n.status == NodeStatus.IDLE]
            )
        
        self._statistics.last_updated = datetime.now()
    
    def get_statistics(self) -> SchedulerStatistics:
        """
        获取统计数据
        
        Returns:
            统计数据对象
        """
        self._update_statistics()
        return self._statistics
    
    def get_load_distribution(self) -> Dict[str, Any]:
        """
        获取负载分布
        
        Returns:
            负载分布信息
        """
        return self.load_balancer.get_load_distribution(self.get_all_nodes())
