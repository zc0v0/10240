# 异常处理器
import threading
import traceback
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable, Type
from queue import Queue

from ..core.models import Alert, AlertType
from ..core.logger import SchedulerLogger
from .alert_manager import AlertManager
from .alert_notifier import AlertNotifier


class AlertHandler:
    """异常处理器
    
    整合告警管理器和通知器，提供统一的异常处理接口
    """
    
    def __init__(
        self,
        alert_manager: AlertManager = None,
        alert_notifier: AlertNotifier = None,
        config: Dict[str, Any] = None,
        logger: SchedulerLogger = None
    ):
        # 默认配置
        self.default_config = {
            'auto_notify': True,
            'notify_on_critical': True,
            'notify_on_error': True,
            'notify_on_warning': False,
            'notify_on_info': False,
            'max_queue_size': 10000
        }
        
        # 合并配置
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # 日志
        self.logger = logger or SchedulerLogger('alert_handler')
        
        # 初始化组件
        self.alert_manager = alert_manager or AlertManager()
        self.alert_notifier = alert_notifier or AlertNotifier(config=config)
        
        # 异常队列
        self._exception_queue = Queue(maxsize=self.config['max_queue_size'])
        
        # 运行状态
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 自定义异常处理器
        self._custom_handlers: Dict[Type[Exception], Callable] = {}
        
        # 全局异常计数
        self._exception_counts: Dict[str, int] = {}
    
    def start(self):
        """启动异常处理器"""
        if self._running:
            return
        
        self._running = True
        
        # 启动通知器
        self.alert_notifier.start()
        
        # 启动工作线程
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name="AlertHandler"
        )
        self._worker_thread.start()
        
        self.logger.info("Alert handler started")
    
    def stop(self):
        """停止异常处理器"""
        self._running = False
        self.alert_notifier.stop()
        self.logger.info("Alert handler stopped")
    
    def handle_exception(
        self,
        exception: Exception,
        context: str = "",
        severity: str = "error",
        related_id: str = None,
        notify: bool = None
    ) -> Alert:
        """
        处理异常
        
        Args:
            exception: 异常对象
            context: 异常上下文描述
            severity: 严重程度
            related_id: 关联ID
            notify: 是否发送通知（覆盖配置）
        
        Returns:
            告警对象
        """
        # 构建告警消息
        exception_type = type(exception).__name__
        exception_msg = str(exception)
        stack_trace = traceback.format_exc()
        
        message = f"""
异常类型: {exception_type}
异常消息: {exception_msg}
上下文: {context or 'N/A'}
时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

堆栈跟踪:
{stack_trace}
"""
        
        # 确定告警类型
        alert_type = self._determine_alert_type(exception, context)
        
        # 创建告警
        alert = self.alert_manager.create_alert(
            alert_type=alert_type,
            message=message,
            severity=severity,
            related_id=related_id
        )
        
        # 更新异常计数
        with self._lock:
            if exception_type not in self._exception_counts:
                self._exception_counts[exception_type] = 0
            self._exception_counts[exception_type] += 1
        
        # 检查是否需要通知
        should_notify = notify if notify is not None else self._should_notify(severity)
        
        if should_notify:
            self.alert_notifier.notify(alert)
        
        # 记录日志
        log_level = {
            'info': 'info',
            'warning': 'warning',
            'error': 'error',
            'critical': 'critical'
        }.get(severity, 'error')
        
        getattr(self.logger, log_level)(
            f"Exception handled: {exception_type} - {exception_msg}"
        )
        
        return alert
    
    def handle_task_failure(
        self,
        task_id: str,
        task_name: str,
        exception: Exception,
        retry_count: int = 0
    ) -> Alert:
        """
        处理任务失败
        
        Args:
            task_id: 任务ID
            task_name: 任务名称
            exception: 异常对象
            retry_count: 重试次数
        
        Returns:
            告警对象
        """
        exception_type = type(exception).__name__
        exception_msg = str(exception)
        
        message = f"""
任务执行失败
任务ID: {task_id}
任务名称: {task_name}
重试次数: {retry_count}

异常类型: {exception_type}
异常消息: {exception_msg}

堆栈跟踪:
{traceback.format_exc()}
"""
        
        # 确定严重程度
        if retry_count >= 2:
            severity = 'error'
        else:
            severity = 'warning'
        
        alert = self.alert_manager.create_alert(
            alert_type=AlertType.TASK_FAILED,
            message=message,
            severity=severity,
            related_id=task_id
        )
        
        # 发送通知
        if self._should_notify(severity):
            self.alert_notifier.notify(alert)
        
        self.logger.task_log(
            task_id,
            f"Task failed: {exception_type} - {exception_msg}",
            'error'
        )
        
        return alert
    
    def handle_task_timeout(
        self,
        task_id: str,
        task_name: str,
        timeout_seconds: int,
        elapsed_seconds: float
    ) -> Alert:
        """
        处理任务超时
        
        Args:
            task_id: 任务ID
            task_name: 任务名称
            timeout_seconds: 超时设置（秒）
            elapsed_seconds: 实际运行时间（秒）
        
        Returns:
            告警对象
        """
        message = f"""
任务执行超时
任务ID: {task_id}
任务名称: {task_name}
超时设置: {timeout_seconds}秒
实际运行: {elapsed_seconds:.1f}秒
超时时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        alert = self.alert_manager.create_alert(
            alert_type=AlertType.TASK_TIMEOUT,
            message=message,
            severity='error',
            related_id=task_id
        )
        
        # 发送通知
        if self.config['notify_on_error']:
            self.alert_notifier.notify(alert)
        
        self.logger.task_log(
            task_id,
            f"Task timeout after {elapsed_seconds:.1f}s (limit: {timeout_seconds}s)",
            'error'
        )
        
        return alert
    
    def handle_node_offline(
        self,
        node_id: str,
        node_name: str,
        heartbeat_age: float
    ) -> Alert:
        """
        处理节点离线
        
        Args:
            node_id: 节点ID
            node_name: 节点名称
            heartbeat_age: 心跳年龄（秒）
        
        Returns:
            告警对象
        """
        message = f"""
节点离线告警
节点ID: {node_id}
节点名称: {node_name}
最后心跳: {heartbeat_age:.1f}秒前
离线时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

请检查节点状态并及时恢复。
"""
        
        alert = self.alert_manager.create_alert(
            alert_type=AlertType.NODE_OFFLINE,
            message=message,
            severity='critical',
            related_id=node_id
        )
        
        # 发送通知
        if self.config['notify_on_critical']:
            self.alert_notifier.notify(alert, force=True)
        
        self.logger.node_log(
            node_id,
            f"Node offline detected (heartbeat age: {heartbeat_age:.1f}s)",
            'error'
        )
        
        return alert
    
    def handle_high_load(
        self,
        node_id: str,
        node_name: str,
        load_percentage: float,
        threshold: float = 80.0
    ) -> Alert:
        """
        处理高负载告警
        
        Args:
            node_id: 节点ID
            node_name: 节点名称
            load_percentage: 负载百分比
            threshold: 告警阈值
        
        Returns:
            告警对象
        """
        message = f"""
节点高负载告警
节点ID: {node_id}
节点名称: {node_name}
当前负载: {load_percentage:.1f}%
告警阈值: {threshold}%
告警时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        # 确定严重程度
        if load_percentage >= 95:
            severity = 'critical'
        elif load_percentage >= 90:
            severity = 'error'
        else:
            severity = 'warning'
        
        alert = self.alert_manager.create_alert(
            alert_type=AlertType.HIGH_LOAD,
            message=message,
            severity=severity,
            related_id=node_id
        )
        
        # 发送通知
        if severity in ['critical', 'error']:
            if self._should_notify(severity):
                self.alert_notifier.notify(alert)
        
        self.logger.node_log(
            node_id,
            f"High load detected: {load_percentage:.1f}%",
            'warning' if severity == 'warning' else 'error'
        )
        
        return alert
    
    def handle_system_error(
        self,
        error_message: str,
        component: str = "system",
        exception: Exception = None
    ) -> Alert:
        """
        处理系统错误
        
        Args:
            error_message: 错误消息
            component: 组件名称
            exception: 异常对象（可选）
        
        Returns:
            告警对象
        """
        if exception:
            stack_trace = traceback.format_exc()
            message = f"""
系统错误告警
组件: {component}
错误消息: {error_message}
异常类型: {type(exception).__name__}
异常消息: {str(exception)}
告警时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

堆栈跟踪:
{stack_trace}
"""
        else:
            message = f"""
系统错误告警
组件: {component}
错误消息: {error_message}
告警时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
        
        alert = self.alert_manager.create_alert(
            alert_type=AlertType.SYSTEM_ERROR,
            message=message,
            severity='error',
            related_id=component
        )
        
        # 发送通知
        if self.config['notify_on_error']:
            self.alert_notifier.notify(alert)
        
        self.logger.error(f"System error in {component}: {error_message}")
        
        return alert
    
    def register_exception_handler(
        self,
        exception_type: Type[Exception],
        handler: Callable
    ):
        """
        注册自定义异常处理器
        
        Args:
            exception_type: 异常类型
            handler: 处理函数，接收(exception, context)参数
        """
        with self._lock:
            self._custom_handlers[exception_type] = handler
        self.logger.info(f"Custom exception handler registered for: {exception_type.__name__}")
    
    def _determine_alert_type(
        self,
        exception: Exception,
        context: str
    ) -> AlertType:
        """
        根据异常类型和上下文确定告警类型
        
        Args:
            exception: 异常对象
            context: 上下文
        
        Returns:
            告警类型
        """
        # 检查上下文关键词
        context_lower = context.lower() if context else ""
        
        if 'task' in context_lower:
            return AlertType.TASK_FAILED
        elif 'node' in context_lower:
            return AlertType.NODE_OFFLINE
        elif 'timeout' in context_lower:
            return AlertType.TASK_TIMEOUT
        elif 'load' in context_lower:
            return AlertType.HIGH_LOAD
        
        # 默认系统错误
        return AlertType.SYSTEM_ERROR
    
    def _should_notify(self, severity: str) -> bool:
        """
        检查是否应该发送通知
        
        Args:
            severity: 严重程度
        
        Returns:
            是否应该通知
        """
        if not self.config['auto_notify']:
            return False
        
        notify_map = {
            'info': self.config['notify_on_info'],
            'warning': self.config['notify_on_warning'],
            'error': self.config['notify_on_error'],
            'critical': self.config['notify_on_critical']
        }
        
        return notify_map.get(severity, False)
    
    def _worker_loop(self):
        """异常处理工作线程"""
        while self._running:
            try:
                # 从队列获取异常
                item = self._exception_queue.get(timeout=1.0)
                
                if isinstance(item, dict):
                    # 处理异常
                    self.handle_exception(
                        exception=item.get('exception'),
                        context=item.get('context', ""),
                        severity=item.get('severity', 'error'),
                        related_id=item.get('related_id'),
                        notify=item.get('notify')
                    )
                    
            except:
                # 队列为空或其他错误，继续循环
                continue
    
    def queue_exception(
        self,
        exception: Exception,
        context: str = "",
        severity: str = "error",
        related_id: str = None,
        notify: bool = None
    ) -> bool:
        """
        将异常加入队列（异步处理）
        
        Args:
            exception: 异常对象
            context: 上下文
            severity: 严重程度
            related_id: 关联ID
            notify: 是否通知
        
        Returns:
            是否成功加入队列
        """
        try:
            self._exception_queue.put({
                'exception': exception,
                'context': context,
                'severity': severity,
                'related_id': related_id,
                'notify': notify
            }, block=False)
            return True
        except:
            self.logger.warning("Exception queue is full, dropping exception")
            return False
    
    def acknowledge_alert(self, alert_id: str, acknowledged_by: str = None) -> bool:
        """
        确认告警
        
        Args:
            alert_id: 告警ID
            acknowledged_by: 确认人
        
        Returns:
            是否确认成功
        """
        return self.alert_manager.acknowledge_alert(alert_id, acknowledged_by)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取统计信息
        
        Returns:
            统计信息字典
        """
        with self._lock:
            return {
                'alert_manager': self.alert_manager.get_statistics(),
                'alert_notifier': self.alert_notifier.get_statistics(),
                'exception_counts': self._exception_counts.copy(),
                'queue_size': self._exception_queue.qsize()
            }
