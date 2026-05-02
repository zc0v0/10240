# 负载均衡器
import threading
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from enum import Enum

from ..core.models import Node, NodeStatus


class LoadBalanceStrategy(Enum):
    """负载均衡策略枚举"""
    LEAST_CONNECTIONS = "least_connections"    # 最少连接
    ROUND_ROBIN = "round_robin"                # 轮询
    RANDOM = "random"                           # 随机
    LEAST_LOAD = "least_load"                  # 最低负载
    HASH = "hash"                               # 哈希


class LoadBalancer:
    """负载均衡器
    
    支持多种负载均衡策略，动态分配任务到可用节点
    """
    
    def __init__(self, strategy: str = "least_connections"):
        self.strategy = LoadBalanceStrategy(strategy)
        self._round_robin_index = 0
        self._lock = threading.RLock()
        
        # 节点选择回调函数
        self._custom_selector: Optional[Callable] = None
    
    def set_strategy(self, strategy: str):
        """
        设置负载均衡策略
        
        Args:
            strategy: 策略名称
        """
        with self._lock:
            self.strategy = LoadBalanceStrategy(strategy)
    
    def set_custom_selector(self, selector: Callable):
        """
        设置自定义节点选择器
        
        Args:
            selector: 自定义选择函数，接收节点列表和任务数据，返回选中的节点
        """
        self._custom_selector = selector
    
    def select_node(
        self, 
        available_nodes: List[Node], 
        task_data: Dict[str, Any] = None
    ) -> Optional[Node]:
        """
        选择一个节点执行任务
        
        Args:
            available_nodes: 可用节点列表
            task_data: 任务数据（用于哈希策略）
        
        Returns:
            选中的节点，如果没有可用节点则返回None
        """
        if not available_nodes:
            return None
        
        # 过滤掉不可用的节点
        valid_nodes = [node for node in available_nodes if node.is_available()]
        if not valid_nodes:
            return None
        
        with self._lock:
            if self._custom_selector:
                return self._custom_selector(valid_nodes, task_data)
            
            if self.strategy == LoadBalanceStrategy.LEAST_CONNECTIONS:
                return self._select_least_connections(valid_nodes)
            elif self.strategy == LoadBalanceStrategy.ROUND_ROBIN:
                return self._select_round_robin(valid_nodes)
            elif self.strategy == LoadBalanceStrategy.RANDOM:
                return self._select_random(valid_nodes)
            elif self.strategy == LoadBalanceStrategy.LEAST_LOAD:
                return self._select_least_load(valid_nodes)
            elif self.strategy == LoadBalanceStrategy.HASH:
                return self._select_hash(valid_nodes, task_data)
            else:
                # 默认使用最少连接
                return self._select_least_connections(valid_nodes)
    
    def _select_least_connections(self, nodes: List[Node]) -> Optional[Node]:
        """选择当前连接数最少的节点"""
        if not nodes:
            return None
        
        # 按当前任务数排序
        nodes_sorted = sorted(nodes, key=lambda n: len(n.current_tasks))
        return nodes_sorted[0]
    
    def _select_round_robin(self, nodes: List[Node]) -> Optional[Node]:
        """轮询选择节点"""
        if not nodes:
            return None
        
        # 按节点ID排序以确保一致性
        nodes_sorted = sorted(nodes, key=lambda n: n.node_id)
        
        # 更新轮询索引
        if self._round_robin_index >= len(nodes_sorted):
            self._round_robin_index = 0
        
        selected = nodes_sorted[self._round_robin_index]
        self._round_robin_index = (self._round_robin_index + 1) % len(nodes_sorted)
        
        return selected
    
    def _select_random(self, nodes: List[Node]) -> Optional[Node]:
        """随机选择节点"""
        if not nodes:
            return None
        
        import random
        return random.choice(nodes)
    
    def _select_least_load(self, nodes: List[Node]) -> Optional[Node]:
        """选择负载最低的节点"""
        if not nodes:
            return None
        
        # 综合考虑CPU、内存和当前任务数
        def calculate_total_load(node: Node) -> float:
            # CPU权重0.3，内存权重0.3，任务负载权重0.4
            return (node.cpu_usage * 0.3 + 
                   node.memory_usage * 0.3 + 
                   node.current_load * 0.4)
        
        nodes_sorted = sorted(nodes, key=calculate_total_load)
        return nodes_sorted[0]
    
    def _select_hash(self, nodes: List[Node], task_data: Dict[str, Any] = None) -> Optional[Node]:
        """基于哈希选择节点"""
        if not nodes:
            return None
        
        # 按节点ID排序以确保一致性
        nodes_sorted = sorted(nodes, key=lambda n: n.node_id)
        
        # 计算哈希值
        import hashlib
        
        if task_data:
            # 使用任务数据计算哈希
            hash_input = str(task_data).encode()
        else:
            # 使用时间戳作为备选
            hash_input = datetime.now().isoformat().encode()
        
        hash_value = int(hashlib.md5(hash_input).hexdigest(), 16)
        index = hash_value % len(nodes_sorted)
        
        return nodes_sorted[index]
    
    def get_load_distribution(self, nodes: List[Node]) -> Dict[str, Any]:
        """
        获取当前负载分布情况
        
        Args:
            nodes: 所有节点列表
        
        Returns:
            负载分布统计
        """
        distribution = {
            'strategy': self.strategy.value,
            'total_nodes': len(nodes),
            'available_nodes': len([n for n in nodes if n.is_available()]),
            'nodes': []
        }
        
        for node in nodes:
            node_info = {
                'node_id': node.node_id,
                'node_name': node.node_name,
                'status': node.status.value,
                'current_tasks': len(node.current_tasks),
                'max_tasks': node.max_concurrent_tasks,
                'available_slots': node.available_slots,
                'cpu_usage': node.cpu_usage,
                'memory_usage': node.memory_usage,
                'load_percentage': node.current_load * 100
            }
            distribution['nodes'].append(node_info)
        
        # 计算整体负载
        total_slots = sum(n.max_concurrent_tasks for n in nodes)
        used_slots = sum(len(n.current_tasks) for n in nodes)
        
        distribution['overall_load'] = {
            'total_slots': total_slots,
            'used_slots': used_slots,
            'load_percentage': (used_slots / total_slots * 100) if total_slots > 0 else 0
        }
        
        return distribution
    
    def rebalance_tasks(
        self, 
        nodes: List[Node], 
        running_tasks: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        建议任务重平衡方案
        
        Args:
            nodes: 所有节点列表
            running_tasks: 运行中的任务字典 {task_id: task_info}
        
        Returns:
            建议的任务迁移列表 [{'from_node': node_id, 'to_node': node_id, 'task_id': task_id}]
        """
        migrations = []
        
        # 只有当有多个节点时才考虑重平衡
        if len(nodes) < 2:
            return migrations
        
        # 计算平均负载
        avg_load = sum(n.current_load for n in nodes) / len(nodes)
        
        # 找出高负载和低负载节点
        high_load_nodes = [n for n in nodes if n.current_load > avg_load * 1.2]
        low_load_nodes = [n for n in nodes if n.current_load < avg_load * 0.8 and n.available_slots > 0]
        
        # 生成迁移建议
        for high_node in high_load_nodes:
            # 从高负载节点选择可迁移的任务
            tasks_to_migrate = high_node.current_tasks[:int(len(high_node.current_tasks) * 0.3)]
            
            for task_id in tasks_to_migrate:
                if not low_load_nodes:
                    break
                
                # 选择负载最低的目标节点
                target_node = min(low_load_nodes, key=lambda n: n.current_load)
                
                migrations.append({
                    'from_node': high_node.node_id,
                    'to_node': target_node.node_id,
                    'task_id': task_id,
                    'reason': f'Load balance: {high_node.current_load*100:.1f}% -> {target_node.current_load*100:.1f}%'
                })
                
                # 更新目标节点的可用槽位
                if target_node.available_slots <= 1:
                    low_load_nodes.remove(target_node)
        
        return migrations
