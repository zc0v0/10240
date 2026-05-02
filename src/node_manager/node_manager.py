# 节点管理器
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable

from ..core.models import Node, NodeStatus
from ..core.logger import SchedulerLogger
from .node_registry import NodeRegistry
from .heartbeat_monitor import HeartbeatMonitor


class NodeManager:
    """节点管理器
    
    整合节点注册表和心跳监控器，提供统一的节点管理接口
    """
    
    def __init__(
        self,
        config: Dict[str, Any] = None,
        logger: SchedulerLogger = None
    ):
        # 默认配置
        self.default_config = {
            'heartbeat_interval_seconds': 1.0,
            'heartbeat_timeout_seconds': 5.0,
            'max_failures': 3,
            'auto_recovery_enabled': True
        }
        
        # 合并配置
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # 日志
        self.logger = logger or SchedulerLogger('node_manager')
        
        # 初始化组件
        self.node_registry = NodeRegistry()
        self.heartbeat_monitor = HeartbeatMonitor(
            node_registry=self.node_registry,
            heartbeat_interval_seconds=self.config['heartbeat_interval_seconds'],
            heartbeat_timeout_seconds=self.config['heartbeat_timeout_seconds'],
            max_failures=self.config['max_failures']
        )
        
        # 事件回调
        self._callbacks: Dict[str, List[Callable]] = {
            'node_registered': [],
            'node_unregistered': [],
            'node_online': [],
            'node_offline': [],
            'node_recovered': [],
            'node_heartbeat_missed': []
        }
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 运行状态
        self._running = False
        
        # 注册内部回调
        self._setup_internal_callbacks()
    
    def _setup_internal_callbacks(self):
        """设置内部回调"""
        # 节点注册表回调
        self.node_registry.register_callback('node_registered', self._on_node_registered)
        self.node_registry.register_callback('node_unregistered', self._on_node_unregistered)
        self.node_registry.register_callback('node_status_changed', self._on_node_status_changed)
        
        # 心跳监控器回调
        self.heartbeat_monitor.register_callback('node_heartbeat_received', self._on_heartbeat_received)
        self.heartbeat_monitor.register_callback('node_heartbeat_missed', self._on_heartbeat_missed)
        self.heartbeat_monitor.register_callback('node_offline_detected', self._on_node_offline)
        self.heartbeat_monitor.register_callback('node_recovered', self._on_node_recovered)
    
    def start(self):
        """启动节点管理器"""
        if self._running:
            return
        
        self._running = True
        self.heartbeat_monitor.start()
        self.logger.info("Node manager started")
    
    def stop(self):
        """停止节点管理器"""
        self._running = False
        self.heartbeat_monitor.stop()
        self.logger.info("Node manager stopped")
    
    def register_node(
        self,
        node_name: str,
        node_host: str,
        node_port: int,
        max_concurrent_tasks: int = 10,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        注册节点
        
        Args:
            node_name: 节点名称
            node_host: 节点主机地址
            node_port: 节点端口
            max_concurrent_tasks: 最大并发任务数
            metadata: 额外元数据
        
        Returns:
            节点ID
        """
        node_id = self.node_registry.register_node(
            node_name=node_name,
            node_host=node_host,
            node_port=node_port,
            max_concurrent_tasks=max_concurrent_tasks,
            metadata=metadata
        )
        
        self.logger.node_log(node_id, f"Node registered: {node_name} ({node_host}:{node_port})")
        
        return node_id
    
    def unregister_node(self, node_id: str) -> bool:
        """
        注销节点
        
        Args:
            node_id: 节点ID
        
        Returns:
            是否注销成功
        """
        node = self.node_registry.get_node(node_id)
        if node:
            self.logger.node_log(node_id, f"Node unregistered: {node.node_name}")
        
        return self.node_registry.unregister_node(node_id)
    
    def update_heartbeat(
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
            cpu_usage: CPU使用率 (0.0-1.0)
            memory_usage: 内存使用率 (0.0-1.0)
            current_tasks: 当前任务列表
        
        Returns:
            是否更新成功
        """
        return self.heartbeat_monitor.record_heartbeat(
            node_id=node_id,
            cpu_usage=cpu_usage,
            memory_usage=memory_usage,
            current_tasks=current_tasks
        )
    
    def get_node(self, node_id: str) -> Optional[Node]:
        """
        获取节点
        
        Args:
            node_id: 节点ID
        
        Returns:
            节点对象或None
        """
        return self.node_registry.get_node(node_id)
    
    def get_node_by_name(self, node_name: str) -> Optional[Node]:
        """
        根据名称获取节点
        
        Args:
            node_name: 节点名称
        
        Returns:
            节点对象或None
        """
        return self.node_registry.get_node_by_name(node_name)
    
    def get_all_nodes(self) -> List[Node]:
        """
        获取所有节点
        
        Returns:
            节点列表
        """
        return self.node_registry.get_all_nodes()
    
    def get_online_nodes(self) -> List[Node]:
        """
        获取所有在线节点
        
        Returns:
            在线节点列表
        """
        return self.node_registry.get_online_nodes()
    
    def get_available_nodes(self) -> List[Node]:
        """
        获取所有可用节点（可以接受新任务）
        
        Returns:
            可用节点列表
        """
        return self.node_registry.get_available_nodes()
    
    def get_offline_nodes(self) -> List[Node]:
        """
        获取所有离线节点
        
        Returns:
            离线节点列表
        """
        return self.node_registry.get_offline_nodes()
    
    def get_node_health(self, node_id: str) -> Dict[str, Any]:
        """
        获取节点健康状态
        
        Args:
            node_id: 节点ID
        
        Returns:
            健康状态信息
        """
        return self.heartbeat_monitor.get_node_health(node_id)
    
    def get_all_nodes_health(self) -> List[Dict[str, Any]]:
        """
        获取所有节点的健康状态
        
        Returns:
            节点健康状态列表
        """
        return self.heartbeat_monitor.get_all_nodes_health()
    
    def add_task_to_node(self, node_id: str, task_id: str) -> bool:
        """
        添加任务到节点
        
        Args:
            node_id: 节点ID
            task_id: 任务ID
        
        Returns:
            是否添加成功
        """
        return self.node_registry.add_task_to_node(node_id, task_id)
    
    def remove_task_from_node(self, node_id: str, task_id: str) -> bool:
        """
        从节点移除任务
        
        Args:
            node_id: 节点ID
            task_id: 任务ID
        
        Returns:
            是否移除成功
        """
        return self.node_registry.remove_task_from_node(node_id, task_id)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取节点管理统计信息
        
        Returns:
            统计信息字典
        """
        registry_stats = self.node_registry.get_statistics()
        monitor_stats = self.heartbeat_monitor.get_statistics()
        
        return {
            'registry': registry_stats,
            'monitor': monitor_stats,
            'timestamp': datetime.now().isoformat()
        }
    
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
    
    # 内部回调处理方法
    def _on_node_registered(self, node: Node):
        """节点注册回调"""
        self.logger.node_log(node.node_id, f"Node registered: {node.node_name}")
        self._trigger_callback('node_registered', node)
    
    def _on_node_unregistered(self, node: Node):
        """节点注销回调"""
        self.logger.node_log(node.node_id, f"Node unregistered: {node.node_name}")
        self._trigger_callback('node_unregistered', node)
    
    def _on_node_status_changed(self, node: Node, old_status: NodeStatus, new_status: NodeStatus):
        """节点状态变更回调"""
        self.logger.node_log(
            node.node_id,
            f"Node status changed: {old_status.value} -> {new_status.value}"
        )
        
        if new_status in [NodeStatus.ONLINE, NodeStatus.IDLE]:
            self._trigger_callback('node_online', node)
        elif new_status == NodeStatus.OFFLINE:
            self._trigger_callback('node_offline', node)
    
    def _on_heartbeat_received(self, node: Node):
        """心跳接收回调"""
        # 详细日志可以在这里添加
        pass
    
    def _on_heartbeat_missed(self, node: Node, heartbeat_age: float, failure_count: int):
        """心跳丢失回调"""
        self.logger.node_log(
            node.node_id,
            f"Heartbeat missed (age: {heartbeat_age:.1f}s, failure: {failure_count}/{self.config['max_failures']})",
            'warning'
        )
        self._trigger_callback('node_heartbeat_missed', node, heartbeat_age, failure_count)
    
    def _on_node_offline(self, node: Node, heartbeat_age: float):
        """节点离线回调"""
        self.logger.node_log(
            node.node_id,
            f"Node detected offline (heartbeat age: {heartbeat_age:.1f}s)",
            'error'
        )
        self._trigger_callback('node_offline', node)
    
    def _on_node_recovered(self, node: Node, old_failure_count: int):
        """节点恢复回调"""
        self.logger.node_log(
            node.node_id,
            f"Node recovered from {old_failure_count} failures",
            'info'
        )
        self._trigger_callback('node_recovered', node)
