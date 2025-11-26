"""Константы приложения"""
import os
from sigur_app.settings import get_settings

# Получаем настройки
_settings = get_settings()
SIGUR_BASE_PATH = _settings.get_sigur_path()

# Динамические пути на основе настроек
TARGET_DIR = SIGUR_BASE_PATH
CONFIG_DIR = os.path.join(SIGUR_BASE_PATH, "server", "sphinxd")
CONFIG_FILES = ["Tracer.cfg", "sphinxd.cfg"]
RABBITMQ_CONFIG_DIR = SIGUR_BASE_PATH
RABBITMQ_WEB_CONFIG_DIR = os.path.join(SIGUR_BASE_PATH, "web", "services", "conf")
MYSQL_PATH = os.path.join(SIGUR_BASE_PATH, "server", "mysql.exe")
ENCODINGS = ['cp1251', 'utf-8', 'windows-1251', 'utf-16', 'ascii']


def get_sigur_path():
    """Получает актуальный путь к установке SIGUR"""
    return get_settings().get_sigur_path()


def update_paths():
    """Обновляет пути на основе текущих настроек"""
    global TARGET_DIR, CONFIG_DIR, RABBITMQ_CONFIG_DIR, RABBITMQ_WEB_CONFIG_DIR, MYSQL_PATH, SIGUR_BASE_PATH
    SIGUR_BASE_PATH = get_sigur_path()
    TARGET_DIR = SIGUR_BASE_PATH
    CONFIG_DIR = os.path.join(SIGUR_BASE_PATH, "server", "sphinxd")
    RABBITMQ_CONFIG_DIR = SIGUR_BASE_PATH
    RABBITMQ_WEB_CONFIG_DIR = os.path.join(SIGUR_BASE_PATH, "web", "services", "conf")
    MYSQL_PATH = os.path.join(SIGUR_BASE_PATH, "server", "mysql.exe")

