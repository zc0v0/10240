# 节点管理面板
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
import json
from typing import Dict, Any, Optional, Callable

from ..core.models import Node, NodeStatus


class NodePanel:
    """节点管理面板"""
    
    def __init__(
        self,
        parent,
        on_register_node: Callable = None,
        on_unregister_node: Callable = None
    ):
        self.parent = parent
        self.on_register_node = on_register_node
        self.on_unregister_node = on_unregister_node
        self._nodes: Dict[str, Node] = {}
        
        self._create_ui()
    
    def _create_ui(self):
        """创建UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="节点管理",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # 创建Notebook，分为"注册节点"和"节点列表"两个标签页
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # 注册节点标签页
        register_frame = ttk.Frame(notebook, padding="10")
        notebook.add(register_frame, text="注册节点")
        self._create_register_ui(register_frame)
        
        # 节点列表标签页
        list_frame = ttk.Frame(notebook, padding="10")
        notebook.add(list_frame, text="节点列表")
        self._create_list_ui(list_frame)
    
    def _create_register_ui(self, parent):
        """创建注册节点UI"""
        # 节点名称
        ttk.Label(parent, text="节点名称:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.node_name_entry = ttk.Entry(parent, width=40)
        self.node_name_entry.grid(row=0, column=1, sticky=tk.EW, pady=5)
        
        # 节点主机
        ttk.Label(parent, text="节点主机:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.node_host_entry = ttk.Entry(parent, width=40)
        self.node_host_entry.insert(tk.END, 'localhost')
        self.node_host_entry.grid(row=1, column=1, sticky=tk.EW, pady=5)
        
        # 节点端口
        ttk.Label(parent, text="节点端口:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.node_port_var = tk.IntVar(value=8080)
        port_spin = ttk.Spinbox(parent, from_=1, to=65535, textvariable=self.node_port_var, width=15)
        port_spin.grid(row=2, column=1, sticky=tk.W, pady=5)
        
        # 最大并发任务数
        ttk.Label(parent, text="最大并发任务数:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.max_tasks_var = tk.IntVar(value=10)
        max_tasks_spin = ttk.Spinbox(parent, from_=1, to=1000, textvariable=self.max_tasks_var, width=15)
        max_tasks_spin.grid(row=3, column=1, sticky=tk.W, pady=5)
        
        # 节点标签
        ttk.Label(parent, text="节点标签 (JSON):").grid(row=4, column=0, sticky=tk.NW, pady=5)
        self.node_tags_text = scrolledtext.ScrolledText(parent, width=40, height=4)
        self.node_tags_text.grid(row=4, column=1, sticky=tk.EW, pady=5)
        self.node_tags_text.insert(tk.END, '{"environment": "production"}')
        
        # 注册按钮
        register_btn = ttk.Button(
            parent,
            text="注册节点",
            command=self._register_node,
            width=20
        )
        register_btn.grid(row=5, column=0, columnspan=2, pady=20)
        
        # 配置网格权重
        parent.columnconfigure(1, weight=1)
    
    def _create_list_ui(self, parent):
        """创建节点列表UI"""
        # 过滤区域
        filter_frame = ttk.LabelFrame(parent, text="过滤条件", padding="10")
        filter_frame.pack(fill=tk.X, pady=5)
        
        # 状态过滤
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        status_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "online", "idle", "busy", "offline", "error"],
            width=15,
            state="readonly"
        )
        status_combo.pack(side=tk.LEFT, padx=5)
        
        # 按钮
        refresh_btn = ttk.Button(filter_frame, text="刷新", command=self.refresh_node_list)
        refresh_btn.pack(side=tk.LEFT, padx=5)
        
        # 节点列表表格
        list_frame = ttk.Frame(parent)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 创建表格
        columns = (
            'node_id', 'node_name', 'status', 'current_load', 
            'cpu_usage', 'memory_usage', 'current_tasks', 
            'max_tasks', 'last_heartbeat'
        )
        self.node_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )
        
        # 设置列标题
        self.node_tree.heading('node_id', text='节点ID')
        self.node_tree.heading('node_name', text='节点名称')
        self.node_tree.heading('status', text='状态')
        self.node_tree.heading('current_load', text='负载%')
        self.node_tree.heading('cpu_usage', text='CPU%')
        self.node_tree.heading('memory_usage', text='内存%')
        self.node_tree.heading('current_tasks', text='当前任务')
        self.node_tree.heading('max_tasks', text='最大任务')
        self.node_tree.heading('last_heartbeat', text='最后心跳')
        
        # 设置列宽
        self.node_tree.column('node_id', width=180)
        self.node_tree.column('node_name', width=120)
        self.node_tree.column('status', width=80)
        self.node_tree.column('current_load', width=60)
        self.node_tree.column('cpu_usage', width=60)
        self.node_tree.column('memory_usage', width=60)
        self.node_tree.column('current_tasks', width=80)
        self.node_tree.column('max_tasks', width=80)
        self.node_tree.column('last_heartbeat', width=150)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.node_tree.yview)
        self.node_tree.configure(yscrollcommand=scrollbar.set)
        
        self.node_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定选择事件
        self.node_tree.bind('<<TreeviewSelect>>', self._on_node_select)
        
        # 操作按钮区域
        action_frame = ttk.Frame(parent)
        action_frame.pack(fill=tk.X, pady=10)
        
        self.unregister_btn = ttk.Button(
            action_frame,
            text="注销节点",
            command=self._unregister_selected_node,
            state=tk.DISABLED
        )
        self.unregister_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_details_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_node_details,
            state=tk.DISABLED
        )
        self.view_details_btn.pack(side=tk.LEFT, padx=5)
        
        # 节点详情区域
        details_frame = ttk.LabelFrame(parent, text="节点详情", padding="10")
        details_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.details_text = scrolledtext.ScrolledText(details_frame, height=8, state=tk.DISABLED)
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
    
    def _get_status_color(self, status: str) -> str:
        """
        获取状态颜色
        
        Args:
            status: 状态值
        
        Returns:
            颜色名称
        """
        color_map = {
            'online': 'green',
            'idle': 'blue',
            'busy': 'orange',
            'offline': 'red',
            'error': 'dark red',
        }
        return color_map.get(status, 'gray')
    
    def _register_node(self):
        """注册节点"""
        node_name = self.node_name_entry.get().strip()
        if not node_name:
            messagebox.showwarning("警告", "请输入节点名称")
            return
        
        node_host = self.node_host_entry.get().strip()
        if not node_host:
            messagebox.showwarning("警告", "请输入节点主机")
            return
        
        node_port = self.node_port_var.get()
        max_concurrent_tasks = self.max_tasks_var.get()
        
        try:
            tags_str = self.node_tags_text.get(1.0, tk.END).strip()
            node_tags = json.loads(tags_str) if tags_str else {}
        except json.JSONDecodeError as e:
            messagebox.showerror("错误", f"节点标签JSON格式错误: {e}")
            return
        
        try:
            if self.on_register_node:
                node_id = self.on_register_node(
                    node_name=node_name,
                    node_host=node_host,
                    node_port=node_port,
                    max_concurrent_tasks=max_concurrent_tasks,
                    node_tags=node_tags
                )
                if node_id:
                    messagebox.showinfo("成功", f"节点已注册\n节点ID: {node_id}")
                    self.refresh_node_list()
                else:
                    messagebox.showerror("错误", "节点注册失败")
        except Exception as e:
            messagebox.showerror("错误", f"注册节点时出错: {e}")
    
    def refresh_node_list(self):
        """刷新节点列表"""
        # 清空表格
        for item in self.node_tree.get_children():
            self.node_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        
        # 过滤节点
        filtered_nodes = []
        for node in self._nodes.values():
            if status_filter != "all" and node.status.value != status_filter:
                continue
            filtered_nodes.append(node)
        
        # 按注册时间排序
        filtered_nodes.sort(key=lambda n: n.registered_at or datetime.min, reverse=True)
        
        # 填充表格
        for node in filtered_nodes:
            load_percent = round(node.current_load * 100, 1)
            cpu_percent = round(node.cpu_usage * 100, 1)
            memory_percent = round(node.memory_usage * 100, 1)
            
            item = self.node_tree.insert('', tk.END, values=(
                node.node_id,
                node.node_name,
                node.status.value,
                load_percent,
                cpu_percent,
                memory_percent,
                len(node.current_tasks),
                node.max_concurrent_tasks,
                node.last_heartbeat.strftime('%H:%M:%S') if node.last_heartbeat else '-'
            ))
            
            # 根据状态设置颜色
            status_color = self._get_status_color(node.status.value)
            self.node_tree.tag_configure(node.status.value, foreground=status_color)
            self.node_tree.item(item, tags=(node.status.value,))
        
        self._update_status(f"共 {len(filtered_nodes)} 个节点")
    
    def _on_node_select(self, event):
        """节点选择事件"""
        selection = self.node_tree.selection()
        if selection:
            self.unregister_btn.config(state=tk.NORMAL)
            self.view_details_btn.config(state=tk.NORMAL)
            self._view_node_details()
        else:
            self.unregister_btn.config(state=tk.DISABLED)
            self.view_details_btn.config(state=tk.DISABLED)
    
    def _view_node_details(self):
        """查看节点详情"""
        selection = self.node_tree.selection()
        if not selection:
            return
        
        item = self.node_tree.item(selection[0])
        node_id = item['values'][0]
        
        node = self._nodes.get(node_id)
        if not node:
            return
        
        # 构建详情文本
        details = f"节点ID: {node.node_id}\n"
        details += f"节点名称: {node.node_name}\n"
        details += f"状态: {node.status.value}\n"
        details += f"主机: {node.node_host}\n"
        details += f"端口: {node.node_port}\n"
        details += f"最大并发任务: {node.max_concurrent_tasks}\n"
        details += f"当前负载: {round(node.current_load * 100, 1)}%\n"
        details += f"CPU使用: {round(node.cpu_usage * 100, 1)}%\n"
        details += f"内存使用: {round(node.memory_usage * 100, 1)}%\n"
        details += f"可用槽位: {node.available_slots}\n"
        details += f"当前任务数: {len(node.current_tasks)}\n"
        details += f"完成任务数: {node.task_completed_count}\n"
        details += f"失败任务数: {node.task_failed_count}\n"
        details += f"失败次数: {node.failure_count}\n"
        details += f"注册时间: {node.registered_at}\n"
        details += f"最后心跳: {node.last_heartbeat or '-'}\n"
        details += f"\n节点标签:\n{json.dumps(node.node_tags, indent=2)}\n"
        
        if node.current_tasks:
            details += f"\n当前任务:\n"
            for task_id in node.current_tasks:
                details += f"  - {task_id}\n"
        
        self.details_text.config(state=tk.NORMAL)
        self.details_text.delete(1.0, tk.END)
        self.details_text.insert(tk.END, details)
        self.details_text.config(state=tk.DISABLED)
    
    def _unregister_selected_node(self):
        """注销选中的节点"""
        selection = self.node_tree.selection()
        if not selection:
            return
        
        item = self.node_tree.item(selection[0])
        node_id = item['values'][0]
        node_name = item['values'][1]
        
        if messagebox.askyesno("确认", f"确定要注销节点 '{node_name}' 吗?"):
            try:
                if self.on_unregister_node:
                    if self.on_unregister_node(node_id):
                        messagebox.showinfo("成功", "节点已注销")
                        self.refresh_node_list()
                    else:
                        messagebox.showwarning("警告", "无法注销该节点")
            except Exception as e:
                messagebox.showerror("错误", f"注销节点时出错: {e}")
    
    def set_nodes(self, nodes: Dict[str, Node]):
        """
        设置节点数据
        
        Args:
            nodes: 节点字典
        """
        self._nodes = nodes
        self.refresh_node_list()
    
    def set_callbacks(
        self,
        on_register_node: Callable = None,
        on_unregister_node: Callable = None
    ):
        """
        设置回调函数
        
        Args:
            on_register_node: 注册节点回调
            on_unregister_node: 注销节点回调
        """
        if on_register_node:
            self.on_register_node = on_register_node
        if on_unregister_node:
            self.on_unregister_node = on_unregister_node
