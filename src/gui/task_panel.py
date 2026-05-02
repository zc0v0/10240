import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
import json
from typing import Dict, Optional, Callable


class TaskPanel:
    """任务管理面板"""
    
    def __init__(self, parent, on_submit_task: Callable = None, on_cancel_task: Callable = None):
        self.parent = parent
        self.on_submit_task = on_submit_task
        self.on_cancel_task = on_cancel_task
        self._tasks: Dict = {}
        
        self._create_ui()
    
    def _create_ui(self):
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            header_frame,
            text="任务管理",
            font=('Arial', 16, 'bold')
        ).pack(side=tk.LEFT)
        
        btn_frame = ttk.Frame(header_frame)
        btn_frame.pack(side=tk.RIGHT)
        
        ttk.Button(
            btn_frame,
            text="新建任务",
            command=self._show_new_task_dialog
        ).pack(side=tk.LEFT, padx=2)
        
        ttk.Button(
            btn_frame,
            text="刷新列表",
            command=self.refresh_task_list
        ).pack(side=tk.LEFT, padx=2)
        
        # 过滤区域
        filter_frame = ttk.LabelFrame(main_frame, text="过滤", padding="5")
        filter_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "pending", "running", "completed", "failed", "timeout", "cancelled"],
            width=12,
            state="readonly"
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(filter_frame, text="搜索:").pack(side=tk.LEFT, padx=5)
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, width=25)
        search_entry.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            filter_frame,
            text="过滤",
            command=self._apply_filter
        ).pack(side=tk.LEFT, padx=5)
        
        # 任务列表表格
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        columns = ('task_id', 'task_name', 'status', 'priority', 'assigned_node', 'created_at')
        self.task_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )
        
        self.task_tree.heading('task_id', text='任务ID')
        self.task_tree.heading('task_name', text='任务名称')
        self.task_tree.heading('status', text='状态')
        self.task_tree.heading('priority', text='优先级')
        self.task_tree.heading('assigned_node', text='分配节点')
        self.task_tree.heading('created_at', text='创建时间')
        
        self.task_tree.column('task_id', width=200)
        self.task_tree.column('task_name', width=150)
        self.task_tree.column('status', width=80)
        self.task_tree.column('priority', width=60)
        self.task_tree.column('assigned_node', width=100)
        self.task_tree.column('created_at', width=150)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        self.task_tree.configure(yscrollcommand=scrollbar.set)
        
        self.task_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.task_tree.bind('<<TreeviewSelect>>', self._on_task_select)
        
        # 操作按钮
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=5)
        
        self.cancel_btn = ttk.Button(
            action_frame,
            text="取消任务",
            command=self._cancel_selected_task,
            state=tk.DISABLED
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_task_details,
            state=tk.DISABLED
        )
        self.view_btn.pack(side=tk.LEFT, padx=5)
        
        # 任务详情面板
        details_frame = ttk.LabelFrame(main_frame, text="任务详情", padding="10")
        details_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.details_text = scrolledtext.ScrolledText(details_frame, height=8, state=tk.DISABLED)
        self.details_text.pack(fill=tk.BOTH, expand=True)
        
        # 状态栏
        self.status_bar = ttk.Label(
            main_frame,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(fill=tk.X, pady=(10, 0))
    
    def _show_new_task_dialog(self):
        dialog = tk.Toplevel(self.parent)
        dialog.title("新建任务")
        dialog.geometry("500x400")
        dialog.transient(self.parent)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="任务名称:").grid(row=0, column=0, sticky=tk.W, pady=5)
        task_name_entry = ttk.Entry(frame, width=40)
        task_name_entry.grid(row=0, column=1, sticky=tk.EW, pady=5)
        
        ttk.Label(frame, text="任务数据 (JSON):").grid(row=1, column=0, sticky=tk.NW, pady=5)
        task_data_text = scrolledtext.ScrolledText(frame, width=40, height=6)
        task_data_text.grid(row=1, column=1, sticky=tk.EW, pady=5)
        task_data_text.insert(tk.END, '{}')
        
        ttk.Label(frame, text="优先级:").grid(row=2, column=0, sticky=tk.W, pady=5)
        priority_var = tk.IntVar(value=0)
        priority_frame = ttk.Frame(frame)
        priority_frame.grid(row=2, column=1, sticky=tk.W, pady=5)
        ttk.Radiobutton(priority_frame, text="低 (-1)", variable=priority_var, value=-1).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="普通 (0)", variable=priority_var, value=0).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="高 (1)", variable=priority_var, value=1).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="紧急 (2)", variable=priority_var, value=2).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(frame, text="超时时间 (秒):").grid(row=3, column=0, sticky=tk.W, pady=5)
        timeout_var = tk.IntVar(value=300)
        timeout_spin = ttk.Spinbox(frame, from_=1, to=86400, textvariable=timeout_var, width=15)
        timeout_spin.grid(row=3, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(frame, text="幂等键 (可选):").grid(row=4, column=0, sticky=tk.W, pady=5)
        idempotent_entry = ttk.Entry(frame, width=40)
        idempotent_entry.grid(row=4, column=1, sticky=tk.EW, pady=5)
        
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=20)
        
        def submit():
            task_name = task_name_entry.get().strip()
            if not task_name:
                messagebox.showwarning("警告", "请输入任务名称")
                return
            
            try:
                task_data = json.loads(task_data_text.get(1.0, tk.END).strip())
            except json.JSONDecodeError as e:
                messagebox.showerror("错误", f"任务数据JSON格式错误: {e}")
                return
            
            if self.on_submit_task:
                task_id = self.on_submit_task(
                    task_name=task_name,
                    task_data=task_data,
                    priority=priority_var.get(),
                    timeout=timeout_var.get(),
                    idempotent_key=idempotent_entry.get().strip() or None
                )
                if task_id:
                    messagebox.showinfo("成功", f"任务已提交\n任务ID: {task_id}")
                    dialog.destroy()
                    self.refresh_task_list()
                else:
                    messagebox.showerror("错误", "任务提交失败")
        
        ttk.Button(btn_frame, text="提交", command=submit, width=15).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy, width=15).pack(side=tk.LEFT, padx=10)
        
        frame.columnconfigure(1, weight=1)
    
    def _apply_filter(self):
        self.refresh_task_list()
    
    def refresh_task_list(self):
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        search_text = self.search_var.get().lower()
        
        filtered = []
        for task in self._tasks.values():
            if status_filter != "all" and task.status.value != status_filter:
                continue
            
            if search_text:
                if search_text not in task.task_id.lower() and \
                   search_text not in task.task_name.lower():
                    continue
            
            filtered.append(task)
        
        filtered.sort(key=lambda t: t.created_at or datetime.min, reverse=True)
        
        for task in filtered:
            self.task_tree.insert('', tk.END, values=(
                task.task_id,
                task.task_name,
                task.status.value,
                task.priority,
                task.assigned_node or '-',
                task.created_at.strftime('%Y-%m-%d %H:%M:%S') if task.created_at else '-'
            ))
        
        self.status_bar.config(text=f"共 {len(filtered)} 个任务")
    
    def _on_task_select(self, event):
        selection = self.task_tree.selection()
        if selection:
            self.cancel_btn.config(state=tk.NORMAL)
            self.view_btn.config(state=tk.NORMAL)
            self._view_task_details()
        else:
            self.cancel_btn.config(state=tk.DISABLED)
            self.view_btn.config(state=tk.DISABLED)
    
    def _view_task_details(self):
        selection = self.task_tree.selection()
        if not selection:
            return
        
        item = self.task_tree.item(selection[0])
        task_id = item['values'][0]
        
        task = self._tasks.get(task_id)
        if not task:
            return
        
        details = f"任务ID: {task.task_id}\n"
        details += f"任务名称: {task.task_name}\n"
        details += f"状态: {task.status.value}\n"
        details += f"优先级: {task.priority}\n"
        details += f"分配节点: {task.assigned_node or '-'}\n"
        details += f"超时时间: {task.timeout}秒\n"
        details += f"重试次数: {task.retry_count}/{task.max_retries}\n"
        details += f"幂等键: {task.idempotent_key}\n"
        details += f"创建时间: {task.created_at}\n"
        details += f"开始时间: {task.started_at or '-'}\n"
        details += f"完成时间: {task.completed_at or '-'}\n"
        details += f"错误信息: {task.error_message or '-'}\n\n"
        details += f"任务数据:\n{json.dumps(task.task_data, indent=2, default=str)}\n"
        
        self.details_text.config(state=tk.NORMAL)
        self.details_text.delete(1.0, tk.END)
        self.details_text.insert(tk.END, details)
        self.details_text.config(state=tk.DISABLED)
    
    def _cancel_selected_task(self):
        selection = self.task_tree.selection()
        if not selection:
            return
        
        item = self.task_tree.item(selection[0])
        task_id = item['values'][0]
        task_name = item['values'][1]
        
        if messagebox.askyesno("确认", f"确定要取消任务 '{task_name}' 吗?"):
            if self.on_cancel_task:
                if self.on_cancel_task(task_id):
                    messagebox.showinfo("成功", "任务已取消")
                    self.refresh_task_list()
                else:
                    messagebox.showwarning("警告", "无法取消该任务")
    
    def set_tasks(self, tasks: Dict):
        self._tasks = tasks
        self.refresh_task_list()
    
    def set_callbacks(self, on_submit_task: Callable = None, on_cancel_task: Callable = None):
        if on_submit_task:
            self.on_submit_task = on_submit_task
        if on_cancel_task:
            self.on_cancel_task = on_cancel_task
