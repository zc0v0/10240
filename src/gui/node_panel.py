import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
import json
from typing import Dict, Optional, Callable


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
        self._nodes: Dict = {}
        
        self._create_ui()
    
    def _create_ui(self):
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            header_frame,
            text="节点管理",
            font=('Arial', 16, 'bold')
        ).pack(side=tk.LEFT)
        
        btn_frame = ttk.Frame(header_frame)
        btn_frame.pack(side=tk.RIGHT)
        
        ttk.Button(
            btn_frame,
            text="注册节点",
            command=self._show_register_dialog
        ).pack(side=tk.LEFT, padx=2)
        
        ttk.Button(
            btn_frame,
            text="刷新列表",
            command=self.refresh_node_list
        ).pack(side=tk.LEFT, padx=2)
        
        # 过滤区域
        filter_frame = ttk.LabelFrame(main_frame, text="过滤", padding="5")
        filter_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "online", "idle", "busy", "offline", "error"],
            width=12,
            state="readonly"
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            filter_frame,
            text="过滤",
            command=self._apply_filter
        ).pack(side=tk.LEFT, padx=5)
        
        # 节点列表表格
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        columns = (
            'node_id', 'node_name', 'status', 'load',
            'cpu', 'memory', 'current_tasks', 'max_tasks', 'last_heartbeat'
        )
        self.node_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )
        
        self.node_tree.heading('node_id', text='节点ID')
        self.node_tree.heading('node_name', text='节点名称')
        self.node_tree.heading('status', text='状态')
        self.node_tree.heading('load', text='负载%')
        self.node_tree.heading('cpu', text='CPU%')
        self.node_tree.heading('memory', text='内存%')
        self.node_tree.heading('current_tasks', text='当前任务')
        self.node_tree.heading('max_tasks', text='最大任务')
        self.node_tree.heading('last_heartbeat', text='最后心跳')
        
        self.node_tree.column('node_id', width=180)
        self.node_tree.column('node_name', width=120)
        self.node_tree.column('status', width=80)
        self.node_tree.column('load', width=60)
        self.node_tree.column('cpu', width=60)
        self.node_tree.column('memory', width=60)
        self.node_tree.column('current_tasks', width=80)
        self.node_tree.column('max_tasks', width=80)
        self.node_tree.column('last_heartbeat', width=150)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.node_tree.yview)
        self.node_tree.configure(yscrollcommand=scrollbar.set)
        
        self.node_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.node_tree.bind('<<TreeviewSelect>>', self._on_node_select)
        
        # 操作按钮
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=5)
        
        self.unregister_btn = ttk.Button(
            action_frame,
            text="注销节点",
            command=self._unregister_selected_node,
            state=tk.DISABLED
        )
        self.unregister_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_node_details,
            state=tk.DISABLED
        )
        self.view_btn.pack(side=tk.LEFT, padx=5)
        
        # 节点详情面板
        details_frame = ttk.LabelFrame(main_frame, text="节点详情", padding="10")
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
    
    def _show_register_dialog(self):
        dialog = tk.Toplevel(self.parent)
        dialog.title("注册节点")
        dialog.geometry("450x350")
        dialog.transient(self.parent)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="节点名称:").grid(row=0, column=0, sticky=tk.W, pady=5)
        node_name_entry = ttk.Entry(frame, width=35)
        node_name_entry.grid(row=0, column=1, sticky=tk.EW, pady=5)
        
        ttk.Label(frame, text="节点主机:").grid(row=1, column=0, sticky=tk.W, pady=5)
        node_host_entry = ttk.Entry(frame, width=35)
        node_host_entry.insert(tk.END, 'localhost')
        node_host_entry.grid(row=1, column=1, sticky=tk.EW, pady=5)
        
        ttk.Label(frame, text="节点端口:").grid(row=2, column=0, sticky=tk.W, pady=5)
        port_var = tk.IntVar(value=8080)
        port_spin = ttk.Spinbox(frame, from_=1, to=65535, textvariable=port_var, width=15)
        port_spin.grid(row=2, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(frame, text="最大并发任务:").grid(row=3, column=0, sticky=tk.W, pady=5)
        max_tasks_var = tk.IntVar(value=10)
        max_tasks_spin = ttk.Spinbox(frame, from_=1, to=1000, textvariable=max_tasks_var, width=15)
        max_tasks_spin.grid(row=3, column=1, sticky=tk.W, pady=5)
        
        ttk.Label(frame, text="节点标签 (JSON):").grid(row=4, column=0, sticky=tk.NW, pady=5)
        tags_text = scrolledtext.ScrolledText(frame, width=35, height=4)
        tags_text.grid(row=4, column=1, sticky=tk.EW, pady=5)
        tags_text.insert(tk.END, '{}')
        
        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=20)
        
        def register():
            node_name = node_name_entry.get().strip()
            if not node_name:
                messagebox.showwarning("警告", "请输入节点名称")
                return
            
            node_host = node_host_entry.get().strip()
            if not node_host:
                messagebox.showwarning("警告", "请输入节点主机")
                return
            
            try:
                tags = json.loads(tags_text.get(1.0, tk.END).strip())
            except json.JSONDecodeError as e:
                messagebox.showerror("错误", f"节点标签JSON格式错误: {e}")
                return
            
            if self.on_register_node:
                node_id = self.on_register_node(
                    node_name=node_name,
                    node_host=node_host,
                    node_port=port_var.get(),
                    max_concurrent_tasks=max_tasks_var.get(),
                    node_tags=tags
                )
                if node_id:
                    messagebox.showinfo("成功", f"节点已注册\n节点ID: {node_id}")
                    dialog.destroy()
                    self.refresh_node_list()
                else:
                    messagebox.showerror("错误", "节点注册失败")
        
        ttk.Button(btn_frame, text="注册", command=register, width=15).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy, width=15).pack(side=tk.LEFT, padx=10)
        
        frame.columnconfigure(1, weight=1)
    
    def _apply_filter(self):
        self.refresh_node_list()
    
    def refresh_node_list(self):
        for item in self.node_tree.get_children():
            self.node_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        
        filtered = []
        for node in self._nodes.values():
            if status_filter != "all" and node.status.value != status_filter:
                continue
            filtered.append(node)
        
        filtered.sort(key=lambda n: n.registered_at or datetime.min, reverse=True)
        
        for node in filtered:
            load_percent = round(node.current_load * 100, 1)
            cpu_percent = round(node.cpu_usage * 100, 1)
            memory_percent = round(node.memory_usage * 100, 1)
            
            self.node_tree.insert('', tk.END, values=(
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
        
        self.status_bar.config(text=f"共 {len(filtered)} 个节点")
    
    def _on_node_select(self, event):
        selection = self.node_tree.selection()
        if selection:
            self.unregister_btn.config(state=tk.NORMAL)
            self.view_btn.config(state=tk.NORMAL)
            self._view_node_details()
        else:
            self.unregister_btn.config(state=tk.DISABLED)
            self.view_btn.config(state=tk.DISABLED)
    
    def _view_node_details(self):
        selection = self.node_tree.selection()
        if not selection:
            return
        
        item = self.node_tree.item(selection[0])
        node_id = item['values'][0]
        
        node = self._nodes.get(node_id)
        if not node:
            return
        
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
        details += f"最后心跳: {node.last_heartbeat or '-'}\n\n"
        details += f"节点标签:\n{json.dumps(node.node_tags, indent=2)}\n"
        
        self.details_text.config(state=tk.NORMAL)
        self.details_text.delete(1.0, tk.END)
        self.details_text.insert(tk.END, details)
        self.details_text.config(state=tk.DISABLED)
    
    def _unregister_selected_node(self):
        selection = self.node_tree.selection()
        if not selection:
            return
        
        item = self.node_tree.item(selection[0])
        node_id = item['values'][0]
        node_name = item['values'][1]
        
        if messagebox.askyesno("确认", f"确定要注销节点 '{node_name}' 吗?"):
            if self.on_unregister_node:
                if self.on_unregister_node(node_id):
                    messagebox.showinfo("成功", "节点已注销")
                    self.refresh_node_list()
                else:
                    messagebox.showwarning("警告", "无法注销该节点")
    
    def set_nodes(self, nodes: Dict):
        self._nodes = nodes
        self.refresh_node_list()
    
    def set_callbacks(
        self,
        on_register_node: Callable = None,
        on_unregister_node: Callable = None
    ):
        if on_register_node:
            self.on_register_node = on_register_node
        if on_unregister_node:
            self.on_unregister_node = on_unregister_node
