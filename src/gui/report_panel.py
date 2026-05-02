import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
import json
from typing import Dict, Optional, Callable


class ReportPanel:
    """统计报表面板"""
    
    def __init__(self, parent, report_generator=None, dashboard_data=None):
        self.parent = parent
        self.report_generator = report_generator
        self.dashboard_data = dashboard_data
        
        self._tasks: Dict = {}
        self._nodes: Dict = {}
        self._alerts: list = []
        
        self._create_ui()
    
    def _create_ui(self):
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            header_frame,
            text="统计报表",
            font=('Arial', 16, 'bold')
        ).pack(side=tk.LEFT)
        
        # 报表类型选择
        type_frame = ttk.LabelFrame(main_frame, text="报表类型", padding="10")
        type_frame.pack(fill=tk.X, pady=5)
        
        self.report_type_var = tk.StringVar(value="dashboard")
        
        types = [
            ("调度大盘报表", "dashboard"),
            ("任务报表", "task"),
            ("节点报表", "node"),
            ("告警报表", "alert"),
        ]
        
        for i, (label, value) in enumerate(types):
            ttk.Radiobutton(
                type_frame,
                text=label,
                variable=self.report_type_var,
                value=value
            ).pack(side=tk.LEFT, padx=15)
        
        # 详细程度
        detail_frame = ttk.LabelFrame(main_frame, text="详细程度", padding="10")
        detail_frame.pack(fill=tk.X, pady=5)
        
        self.report_detail_var = tk.StringVar(value="summary")
        
        ttk.Radiobutton(
            detail_frame,
            text="汇总报表",
            variable=self.report_detail_var,
            value="summary"
        ).pack(side=tk.LEFT, padx=15)
        
        ttk.Radiobutton(
            detail_frame,
            text="详细报表",
            variable=self.report_detail_var,
            value="detailed"
        ).pack(side=tk.LEFT, padx=15)
        
        # 导出格式
        format_frame = ttk.LabelFrame(main_frame, text="导出格式", padding="10")
        format_frame.pack(fill=tk.X, pady=5)
        
        self.export_format_var = tk.StringVar(value="json")
        
        ttk.Radiobutton(
            format_frame,
            text="JSON 格式",
            variable=self.export_format_var,
            value="json"
        ).pack(side=tk.LEFT, padx=15)
        
        ttk.Radiobutton(
            format_frame,
            text="CSV 格式",
            variable=self.export_format_var,
            value="csv"
        ).pack(side=tk.LEFT, padx=15)
        
        # 操作按钮
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=15)
        
        ttk.Button(
            action_frame,
            text="生成报表",
            command=self._generate_report,
            width=15
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            action_frame,
            text="导出到文件",
            command=self._export_to_file,
            width=15
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            action_frame,
            text="复制到剪贴板",
            command=self._copy_to_clipboard,
            width=15
        ).pack(side=tk.LEFT, padx=5)
        
        # 报表预览
        preview_frame = ttk.LabelFrame(main_frame, text="报表预览", padding="10")
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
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
        
        self._current_report = None
    
    def _generate_report(self):
        if self.report_generator is None:
            messagebox.showwarning("警告", "报表生成器未初始化")
            return
        
        try:
            report_type = self.report_type_var.get()
            report_detail = self.report_detail_var.get()
            
            report_data = None
            
            if report_type == "task":
                tasks = list(self._tasks.values())
                report_data = self.report_generator.generate_task_report(tasks, report_detail)
                
            elif report_type == "node":
                nodes = list(self._nodes.values())
                report_data = self.report_generator.generate_node_report(nodes, report_detail)
                
            elif report_type == "alert":
                report_data = self.report_generator.generate_alert_report(self._alerts, report_detail)
                
            elif report_type == "dashboard":
                if self.dashboard_data:
                    overview = self.dashboard_data.get_dashboard_overview()
                    task_stats = overview.get('tasks', {})
                    node_stats = overview.get('nodes', {})
                    alert_stats = overview.get('alerts', {})
                    
                    report_data = self.report_generator.generate_dashboard_report(
                        task_stats, node_stats, alert_stats
                    )
                else:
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
                self.status_bar.config(text="报表生成成功")
            else:
                messagebox.showwarning("警告", "没有可用数据生成报表")
                
        except Exception as e:
            messagebox.showerror("错误", f"生成报表时出错: {e}")
            self.status_bar.config(text=f"报表生成失败: {e}")
    
    def _display_report(self, report_data: Dict):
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
        if not self._current_report:
            messagebox.showwarning("警告", "请先生成报表")
            return
        
        report_type = self._current_report.get('report_type', 'report')
        file_ext = self.export_format_var.get().lower()
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        default_filename = f"{report_type}_{timestamp}.{file_ext}"
        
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
                    self.status_bar.config(text=f"报表已保存: {file_path}")
                else:
                    messagebox.showerror("错误", "保存报表失败")
            except Exception as e:
                messagebox.showerror("错误", f"保存报表时出错: {e}")
    
    def _copy_to_clipboard(self):
        if not self._current_report:
            messagebox.showwarning("警告", "请先生成报表")
            return
        
        try:
            export_format = self.export_format_var.get()
            
            if export_format == "json":
                content = self.report_generator.export_to_json(self._current_report, indent=2)
            else:
                content = self.report_generator.export_to_csv(self._current_report)
            
            self.parent.clipboard_clear()
            self.parent.clipboard_append(content)
            self.parent.update()
            
            self.status_bar.config(text="已复制到剪贴板")
            messagebox.showinfo("成功", "报表内容已复制到剪贴板")
            
        except Exception as e:
            messagebox.showerror("错误", f"复制到剪贴板时出错: {e}")
    
    def set_data(self, tasks: Dict = None, nodes: Dict = None, alerts: list = None):
        if tasks is not None:
            self._tasks = tasks
        if nodes is not None:
            self._nodes = nodes
        if alerts is not None:
            self._alerts = alerts
    
    def set_dashboard_data(self, dashboard_data):
        self.dashboard_data = dashboard_data
