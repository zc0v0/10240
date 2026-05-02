# 心跳监控器
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from enum import Enum

from ..core.models import Node, NodeStatus, Alert, AlertType
from .node_registry import NodeRegistry


class HeartbeatMonitor:
    """心跳监控器
    
    秒级感知节点状态，实时监控节点心跳，检测节点故障
    """
    
    def __init__(
        self,
        node_registry: NodeRegistry,
        heartbeat_interval_seconds: float = 1.0,
        heartbeat_timeout_seconds: float = 5.0,
        max_failures: int = 3
    ):
        """
        初始化心跳监控器
        
        Args:
            node_registry: 节点注册表
            heartbeat_interval_seconds: 心跳检查间隔（秒）
            heartbeat_timeout_seconds: 心跳超时时间（秒）
            max_failures: 最大失败次数，超过后标记节点为离线
        """
        self.node_registry = node_registry
        self.heartbeat_interval = heartbeat_interval_seconds
        self.heartbeat_timeout = heartbeat_timeout_seconds
        self.max_failures = max_failures
        
        # 运行状态
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        
        # 事件回调
        self._callbacks: Dict[str, List[Callable]] = {
            'node_heartbeat_received': [],
            'node_heartbeat_missed': [],
            'node_offline_detected': [],
            'node_recovered': []
        }
        
        # 节点失败计数
        self._failure_counts: Dict[str, int] = {}
        
        # 线程锁
        self._lock = threading.RLock()
    
    def start(self):
        """启动心跳监控器"""
        if self._running:
            return
        
        self._running = True
        
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True,
            name="HeartbeatMonitor"
        )
        self._monitor_thread.start()
    
    def stop(self):
        """停止心跳监控器"""
        self._running = False
    
    def _monitor_loop(self):
        """监控主循环"""
        while self._running:
            try:
                current_time = datetime.now()
                
                # 获取所有节点
                nodes = self.node_registry.get_all_nodes()
                
                for node in nodes:
                    # 计算心跳年龄
                    heartbeat_age = (current_time - node.last_heartbeat).total_seconds()
                    
                    if heartbeat_age > self.heartbeat_timeout:
                        # 心跳超时
                        self._handle_heartbeat_timeout(node, heartbeat_age)
                    else:
                        # 心跳正常
                        self._handle_heartbeat_ok(node)
                
            except Exception as e:
                # 记录错误但继续运行
                pass
            
            # 等待下一次检查
            time.sleep(self.heartbeat_interval)
    
    def _handle_heartbeat_timeout(self, node: Node, heartbeat_age: float):
        """
        处理心跳超时
        
        Args:
            node: 节点对象
            heartbeat_age: 心跳年龄（秒）
        """
        with self._lock:
            # 增加失败计数
            if node.node_id not in self._failure_counts:
                self._failure_counts[node.node_id] = 0
            
            self._failure_counts[node.node_id] += 1
            failure_count = self._failure_counts[node.node_id]
            
            # 触发回调
            self._trigger_callback('node_heartbeat_missed', node, heartbeat_age, failure_count)
            
            # 检查是否达到最大失败次数
            if failure_count >= self.max_failures:
                # 标记节点为离线
                if node.status != NodeStatus.OFFLINE:
                    self.node_registry.update_node_status(node.node_id, NodeStatus.OFFLINE)
                    self._trigger_callback('node_offline_detected', node, heartbeat_age)
            else:
                # 标记节点为无响应
                if node.status not in [NodeStatus.OFFLINE, NodeStatus.UNRESPONSIVE]:
                    self.node_registry.update_node_status(node.node_id, NodeStatus.UNRESPONSIVE)
    
    def _handle_heartbeat_ok(self, node: Node):
        """
        处理心跳正常
        
        Args:
            node: 节点对象
        """
        with self._lock:
            # 检查是否从故障中恢复
            if node.node_id in self._failure_counts and self._failure_counts[node.node_id] > 0:
                old_failure_count = self._failure_counts[node.node_id]
                self._failure_counts[node.node_id] = 0
                
                # 如果节点之前是离线或无响应状态，标记为恢复
                if node.status in [NodeStatus.OFFLINE, NodeStatus.UNRESPONSIVE]:
                    self.node_registry.update_node_status(node.node_id, NodeStatus.ONLINE)
                    self._trigger_callback('node_recovered', node, old_failure_count)
            
            # 重置失败计数
            self._failure_counts[node.node_id] = 0
    
    def record_heartbeat(
        self,
        node_id: str,
        cpu_usage: float = 0.0,
        memory_usage: float = 0.0,
        current_tasks: List[str] = None
    ) -> bool:
        """
        记录节点心跳
        
        Args:
            node_id: 节点ID
            cpu_usage: CPU使用率
            memory_usage: 内存使用率
            current_tasks: 当前任务列表
        
        Returns:
            是否记录成功
        """
        success = self.node_registry.update_node_heartbeat(
            node_id,
            cpu_usage,
            memory_usage,
            current_tasks
        )
        
        if success:
            node = self.node_registry.get_node(node_id)
            if node:
                self._trigger_callback('node_heartbeat_received', node)
        
        return success
    
    def get_node_health(self, node_id: str) -> Dict[str, Any]:
        """
        获取节点健康状态
        
        Args:
            node_id: 节点ID
        
        Returns:
            健康状态信息
        """
        node = self.node_registry.get_node(node_id)
        if not node:
            return {'error': 'Node not found'}
        
        with self._lock:
            current_time = datetime.now()
            heartbeat_age = (current_time - node.last_heartbeat).total_seconds()
            failure_count = self._failure_counts.get(node_id, 0)
            
            # 计算健康分数 (0-100)
            if node.status == NodeStatus.OFFLINE:
                health_score = 0
            elif node.status == NodeStatus.UNRESPONSIVE:
                health_score = 30
            elif failure_count > 0:
                health_score = max(50, 100 - failure_count * 20)
            else:
                health_score = 100
            
            return {
                'node_id': node_id,
                'node_name': node.node_name,
                'status': node.status.value,
                'health_score': health_score,
                'heartbeat_age_seconds': heartbeat_age,
                'failure_count': failure_count,
                'max_failures': self.max_failures,
                'cpu_usage': node.cpu_usage,
                'memory_usage': node.memory_usage,
                'current_tasks': len(node.current_tasks),
                'max_tasks': node.max_concurrent_tasks
            }
    
    def get_all_nodes_health(self) -> List[Dict[str, Any]]:
        """
        获取所有节点的健康状态
        
        Returns:
            节点健康状态列表
        """
        nodes = self.node_registry.get_all_nodes()
        return [self.get_node_health(node.node_id) for node in nodes]
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取监控统计信息
        
        Returns:
            统计信息字典
        """
        nodes = self.node_registry.get_all_nodes()
        
        with self._lock:
            # 计算各种状态的节点数量
            online_count = 0
            offline_count = 0
            unresponsive_count = 0
            healthy_count = 0
            warning_count = 0
            
            for node in nodes:
                health = self.get_node_health(node.node_id)
                score = health.get('health_score', 0)
                
                if node.status == NodeStatus.OFFLINE:
                    offline_count += 1
                elif node.status == NodeStatus.UNRESPONSIVE:
                    unresponsive_count += 1
                else:
                    online_count += 1
                
                if score >= 80:
                    healthy_count += 1
                elif score >= 50:
                    warning_count += 1
            
            return {
                'total_nodes': len(nodes),
                'online_nodes': online_count,
                'offline_nodes': offline_count,
                'unresponsive_nodes': unresponsive_count,
                'healthy_nodes': healthy_count,
                'warning_nodes': warning_count,
                'heartbeat_interval': self.heartbeat_interval,
                'heartbeat_timeout': self.heartbeat_timeout,
                'max_failures': self.max_failures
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
                except Exception:
                    # 静默处理回调错误
                    pass
