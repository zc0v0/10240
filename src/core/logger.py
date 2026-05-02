# 日志系统
import logging
import os
from logging.handlers import RotatingFileHandler
from datetime import datetime


def get_logger(name: str, config: dict = None) -> logging.Logger:
    """
    获取日志记录器
    
    Args:
        name: 日志记录器名称
        config: 日志配置字典
    
    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)
    
    if logger.handlers:
        return logger
    
    # 默认配置
    default_config = {
        'level': 'INFO',
        'file_path': 'logs/scheduler.log',
        'max_file_size_mb': 10,
        'backup_count': 5
    }
    
    if config:
        default_config.update(config)
    
    config = default_config
    
    # 确保日志目录存在
    log_dir = os.path.dirname(config['file_path'])
    if log_dir and not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # 设置日志级别
    level_mapping = {
        'DEBUG': logging.DEBUG,
        'INFO': logging.INFO,
        'WARNING': logging.WARNING,
        'ERROR': logging.ERROR,
        'CRITICAL': logging.CRITICAL
    }
    logger.setLevel(level_mapping.get(config['level'].upper(), logging.INFO))
    
    # 创建格式化器
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 创建控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 创建文件处理器（带滚动）
    max_bytes = config['max_file_size_mb'] * 1024 * 1024
    file_handler = RotatingFileHandler(
        config['file_path'],
        maxBytes=max_bytes,
        backupCount=config['backup_count'],
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger


class SchedulerLogger:
    """调度器专属日志类，提供更细粒度的日志控制"""
    
    def __init__(self, name: str = 'scheduler', config: dict = None):
        self.logger = get_logger(name, config)
        self.name = name
    
    def debug(self, message: str, *args, **kwargs):
        self.logger.debug(message, *args, **kwargs)
    
    def info(self, message: str, *args, **kwargs):
        self.logger.info(message, *args, **kwargs)
    
    def warning(self, message: str, *args, **kwargs):
        self.logger.warning(message, *args, **kwargs)
    
    def error(self, message: str, *args, **kwargs):
        self.logger.error(message, *args, **kwargs)
    
    def critical(self, message: str, *args, **kwargs):
        self.logger.critical(message, *args, **kwargs)
    
    def task_log(self, task_id: str, message: str, level: str = 'info'):
        """记录任务相关日志"""
        log_message = f"[Task: {task_id}] {message}"
        getattr(self, level)(log_message)
    
    def node_log(self, node_id: str, message: str, level: str = 'info'):
        """记录节点相关日志"""
        log_message = f"[Node: {node_id}] {message}"
        getattr(self, level)(log_message)
    
    def alert_log(self, alert_type: str, message: str, level: str = 'warning'):
        """记录告警相关日志"""
        log_message = f"[Alert: {alert_type}] {message}"
        getattr(self, level)(log_message)
