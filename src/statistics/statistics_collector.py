# 统计数据收集器
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from collections import deque, defaultdict

from ..core.models import Task, TaskStatus, Node, NodeStatus, Alert, AlertType


class StatisticsCollector:
    """统计数据收集器
    
    收集和聚合系统运行数据，提供实时和历史统计
    """
    
    def __init__(
        self,
        history_window_hours: int = 24,
        sample_interval_seconds: int = 60
    ):
        """
        初始化统计收集器
        
        Args:
            history_window_hours: 历史数据窗口（小时）
            sample_interval_seconds: 采样间隔（秒）
        """
        self.history_window_hours = history_window_hours
        self.sample_interval_seconds = sample_interval_seconds
        
        # 实时统计
        self._realtime_stats = {
            'tasks': {
                'total': 0,
                'pending': 0,
                'running': 0,
                'completed': 0,
                'failed': 0,
                'cancelled': 0,
                'timeout': 0
            },
            'nodes': {
                'total': 0,
                'online': 0,
                'offline': 0,
                'busy': 0,
                'idle': 0
            },
            'alerts': {
                'active': 0,
                'total': 0
            }
        }
        
        # 历史数据采样
        # 使用deque存储，自动移除旧数据
        self._task_history: deque = deque(maxlen=history_window_hours * 3600 // sample_interval_seconds)
        self._node_history: deque = deque(maxlen=history_window_hours * 3600 // sample_interval_seconds)
        self._load_history: deque = deque(maxlen=history_window_hours * 3600 // sample_interval_seconds)
        
        # 任务执行时间统计
        self._execution_times: deque = deque(maxlen=10000)
        
        # 任务吞吐量统计（按分钟）
        self._throughput_stats: Dict[str, int] = defaultdict(int)
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 运行状态
        self._running = False
        self._collector_thread: Optional[threading.Thread] = None
    
    def start(self):
        """启动统计收集器"""
        if self._running:
            return
        
        self._running = True
        
        self._collector_thread = threading.Thread(
            target=self._collector_loop,
            daemon=True,
            name="StatsCollector"
        )
        self._collector_thread.start()
    
    def stop(self):
        """停止统计收集器"""
        self._running = False
    
    def _collector_loop(self):
        """收集器主循环"""
        while self._running:
            try:
                # 定期采样
                self._take_sample()
                
            except Exception:
                # 忽略收集错误
                pass
            
            # 等待下一次采样
            threading.Event().wait(self.sample_interval_seconds)
    
    def _take_sample(self):
        """采集当前状态样本"""
        with self._lock:
            timestamp = datetime.now()
            
            # 任务状态采样
            task_sample = {
                'timestamp': timestamp,
                'total': self._realtime_stats['tasks']['total'],
                'pending': self._realtime_stats['tasks']['pending'],
                'running': self._realtime_stats['tasks']['running'],
                'completed': self._realtime_stats['tasks']['completed'],
                'failed': self._realtime_stats['tasks']['failed']
            }
            self._task_history.append(task_sample)
            
            # 节点状态采样
            node_sample = {
                'timestamp': timestamp,
                'total': self._realtime_stats['nodes']['total'],
                'online': self._realtime_stats['nodes']['online'],
                'offline': self._realtime_stats['nodes']['offline'],
                'busy': self._realtime_stats['nodes']['busy'],
                'idle': self._realtime_stats['nodes']['idle']
            }
            self._node_history.append(node_sample)
    
    def update_task_stats(self, task_stats: Dict[str, int]):
        """
        更新任务统计
        
        Args:
            task_stats: 任务统计字典
        """
        with self._lock:
            self._realtime_stats['tasks'].update(task_stats)
    
    def update_node_stats(self, node_stats: Dict[str, int]):
        """
        更新节点统计
        
        Args:
            node_stats: 节点统计字典
        """
        with self._lock:
            self._realtime_stats['nodes'].update(node_stats)
    
    def update_alert_stats(self, alert_stats: Dict[str, int]):
        """
        更新告警统计
        
        Args:
            alert_stats: 告警统计字典
        """
        with self._lock:
            self._realtime_stats['alerts'].update(alert_stats)
    
    def record_task_execution(self, execution_time_seconds: float):
        """
        记录任务执行时间
        
        Args:
            execution_time_seconds: 执行时间（秒）
        """
        with self._lock:
            self._execution_times.append(execution_time_seconds)
            
            # 更新吞吐量统计
            minute_key = datetime.now().strftime('%Y-%m-%d %H:%M')
            self._throughput_stats[minute_key] += 1
    
    def record_task_completed(self):
        """记录任务完成"""
        with self._lock:
            self._realtime_stats['tasks']['completed'] += 1
    
    def record_task_failed(self):
        """记录任务失败"""
        with self._lock:
            self._realtime_stats['tasks']['failed'] += 1
    
    def get_realtime_stats(self) -> Dict[str, Any]:
        """
        获取实时统计
        
        Returns:
            实时统计字典
        """
        with self._lock:
            # 计算平均执行时间
            avg_execution_time = 0.0
            if self._execution_times:
                avg_execution_time = sum(self._execution_times) / len(self._execution_times)
            
            # 计算最近1分钟的吞吐量
            current_minute = datetime.now().strftime('%Y-%m-%d %H:%M')
            throughput_current = self._throughput_stats.get(current_minute, 0)
            
            # 计算最近5分钟的平均吞吐量
            last_5_minutes = []
            for i in range(5):
                minute = (datetime.now() - timedelta(minutes=i)).strftime('%Y-%m-%d %H:%M')
                last_5_minutes.append(self._throughput_stats.get(minute, 0))
            avg_throughput_5min = sum(last_5_minutes) / 5 if last_5_minutes else 0
            
            stats = self._realtime_stats.copy()
            stats['tasks']['average_execution_time_seconds'] = round(avg_execution_time, 2)
            stats['tasks']['throughput_current_minute'] = throughput_current
            stats['tasks']['throughput_avg_5min'] = round(avg_throughput_5min, 2)
            stats['timestamp'] = datetime.now().isoformat()
            
            return stats
    
    def get_task_history(
        self,
        last_hours: int = 1
    ) -> List[Dict[str, Any]]:
        """
        获取任务历史统计
        
        Args:
            last_hours: 最近多少小时
        
        Returns:
            历史统计列表
        """
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=last_hours)
            
            return [
                sample for sample in self._task_history
                if sample['timestamp'] >= cutoff_time
            ]
    
    def get_node_history(
        self,
        last_hours: int = 1
    ) -> List[Dict[str, Any]]:
        """
        获取节点历史统计
        
        Args:
            last_hours: 最近多少小时
        
        Returns:
            历史统计列表
        """
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=last_hours)
            
            return [
                sample for sample in self._node_history
                if sample['timestamp'] >= cutoff_time
            ]
    
    def get_throughput_trend(
        self,
        last_hours: int = 1
    ) -> Dict[str, Any]:
        """
        获取吞吐量趋势
        
        Args:
            last_hours: 最近多少小时
        
        Returns:
            吞吐量趋势数据
        """
        with self._lock:
            # 按小时分组统计
            hourly_stats = defaultdict(int)
            cutoff_time = datetime.now() - timedelta(hours=last_hours)
            
            for minute_key, count in self._throughput_stats.items():
                try:
                    minute_time = datetime.strptime(minute_key, '%Y-%m-%d %H:%M')
                    if minute_time >= cutoff_time:
                        hour_key = minute_time.strftime('%Y-%m-%d %H:00')
                        hourly_stats[hour_key] += count
                except:
                    continue
            
            # 转换为有序列表
            trend = [
                {'hour': hour, 'tasks_completed': count}
                for hour, count in sorted(hourly_stats.items())
            ]
            
            return {
                'period_hours': last_hours,
                'trend': trend,
                'total_tasks': sum(hourly_stats.values())
            }
    
    def get_execution_time_stats(self) -> Dict[str, Any]:
        """
        获取执行时间统计
        
        Returns:
            执行时间统计
        """
        with self._lock:
            if not self._execution_times:
                return {
                    'count': 0,
                    'min_seconds': 0,
                    'max_seconds': 0,
                    'avg_seconds': 0,
                    'median_seconds': 0
                }
            
            times = list(self._execution_times)
            times.sort()
            
            count = len(times)
            min_time = times[0]
            max_time = times[-1]
            avg_time = sum(times) / count
            
            # 计算中位数
            if count % 2 == 0:
                median_time = (times[count//2 - 1] + times[count//2]) / 2
            else:
                median_time = times[count//2]
            
            return {
                'count': count,
                'min_seconds': round(min_time, 2),
                'max_seconds': round(max_time, 2),
                'avg_seconds': round(avg_time, 2),
                'median_seconds': round(median_time, 2)
            }
    
    def get_all_stats(self) -> Dict[str, Any]:
        """
        获取所有统计数据
        
        Returns:
            完整的统计数据
        """
        return {
            'realtime': self.get_realtime_stats(),
            'execution_time': self.get_execution_time_stats(),
            'throughput_1h': self.get_throughput_trend(last_hours=1),
            'throughput_24h': self.get_throughput_trend(last_hours=24),
            'task_history_1h': self.get_task_history(last_hours=1),
            'node_history_1h': self.get_node_history(last_hours=1)
        }
    
    def reset(self):
        """重置统计数据"""
        with self._lock:
            self._realtime_stats = {
                'tasks': {
                    'total': 0,
                    'pending': 0,
                    'running': 0,
                    'completed': 0,
                    'failed': 0,
                    'cancelled': 0,
                    'timeout': 0
                },
                'nodes': {
                    'total': 0,
                    'online': 0,
                    'offline': 0,
                    'busy': 0,
                    'idle': 0
                },
                'alerts': {
                    'active': 0,
                    'total': 0
                }
            }
            
            self._task_history.clear()
            self._node_history.clear()
            self._load_history.clear()
            self._execution_times.clear()
            self._throughput_stats.clear()
