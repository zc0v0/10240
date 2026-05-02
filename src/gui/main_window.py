# GUI主窗口
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
from typing import Dict, Any, Optional, Callable

from .dashboard_panel import DashboardPanel
from .task_panel import TaskPanel
from .node_panel import NodePanel
from .alert_panel import AlertPanel
from .report_panel import ReportPanel
from ..statistics.dashboard_data import DashboardData
from ..statistics.report_generator import ReportGenerator


class SchedulerGUI:
    """分布式任务调度系统GUI主窗口"""
    
    def __init__(
        self,
        title: str = "分布式任务调度系统",
        width: int = 1200,
        height: int = 800,
        dashboard_data: DashboardData = None,
        report_generator: ReportGenerator = None
    ):
        self.dashboard_data = dashboard_data
        self.report_generator = report_generator
        
        # 回调函数
        self.on_submit_task: Callable = None
        self.on_cancel_task: Callable = None
        self.on_register_node: Callable = None
        self.on_unregister_node: Callable = None
        self.on_acknowledge_alert: Callable = None
        
        # 创建主窗口
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(900, 600)
        
        # 数据引用
        self._tasks: Dict = {}
        self._nodes: Dict = {}
        self._alerts: list = []
        
        # 创建UI
        self._create_ui()
        
        # 自动刷新定时器
        self._auto_refresh_id = None
        self._auto_refresh = True
        self._refresh_interval = 5000  # 5秒
        
        # 启动自动刷新
        self._start_auto_refresh()
    
    def _create_ui(self):
        """创建主界面"""
        # 菜单栏
        self._create_menu_bar()
        
        # 主框架
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 创建Notebook（标签页容器）
        self.notebook = ttk.Notebook(main_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # 1. 调度大盘标签页
        dashboard_frame = ttk.Frame(self.notebook)
        self.notebook.add(dashboard_frame, text="调度大盘")
        self.dashboard_panel = DashboardPanel(
            dashboard_frame,
            dashboard_data=self.dashboard_data
        )
        
        # 2. 任务管理标签页
        task_frame = ttk.Frame(self.notebook)
        self.notebook.add(task_frame, text="任务管理")
        self.task_panel = TaskPanel(task_frame)
        
        # 3. 节点管理标签页
        node_frame = ttk.Frame(self.notebook)
        self.notebook.add(node_frame, text="节点管理")
        self.node_panel = NodePanel(node_frame)
        
        # 4. 告警中心标签页
        alert_frame = ttk.Frame(self.notebook)
        self.notebook.add(alert_frame, text="告警中心")
        self.alert_panel = AlertPanel(alert_frame)
        
        # 5. 统计报表标签页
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
            text="系统就绪 - 分布式任务调度系统",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 绑定标签页切换事件
        self.notebook.bind('<<NotebookTabChanged>>', self._on_tab_changed)
    
    def _create_menu_bar(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        file_menu.add_command(label="导出报表", command=self._export_report)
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
        
        # 工具菜单
        tool_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tool_menu)
        
        tool_menu.add_command(label="提交任务", command=lambda: self._switch_to_tab(1))
        tool_menu.add_command(label="注册节点", command=lambda: self._switch_to_tab(2))
        tool_menu.add_separator()
        tool_menu.add_command(label="查看告警", command=lambda: self._switch_to_tab(3))
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        help_menu.add_command(label="关于", command=self._show_about)
    
    def _switch_to_tab(self, tab_index: int):
        """切换到指定标签页"""
        self.notebook.select(tab_index)
    
    def _on_tab_changed(self, event):
        """标签页切换事件"""
        current_tab = self.notebook.index(self.notebook.select())
        tab_names = ["调度大盘", "任务管理", "节点管理", "告警中心", "统计报表"]
        
        if current_tab < len(tab_names):
            self.status_bar.config(
                text=f"当前视图: {tab_names[current_tab]} - [{datetime.now().strftime('%H:%M:%S')}]"
            )
    
    def _start_auto_refresh(self):
        """启动自动刷新"""
        if self._auto_refresh and self._auto_refresh_menu_var.get():
            self._auto_refresh_id = self.root.after(
                self._refresh_interval,
                self._auto_refresh_callback
            )
    
    def _auto_refresh_callback(self):
        """自动刷新回调"""
        try:
            self.refresh_all()
        except Exception:
            pass
        
        # 继续调度
        if self._auto_refresh and self._auto_refresh_menu_var.get():
            self._auto_refresh_id = self.root.after(
                self._refresh_interval,
                self._auto_refresh_callback
            )
    
    def _toggle_auto_refresh(self):
        """切换自动刷新"""
        self._auto_refresh = self._auto_refresh_menu_var.get()
        
        if self._auto_refresh:
            self._start_auto_refresh()
            self.status_bar.config(text="自动刷新已启用")
        else:
            if self._auto_refresh_id:
                self.root.after_cancel(self._auto_refresh_id)
                self._auto_refresh_id = None
            self.status_bar.config(text="自动刷新已禁用")
    
    def _export_report(self):
        """导出报表"""
        self._switch_to_tab(4)  # 切换到统计报表标签页
    
    def _show_about(self):
        """显示关于对话框"""
        about_text = """分布式任务调度系统

版本: 1.0.0
功能特性:
- 动态负载均衡调度
- 幂等执行控制
- 秒级节点状态感知
- 实时异常拦截
- 超时告警通知
- 全局调度大盘报表

使用 Python + Tkinter 开发
"""
        messagebox.showinfo("关于", about_text)
    
    def refresh_all(self):
        """刷新所有面板"""
        try:
            # 更新大盘数据
            if self.dashboard_data:
                self.dashboard_panel.refresh()
            
            # 更新任务列表
            self.task_panel.set_tasks(self._tasks)
            
            # 更新节点列表
            self.node_panel.set_nodes(self._nodes)
            
            # 更新告警列表
            self.alert_panel.set_alerts(self._alerts)
            
            # 更新报表面板数据
            self.report_panel.set_data(
                tasks=self._tasks,
                nodes=self._nodes,
                alerts=self._alerts
            )
            
            self.status_bar.config(
                text=f"数据已刷新 - [{datetime.now().strftime('%H:%M:%S')}]"
            )
            
        except Exception as e:
            self.status_bar.config(text=f"刷新失败: {e}")
    
    def set_data(
        self,
        tasks: Dict = None,
        nodes: Dict = None,
        alerts: list = None
    ):
        """
        设置数据
        
        Args:
            tasks: 任务字典
            nodes: 节点字典
            alerts: 告警列表
        """
        if tasks is not None:
            self._tasks = tasks
        if nodes is not None:
            self._nodes = nodes
        if alerts is not None:
            self._alerts = alerts
        
        # 更新大盘数据引用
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
        """
        设置回调函数
        
        Args:
            on_submit_task: 提交任务回调
            on_cancel_task: 取消任务回调
            on_register_node: 注册节点回调
            on_unregister_node: 注销节点回调
            on_acknowledge_alert: 确认告警回调
        """
        self.on_submit_task = on_submit_task
        self.on_cancel_task = on_cancel_task
        self.on_register_node = on_register_node
        self.on_unregister_node = on_unregister_node
        self.on_acknowledge_alert = on_acknowledge_alert
        
        # 设置子面板的回调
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
        """运行GUI主循环"""
        self.status_bar.config(text="分布式任务调度系统 - 就绪")
        self.root.mainloop()
    
    def stop(self):
        """停止GUI"""
        if self._auto_refresh_id:
            self.root.after_cancel(self._auto_refresh_id)
        self.root.quit()
