# 告警管理器
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from collections import deque

from ..core.models import Alert, AlertType


class AlertManager:
    """告警管理器
    
    管理系统告警，提供告警的创建、查询、确认和统计功能
    """
    
    def __init__(
        self,
        max_alerts: int = 10000,
        auto_acknowledge_hours: int = 24
    ):
        """
        初始化告警管理器
        
        Args:
            max_alerts: 最大告警数量
            auto_acknowledge_hours: 自动确认告警的时间（小时）
        """
        self.max_alerts = max_alerts
        self.auto_acknowledge_hours = auto_acknowledge_hours
        
        # 告警存储: {alert_id: Alert}
        self._alerts: Dict[str, Alert] = {}
        
        # 活跃告警（未确认）
        self._active_alerts: Dict[str, Alert] = {}
        
        # 按类型索引
        self._alerts_by_type: Dict[AlertType, List[str]] = {}
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 事件回调
        self._callbacks: Dict[str, List[Callable]] = {
            'alert_created': [],
            'alert_acknowledged': [],
            'alert_cleared': []
        }
        
        # 告警统计
        self._stats = {
            'total_created': 0,
            'total_acknowledged': 0,
            'total_cleared': 0,
            'by_type': {}
        }
    
    def create_alert(
        self,
        alert_type: AlertType,
        message: str,
        severity: str = 'warning',
        related_id: str = None,
        metadata: Dict[str, Any] = None
    ) -> Alert:
        """
        创建告警
        
        Args:
            alert_type: 告警类型
            message: 告警消息
            severity: 严重程度 (info, warning, error, critical)
            related_id: 关联的任务ID或节点ID
            metadata: 额外元数据
        
        Returns:
            告警对象
        """
        with self._lock:
            # 创建告警对象
            alert = Alert(
                alert_type=alert_type,
                message=message,
                severity=severity,
                related_id=related_id
            )
            
            # 存储告警
            self._alerts[alert.alert_id] = alert
            self._active_alerts[alert.alert_id] = alert
            
            # 按类型索引
            if alert_type not in self._alerts_by_type:
                self._alerts_by_type[alert_type] = []
            self._alerts_by_type[alert_type].append(alert.alert_id)
            
            # 更新统计
            self._stats['total_created'] += 1
            if alert_type not in self._stats['by_type']:
                self._stats['by_type'][alert_type.value] = 0
            self._stats['by_type'][alert_type.value] += 1
            
            # 检查是否超过最大数量
            self._cleanup_old_alerts()
            
            # 触发回调
            self._trigger_callback('alert_created', alert)
            
            return alert
    
    def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str = None
    ) -> bool:
        """
        确认告警
        
        Args:
            alert_id: 告警ID
            acknowledged_by: 确认人
        
        Returns:
            是否确认成功
        """
        with self._lock:
            alert = self._alerts.get(alert_id)
            if not alert:
                return False
            
            if alert.acknowledged:
                return True
            
            alert.acknowledged = True
            alert.acknowledged_at = datetime.now()
            alert.acknowledged_by = acknowledged_by or 'system'
            
            # 从活跃告警移除
            self._active_alerts.pop(alert_id, None)
            
            # 更新统计
            self._stats['total_acknowledged'] += 1
            
            # 触发回调
            self._trigger_callback('alert_acknowledged', alert)
            
            return True
    
    def clear_alert(self, alert_id: str) -> bool:
        """
        清除告警
        
        Args:
            alert_id: 告警ID
        
        Returns:
            是否清除成功
        """
        with self._lock:
            alert = self._alerts.get(alert_id)
            if not alert:
                return False
            
            # 从活跃告警移除
            self._active_alerts.pop(alert_id, None)
            
            # 更新统计
            self._stats['total_cleared'] += 1
            
            # 触发回调
            self._trigger_callback('alert_cleared', alert)
            
            return True
    
    def get_alert(self, alert_id: str) -> Optional[Alert]:
        """
        获取告警
        
        Args:
            alert_id: 告警ID
        
        Returns:
            告警对象或None
        """
        with self._lock:
            return self._alerts.get(alert_id)
    
    def get_active_alerts(self) -> List[Alert]:
        """
        获取所有活跃告警（未确认）
        
        Returns:
            活跃告警列表
        """
        with self._lock:
            alerts = list(self._active_alerts.values())
            # 按创建时间降序排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts
    
    def get_alerts_by_type(self, alert_type: AlertType) -> List[Alert]:
        """
        按类型获取告警
        
        Args:
            alert_type: 告警类型
        
        Returns:
            告警列表
        """
        with self._lock:
            alert_ids = self._alerts_by_type.get(alert_type, [])
            alerts = [self._alerts[aid] for aid in alert_ids if aid in self._alerts]
            # 按创建时间降序排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts
    
    def get_alerts_by_severity(self, severity: str) -> List[Alert]:
        """
        按严重程度获取告警
        
        Args:
            severity: 严重程度
        
        Returns:
            告警列表
        """
        with self._lock:
            alerts = [
                alert for alert in self._alerts.values()
                if alert.severity == severity
            ]
            # 按创建时间降序排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts
    
    def get_recent_alerts(self, limit: int = 100) -> List[Alert]:
        """
        获取最近的告警
        
        Args:
            limit: 返回数量限制
        
        Returns:
            告警列表
        """
        with self._lock:
            alerts = list(self._alerts.values())
            # 按创建时间降序排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts[:limit]
    
    def get_alerts_by_related_id(self, related_id: str) -> List[Alert]:
        """
        按关联ID获取告警
        
        Args:
            related_id: 关联ID（任务ID或节点ID）
        
        Returns:
            告警列表
        """
        with self._lock:
            alerts = [
                alert for alert in self._alerts.values()
                if alert.related_id == related_id
            ]
            # 按创建时间降序排序
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts
    
    def acknowledge_all_alerts(self, acknowledged_by: str = None) -> int:
        """
        确认所有活跃告警
        
        Args:
            acknowledged_by: 确认人
        
        Returns:
            确认的告警数量
        """
        with self._lock:
            active_alert_ids = list(self._active_alerts.keys())
            count = 0
            
            for alert_id in active_alert_ids:
                if self.acknowledge_alert(alert_id, acknowledged_by):
                    count += 1
            
            return count
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取告警统计信息
        
        Returns:
            统计信息字典
        """
        with self._lock:
            # 按严重程度统计
            severity_stats = {
                'info': 0,
                'warning': 0,
                'error': 0,
                'critical': 0
            }
            
            for alert in self._alerts.values():
                if alert.severity in severity_stats:
                    severity_stats[alert.severity] += 1
            
            # 活跃告警按严重程度统计
            active_severity_stats = {
                'info': 0,
                'warning': 0,
                'error': 0,
                'critical': 0
            }
            
            for alert in self._active_alerts.values():
                if alert.severity in active_severity_stats:
                    active_severity_stats[alert.severity] += 1
            
            return {
                'total_created': self._stats['total_created'],
                'total_acknowledged': self._stats['total_acknowledged'],
                'total_cleared': self._stats['total_cleared'],
                'active_alerts': len(self._active_alerts),
                'total_alerts': len(self._alerts),
                'by_type': self._stats['by_type'].copy(),
                'by_severity': severity_stats,
                'active_by_severity': active_severity_stats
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
    
    def _cleanup_old_alerts(self):
        """清理旧的告警"""
        if len(self._alerts) <= self.max_alerts:
            return
        
        # 按创建时间排序，移除最旧的
        alerts_sorted = sorted(
            self._alerts.values(),
            key=lambda a: a.created_at
        )
        
        # 计算需要移除的数量
        remove_count = len(self._alerts) - self.max_alerts
        alerts_to_remove = alerts_sorted[:remove_count]
        
        for alert in alerts_to_remove:
            # 从主存储移除
            self._alerts.pop(alert.alert_id, None)
            
            # 从活跃告警移除
            self._active_alerts.pop(alert.alert_id, None)
            
            # 从类型索引移除
            if alert.alert_type in self._alerts_by_type:
                if alert.alert_id in self._alerts_by_type[alert.alert_type]:
                    self._alerts_by_type[alert.alert_type].remove(alert.alert_id)
    
    def auto_acknowledge_old_alerts(self):
        """自动确认旧的告警"""
        cutoff_time = datetime.now() - timedelta(hours=self.auto_acknowledge_hours)
        
        with self._lock:
            alerts_to_acknowledge = [
                alert_id for alert_id, alert in self._active_alerts.items()
                if alert.created_at < cutoff_time and not alert.acknowledged
            ]
            
            for alert_id in alerts_to_acknowledge:
                self.acknowledge_alert(alert_id, 'auto_acknowledge')
            
            return len(alerts_to_acknowledge)
