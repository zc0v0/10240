# 告警中心面板
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable

from ..core.models import Alert, AlertType


class AlertPanel:
    """告警中心面板"""
    
    def __init__(
        self,
        parent,
        on_acknowledge_alert: Callable = None
    ):
        self.parent = parent
        self.on_acknowledge_alert = on_acknowledge_alert
        self._alerts: List[Alert] = []
        
        self._create_ui()
    
    def _create_ui(self):
        """创建UI界面"""
        # 主框架
        main_frame = ttk.Frame(self.parent, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(
            main_frame,
            text="告警中心",
            font=('Arial', 14, 'bold')
        )
        title_label.pack(pady=(0, 10))
        
        # 过滤区域
        filter_frame = ttk.LabelFrame(main_frame, text="过滤条件", padding="10")
        filter_frame.pack(fill=tk.X, pady=5)
        
        # 状态过滤
        ttk.Label(filter_frame, text="状态:").pack(side=tk.LEFT, padx=5)
        self.status_filter_var = tk.StringVar(value="all")
        status_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.status_filter_var,
            values=["all", "active", "acknowledged"],
            width=15,
            state="readonly"
        )
        status_combo.pack(side=tk.LEFT, padx=5)
        
        # 严重程度过滤
        ttk.Label(filter_frame, text="严重程度:").pack(side=tk.LEFT, padx=5)
        self.severity_filter_var = tk.StringVar(value="all")
        severity_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.severity_filter_var,
            values=["all", "critical", "error", "warning", "info"],
            width=15,
            state="readonly"
        )
        severity_combo.pack(side=tk.LEFT, padx=5)
        
        # 按钮
        filter_btn = ttk.Button(filter_frame, text="过滤", command=self._apply_filter)
        filter_btn.pack(side=tk.LEFT, padx=5)
        
        refresh_btn = ttk.Button(filter_frame, text="刷新", command=self.refresh_alert_list)
        refresh_btn.pack(side=tk.LEFT, padx=5)
        
        # 告警列表表格
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # 创建表格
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
        
        # 设置列标题
        self.alert_tree.heading('alert_id', text='告警ID')
        self.alert_tree.heading('alert_type', text='告警类型')
        self.alert_tree.heading('message', text='消息')
        self.alert_tree.heading('severity', text='严重程度')
        self.alert_tree.heading('related_id', text='关联ID')
        self.alert_tree.heading('created_at', text='创建时间')
        self.alert_tree.heading('acknowledged', text='已确认')
        
        # 设置列宽
        self.alert_tree.column('alert_id', width=150)
        self.alert_tree.column('alert_type', width=100)
        self.alert_tree.column('message', width=300)
        self.alert_tree.column('severity', width=80)
        self.alert_tree.column('related_id', width=150)
        self.alert_tree.column('created_at', width=150)
        self.alert_tree.column('acknowledged', width=60)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.alert_tree.yview)
        self.alert_tree.configure(yscrollcommand=scrollbar.set)
        
        self.alert_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定选择事件
        self.alert_tree.bind('<<TreeviewSelect>>', self._on_alert_select)
        
        # 操作按钮区域
        action_frame = ttk.Frame(main_frame)
        action_frame.pack(fill=tk.X, pady=10)
        
        self.acknowledge_btn = ttk.Button(
            action_frame,
            text="确认告警",
            command=self._acknowledge_selected_alert,
            state=tk.DISABLED
        )
        self.acknowledge_btn.pack(side=tk.LEFT, padx=5)
        
        self.view_details_btn = ttk.Button(
            action_frame,
            text="查看详情",
            command=self._view_alert_details,
            state=tk.DISABLED
        )
        self.view_details_btn.pack(side=tk.LEFT, padx=5)
        
        # 告警详情区域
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
    
    def _update_status(self, message: str):
        """更新状态栏"""
        self.status_bar.config(text=f"[{datetime.now().strftime('%H:%M:%S')}] {message}")
    
    def _get_severity_color(self, severity: str) -> str:
        """
        获取严重程度颜色
        
        Args:
            severity: 严重程度
        
        Returns:
            颜色名称
        """
        color_map = {
            'critical': 'dark red',
            'error': 'red',
            'warning': 'orange',
            'info': 'blue',
        }
        return color_map.get(severity, 'gray')
    
    def _apply_filter(self):
        """应用过滤条件"""
        self.refresh_alert_list()
    
    def refresh_alert_list(self):
        """刷新告警列表"""
        # 清空表格
        for item in self.alert_tree.get_children():
            self.alert_tree.delete(item)
        
        status_filter = self.status_filter_var.get()
        severity_filter = self.severity_filter_var.get()
        
        # 过滤告警
        filtered_alerts = []
        for alert in self._alerts:
            # 状态过滤
            if status_filter == "active" and alert.acknowledged:
                continue
            if status_filter == "acknowledged" and not alert.acknowledged:
                continue
            
            # 严重程度过滤
            if severity_filter != "all" and alert.severity != severity_filter:
                continue
            
            filtered_alerts.append(alert)
        
        # 按创建时间排序（新的在前）
        filtered_alerts.sort(key=lambda a: a.created_at or datetime.min, reverse=True)
        
        # 填充表格
        for alert in filtered_alerts:
            # 截断消息显示
            message = alert.message
            if len(message) > 50:
                message = message[:47] + "..."
            
            item = self.alert_tree.insert('', tk.END, values=(
                alert.alert_id,
                alert.alert_type.value,
                message,
                alert.severity,
                alert.related_id or '-',
                alert.created_at.strftime('%Y-%m-%d %H:%M:%S') if alert.created_at else '-',
                '是' if alert.acknowledged else '否'
            ))
            
            # 根据严重程度设置颜色
            severity_color = self._get_severity_color(alert.severity)
            tag = alert.severity
            if alert.acknowledged:
                tag = f"{tag}_ack"
            
            self.alert_tree.tag_configure(tag, foreground=severity_color)
            self.alert_tree.item(item, tags=(tag,))
        
        self._update_status(f"共 {len(filtered_alerts)} 个告警")
    
    def _on_alert_select(self, event):
        """告警选择事件"""
        selection = self.alert_tree.selection()
        if selection:
            item = self.alert_tree.item(selection[0])
            acknowledged = item['values'][6] == '是'
            
            # 只有未确认的告警才能确认
            if not acknowledged:
                self.acknowledge_btn.config(state=tk.NORMAL)
            else:
                self.acknowledge_btn.config(state=tk.DISABLED)
            
            self.view_details_btn.config(state=tk.NORMAL)
            self._view_alert_details()
        else:
            self.acknowledge_btn.config(state=tk.DISABLED)
            self.view_details_btn.config(state=tk.DISABLED)
    
    def _view_alert_details(self):
        """查看告警详情"""
        selection = self.alert_tree.selection()
        if not selection:
            return
        
        item = self.alert_tree.item(selection[0])
        alert_id = item['values'][0]
        
        # 查找对应的告警对象
        alert = None
        for a in self._alerts:
            if a.alert_id == alert_id:
                alert = a
                break
        
        if not alert:
            return
        
        # 构建详情文本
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
        """确认选中的告警"""
        selection = self.alert_tree.selection()
        if not selection:
            return
        
        item = self.alert_tree.item(selection[0])
        alert_id = item['values'][0]
        alert_type = item['values'][1]
        severity = item['values'][3]
        
        if messagebox.askyesno("确认", f"确定要确认这个告警吗?\n类型: {alert_type}\n严重程度: {severity}"):
            try:
                if self.on_acknowledge_alert:
                    if self.on_acknowledge_alert(alert_id):
                        messagebox.showinfo("成功", "告警已确认")
                        self.refresh_alert_list()
                    else:
                        messagebox.showwarning("警告", "无法确认该告警")
            except Exception as e:
                messagebox.showerror("错误", f"确认告警时出错: {e}")
    
    def set_alerts(self, alerts: List[Alert]):
        """
        设置告警数据
        
        Args:
            alerts: 告警列表
        """
        self._alerts = alerts
        self.refresh_alert_list()
    
    def set_callbacks(self, on_acknowledge_alert: Callable = None):
        """
        设置回调函数
        
        Args:
            on_acknowledge_alert: 确认告警回调
        """
        if on_acknowledge_alert:
            self.on_acknowledge_alert = on_acknowledge_alert
