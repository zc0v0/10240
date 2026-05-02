# 告警通知器
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from queue import Queue

from ..core.models import Alert, AlertType
from ..core.logger import SchedulerLogger


class AlertNotifier:
    """告警通知器
    
    负责发送告警通知，支持多种通知渠道
    """
    
    def __init__(
        self,
        config: Dict[str, Any] = None,
        logger: SchedulerLogger = None
    ):
        # 默认配置
        self.default_config = {
            'email_enabled': False,
            'smtp_server': '',
            'smtp_port': 587,
            'smtp_user': '',
            'smtp_password': '',
            'email_recipients': [],
            'slack_enabled': False,
            'slack_webhook_url': '',
            'dingtalk_enabled': False,
            'dingtalk_webhook_url': '',
            'wechat_enabled': False,
            'wechat_webhook_url': '',
            'throttle_seconds': 60  # 同一类型告警的限流时间
        }
        
        # 合并配置
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # 日志
        self.logger = logger or SchedulerLogger('alert_notifier')
        
        # 通知队列
        self._notification_queue = Queue()
        
        # 运行状态
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        
        # 限流记录: {(alert_type, related_id): last_send_time}
        self._throttle_map: Dict[tuple, datetime] = {}
        
        # 线程锁
        self._lock = threading.RLock()
        
        # 自定义通知渠道
        self._custom_channels: Dict[str, Callable] = {}
    
    def start(self):
        """启动通知器"""
        if self._running:
            return
        
        self._running = True
        
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name="AlertNotifier"
        )
        self._worker_thread.start()
        
        self.logger.info("Alert notifier started")
    
    def stop(self):
        """停止通知器"""
        self._running = False
        self.logger.info("Alert notifier stopped")
    
    def notify(self, alert: Alert, force: bool = False) -> bool:
        """
        发送告警通知
        
        Args:
            alert: 告警对象
            force: 是否强制发送（忽略限流）
        
        Returns:
            是否成功加入队列
        """
        # 检查限流
        if not force:
            throttle_key = (alert.alert_type, alert.related_id)
            
            with self._lock:
                if throttle_key in self._throttle_map:
                    last_send = self._throttle_map[throttle_key]
                    elapsed = (datetime.now() - last_send).total_seconds()
                    
                    if elapsed < self.config['throttle_seconds']:
                        self.logger.debug(
                            f"Alert throttled: {alert.alert_type.value} - "
                            f"last sent {elapsed:.1f}s ago"
                        )
                        return False
                
                # 更新发送时间
                self._throttle_map[throttle_key] = datetime.now()
        
        # 加入队列
        self._notification_queue.put(alert)
        self.logger.info(f"Alert queued for notification: {alert.alert_type.value} - {alert.message[:50]}")
        
        return True
    
    def register_custom_channel(self, channel_name: str, handler: Callable):
        """
        注册自定义通知渠道
        
        Args:
            channel_name: 渠道名称
            handler: 处理函数，接收alert对象作为参数
        """
        with self._lock:
            self._custom_channels[channel_name] = handler
        self.logger.info(f"Custom notification channel registered: {channel_name}")
    
    def _worker_loop(self):
        """通知工作线程"""
        while self._running:
            try:
                # 从队列获取告警
                alert = self._notification_queue.get(timeout=1.0)
                
                # 发送到所有启用的渠道
                self._send_to_all_channels(alert)
                
            except:
                # 队列为空或其他错误，继续循环
                continue
    
    def _send_to_all_channels(self, alert: Alert):
        """
        发送告警到所有启用的渠道
        
        Args:
            alert: 告警对象
        """
        # 发送邮件
        if self.config['email_enabled']:
            try:
                self._send_email(alert)
            except Exception as e:
                self.logger.error(f"Failed to send email alert: {e}")
        
        # 发送Slack
        if self.config['slack_enabled']:
            try:
                self._send_slack(alert)
            except Exception as e:
                self.logger.error(f"Failed to send slack alert: {e}")
        
        # 发送钉钉
        if self.config['dingtalk_enabled']:
            try:
                self._send_dingtalk(alert)
            except Exception as e:
                self.logger.error(f"Failed to send dingtalk alert: {e}")
        
        # 发送企业微信
        if self.config['wechat_enabled']:
            try:
                self._send_wechat(alert)
            except Exception as e:
                self.logger.error(f"Failed to send wechat alert: {e}")
        
        # 发送到自定义渠道
        with self._lock:
            for channel_name, handler in self._custom_channels.items():
                try:
                    handler(alert)
                    self.logger.debug(f"Alert sent to custom channel: {channel_name}")
                except Exception as e:
                    self.logger.error(f"Failed to send alert to {channel_name}: {e}")
    
    def _send_email(self, alert: Alert):
        """
        发送邮件告警
        
        Args:
            alert: 告警对象
        """
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        if not self.config['email_recipients']:
            return
        
        # 构建邮件内容
        subject = f"[Scheduler Alert] {alert.alert_type.value.upper()}: {alert.severity.upper()}"
        
        body = f"""
分布式任务调度系统告警通知
=====================================

告警类型: {alert.alert_type.value}
严重程度: {alert.severity}
告警时间: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}
告警ID: {alert.alert_id}
关联ID: {alert.related_id or 'N/A'}

告警消息:
{alert.message}

=====================================
此邮件由系统自动发送，请勿直接回复。
"""
        
        # 发送邮件
        msg = MIMEMultipart()
        msg['From'] = self.config['smtp_user']
        msg['To'] = ', '.join(self.config['email_recipients'])
        msg['Subject'] = subject
        
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        try:
            with smtplib.SMTP(self.config['smtp_server'], self.config['smtp_port']) as server:
                server.starttls()
                server.login(self.config['smtp_user'], self.config['smtp_password'])
                server.send_message(msg)
            
            self.logger.info(f"Email alert sent to {len(self.config['email_recipients'])} recipients")
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            raise
    
    def _send_slack(self, alert: Alert):
        """
        发送Slack告警
        
        Args:
            alert: 告警对象
        """
        import json
        
        webhook_url = self.config['slack_webhook_url']
        if not webhook_url:
            return
        
        # 构建消息
        severity_colors = {
            'info': '#36a64f',
            'warning': '#daa038',
            'error': '#a63636',
            'critical': '#ff0000'
        }
        
        color = severity_colors.get(alert.severity, '#daa038')
        
        payload = {
            'attachments': [
                {
                    'color': color,
                    'title': f"[Scheduler Alert] {alert.alert_type.value.upper()}",
                    'fields': [
                        {
                            'title': '严重程度',
                            'value': alert.severity.upper(),
                            'short': True
                        },
                        {
                            'title': '告警时间',
                            'value': alert.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                            'short': True
                        },
                        {
                            'title': '关联ID',
                            'value': alert.related_id or 'N/A',
                            'short': True
                        },
                        {
                            'title': '告警ID',
                            'value': alert.alert_id[:8] + '...',
                            'short': True
                        }
                    ],
                    'text': alert.message,
                    'footer': 'Distributed Task Scheduler',
                    'ts': alert.created_at.timestamp()
                }
            ]
        }
        
        try:
            import urllib.request
            
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                if response.status == 200:
                    self.logger.info("Slack alert sent successfully")
                else:
                    self.logger.warning(f"Slack webhook returned status {response.status}")
        except Exception as e:
            self.logger.error(f"Failed to send slack alert: {e}")
            raise
    
    def _send_dingtalk(self, alert: Alert):
        """
        发送钉钉告警
        
        Args:
            alert: 告警对象
        """
        import json
        
        webhook_url = self.config['dingtalk_webhook_url']
        if not webhook_url:
            return
        
        # 构建消息
        severity_emoji = {
            'info': 'ℹ️',
            'warning': '⚠️',
            'error': '❌',
            'critical': '🚨'
        }
        
        emoji = severity_emoji.get(alert.severity, '⚠️')
        
        payload = {
            'msgtype': 'markdown',
            'markdown': {
                'title': f"调度系统告警: {alert.alert_type.value}",
                'text': f"""
{emoji} **分布式任务调度系统告警**

**告警类型**: {alert.alert_type.value}
**严重程度**: {alert.severity.upper()}
**告警时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}
**关联ID**: {alert.related_id or 'N/A'}

**告警详情**:
{alert.message}

---
*此消息由系统自动发送*
"""
            }
        }
        
        try:
            import urllib.request
            
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))
                if result.get('errcode') == 0:
                    self.logger.info("DingTalk alert sent successfully")
                else:
                    self.logger.warning(f"DingTalk webhook error: {result.get('errmsg')}")
        except Exception as e:
            self.logger.error(f"Failed to send dingtalk alert: {e}")
            raise
    
    def _send_wechat(self, alert: Alert):
        """
        发送企业微信告警
        
        Args:
            alert: 告警对象
        """
        import json
        
        webhook_url = self.config['wechat_webhook_url']
        if not webhook_url:
            return
        
        # 构建消息
        severity_colors = {
            'info': 'info',
            'warning': 'warning',
            'error': 'comment',
            'critical': 'warning'
        }
        
        color = severity_colors.get(alert.severity, 'warning')
        
        payload = {
            'msgtype': 'markdown',
            'markdown': {
                'content': f"""
## 分布式任务调度系统告警

> **告警类型**: <font color="{color}">{alert.alert_type.value}</font>
> **严重程度**: <font color="{color}">{alert.severity.upper()}</font>
> **告警时间**: {alert.created_at.strftime('%Y-%m-%d %H:%M:%S')}
> **关联ID**: {alert.related_id or 'N/A'}

### 告警详情
{alert.message}

---
*此消息由系统自动发送*
"""
            }
        }
        
        try:
            import urllib.request
            
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))
                if result.get('errcode') == 0:
                    self.logger.info("WeChat alert sent successfully")
                else:
                    self.logger.warning(f"WeChat webhook error: {result.get('errmsg')}")
        except Exception as e:
            self.logger.error(f"Failed to send wechat alert: {e}")
            raise
    
    def clear_throttle(self):
        """清除限流记录"""
        with self._lock:
            self._throttle_map.clear()
        self.logger.info("Alert throttle cache cleared")
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        获取通知器统计信息
        
        Returns:
            统计信息字典
        """
        with self._lock:
            return {
                'queue_size': self._notification_queue.qsize(),
                'throttle_cache_size': len(self._throttle_map),
                'email_enabled': self.config['email_enabled'],
                'slack_enabled': self.config['slack_enabled'],
                'dingtalk_enabled': self.config['dingtalk_enabled'],
                'wechat_enabled': self.config['wechat_enabled'],
                'custom_channels': list(self._custom_channels.keys()),
                'throttle_seconds': self.config['throttle_seconds']
            }
