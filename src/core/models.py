# 数据模型定义
import uuid
import hashlib
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"           # 等待执行
    RUNNING = "running"           # 正在执行
    COMPLETED = "completed"       # 执行完成
    FAILED = "failed"             # 执行失败
    CANCELLED = "cancelled"       # 已取消
    TIMEOUT = "timeout"           # 执行超时
    RETRYING = "retrying"         # 重试中


class NodeStatus(Enum):
    """节点状态枚举"""
    ONLINE = "online"             # 在线
    OFFLINE = "offline"           # 离线
    BUSY = "busy"                 # 繁忙
    IDLE = "idle"                 # 空闲
    MAINTENANCE = "maintenance"   # 维护中
    UNRESPONSIVE = "unresponsive" # 无响应


class AlertType(Enum):
    """告警类型枚举"""
    TASK_FAILED = "task_failed"           # 任务失败
    TASK_TIMEOUT = "task_timeout"         # 任务超时
    NODE_OFFLINE = "node_offline"         # 节点离线
    NODE_UNRESPONSIVE = "node_unresponsive"  # 节点无响应
    HIGH_LOAD = "high_load"               # 高负载
    SYSTEM_ERROR = "system_error"         # 系统错误
    TASK_RETRY = "task_retry"             # 任务重试


class Task:
    """任务数据模型"""
    
    def __init__(
        self,
        task_name: str,
        task_data: Dict[str, Any],
        priority: int = 0,
        timeout: int = 300,
        max_retries: int = 3,
        idempotent_key: Optional[str] = None
    ):
        self.task_id = str(uuid.uuid4())
        self.task_name = task_name
        self.task_data = task_data
        self.priority = priority
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_count = 0
        self.status = TaskStatus.PENDING
        self.assigned_node: Optional[str] = None
        self.created_at = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.failed_at: Optional[datetime] = None
        self.error_message: Optional[str] = None
        self.result: Optional[Dict[str, Any]] = None
        
        # 幂等控制
        self.idempotent_key = idempotent_key or self._generate_idempotent_key()
    
    def _generate_idempotent_key(self) -> str:
        """生成幂等键"""
        key_data = f"{self.task_name}_{str(self.task_data)}_{self.created_at.isoformat()}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:16]
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'task_id': self.task_id,
            'task_name': self.task_name,
            'task_data': self.task_data,
            'priority': self.priority,
            'timeout': self.timeout,
            'max_retries': self.max_retries,
            'retry_count': self.retry_count,
            'status': self.status.value,
            'assigned_node': self.assigned_node,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'failed_at': self.failed_at.isoformat() if self.failed_at else None,
            'error_message': self.error_message,
            'result': self.result,
            'idempotent_key': self.idempotent_key
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Task':
        """从字典创建任务对象"""
        task = cls(
            task_name=data['task_name'],
            task_data=data['task_data'],
            priority=data.get('priority', 0),
            timeout=data.get('timeout', 300),
            max_retries=data.get('max_retries', 3),
            idempotent_key=data.get('idempotent_key')
        )
        task.task_id = data['task_id']
        task.retry_count = data.get('retry_count', 0)
        task.status = TaskStatus(data['status'])
        task.assigned_node = data.get('assigned_node')
        
        # 解析时间戳
        def parse_time(time_str: Optional[str]) -> Optional[datetime]:
            if time_str:
                return datetime.fromisoformat(time_str)
            return None
        
        task.created_at = parse_time(data.get('created_at'))
        task.started_at = parse_time(data.get('started_at'))
        task.completed_at = parse_time(data.get('completed_at'))
        task.failed_at = parse_time(data.get('failed_at'))
        
        task.error_message = data.get('error_message')
        task.result = data.get('result')
        
        return task
    
    def is_executable(self) -> bool:
        """检查任务是否可执行"""
        return self.status in [TaskStatus.PENDING, TaskStatus.RETRYING]
    
    def can_retry(self) -> bool:
        """检查任务是否可以重试"""
        return self.retry_count < self.max_retries


class Node:
    """节点数据模型"""
    
    def __init__(
        self,
        node_name: str,
        node_host: str,
        node_port: int,
        max_concurrent_tasks: int = 10
    ):
        self.node_id = str(uuid.uuid4())
        self.node_name = node_name
        self.node_host = node_host
        self.node_port = node_port
        self.max_concurrent_tasks = max_concurrent_tasks
        self.current_tasks: List[str] = []  # 当前执行的任务ID列表
        self.status = NodeStatus.IDLE
        self.last_heartbeat = datetime.now()
        self.failure_count = 0
        self.registered_at = datetime.now()
        self.cpu_usage: float = 0.0
        self.memory_usage: float = 0.0
        self.task_completed_count = 0
        self.task_failed_count = 0
    
    @property
    def current_load(self) -> float:
        """计算当前负载"""
        if self.max_concurrent_tasks == 0:
            return 1.0
        return len(self.current_tasks) / self.max_concurrent_tasks
    
    @property
    def available_slots(self) -> int:
        """计算可用任务槽位"""
        return self.max_concurrent_tasks - len(self.current_tasks)
    
    def is_available(self) -> bool:
        """检查节点是否可用"""
        return (
            self.status in [NodeStatus.ONLINE, NodeStatus.IDLE]
            and self.available_slots > 0
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'node_id': self.node_id,
            'node_name': self.node_name,
            'node_host': self.node_host,
            'node_port': self.node_port,
            'max_concurrent_tasks': self.max_concurrent_tasks,
            'current_tasks': self.current_tasks,
            'status': self.status.value,
            'last_heartbeat': self.last_heartbeat.isoformat(),
            'failure_count': self.failure_count,
            'registered_at': self.registered_at.isoformat(),
            'cpu_usage': self.cpu_usage,
            'memory_usage': self.memory_usage,
            'task_completed_count': self.task_completed_count,
            'task_failed_count': self.task_failed_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Node':
        """从字典创建节点对象"""
        node = cls(
            node_name=data['node_name'],
            node_host=data['node_host'],
            node_port=data['node_port'],
            max_concurrent_tasks=data.get('max_concurrent_tasks', 10)
        )
        node.node_id = data['node_id']
        node.current_tasks = data.get('current_tasks', [])
        node.status = NodeStatus(data['status'])
        node.last_heartbeat = datetime.fromisoformat(data['last_heartbeat'])
        node.failure_count = data.get('failure_count', 0)
        node.registered_at = datetime.fromisoformat(data['registered_at'])
        node.cpu_usage = data.get('cpu_usage', 0.0)
        node.memory_usage = data.get('memory_usage', 0.0)
        node.task_completed_count = data.get('task_completed_count', 0)
        node.task_failed_count = data.get('task_failed_count', 0)
        
        return node


class Alert:
    """告警数据模型"""
    
    def __init__(
        self,
        alert_type: AlertType,
        message: str,
        severity: str = 'warning',
        related_id: Optional[str] = None
    ):
        self.alert_id = str(uuid.uuid4())
        self.alert_type = alert_type
        self.message = message
        self.severity = severity  # info, warning, error, critical
        self.related_id = related_id  # 关联的任务ID或节点ID
        self.created_at = datetime.now()
        self.acknowledged = False
        self.acknowledged_at: Optional[datetime] = None
        self.acknowledged_by: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'alert_id': self.alert_id,
            'alert_type': self.alert_type.value,
            'message': self.message,
            'severity': self.severity,
            'related_id': self.related_id,
            'created_at': self.created_at.isoformat(),
            'acknowledged': self.acknowledged,
            'acknowledged_at': self.acknowledged_at.isoformat() if self.acknowledged_at else None,
            'acknowledged_by': self.acknowledged_by
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Alert':
        """从字典创建告警对象"""
        alert = cls(
            alert_type=AlertType(data['alert_type']),
            message=data['message'],
            severity=data.get('severity', 'warning'),
            related_id=data.get('related_id')
        )
        alert.alert_id = data['alert_id']
        alert.created_at = datetime.fromisoformat(data['created_at'])
        alert.acknowledged = data.get('acknowledged', False)
        alert.acknowledged_at = (
            datetime.fromisoformat(data['acknowledged_at'])
            if data.get('acknowledged_at') else None
        )
        alert.acknowledged_by = data.get('acknowledged_by')
        
        return alert


class SchedulerStatistics:
    """调度器统计数据模型"""
    
    def __init__(self):
        self.tasks_total = 0
        self.tasks_pending = 0
        self.tasks_running = 0
        self.tasks_completed = 0
        self.tasks_failed = 0
        self.tasks_cancelled = 0
        self.tasks_timeout = 0
        
        self.nodes_total = 0
        self.nodes_online = 0
        self.nodes_offline = 0
        self.nodes_busy = 0
        self.nodes_idle = 0
        
        self.alerts_active = 0
        self.alerts_total = 0
        
        self.average_task_execution_time: float = 0.0
        self.task_throughput_per_minute: float = 0.0
        self.system_load: float = 0.0
        
        self.last_updated = datetime.now()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'tasks_total': self.tasks_total,
            'tasks_pending': self.tasks_pending,
            'tasks_running': self.tasks_running,
            'tasks_completed': self.tasks_completed,
            'tasks_failed': self.tasks_failed,
            'tasks_cancelled': self.tasks_cancelled,
            'tasks_timeout': self.tasks_timeout,
            'nodes_total': self.nodes_total,
            'nodes_online': self.nodes_online,
            'nodes_offline': self.nodes_offline,
            'nodes_busy': self.nodes_busy,
            'nodes_idle': self.nodes_idle,
            'alerts_active': self.alerts_active,
            'alerts_total': self.alerts_total,
            'average_task_execution_time': self.average_task_execution_time,
            'task_throughput_per_minute': self.task_throughput_per_minute,
            'system_load': self.system_load,
            'last_updated': self.last_updated.isoformat()
        }
