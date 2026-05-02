import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Dict, Optional, Callable

from .dashboard_panel import DashboardPanel
from .task_panel import TaskPanel
from .node_panel import NodePanel
from .alert_panel import AlertPanel
from .report_panel import ReportPanel


class SchedulerGUI:
    """分布式任务调度系统GUI主窗口"""
    
    def __init__(
        self,
        title: str = "分布式任务调度系统",
        width: int = 1200,
        height: int = 800,
        dashboard_data=None,
        report_generator=None
    ):
        self.dashboard_data = dashboard_data
        self.report_generator = report_generator
        
        self.on_submit_task: Callable = None
        self.on_cancel_task: Callable = None
        self.on_register_node: Callable = None
        self.on_unregister_node: Callable = None
        self.on_acknowledge_alert: Callable = None
        
        self._tasks: Dict = {}
        self._nodes: Dict = {}
        self._alerts: list = []
        
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(900, 600)
        
        self._auto_refresh = True
        self._auto_refresh_id = None
        self._refresh_interval = 5000
        
        self._create_ui()
        self._start_auto_refresh()
    
    def _create_ui(self):
        self._create_menu_bar()
        
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # 调度大盘
        dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(dashboard_frame, text="调度大盘")
        self.dashboard_panel = DashboardPanel(
            dashboard_frame,
            dashboard_data=self.dashboard_data
        )
        
        # 任务管理
        task_frame = ttk.Frame(self.notebook)
        self.notebook.add(task_frame, text="任务管理")
        self.task_panel = TaskPanel(task_frame)
        
        # 节点管理
        node_frame = ttk.Frame(self.notebook)
        self.notebook.add(node_frame, text="节点管理")
        self.node_panel = NodePanel(node_frame)
        
        # 告警中心
        alert_frame = ttk.Frame(self.notebook)
        self.notebook.add(alert_frame, text="告警中心")
        self.alert_panel = AlertPanel(alert_frame)
        
        # 统计报表
        report_frame = ttk.Frame(self.notebook)
        self.notebook.add(report_frame, text="统计报表")
        self.report_panel = ReportPanel(
            report_frame,
            report_generator=self.report_generator,
            dashboard_data=self.dashboard_data
        )
        
        # 状态栏
        self.status_bar = ttk.Label(
            self.root,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
    
    def _create_menu_bar(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        file_menu.add_command(label="导出报表", command=lambda: self.notebook.select(4))
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        # 视图菜单
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="视图", menu=view_menu)
        
        self._auto_refresh_menu_var = tk.BooleanVar(value=True)
        view_menu.add_checkbutton(
            label="自动刷新",
            variable=self._auto_refresh_menu_var,
            command=self._toggle_auto_refresh
        )
        view_menu.add_separator()
        view_menu.add_command(label="刷新全部", command=self.refresh_all)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        help_menu.add_command(label="关于", command=self._show_about)
    
    def _show_about(self):
        messagebox.showinfo(
            "关于",
            "分布式任务调度系统\n\n"
            "版本: 1.0.0\n\n"
            "功能:\n"
            "- 动态负载均衡调度\n"
            "- 幂等执行控制\n"
            "- 秒级节点状态感知\n"
            "- 实时异常拦截\n"
            "- 超时告警通知\n"
            "- 全局调度大盘报表"
        )
    
    def _toggle_auto_refresh(self):
        self._auto_refresh = self._auto_refresh_menu_var.get()
        
        if self._auto_refresh:
            self._start_auto_refresh()
            self.status_bar.config(text="自动刷新已启用")
        else:
            if self._auto_refresh_id:
                self.root.after_cancel(self._auto_refresh_id)
                self._auto_refresh_id = None
            self.status_bar.config(text="自动刷新已禁用")
    
    def _start_auto_refresh(self):
        if self._auto_refresh and self._auto_refresh_menu_var.get():
            self._auto_refresh_id = self.root.after(
                self._refresh_interval,
                self._auto_refresh_callback
            )
    
    def _auto_refresh_callback(self):
        if self._auto_refresh and self._auto_refresh_menu_var.get():
            try:
                self.refresh_all()
            except Exception:
                pass
            self._start_auto_refresh()
    
    def refresh_all(self):
        try:
            if self.dashboard_data:
                self.dashboard_panel.refresh()
            
            self.task_panel.set_tasks(self._tasks)
            self.node_panel.set_nodes(self._nodes)
            self.alert_panel.set_alerts(self._alerts)
            
            self.report_panel.set_data(
                tasks=self._tasks,
                nodes=self._nodes,
                alerts=self._alerts
            )
            
            self.status_bar.config(
                text=f"数据已更新 - [{datetime.now().strftime('%H:%M:%S')}]"
            )
            
        except Exception as e:
            self.status_bar.config(text=f"刷新失败: {e}")
    
    def set_data(self, tasks: Dict = None, nodes: Dict = None, alerts: list = None):
        if tasks is not None:
            self._tasks = tasks
        if nodes is not None:
            self._nodes = nodes
        if alerts is not None:
            self._alerts = alerts
        
        if self.dashboard_data:
            self.dashboard_data.set_tasks(self._tasks)
            self.dashboard_data.set_nodes(self._nodes)
            self.dashboard_data.set_alerts(self._alerts)
    
    def set_callbacks(
        self,
        on_submit_task: Callable = None,
        on_cancel_task: Callable = None,
        on_register_node: Callable = None,
        on_unregister_node: Callable = None,
        on_acknowledge_alert: Callable = None
    ):
        self.on_submit_task = on_submit_task
        self.on_cancel_task = on_cancel_task
        self.on_register_node = on_register_node
        self.on_unregister_node = on_unregister_node
        self.on_acknowledge_alert = on_acknowledge_alert
        
        self.task_panel.set_callbacks(
            on_submit_task=on_submit_task,
            on_cancel_task=on_cancel_task
        )
        
        self.node_panel.set_callbacks(
            on_register_node=on_register_node,
            on_unregister_node=on_unregister_node
        )
        
        self.alert_panel.set_callbacks(
            on_acknowledge_alert=on_acknowledge_alert
        )
    
    def run(self):
        self.root.mainloop()
    
    def stop(self):
        if self._auto_refresh_id:
            self.root.after_cancel(self._auto_refresh_id)
        self.root.quit()
