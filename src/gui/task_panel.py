# 任务管理面板
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
import json
from typing import Dict, Any, Optional, List, Callable

from ..core.models import Task, TaskStatus


class TaskPanel:
    """任务管理面板"""
    
    def __init__(self, parent, on_submit_task: Callable = None, on_cancel_task: Callable = None):
        self.parent = parent
        self.on_submit_task = on_submit_task
        self.on_cancel_task = on_cancel_task
        self._tasks: Dict[str, Task] = {}
        self._auto_refresh = False
        
        self._create_ui()
    
    def _create_ui(self):
        """创建UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="任务管理",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # 创建Notebook，分为"提交任务"和"任务列表"两个标签页
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # 提交任务标签页
        submit_frame = ttk.Frame(notebook, padding="10")
        notebook.add(submit_frame, text="提交任务")
        self._create_submit_ui(submit_frame)
        
        # 任务列表标签页
        list_frame = ttk.Frame(notebook, padding="10")
        notebook.add(list_frame, text="任务列表")
        self._create_list_ui(list_frame)
    
    def _create_submit_ui(self, parent):
        """创建提交任务UI"""
        # 任务名称
        ttk.Label(parent, text="任务名称:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.task_name_entry = ttk.Entry(parent, width=50)
        self.task_name_entry.grid(row=0, column=1, columnspan=3, sticky=tk.EW, pady=5)
        
        # 任务数据
        ttk.Label(parent, text="任务数据 (JSON):").grid(row=1, column=0, sticky=tk.NW, pady=5)
        self.task_data_text = scrolledtext.ScrolledText(parent, width=50, height=8)
        self.task_data_text.grid(row=1, column=1, columnspan=3, sticky=tk.EW, pady=5)
        self.task_data_text.insert(tk.END, '{"key": "value"}')
        
        # 优先级
        ttk.Label(parent, text="优先级:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.priority_var = tk.IntVar(value=0)
        priority_frame = ttk.Frame(parent)
        priority_frame.grid(row=2, column=1, sticky=tk.W, pady=5)
        
        ttk.Radiobutton(priority_frame, text="低 (-1)", variable=self.priority_var, value=-1).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="普通 (0)", variable=self.priority_var, value=0).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="高 (1)", variable=self.priority_var, value=1).pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(priority_frame, text="紧急 (2)", variable=self.priority_var, value=2).pack(side=tk.LEFT, padx=5)
        
        # 超时设置
        ttk.Label(parent, text="超时时间 (秒):").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.timeout_var = tk.IntVar(value=300)
        timeout_spin = ttk.Spinbox(parent, from_=1, to=86400, textvariable=self.timeout_var, width=15)
        timeout_spin.grid(row=3, column=1, sticky=tk.W, pady=5)
        
        # 重试设置
        ttk.Label(parent, text="最大重试次数:").grid(row=3, column=2, sticky=tk.W, pady=5)
        self.retry_var = tk.IntVar(value=3)
        retry_spin = ttk.Spinbox(parent, from_=0, to=10, textvariable=self.retry_var, width=15)
        retry_spin.grid(row=3, column=3, sticky=tk.W, pady=5)
        
        # 幂等键
        ttk.Label(parent, text="幂等键 (可选):").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.idempotent_key_entry = ttk.Entry(parent, width=50)
        self.idempotent_key_entry.grid(row=4, column=1, columnspan=3, sticky=tk.EW, pady=5)
        
        # 提交按钮
        submit_btn = ttk.Button(
            parent,
            text="提交任务",
            command=self._submit_task,
            width=20
        )
        submit_btn.grid(row=5, column=0, columnspan=4, pady=20)
        
        # 配置网格权重
        parent.columnconfigure(1, weight=1)
        parent.columnconfigure(2, weight=1)
        parent.columnconfigure(3, weight=1)
    
    def _create_list_ui(self, parent):
        """创建任务列表UI"""
        # 过滤区域
        filter_frame = ttk.LabelFrame(parent, text="过滤条件", padding="10")
        filter_frame.pack(fill=tk.X, pady=5)
        
        # 状态过滤
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        status_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "pending", "running", "completed", "failed", "timeout", "cancelled"],
            width=15,
            state="readonly"
        )
        status_combo.pack(side=tk.LEFT, padx=5)
        
        # 搜索
        ttk.Label(filter_frame, text="搜索:").pack(side=tk.LEFT, padx=5)
        self.search_var = tk.StringVar()
        search_entry = ttk.Entry(filter_frame, textvariable=self.search_var, width=30)
        search_entry.pack(side=tk.LEFT, padx=5)
        
        # 按钮
        filter_btn = ttk.Button(filter_frame, text="过滤", command=self._apply_filter)
        filter_btn.pack(side=tk.LEFT, padx=5)
        
        refresh_btn = ttk.Button(filter_frame, text="刷新", command=self.refresh_task_list)
        refresh_btn.pack(side=tk.LEFT, padx=5)
        
        # 任务列表表格
        list_frame = ttk.Frame(parent)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 创建表格
        columns = ('task_id', 'task_name', 'status', 'priority', 'assigned_node', 'created_at')
        self.task_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )
        
        # 设置列标题
        self.task_tree.heading('task_id', text='任务ID')
        self.task_tree.heading('task_name', text='任务名称')
        self.task_tree.heading('status', text='状态')
        self.task_tree.heading('priority', text='优先级')
        self.task_tree.heading('assigned_node', text='分配节点')
        self.task_tree.heading('created_at', text='创建时间')
        
        # 设置列宽
        self.task_tree.column('task_id', width=200)
        self.task_tree.column('task_name', width=150)
        self.task_tree.column('status', width=80)
        self.task_tree.column('priority', width=60)
        self.task_tree.column('assigned_node', width=100)
        self.task_tree.column('created_at', width=150)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.task_tree.yview)
        self.task_tree.configure(yscrollcommand=scrollbar.set)
        
        self.task_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定选择事件
        self.task_tree.bind('<<TreeviewSelect>>', self._on_task_select)
        
        # 操作按钮区域
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, pady=10)
        
        self.cancel_btn = ttk.Button(
            action_frame,
            text="取消任务",
            command=self._cancel_selected_task,
            state=tk.DISABLED
        )
        self.cancel_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_details_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_task_details,
            state=tk.DISABLED
        )
        self.view_details_btn.pack(side=tk.LEFT, padx=5)
        
        # 任务详情区域
        details_frame = ttk.LabelFrame(parent, text="任务详情", padding="10")
        details_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.details_text = scrolledtext.ScrolledText(details_frame, height=10, state=tk.DISABLED)
        self.details_text.pack(fill=tk.BOTH, expand=True)
        
        # 状态栏
        self.status_bar = ttk.Label(
            parent,
            text="就绪",
            relief=tk.SUNKEN,
            anchor=tk.W
        )
        self.status_bar.pack(fill=tk.X, pady=(10, 0))
    
    def _update_status(self, message: str):
        """更新状态栏"""
        self.status_bar.config(text=f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def _submit_task(self):
        """提交任务"""
        task_name = self.task_name_entry.get().strip()
        if not task_name:
            messagebox.showwarning("警告", "请输入任务名称")
            return
        
        try:
            task_data_str = self.task_data_text.get(1.0, tk.END).strip()
            task_data = json.loads(task_data_str)
        except json.JSONDecodeError as e:
            messagebox.showerror("错误", f"任务数据JSON格式错误: {e}")
            return
        
        priority = self.priority_var.get()
        timeout = self.timeout_var.get()
        max_retries = self.retry_var.get()
        idempotent_key = self.idempotent_key_entry.get().strip() or None
        
        try:
            if self.on_submit_task:
                task_id = self.on_submit_task(
                    task_name=task_name,
                    task_data=task_data,
                    priority=priority,
                    timeout=timeout,
                    max_retries=max_retries,
                    idempotent_key=idempotent_key
                )
                if task_id:
                    messagebox.showinfo("成功", f"任务已提交\n任务ID: {task_id}")
                    self.task_name_entry.delete(0, tk.END)
                    self.idempotent_key_entry.delete(0, tk.END)
                    self.refresh_task_list()
                else:
                    messagebox.showerror("错误", "任务提交失败")
        except Exception as e:
            messagebox.showerror("错误", f"提交任务时出错: {e}")
    
    def _apply_filter(self):
        """应用过滤条件"""
        self.refresh_task_list()
    
    def refresh_task_list(self):
        """刷新任务列表"""
        # 清空表格
        for item in self.task_tree.get_children():
            self.task_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        search_text = self.search_var.get().lower()
        
        # 过滤任务
        filtered_tasks = []
        for task in self._tasks.values():
            # 状态过滤
            if status_filter != "all" and task.status.value != status_filter:
                continue
            
            # 搜索过滤
            if search_text:
                if search_text not in task.task_id.lower() and \
                   search_text not in task.task_name.lower():
                    continue
            
            filtered_tasks.append(task)
        
        # 按创建时间排序（新的在前）
        filtered_tasks.sort(key=lambda t: t.created_at or datetime.min, reverse=True)
        
        # 填充表格
        for task in filtered_tasks:
            self.task_tree.insert('', tk.END, values=(
                task.task_id,
                task.task_name,
                task.status.value,
                task.priority,
                task.assigned_node or '-',
                task.created_at.strftime('%Y-%m-%d %H:%M:%S') if task.created_at else '-'
            ))
        
        self._update_status(f"共 {len(filtered_tasks)} 个任务")
    
    def _on_task_select(self, event):
        """任务选择事件"""
        selection = self.task_tree.selection()
        if selection:
            self.cancel_btn.config(state=tk.NORMAL)
            self.view_details_btn.config(state=tk.NORMAL)
            self._view_task_details()
        else:
            self.cancel_btn.config(state=tk.DISABLED)
            self.view_details_btn.config(state=tk.DISABLED)
    
    def _view_task_details(self):
        """查看任务详情"""
        selection = self.task_tree.selection()
        if not selection:
            return
        
        item = self.task_tree.item(selection[0])
        task_id = item['values'][0]
        
        task = self._tasks.get(task_id)
        if not task:
            return
        
        # 构建详情文本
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
        details += f"失败时间: {task.failed_at or '-'}\n"
        details += f"错误信息: {task.error_message or '-'}\n"
        details += f"\n任务数据:\n{json.dumps(task.task_data, indent=2, default=str)}\n"
        
        self.details_text.config(state=tk.NORMAL)
        self.details_text.delete(1.0, tk.END)
        self.details_text.insert(tk.END, details)
        self.details_text.config(state=tk.DISABLED)
    
    def _cancel_selected_task(self):
        """取消选中的任务"""
        selection = self.task_tree.selection()
        if not selection:
            return
        
        item = self.task_tree.item(selection[0])
        task_id = item['values'][0]
        task_name = item['values'][1]
        
        if messagebox.askyesno("确认", f"确定要取消任务 '{task_name}' 吗?"):
            try:
                if self.on_cancel_task:
                    if self.on_cancel_task(task_id):
                        messagebox.showinfo("成功", "任务已取消")
                        self.refresh_task_list()
                    else:
                        messagebox.showwarning("警告", "无法取消该任务")
            except Exception as e:
                messagebox.showerror("错误", f"取消任务时出错: {e}")
    
    def set_tasks(self, tasks: Dict[str, Task]):
        """
        设置任务数据
        
        Args:
            tasks: 任务字典
        """
        self._tasks = tasks
        self.refresh_task_list()
    
    def set_callbacks(self, on_submit_task: Callable = None, on_cancel_task: Callable = None):
        """
        设置回调函数
        
        Args:
            on_submit_task: 提交任务回调
            on_cancel_task: 取消任务回调
        """
        if on_submit_task:
            self.on_submit_task = on_submit_task
        if on_cancel_task:
            self.on_cancel_task = on_cancel_task
