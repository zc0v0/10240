import tkinter as tk
from tkinter import ttk
from datetime import datetime
from typing import Optional


class DashboardPanel:
    """调度大盘面板"""
    
    def __init__(self, parent, dashboard_data=None):
        self.parent = parent
        self.dashboard_data = dashboard_data
        self._auto_refresh = True
        self._refresh_interval = 5000
        
        self._create_ui()
        self._start_auto_refresh()
    
    def _create_ui(self):
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 15))
        
        ttk.Label(
            header_frame,
            text="调度大盘",
            font=('Arial', 16, 'bold')
        ).pack(side=tk.LEFT)
        
        self.last_update_label = ttk.Label(
            header_frame,
            text="",
            font=('Arial', 9),
            foreground='gray'
        )
        self.last_update_label.pack(side=tk.RIGHT)
        
        # 系统状态指示器
        status_frame = ttk.LabelFrame(main_frame, text="系统状态", padding="10")
        status_frame.pack(fill=tk.X, pady=5)
        
        self.status_canvas = tk.Canvas(status_frame, width=20, height=20, highlightthickness=0)
        self.status_canvas.pack(side=tk.LEFT, padx=(0, 10))
        
        self.status_text_label = ttk.Label(
            status_frame,
            text="正在检查...",
            font=('Arial', 11)
        )
        self.status_text_label.pack(side=tk.LEFT)
        
        # 统计卡片区域
        cards_frame = ttk.Frame(main_frame)
        cards_frame.pack(fill=tk.X, pady=10)
        
        # 任务统计卡片
        task_card = self._create_stat_card(cards_frame, "任务统计", 0, 0)
        self.task_total_label = self._add_stat_item(task_card, "总任务数", "0")
        self.task_running_label = self._add_stat_item(task_card, "运行中", "0")
        self.task_pending_label = self._add_stat_item(task_card, "等待中", "0")
        self.task_success_label = self._add_stat_item(task_card, "成功率", "0%")
        
        # 节点统计卡片
        node_card = self._create_stat_card(cards_frame, "节点统计", 0, 1)
        self.node_total_label = self._add_stat_item(node_card, "总节点数", "0")
        self.node_online_label = self._add_stat_item(node_card, "在线节点", "0")
        self.node_offline_label = self._add_stat_item(node_card, "离线节点", "0")
        self.node_load_label = self._add_stat_item(node_card, "平均负载", "0%")
        
        # 告警统计卡片
        alert_card = self._create_stat_card(cards_frame, "告警统计", 0, 2)
        self.alert_total_label = self._add_stat_item(alert_card, "总告警数", "0")
        self.alert_active_label = self._add_stat_item(alert_card, "活跃告警", "0")
        self.alert_critical_label = self._add_stat_item(alert_card, "严重告警", "0")
        self.alert_error_label = self._add_stat_item(alert_card, "错误告警", "0")
        
        # 控制按钮
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=10)
        
        self.auto_refresh_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            control_frame,
            text="自动刷新",
            variable=self.auto_refresh_var,
            command=self._toggle_auto_refresh
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            control_frame,
            text="立即刷新",
            command=self.refresh
        ).pack(side=tk.LEFT, padx=5)
        
        # 状态栏
        self.status_bar = ttk.Label(
            main_frame,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(fill=tk.X, pady=(10, 0))
    
    def _create_stat_card(self, parent, title: str, row: int, col: int) -> ttk.LabelFrame:
        card = ttk.LabelFrame(parent, text=title, padding="15")
        card.grid(row=row, column=col, padx=10, pady=5, sticky="nsew")
        parent.columnconfigure(col, weight=1)
        return card
    
    def _add_stat_item(self, parent, label: str, value: str) -> ttk.Label:
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=3)
        
        ttk.Label(frame, text=label, font=('Arial', 9)).pack(side=tk.LEFT)
        
        value_label = ttk.Label(frame, text=value, font=('Arial', 12, 'bold'))
        value_label.pack(side=tk.RIGHT)
        
        return value_label
    
    def _update_status_indicator(self, status: str):
        color_map = {
            'healthy': '#22c55e',
            'warning': '#f59e0b',
            'error': '#ef4444',
            'critical': '#dc2626',
        }
        color = color_map.get(status, '#9ca3af')
        
        text_map = {
            'healthy': '运行正常',
            'warning': '运行警告',
            'error': '运行异常',
            'critical': '系统严重',
        }
        text = text_map.get(status, '状态未知')
        
        self.status_canvas.delete("all")
        self.status_canvas.create_oval(2, 2, 18, 18, fill=color, outline=color)
        self.status_text_label.config(text=text, foreground=color)
    
    def _toggle_auto_refresh(self):
        self._auto_refresh = self.auto_refresh_var.get()
        if self._auto_refresh:
            self._start_auto_refresh()
    
    def _start_auto_refresh(self):
        if self._auto_refresh:
            self.parent.after(self._refresh_interval, self._auto_refresh_callback)
    
    def _auto_refresh_callback(self):
        if self._auto_refresh:
            try:
                self.refresh()
            except Exception:
                pass
            self._start_auto_refresh()
    
    def refresh(self):
        if self.dashboard_data is None:
            return
        
        try:
            overview = self.dashboard_data.get_dashboard_overview()
            
            system_status = overview.get('system_status', 'unknown')
            self._update_status_indicator(system_status)
            
            self.last_update_label.config(
                text=f"更新于 {datetime.now().strftime('%H:%M:%S')}"
            )
            
            task_stats = overview.get('tasks', {})
            self.task_total_label.config(text=str(task_stats.get('total', 0)))
            self.task_running_label.config(text=str(task_stats.get('running', 0)))
            self.task_pending_label.config(text=str(task_stats.get('pending', 0)))
            self.task_success_label.config(text=f"{task_stats.get('success_rate_percent', 0)}%")
            
            node_stats = overview.get('nodes', {})
            self.node_total_label.config(text=str(node_stats.get('total', 0)))
            self.node_online_label.config(text=str(node_stats.get('online', 0)))
            self.node_offline_label.config(text=str(node_stats.get('offline', 0)))
            self.node_load_label.config(text=f"{node_stats.get('average_load_percent', 0)}%")
            
            alert_stats = overview.get('alerts', {})
            self.alert_total_label.config(text=str(alert_stats.get('total', 0)))
            self.alert_active_label.config(text=str(alert_stats.get('active', 0)))
            self.alert_critical_label.config(text=str(alert_stats.get('critical_count', 0)))
            self.alert_error_label.config(text=str(alert_stats.get('error_count', 0)))
            
            self.status_bar.config(text="数据已刷新")
            
        except Exception as e:
            self.status_bar.config(text=f"刷新失败: {e}")
    
    def set_dashboard_data(self, dashboard_data):
        self.dashboard_data = dashboard_data
        self.refresh()
