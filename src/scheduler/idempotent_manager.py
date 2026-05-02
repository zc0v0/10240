# 幂等管理器
import threading
import hashlib
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Set
from collections import OrderedDict


class IdempotentManager:
    """幂等管理器
    
    确保相同的任务不会被重复执行，支持多种幂等键生成策略
    """
    
    def __init__(self, ttl_seconds: int = 86400, max_entries: int = 100000):
        """
        初始化幂等管理器
        
        Args:
            ttl_seconds: 幂等键的过期时间（秒），默认24小时
            max_entries: 最大记录数
        """
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        
        # 幂等键存储: {idempotent_key: {'task_id': str, 'timestamp': datetime, 'status': str}}
        self._idempotent_store: Dict[str, Dict[str, Any]] = OrderedDict()
        
        # 已完成的任务幂等键（防止重复执行完成的任务）
        self._completed_keys: Set[str] = set()
        
        # 线程锁
        self._lock = threading.RLock()
    
    def generate_key(
        self, 
        task_name: str, 
        task_data: Dict[str, Any],
        custom_key: str = None
    ) -> str:
        """
        生成幂等键
        
        Args:
            task_name: 任务名称
            task_data: 任务数据
            custom_key: 自定义幂等键（如果提供则直接使用）
        
        Returns:
            幂等键字符串
        """
        if custom_key:
            return custom_key
        
        # 基于任务名称和数据生成哈希
        key_data = f"{task_name}_{str(sorted(task_data.items()))}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:16]
    
    def check_and_register(
        self, 
        idempotent_key: str, 
        task_id: str
    ) -> tuple[bool, Optional[str]]:
        """
        检查幂等键并注册任务
        
        Args:
            idempotent_key: 幂等键
            task_id: 任务ID
        
        Returns:
            (是否可以执行, 已存在的任务ID或None)
        """
        with self._lock:
            # 先清理过期的键
            self._cleanup_expired()
            
            # 检查是否已存在
            if idempotent_key in self._idempotent_store:
                existing = self._idempotent_store[idempotent_key]
                return False, existing['task_id']
            
            # 检查是否已完成（防止重复执行已完成的任务）
            if idempotent_key in self._completed_keys:
                return False, None
            
            # 注册新任务
            self._idempotent_store[idempotent_key] = {
                'task_id': task_id,
                'timestamp': datetime.now(),
                'status': 'pending'
            }
            
            # 检查是否超过最大数量，如果是则移除最旧的
            while len(self._idempotent_store) > self.max_entries:
                self._idempotent_store.popitem(last=False)
            
            return True, None
    
    def update_status(
        self, 
        idempotent_key: str, 
        status: str,
        task_id: str = None
    ) -> bool:
        """
        更新幂等键对应的任务状态
        
        Args:
            idempotent_key: 幂等键
            status: 状态 ('pending', 'running', 'completed', 'failed')
            task_id: 任务ID（用于验证）
        
        Returns:
            是否更新成功
        """
        with self._lock:
            if idempotent_key not in self._idempotent_store:
                return False
            
            record = self._idempotent_store[idempotent_key]
            
            # 验证任务ID（如果提供）
            if task_id and record['task_id'] != task_id:
                return False
            
            # 更新状态
            record['status'] = status
            record['timestamp'] = datetime.now()
            
            # 如果任务完成，添加到已完成集合
            if status == 'completed':
                self._completed_keys.add(idempotent_key)
                # 从活跃存储中移除（保留在已完成集合中）
                self._idempotent_store.pop(idempotent_key, None)
            
            # 如果任务失败，根据策略决定是否保留
            elif status == 'failed':
                # 失败的任务可以允许重试，所以不立即移除
                pass
            
            return True
    
    def is_executable(self, idempotent_key: str) -> bool:
        """
        检查幂等键对应的任务是否可以执行
        
        Args:
            idempotent_key: 幂等键
        
        Returns:
            是否可以执行
        """
        with self._lock:
            self._cleanup_expired()
            
            # 检查是否已在执行中
            if idempotent_key in self._idempotent_store:
                return False
            
            # 检查是否已完成
            if idempotent_key in self._completed_keys:
                return False
            
            return True
    
    def get_task_id(self, idempotent_key: str) -> Optional[str]:
        """
        根据幂等键获取任务ID
        
        Args:
            idempotent_key: 幂等键
        
        Returns:
            任务ID或None
        """
        with self._lock:
            record = self._idempotent_store.get(idempotent_key)
            if record:
                return record['task_id']
            return None
    
    def remove_key(self, idempotent_key: str) -> bool:
        """
        移除幂等键（用于允许重试失败的任务）
        
        Args:
            idempotent_key: 幂等键
        
        Returns:
            是否移除成功
        """
        with self._lock:
            # 从活跃存储移除
            if idempotent_key in self._idempotent_store:
                self._idempotent_store.pop(idempotent_key, None)
                return True
            
            # 从已完成集合移除（谨慎使用！）
            if idempotent_key in self._completed_keys:
                self._completed_keys.remove(idempotent_key)
                return True
            
            return False
    
    def _cleanup_expired(self):
        """清理过期的幂等键"""
        cutoff_time = datetime.now() - timedelta(seconds=self.ttl_seconds)
        
        # 收集需要移除的键
        keys_to_remove = []
        for key, record in self._idempotent_store.items():
            if record['timestamp'] < cutoff_time:
                keys_to_remove.append(key)
        
        # 移除过期键
        for key in keys_to_remove:
            self._idempotent_store.pop(key, None)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取幂等管理器统计信息
        
        Returns:
            统计信息字典
        """
        with self._lock:
            return {
                'active_keys': len(self._idempotent_store),
                'completed_keys': len(self._completed_keys),
                'ttl_seconds': self.ttl_seconds,
                'max_entries': self.max_entries
            }
    
    def clear_all(self):
        """
        清空所有幂等记录（谨慎使用！）
        """
        with self._lock:
            self._idempotent_store.clear()
            self._completed_keys.clear()


class IdempotentTaskWrapper:
    """幂等任务包装器
    
    用于包装任务执行函数，自动处理幂等逻辑
    """
    
    def __init__(self, idempotent_manager: IdempotentManager):
        self.manager = idempotent_manager
    
    def execute(
        self,
        task_id: str,
        task_name: str,
        task_data: Dict[str, Any],
        execute_func,
        idempotent_key: str = None,
        *args,
        **kwargs
    ):
        """
        执行幂等任务
        
        Args:
            task_id: 任务ID
            task_name: 任务名称
            task_data: 任务数据
            execute_func: 实际执行函数
            idempotent_key: 自定义幂等键
            *args: 传递给执行函数的参数
            **kwargs: 传递给执行函数的关键字参数
        
        Returns:
            执行结果
        """
        # 生成幂等键
        key = self.manager.generate_key(task_name, task_data, idempotent_key)
        
        # 检查并注册
        can_execute, existing_task_id = self.manager.check_and_register(key, task_id)
        
        if not can_execute:
            if existing_task_id:
                raise RuntimeError(
                    f"Task with same idempotent key is already running. "
                    f"Existing task ID: {existing_task_id}"
                )
            else:
                raise RuntimeError(
                    f"Task with same idempotent key has already been completed."
                )
        
        try:
            # 更新状态为运行中
            self.manager.update_status(key, 'running', task_id)
            
            # 执行实际函数
            result = execute_func(*args, **kwargs)
            
            # 更新状态为完成
            self.manager.update_status(key, 'completed', task_id)
            
            return result
            
        except Exception as e:
            # 更新状态为失败
            self.manager.update_status(key, 'failed', task_id)
            raise
