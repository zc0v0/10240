import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
from typing import Dict, Optional, Callable, List


class AlertPanel:
    """告警中心面板"""
    
    def __init__(self, parent, on_acknowledge_alert: Callable = None):
        self.parent = parent
        self.on_acknowledge_alert = on_acknowledge_alert
        self._alerts: List = []
        
        self._create_ui()
    
    def _create_ui(self):
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题栏
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(
            header_frame,
            text="告警中心",
            font=('Arial', 16, 'bold')
        ).pack(side=tk.LEFT)
        
        ttk.Button(
            header_frame,
            text="刷新列表",
            command=self.refresh_alert_list
        ).pack(side=tk.RIGHT)
        
        # 统计卡片
        stats_frame = ttk.Frame(main_frame)
        stats_frame.pack(fill=tk.X, pady=5)
        
        self.stat_cards = []
        self._create_stat_card(stats_frame, "总告警数", "0", 0)
        self._create_stat_card(stats_frame, "活跃告警", "0", 1)
        self._create_stat_card(stats_frame, "严重告警", "0", 2)
        self._create_stat_card(stats_frame, "错误告警", "0", 3)
        
        # 过滤区域
        filter_frame = ttk.LabelFrame(main_frame, text="过滤", padding="5")
        filter_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "active", "acknowledged"],
            width=12,
            state="readonly"
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Label(filter_frame, text="严重程度:").pack(side=tk.LEFT, padx=5)
        self.severity_filter_var = tk.StringVar(value="all")
        ttk.Combobox(
            filter_frame,
            textvariable=self.severity_filter_var,
            values=["all", "critical", "error", "warning", "info"],
            width=12,
            state="readonly"
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            filter_frame,
            text="过滤",
            command=self._apply_filter
        ).pack(side=tk.LEFT, padx=5)
        
        # 告警列表表格
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        columns = (
            'alert_id', 'alert_type', 'message', 'severity',
            'related_id', 'created_at', 'acknowledged'
        )
        self.alert_tree = ttk.Treeview(
            list_frame,
            columns=columns,
            show='headings',
            selectmode='browse'
        )
        
        self.alert_tree.heading('alert_id', text='告警ID')
        self.alert_tree.heading('alert_type', text='告警类型')
        self.alert_tree.heading('message', text='消息')
        self.alert_tree.heading('severity', text='严重程度')
        self.alert_tree.heading('related_id', text='关联ID')
        self.alert_tree.heading('created_at', text='创建时间')
        self.alert_tree.heading('acknowledged', text='已确认')
        
        self.alert_tree.column('alert_id', width=150)
        self.alert_tree.column('alert_type', width=100)
        self.alert_tree.column('message', width=300)
        self.alert_tree.column('severity', width=80)
        self.alert_tree.column('related_id', width=150)
        self.alert_tree.column('created_at', width=150)
        self.alert_tree.column('acknowledged', width=60)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.alert_tree.yview)
        self.alert_tree.configure(yscrollcommand=scrollbar.set)
        
        self.alert_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.alert_tree.bind('<<TreeviewSelect>>', self._on_alert_select)
        
        # 操作按钮
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=5)
        
        self.acknowledge_btn = ttk.Button(
            action_frame,
            text="确认告警",
            command=self._acknowledge_selected_alert,
            state=tk.DISABLED
        )
        self.acknowledge_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_alert_details,
            state=tk.DISABLED
        )
        self.view_btn.pack(side=tk.LEFT, padx=5)
        
        # 告警详情面板
        details_frame = ttk.LabelFrame(main_frame, text="告警详情", padding="10")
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
    
    def _create_stat_card(self, parent, label: str, value: str, col: int):
        card = ttk.LabelFrame(parent, text=label, padding="10")
        card.grid(row=0, column=col, padx=10, pady=5, sticky="nsew")
        parent.columnconfigure(col, weight=1)
        
        value_label = ttk.Label(card, text=value, font=('Arial', 16, 'bold'))
        value_label.pack()
        
        self.stat_cards.append(value_label)
    
    def _update_stats(self):
        total = len(self._alerts)
        active = sum(1 for a in self._alerts if not a.acknowledged)
        critical = sum(1 for a in self._alerts if a.severity == 'critical')
        error = sum(1 for a in self._alerts if a.severity == 'error')
        
        self.stat_cards[0].config(text=str(total))
        self.stat_cards[1].config(text=str(active))
        self.stat_cards[2].config(text=str(critical))
        self.stat_cards[3].config(text=str(error))
    
    def _apply_filter(self):
        self.refresh_alert_list()
    
    def refresh_alert_list(self):
        for item in self.alert_tree.get_children():
            self.alert_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        severity_filter = self.severity_filter_var.get()
        
        filtered = []
        for alert in self._alerts:
            if status_filter == "active" and alert.acknowledged:
                continue
            if status_filter == "acknowledged" and not alert.acknowledged:
                continue
            if severity_filter != "all" and alert.severity != severity_filter:
                continue
            filtered.append(alert)
        
        filtered.sort(key=lambda a: a.created_at or datetime.min, reverse=True)
        
        for alert in filtered:
            message = alert.message
            if len(message) > 50:
                message = message[:47] + "..."
            
            self.alert_tree.insert('', tk.END, values=(
                alert.alert_id,
                alert.alert_type.value,
                message,
                alert.severity,
                alert.related_id or '-',
                alert.created_at.strftime('%Y-%m-%d %H:%M:%S') if alert.created_at else '-',
                '是' if alert.acknowledged else '否'
            ))
        
        self._update_stats()
        self.status_bar.config(text=f"共 {len(filtered)} 个告警")
    
    def _on_alert_select(self, event):
        selection = self.alert_tree.selection()
        if selection:
            item = self.alert_tree.item(selection[0])
            acknowledged = item['values'][6] == '是'
            
            if not acknowledged:
                self.acknowledge_btn.config(state=tk.NORMAL)
            else:
                self.acknowledge_btn.config(state=tk.DISABLED)
            
            self.view_btn.config(state=tk.NORMAL)
            self._view_alert_details()
        else:
            self.acknowledge_btn.config(state=tk.DISABLED)
            self.view_btn.config(state=tk.DISABLED)
    
    def _view_alert_details(self):
        selection = self.alert_tree.selection()
        if not selection:
            return
        
        item = self.alert_tree.item(selection[0])
        alert_id = item['values'][0]
        
        alert = None
        for a in self._alerts:
            if a.alert_id == alert_id:
                alert = a
                break
        
        if not alert:
            return
        
        details = f"告警ID: {alert.alert_id}\n"
        details += f"告警类型: {alert.alert_type.value}\n"
        details += f"严重程度: {alert.severity}\n"
        details += f"关联ID: {alert.related_id or '-'}\n"
        details += f"创建时间: {alert.created_at}\n"
        details += f"已确认: {'是' if alert.acknowledged else '否'}\n"
        
        if alert.acknowledged:
            details += f"确认时间: {alert.acknowledged_at or '-'}\n"
            details += f"确认人: {alert.acknowledged_by or '-'}\n"
        
        details += f"\n消息内容:\n{alert.message}\n"
        
        self.details_text.config(state=tk.NORMAL)
        self.details_text.delete(1.0, tk.END)
        self.details_text.insert(tk.END, details)
        self.details_text.config(state=tk.DISABLED)
    
    def _acknowledge_selected_alert(self):
        selection = self.alert_tree.selection()
        if not selection:
            return
        
        item = self.alert_tree.item(selection[0])
        alert_id = item['values'][0]
        alert_type = item['values'][1]
        severity = item['values'][3]
        
        if messagebox.askyesno("确认", f"确定要确认这个告警吗?\n类型: {alert_type}\n严重程度: {severity}"):
            if self.on_acknowledge_alert:
                if self.on_acknowledge_alert(alert_id):
                    messagebox.showinfo("成功", "告警已确认")
                    self.refresh_alert_list()
                else:
                    messagebox.showwarning("警告", "无法确认该告警")
    
    def set_alerts(self, alerts: List):
        self._alerts = alerts
        self.refresh_alert_list()
    
    def set_callbacks(self, on_acknowledge_alert: Callable = None):
        if on_acknowledge_alert:
            self.on_acknowledge_alert = on_acknowledge_alert
