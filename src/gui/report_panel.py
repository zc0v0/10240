# 统计报表面板
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable

from ..statistics.report_generator import ReportGenerator
from ..statistics.dashboard_data import DashboardData


class ReportPanel:
    """统计报表面板"""
    
    def __init__(
        self,
        parent,
        report_generator: ReportGenerator = None,
        dashboard_data: DashboardData = None
    ):
        self.parent = parent
        self.report_generator = report_generator or ReportGenerator()
        self.dashboard_data = dashboard_data
        
        self._tasks: Dict = {}
        self._nodes: Dict = {}
        self._alerts: List = []
        
        self._create_ui()
    
    def _create_ui(self):
        """创建UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="统计报表",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # 报表类型选择区域
        type_frame = ttk.LabelFrame(main_frame, text="报表类型", padding="10")
        type_frame.pack(fill=tk.X, pady=5)
        
        self.report_type_var = tk.StringVar(value="task")
        
        ttk.Radiobutton(
            type_frame,
            text="任务报表",
            variable=self.report_type_var,
            value="task"
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Radiobutton(
            type_frame,
            text="节点报表",
            variable=self.report_type_var,
            value="node"
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Radiobutton(
            type_frame,
            text="告警报表",
            variable=self.report_type_var,
            value="alert"
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Radiobutton(
            type_frame,
            text="调度大盘报表",
            variable=self.report_type_var,
            value="dashboard"
        ).pack(side=tk.LEFT, padx=10)
        
        # 报表详细程度
        detail_frame = ttk.LabelFrame(main_frame, text="报表详细程度", padding="10")
        detail_frame.pack(fill=tk.X, pady=5)
        
        self.report_detail_var = tk.StringVar(value="summary")
        
        ttk.Radiobutton(
            detail_frame,
            text="汇总报表",
            variable=self.report_detail_var,
            value="summary"
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Radiobutton(
            detail_frame,
            text="详细报表",
            variable=self.report_detail_var,
            value="detailed"
        ).pack(side=tk.LEFT, padx=10)
        
        # 导出格式选择
        format_frame = ttk.LabelFrame(main_frame, text="导出格式", padding="10")
        format_frame.pack(fill=tk.X, pady=5)
        
        self.export_format_var = tk.StringVar(value="json")
        
        ttk.Radiobutton(
            format_frame,
            text="JSON 格式",
            variable=self.export_format_var,
            value="json"
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Radiobutton(
            format_frame,
            text="CSV 格式",
            variable=self.export_format_var,
            value="csv"
        ).pack(side=tk.LEFT, padx=10)
        
        # 操作按钮区域
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=10)
        
        generate_btn = ttk.Button(
            action_frame,
            text="生成报表",
            command=self._generate_report
        )
        generate_btn.pack(side=tk.LEFT, padx=5)
        
        export_btn = ttk.Button(
            action_frame,
            text="导出到文件",
            command=self._export_to_file
        )
        export_btn.pack(side=tk.LEFT, padx=5)
        
        copy_btn = ttk.Button(
            action_frame,
            text="复制到剪贴板",
            command=self._copy_to_clipboard
        )
        copy_btn.pack(side=tk.LEFT, padx=5)
        
        # 报表预览区域
        preview_frame = ttk.LabelFrame(main_frame, text="报表预览", padding="10")
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        # 添加文本框预览
        self.preview_text = tk.Text(
            preview_frame,
            wrap=tk.WORD,
            font=('Consolas', 10)
        )
        
        scrollbar = ttk.Scrollbar(preview_frame, orient=tk.VERTICAL, command=self.preview_text.yview)
        self.preview_text.configure(yscrollcommand=scrollbar.set)
        
        self.preview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 状态栏
        self.status_bar = ttk.Label(
            main_frame,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(fill=tk.X, pady=(10, 0))
        
        # 存储当前生成的报表数据
        self._current_report = None
    
    def _update_status(self, message: str):
        """更新状态栏"""
        self.status_bar.config(text=f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def _generate_report(self):
        """生成报表"""
        report_type = self.report_type_var.get()
        report_detail = self.report_detail_var.get()
        
        try:
            report_data = None
            
            if report_type == "task":
                # 任务报表
                tasks = list(self._tasks.values())
                report_data = self.report_generator.generate_task_report(tasks, report_detail)
                
            elif report_type == "node":
                # 节点报表
                nodes = list(self._nodes.values())
                report_data = self.report_generator.generate_node_report(nodes, report_detail)
                
            elif report_type == "alert":
                # 告警报表
                report_data = self.report_generator.generate_alert_report(self._alerts, report_detail)
                
            elif report_type == "dashboard":
                # 调度大盘报表
                if self.dashboard_data:
                    dashboard_full = self.dashboard_data.get_full_dashboard()
                    overview = dashboard_full.get('overview', {})
                    task_stats = overview.get('tasks', {})
                    node_stats = overview.get('nodes', {})
                    alert_stats = overview.get('alerts', {})
                    
                    report_data = self.report_generator.generate_dashboard_report(
                        task_stats, node_stats, alert_stats
                    )
                else:
                    # 使用当前数据生成简化的大盘报表
                    tasks = list(self._tasks.values())
                    nodes = list(self._nodes.values())
                    
                    task_report = self.report_generator.generate_task_report(tasks, "summary")
                    node_report = self.report_generator.generate_node_report(nodes, "summary")
                    alert_report = self.report_generator.generate_alert_report(self._alerts, "summary")
                    
                    report_data = self.report_generator.generate_dashboard_report(
                        task_report, node_report, alert_report
                    )
            
            if report_data:
                self._current_report = report_data
                self._display_report(report_data)
                self._update_status("报表生成成功")
            else:
                messagebox.showwarning("警告", "没有可用数据生成报表")
                
        except Exception as e:
            messagebox.showerror("错误", f"生成报表时出错: {e}")
            self._update_status(f"报表生成失败: {e}")
    
    def _display_report(self, report_data: Dict):
        """显示报表到预览区域"""
        export_format = self.export_format_var.get()
        
        try:
            if export_format == "json":
                content = self.report_generator.export_to_json(report_data, indent=2)
            else:
                content = self.report_generator.export_to_csv(report_data)
            
            self.preview_text.config(state=tk.NORMAL)
            self.preview_text.delete(1.0, tk.END)
            self.preview_text.insert(tk.END, content)
            self.preview_text.config(state=tk.DISABLED)
            
        except Exception as e:
            messagebox.showerror("错误", f"显示报表时出错: {e}")
    
    def _export_to_file(self):
        """导出报表到文件"""
        if not self._current_report:
            messagebox.showwarning("警告", "请先生成报表")
            return
        
        export_format = self._current_report.get('report_type', 'report')
        file_ext = self.export_format_var.get().lower()
        
        # 构建默认文件名
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{export_format}_{timestamp}.{file_ext}"
        
        # 打开文件保存对话框
        file_path = filedialog.asksaveasfilename(
            title="保存报表",
            defaultextension=f".{file_ext}",
            initialfile=default_filename,
            filetypes=[
                (f"{file_ext.upper()} 文件", f"*.{file_ext}"),
                ("所有文件", "*.*")
            ]
        )
        
        if file_path:
            try:
                if self.report_generator.save_to_file(self._current_report, file_path, file_ext):
                    messagebox.showinfo("成功", f"报表已保存到:\n{file_path}")
                    self._update_status(f"报表已保存: {file_path}")
                else:
                    messagebox.showerror("错误", "保存报表失败")
            except Exception as e:
                messagebox.showerror("错误", f"保存报表时出错: {e}")
    
    def _copy_to_clipboard(self):
        """复制报表到剪贴板"""
        if not self._current_report:
            messagebox.showwarning("警告", "请先生成报表")
            return
        
        try:
            export_format = self.export_format_var.get()
            
            if export_format == "json":
                content = self.report_generator.export_to_json(self._current_report, indent=2)
            else:
                content = self.report_generator.export_to_csv(self._current_report)
            
            # 复制到剪贴板
            self.parent.clipboard_clear()
            self.parent.clipboard_append(content)
            self.parent.update()
            
            self._update_status("已复制到剪贴板")
            messagebox.showinfo("成功", "报表内容已复制到剪贴板")
            
        except Exception as e:
            messagebox.showerror("错误", f"复制到剪贴板时出错: {e}")
    
    def set_data(
        self,
        tasks: Dict = None,
        nodes: Dict = None,
        alerts: List = None
    ):
        """
        设置报表数据
        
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
    
    def set_dashboard_data(self, dashboard_data: DashboardData):
        """
        设置大盘数据
        
        Args:
            dashboard_data: 大盘数据对象
        """
        self.dashboard_data = dashboard_data
