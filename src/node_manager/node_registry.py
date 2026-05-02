# 节点注册表
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from collections import OrderedDict

from ..core.models import Node, NodeStatus


class NodeRegistry:
    """节点注册表
    
    管理所有注册的节点，提供节点的增删改查功能
    """
    
    def __init__(self):
        # 节点存储: {node_id: Node}
        self._nodes: Dict[str, Node] = OrderedDict()
        
        # 节点名称索引: {node_name: node_id}
        self._name_index: Dict[str, str] = {}
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 事件回调
        self._callbacks: Dict[str, List[Callable]] = {
            'node_registered': [],
            'node_unregistered': [],
            'node_status_changed': [],
            'node_updated': []
        }
    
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
        with self._lock:
            # 检查是否已存在同名节点
            if node_name in self._name_index:
                existing_node_id = self._name_index[node_name]
                existing_node = self._nodes[existing_node_id]
                
                # 更新已有节点
                existing_node.node_host = node_host
                existing_node.node_port = node_port
                existing_node.max_concurrent_tasks = max_concurrent_tasks
                existing_node.status = NodeStatus.ONLINE
                existing_node.last_heartbeat = datetime.now()
                
                self._trigger_callback('node_updated', existing_node)
                return existing_node_id
            
            # 创建新节点
            node = Node(
                node_name=node_name,
                node_host=node_host,
                node_port=node_port,
                max_concurrent_tasks=max_concurrent_tasks
            )
            node.status = NodeStatus.ONLINE
            
            # 添加到存储
            self._nodes[node.node_id] = node
            self._name_index[node_name] = node.node_id
            
            self._trigger_callback('node_registered', node)
            
            return node.node_id
    
    def unregister_node(self, node_id: str) -> bool:
        """
        注销节点
        
        Args:
            node_id: 节点ID
        
        Returns:
            是否注销成功
        """
        with self._lock:
            if node_id not in self._nodes:
                return False
            
            node = self._nodes.pop(node_id)
            self._name_index.pop(node.node_name, None)
            
            self._trigger_callback('node_unregistered', node)
            
            return True
    
    def get_node(self, node_id: str) -> Optional[Node]:
        """
        根据节点ID获取节点
        
        Args:
            node_id: 节点ID
        
        Returns:
            节点对象或None
        """
        with self._lock:
            return self._nodes.get(node_id)
    
    def get_node_by_name(self, node_name: str) -> Optional[Node]:
        """
        根据节点名称获取节点
        
        Args:
            node_name: 节点名称
        
        Returns:
            节点对象或None
        """
        with self._lock:
            node_id = self._name_index.get(node_name)
            if node_id:
                return self._nodes.get(node_id)
            return None
    
    def get_all_nodes(self) -> List[Node]:
        """
        获取所有节点
        
        Returns:
            节点列表
        """
        with self._lock:
            return list(self._nodes.values())
    
    def get_online_nodes(self) -> List[Node]:
        """
        获取所有在线节点
        
        Returns:
            在线节点列表
        """
        with self._lock:
            return [
                node for node in self._nodes.values()
                if node.status in [NodeStatus.ONLINE, NodeStatus.IDLE, NodeStatus.BUSY]
            ]
    
    def get_available_nodes(self) -> List[Node]:
        """
        获取所有可用节点（可以接受新任务）
        
        Returns:
            可用节点列表
        """
        with self._lock:
            return [
                node for node in self._nodes.values()
                if node.is_available()
            ]
    
    def get_offline_nodes(self) -> List[Node]:
        """
        获取所有离线节点
        
        Returns:
            离线节点列表
        """
        with self._lock:
            return [
                node for node in self._nodes.values()
                if node.status == NodeStatus.OFFLINE
            ]
    
    def update_node_status(self, node_id: str, status: NodeStatus) -> bool:
        """
        更新节点状态
        
        Args:
            node_id: 节点ID
            status: 新状态
        
        Returns:
            是否更新成功
        """
        with self._lock:
            node = self._nodes.get(node_id)
            if not node:
                return False
            
            old_status = node.status
            node.status = status
            
            if old_status != status:
                self._trigger_callback('node_status_changed', node, old_status, status)
            
            return True
    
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
        with self._lock:
            node = self._nodes.get(node_id)
            if not node:
                return False
            
            node.last_heartbeat = datetime.now()
            node.cpu_usage = cpu_usage
            node.memory_usage = memory_usage
            node.failure_count = 0
            
            if current_tasks is not None:
                node.current_tasks = current_tasks
            
            # 根据负载更新状态
            if node.current_load > 0.8:
                if node.status != NodeStatus.BUSY:
                    old_status = node.status
                    node.status = NodeStatus.BUSY
                    self._trigger_callback('node_status_changed', node, old_status, NodeStatus.BUSY)
            else:
                if node.status in [NodeStatus.BUSY, NodeStatus.UNRESPONSIVE]:
                    old_status = node.status
                    node.status = NodeStatus.ONLINE
                    self._trigger_callback('node_status_changed', node, old_status, NodeStatus.ONLINE)
            
            self._trigger_callback('node_updated', node)
            
            return True
    
    def add_task_to_node(self, node_id: str, task_id: str) -> bool:
        """
        添加任务到节点
        
        Args:
            node_id: 节点ID
            task_id: 任务ID
        
        Returns:
            是否添加成功
        """
        with self._lock:
            node = self._nodes.get(node_id)
            if not node:
                return False
            
            if task_id not in node.current_tasks:
                node.current_tasks.append(task_id)
                self._trigger_callback('node_updated', node)
            
            return True
    
    def remove_task_from_node(self, node_id: str, task_id: str) -> bool:
        """
        从节点移除任务
        
        Args:
            node_id: 节点ID
            task_id: 任务ID
        
        Returns:
            是否移除成功
        """
        with self._lock:
            node = self._nodes.get(node_id)
            if not node:
                return False
            
            if task_id in node.current_tasks:
                node.current_tasks.remove(task_id)
                self._trigger_callback('node_updated', node)
            
            return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取节点统计信息
        
        Returns:
            统计信息字典
        """
        with self._lock:
            total = len(self._nodes)
            online = len(self.get_online_nodes())
            offline = len(self.get_offline_nodes())
            available = len(self.get_available_nodes())
            
            # 计算总负载
            total_slots = sum(n.max_concurrent_tasks for n in self._nodes.values())
            used_slots = sum(len(n.current_tasks) for n in self._nodes.values())
            
            return {
                'total_nodes': total,
                'online_nodes': online,
                'offline_nodes': offline,
                'available_nodes': available,
                'total_slots': total_slots,
                'used_slots': used_slots,
                'load_percentage': (used_slots / total_slots * 100) if total_slots > 0 else 0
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
    
    def clear_all(self):
        """清空所有节点（谨慎使用）"""
        with self._lock:
            self._nodes.clear()
            self._name_index.clear()
