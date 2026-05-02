# 系统配置管理
import configparser
import os
from datetime import timedelta


class Config:
    """系统配置管理类"""
    
    # 默认配置
    DEFAULT_CONFIG = {
        'scheduler': {
            'max_concurrent_tasks': '100',
            'task_timeout_seconds': '300',
            'heartbeat_interval_seconds': '1',
            'load_balance_strategy': 'least_connections',
            'idempotent_check_enabled': 'true'
        },
        'node_manager': {
            'node_heartbeat_timeout_seconds': '5',
            'max_node_failures': '3',
            'auto_recovery_enabled': 'true'
        },
        'alert_system': {
            'email_enabled': 'false',
            'smtp_server': '',
            'smtp_port': '587',
            'smtp_user': '',
            'smtp_password': '',
            'alert_email_recipients': '',
            'slack_enabled': 'false',
            'slack_webhook_url': ''
        },
        'database': {
            'path': 'data/scheduler.db',
            'backup_enabled': 'true',
            'backup_interval_hours': '24'
        },
        'gui': {
            'theme': 'default',
            'refresh_interval_ms': '1000',
            'max_log_lines': '1000'
        },
        'logging': {
            'level': 'INFO',
            'file_path': 'logs/scheduler.log',
            'max_file_size_mb': '10',
            'backup_count': '5'
        }
    }
    
    def __init__(self, config_file: str = 'config.ini'):
        self.config = configparser.ConfigParser()
        self.config_file = config_file
        self._load_config()
    
    def _load_config(self):
        """加载配置文件"""
        # 先加载默认配置
        for section, options in self.DEFAULT_CONFIG.items():
            if not self.config.has_section(section):
                self.config.add_section(section)
            for key, value in options.items():
                if not self.config.has_option(section, key):
                    self.config.set(section, key, value)
        
        # 从文件加载配置
        if os.path.exists(self.config_file):
            self.config.read(self.config_file, encoding='utf-8')
        else:
            self.save()
    
    def save(self):
        """保存配置到文件"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            self.config.write(f)
    
    def get(self, section: str, key: str, fallback: str = None) -> str:
        """获取字符串配置"""
        return self.config.get(section, key, fallback=fallback)
    
    def get_int(self, section: str, key: str, fallback: int = 0) -> int:
        """获取整数配置"""
        try:
            return self.config.getint(section, key, fallback=fallback)
        except (ValueError, configparser.NoOptionError):
            return fallback
    
    def get_bool(self, section: str, key: str, fallback: bool = False) -> bool:
        """获取布尔配置"""
        try:
            return self.config.getboolean(section, key, fallback=fallback)
        except (ValueError, configparser.NoOptionError):
            return fallback
    
    def get_float(self, section: str, key: str, fallback: float = 0.0) -> float:
        """获取浮点数配置"""
        try:
            return self.config.getfloat(section, key, fallback=fallback)
        except (ValueError, configparser.NoOptionError):
            return fallback
    
    def set(self, section: str, key: str, value: str):
        """设置配置"""
        if not self.config.has_section(section):
            self.config.add_section(section)
        self.config.set(section, key, value)
    
    @property
    def scheduler_config(self) -> dict:
        """获取调度器配置"""
        return {
            'max_concurrent_tasks': self.get_int('scheduler', 'max_concurrent_tasks', 100),
            'task_timeout_seconds': self.get_int('scheduler', 'task_timeout_seconds', 300),
            'heartbeat_interval_seconds': self.get_int('scheduler', 'heartbeat_interval_seconds', 1),
            'load_balance_strategy': self.get('scheduler', 'load_balance_strategy', 'least_connections'),
            'idempotent_check_enabled': self.get_bool('scheduler', 'idempotent_check_enabled', True)
        }
    
    @property
    def node_config(self) -> dict:
        """获取节点管理配置"""
        return {
            'heartbeat_timeout': self.get_int('node_manager', 'node_heartbeat_timeout_seconds', 5),
            'max_failures': self.get_int('node_manager', 'max_node_failures', 3),
            'auto_recovery': self.get_bool('node_manager', 'auto_recovery_enabled', True)
        }
    
    @property
    def alert_config(self) -> dict:
        """获取告警系统配置"""
        return {
            'email_enabled': self.get_bool('alert_system', 'email_enabled', False),
            'smtp_server': self.get('alert_system', 'smtp_server', ''),
            'smtp_port': self.get_int('alert_system', 'smtp_port', 587),
            'smtp_user': self.get('alert_system', 'smtp_user', ''),
            'smtp_password': self.get('alert_system', 'smtp_password', ''),
            'alert_recipients': self.get('alert_system', 'alert_email_recipients', '').split(','),
            'slack_enabled': self.get_bool('alert_system', 'slack_enabled', False),
            'slack_webhook': self.get('alert_system', 'slack_webhook_url', '')
        }
    
    @property
    def database_config(self) -> dict:
        """获取数据库配置"""
        return {
            'path': self.get('database', 'path', 'data/scheduler.db'),
            'backup_enabled': self.get_bool('database', 'backup_enabled', True),
            'backup_interval': timedelta(hours=self.get_int('database', 'backup_interval_hours', 24))
        }
    
    @property
    def gui_config(self) -> dict:
        """获取GUI配置"""
        return {
            'theme': self.get('gui', 'theme', 'default'),
            'refresh_interval': self.get_int('gui', 'refresh_interval_ms', 1000),
            'max_log_lines': self.get_int('gui', 'max_log_lines', 1000)
        }
