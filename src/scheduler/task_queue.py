# 任务队列管理
import threading
import queue
from datetime import datetime
from typing import Dict, Any, Optional, List
from collections import OrderedDict

from ..core.models import Task, TaskStatus


class TaskQueue:
    """任务队列管理类
    
    支持优先级队列和普通队列，提供线程安全的任务管理
    """
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        
        # 优先级队列：高优先级任务优先处理
        self.priority_queues: Dict[int, queue.Queue] = {}
        
        # 任务索引：快速查找任务
        self.task_index: Dict[str, Task] = {}
        
        # 幂等键索引：用于幂等检查
        self.idempotent_index: Dict[str, str] = {}
        
        # 线程锁
        self.lock = threading.RLock()
        
        # 任务状态统计
        self._stats = {
            'total_submitted': 0,
            'total_completed': 0,
            'total_failed': 0,
            'total_cancelled': 0
        }
    
    def add_task(self, task: Task) -> bool:
        """
        添加任务到队列
        
        Args:
            task: 任务对象
        
        Returns:
            是否添加成功
        """
        with self.lock:
            # 检查队列是否已满
            if len(self.task_index) >= self.max_size:
                return False
            
            # 检查任务是否已存在
            if task.task_id in self.task_index:
                return False
            
            # 初始化优先级队列
            priority = task.priority
            if priority not in self.priority_queues:
                self.priority_queues[priority] = queue.Queue()
            
            # 添加到队列和索引
            self.priority_queues[priority].put(task)
            self.task_index[task.task_id] = task
            self.idempotent_index[task.idempotent_key] = task.task_id
            
            # 更新统计
            self._stats['total_submitted'] += 1
            
            return True
    
    def get_task(self, timeout: float = None) -> Optional[Task]:
        """
        获取下一个可执行的任务
        
        Args:
            timeout: 超时时间（秒）
        
        Returns:
            任务对象，如果队列为空则返回None
        """
        with self.lock:
            # 按优先级从高到低遍历
            priorities = sorted(self.priority_queues.keys(), reverse=True)
            
            for priority in priorities:
                q = self.priority_queues[priority]
                try:
                    # 尝试从队列获取任务
                    if not q.empty():
                        task = q.get(timeout=timeout if timeout else 0.1)
                        # 验证任务状态
                        if task.is_executable():
                            return task
                except queue.Empty:
                    continue
            
            return None
    
    def get_task_by_id(self, task_id: str) -> Optional[Task]:
        """
        根据任务ID获取任务
        
        Args:
            task_id: 任务ID
        
        Returns:
            任务对象，如果不存在则返回None
        """
        with self.lock:
            return self.task_index.get(task_id)
    
    def get_task_by_idempotent_key(self, idempotent_key: str) -> Optional[Task]:
        """
        根据幂等键获取任务
        
        Args:
            idempotent_key: 幂等键
        
        Returns:
            任务对象，如果不存在则返回None
        """
        with self.lock:
            task_id = self.idempotent_index.get(idempotent_key)
            if task_id:
                return self.task_index.get(task_id)
            return None
    
    def update_task_status(self, task_id: str, status: TaskStatus, 
                           error_message: str = None, result: Dict[str, Any] = None) -> bool:
        """
        更新任务状态
        
        Args:
            task_id: 任务ID
            status: 新状态
            error_message: 错误信息（如果失败）
            result: 执行结果（如果成功）
        
        Returns:
            是否更新成功
        """
        with self.lock:
            task = self.task_index.get(task_id)
            if not task:
                return False
            
            task.status = status
            
            if status == TaskStatus.RUNNING:
                task.started_at = datetime.now()
            elif status == TaskStatus.COMPLETED:
                task.completed_at = datetime.now()
                task.result = result
                self._stats['total_completed'] += 1
            elif status == TaskStatus.FAILED:
                task.failed_at = datetime.now()
                task.error_message = error_message
                self._stats['total_failed'] += 1
            elif status == TaskStatus.CANCELLED:
                task.failed_at = datetime.now()
                task.error_message = error_message or "Task cancelled"
                self._stats['total_cancelled'] += 1
            elif status == TaskStatus.TIMEOUT:
                task.failed_at = datetime.now()
                task.error_message = error_message or "Task timeout"
                self._stats['total_failed'] += 1
            
            return True
    
    def retry_task(self, task_id: str) -> bool:
        """
        重试任务
        
        Args:
            task_id: 任务ID
        
        Returns:
            是否可以重试
        """
        with self.lock:
            task = self.task_index.get(task_id)
            if not task:
                return False
            
            if not task.can_retry():
                return False
            
            # 增加重试计数
            task.retry_count += 1
            task.status = TaskStatus.RETRYING
            
            # 重新加入队列
            priority = task.priority
            if priority not in self.priority_queues:
                self.priority_queues[priority] = queue.Queue()
            
            self.priority_queues[priority].put(task)
            
            return True
    
    def cancel_task(self, task_id: str, reason: str = None) -> bool:
        """
        取消任务
        
        Args:
            task_id: 任务ID
            reason: 取消原因
        
        Returns:
            是否取消成功
        """
        with self.lock:
            task = self.task_index.get(task_id)
            if not task:
                return False
            
            # 只能取消等待中的任务
            if task.status not in [TaskStatus.PENDING, TaskStatus.RETRYING]:
                return False
            
            return self.update_task_status(
                task_id, 
                TaskStatus.CANCELLED, 
                error_message=reason or "Task cancelled by user"
            )
    
    def get_pending_tasks(self) -> List[Task]:
        """
        获取所有等待中的任务
        
        Returns:
            等待中的任务列表
        """
        with self.lock:
            return [
                task for task in self.task_index.values()
                if task.status in [TaskStatus.PENDING, TaskStatus.RETRYING]
            ]
    
    def get_running_tasks(self) -> List[Task]:
        """
        获取所有运行中的任务
        
        Returns:
            运行中的任务列表
        """
        with self.lock:
            return [
                task for task in self.task_index.values()
                if task.status == TaskStatus.RUNNING
            ]
    
    def get_completed_tasks(self, limit: int = 100) -> List[Task]:
        """
        获取最近完成的任务
        
        Args:
            limit: 返回数量限制
        
        Returns:
            完成的任务列表
        """
        with self.lock:
            completed = [
                task for task in self.task_index.values()
                if task.status == TaskStatus.COMPLETED
            ]
            # 按完成时间排序
            completed.sort(key=lambda t: t.completed_at or datetime.min, reverse=True)
            return completed[:limit]
    
    def get_failed_tasks(self, limit: int = 100) -> List[Task]:
        """
        获取最近失败的任务
        
        Args:
            limit: 返回数量限制
        
        Returns:
            失败的任务列表
        """
        with self.lock:
            failed = [
                task for task in self.task_index.values()
                if task.status in [TaskStatus.FAILED, TaskStatus.TIMEOUT, TaskStatus.CANCELLED]
            ]
            # 按失败时间排序
            failed.sort(key=lambda t: t.failed_at or datetime.min, reverse=True)
            return failed[:limit]
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取队列统计信息
        
        Returns:
            统计信息字典
        """
        with self.lock:
            pending = len(self.get_pending_tasks())
            running = len(self.get_running_tasks())
            
            return {
                'total_submitted': self._stats['total_submitted'],
                'total_completed': self._stats['total_completed'],
                'total_failed': self._stats['total_failed'],
                'total_cancelled': self._stats['total_cancelled'],
                'pending_tasks': pending,
                'running_tasks': running,
                'queue_size': len(self.task_index),
                'max_queue_size': self.max_size
            }
    
    def clear_completed_tasks(self, older_than_hours: int = 24) -> int:
        """
        清理已完成的任务
        
        Args:
            older_than_hours: 清理超过多少小时的任务
        
        Returns:
            清理的任务数量
        """
        from datetime import timedelta
        
        with self.lock:
            cutoff_time = datetime.now() - timedelta(hours=older_than_hours)
            tasks_to_remove = []
            
            for task_id, task in self.task_index.items():
                if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, 
                                   TaskStatus.CANCELLED, TaskStatus.TIMEOUT]:
                    # 检查完成时间或失败时间
                    task_time = task.completed_at or task.failed_at
                    if task_time and task_time < cutoff_time:
                        tasks_to_remove.append(task_id)
            
            # 移除任务
            for task_id in tasks_to_remove:
                task = self.task_index.pop(task_id, None)
                if task:
                    self.idempotent_index.pop(task.idempotent_key, None)
            
            return len(tasks_to_remove)
    
    def size(self) -> int:
        """
        获取队列大小
        
        Returns:
            队列中的任务总数
        """
        with self.lock:
            return len(self.task_index)
    
    def get_all_tasks(self) -> List[Task]:
        """
        获取所有任务
        
        Returns:
            所有任务的列表
        """
        with self.lock:
            return list(self.task_index.values())
    
    def is_empty(self) -> bool:
        """
        检查队列是否为空
        
        Returns:
            队列是否为空
        """
        with self.lock:
            return len(self.task_index) == 0
