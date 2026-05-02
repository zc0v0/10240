# 调度大盘面板
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Dict, Any, Optional

from ..statistics.dashboard_data import DashboardData


class DashboardPanel:
    """调度大盘面板"""
    
    def __init__(self, parent, dashboard_data: DashboardData = None):
        self.parent = parent
        self.dashboard_data = dashboard_data
        self._auto_refresh = True
        self._refresh_interval = 5000  # 5秒刷新一次
        
        self._create_ui()
        self._start_auto_refresh()
    
    def _create_ui(self):
        """创建UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="调度大盘概览",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # 状态指示器
        status_frame = ttk.LabelFrame(main_frame, text="系统状态", padding="10")
        status_frame.pack(fill=tk.X, pady=5)
        
        self.status_label = ttk.Label(
            status_frame,
            text="状态: 正在加载...",
            font=('Arial', 12, 'bold')
        )
        self.status_label.pack()
        
        self.last_update_label = ttk.Label(
            status_frame,
            text="最后更新: --",
            font=('Arial', 9)
        )
        self.last_update_label.pack()
        
        # 任务统计区域
        task_frame = ttk.LabelFrame(main_frame, text="任务统计", padding="10")
        task_frame.pack(fill=tk.X, pady=5)
        
        task_stats_frame = ttk.Frame(task_frame)
        task_stats_frame.pack(fill=tk.X)
        
        # 任务统计标签
        self.task_total_label = self._create_stat_card(task_stats_frame, "总任务数", "0", 0, 0)
        self.task_running_label = self._create_stat_card(task_stats_frame, "运行中", "0", 0, 1)
        self.task_pending_label = self._create_stat_card(task_stats_frame, "等待中", "0", 0, 2)
        self.task_completed_label = self._create_stat_card(task_stats_frame, "已完成", "0", 0, 3)
        self.task_failed_label = self._create_stat_card(task_stats_frame, "已失败", "0", 0, 4)
        self.task_success_rate_label = self._create_stat_card(task_stats_frame, "成功率", "0%", 0, 5)
        
        # 节点统计区域
        node_frame = ttk.LabelFrame(main_frame, text="节点统计", padding="10")
        node_frame.pack(fill=tk.X, pady=5)
        
        node_stats_frame = ttk.Frame(node_frame)
        node_stats_frame.pack(fill=tk.X)
        
        self.node_total_label = self._create_stat_card(node_stats_frame, "总节点数", "0", 0, 0)
        self.node_online_label = self._create_stat_card(node_stats_frame, "在线节点", "0", 0, 1)
        self.node_offline_label = self._create_stat_card(node_stats_frame, "离线节点", "0", 0, 2)
        self.node_healthy_label = self._create_stat_card(node_stats_frame, "健康节点", "0", 0, 3)
        self.node_load_label = self._create_stat_card(node_stats_frame, "平均负载", "0%", 0, 4)
        
        # 告警统计区域
        alert_frame = ttk.LabelFrame(main_frame, text="告警统计", padding="10")
        alert_frame.pack(fill=tk.X, pady=5)
        
        alert_stats_frame = ttk.Frame(alert_frame)
        alert_stats_frame.pack(fill=tk.X)
        
        self.alert_total_label = self._create_stat_card(alert_stats_frame, "总告警数", "0", 0, 0)
        self.alert_active_label = self._create_stat_card(alert_stats_frame, "活跃告警", "0", 0, 1)
        self.alert_critical_label = self._create_stat_card(alert_stats_frame, "严重告警", "0", 0, 2)
        self.alert_error_label = self._create_stat_card(alert_stats_frame, "错误告警", "0", 0, 3)
        
        # 控制按钮区域
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=10)
        
        self.auto_refresh_var = tk.BooleanVar(value=True)
        auto_refresh_check = ttk.Checkbutton(
            control_frame,
            text="自动刷新 (5秒)",
            variable=self.auto_refresh_var,
            command=self._toggle_auto_refresh
        )
        auto_refresh_check.pack(side=tk.LEFT, padx=5)
        
        refresh_btn = ttk.Button(
            control_frame,
            text="立即刷新",
            command=self.refresh
        )
        refresh_btn.pack(side=tk.LEFT, padx=5)
        
        # 状态栏
        self.status_bar = ttk.Label(
            main_frame,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(fill=tk.X, pady=(10, 0))
    
    def _create_stat_card(self, parent, label: str, value: str, row: int, col: int) -> ttk.Label:
        """
        创建统计卡片
        
        Args:
            parent: 父框架
            label: 标签
            value: 值
            row: 行号
            col: 列号
        
        Returns:
            值标签（用于后续更新）
        """
        card_frame = ttk.LabelFrame(parent, padding="10")
        card_frame.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        
        # 配置网格权重
        parent.columnconfigure(col, weight=1)
        
        # 标签
        ttk.Label(
            card_frame,
            text=label,
            font=('Arial', 9)
        ).pack()
        
        # 值
        value_label = ttk.Label(
            card_frame,
            text=value,
            font=('Arial', 16, 'bold')
        )
        value_label.pack()
        
        return value_label
    
    def _toggle_auto_refresh(self):
        """切换自动刷新"""
        self._auto_refresh = self.auto_refresh_var.get()
        if self._auto_refresh:
            self._start_auto_refresh()
            self._update_status("自动刷新已启用")
        else:
            self._update_status("自动刷新已禁用")
    
    def _start_auto_refresh(self):
        """开始自动刷新"""
        if self._auto_refresh:
            self.parent.after(self._refresh_interval, self._auto_refresh_callback)
    
    def _auto_refresh_callback(self):
        """自动刷新回调"""
        if self._auto_refresh:
            try:
                self.refresh()
            except Exception:
                pass
            self._start_auto_refresh()
    
    def _update_status(self, message: str):
        """更新状态栏"""
        self.status_bar.config(text=f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def refresh(self):
        """刷新数据"""
        if self.dashboard_data is None:
            self._update_status("无数据来源")
            return
        
        try:
            # 获取数据
            overview = self.dashboard_data.get_dashboard_overview()
            
            # 更新系统状态
            system_status = overview.get('system_status', 'unknown')
            status_text, status_color = self._get_status_display(system_status)
            self.status_label.config(text=f"状态: {status_text}", foreground=status_color)
            self.last_update_label.config(
                text=f"最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            )
            
            # 更新任务统计
            task_stats = overview.get('tasks', {})
            self.task_total_label.config(text=str(task_stats.get('total', 0)))
            self.task_running_label.config(text=str(task_stats.get('running', 0)))
            self.task_pending_label.config(text=str(task_stats.get('pending', 0)))
            self.task_completed_label.config(text=str(task_stats.get('completed', 0)))
            self.task_failed_label.config(text=str(task_stats.get('failed', 0)))
            self.task_success_rate_label.config(text=f"{task_stats.get('success_rate_percent', 0)}%")
            
            # 更新节点统计
            node_stats = overview.get('nodes', {})
            self.node_total_label.config(text=str(node_stats.get('total', 0)))
            self.node_online_label.config(text=str(node_stats.get('online', 0)))
            self.node_offline_label.config(text=str(node_stats.get('offline', 0)))
            self.node_healthy_label.config(text=str(node_stats.get('healthy', 0)))
            self.node_load_label.config(text=f"{node_stats.get('average_load_percent', 0)}%")
            
            # 更新告警统计
            alert_stats = overview.get('alerts', {})
            self.alert_total_label.config(text=str(alert_stats.get('total', 0)))
            self.alert_active_label.config(text=str(alert_stats.get('active', 0)))
            self.alert_critical_label.config(text=str(alert_stats.get('critical_count', 0)))
            self.alert_error_label.config(text=str(alert_stats.get('error_count', 0)))
            
            self._update_status("数据已更新")
            
        except Exception as e:
            self._update_status(f"更新失败: {e}")
    
    def _get_status_display(self, status: str) -> tuple:
        """
        获取状态显示文本和颜色
        
        Args:
            status: 状态值
        
        Returns:
            (显示文本, 颜色)
        """
        status_map = {
            'healthy': ('健康', 'green'),
            'warning': ('警告', 'orange'),
            'error': ('错误', 'red'),
            'critical': ('严重', 'dark red'),
        }
        return status_map.get(status, (status.title(), 'gray'))
    
    def set_dashboard_data(self, dashboard_data: DashboardData):
        """
        设置大盘数据来源
        
        Args:
            dashboard_data: 大盘数据对象
        """
        self.dashboard_data = dashboard_data
        self.refresh()
