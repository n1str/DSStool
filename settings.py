"""Настройки приложения"""
import os
import json
from pathlib import Path


class Settings:
    """Класс для управления настройками приложения"""
    
    def __init__(self):
        # Путь к файлу настроек (в директории приложения)
        app_dir = Path(__file__).parent.parent
        self.settings_file = app_dir / "sigur_settings.json"
        self.settings = self.load_settings()
        
    def load_settings(self):
        """Загружает настройки из файла"""
        if self.settings_file.exists():
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        
        # Настройки по умолчанию
        default_settings = {
            'sigur_path': self.detect_sigur_path(),
            'backup_dir': str(Path(__file__).parent.parent / "backups"),
            'theme': 'dark'  # Тема по умолчанию
        }
        return default_settings
    
    def save_settings(self):
        """Сохраняет настройки в файл"""
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.settings, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            print(f"Ошибка сохранения настроек: {e}")
            return False
    
    def detect_sigur_path(self):
        """Автоматически определяет путь установки SIGUR"""
        # Список возможных путей для проверки
        possible_paths = [
            r"C:\Program Files (x86)\SIGUR Access Management",
            r"C:\Program Files\SIGUR Access Management",
            r"D:\Program Files (x86)\SIGUR Access Management",
            r"D:\Program Files\SIGUR Access Management",
            r"E:\Program Files (x86)\SIGUR Access Management",
            r"E:\Program Files\SIGUR Access Management",
        ]
        
        # Проверяем каждый путь
        for path in possible_paths:
            if os.path.exists(path):
                # Проверяем наличие ключевых файлов/папок
                if os.path.exists(os.path.join(path, "server")):
                    return path
        
        # Если не найдено, проверяем все диски
        import string
        for drive in string.ascii_uppercase:
            for program_dir in ["Program Files (x86)", "Program Files"]:
                path = f"{drive}:\\{program_dir}\\SIGUR Access Management"
                if os.path.exists(path) and os.path.exists(os.path.join(path, "server")):
                    return path
        
        # Если ничего не найдено, возвращаем путь по умолчанию
        return r"C:\Program Files (x86)\SIGUR Access Management"
    
    def get(self, key, default=None):
        """Получает значение настройки"""
        return self.settings.get(key, default)
    
    def set(self, key, value):
        """Устанавливает значение настройки"""
        self.settings[key] = value
        self.save_settings()
    
    def get_sigur_path(self):
        """Получает путь к установке SIGUR"""
        path = self.get('sigur_path')
        # Проверяем, что путь существует
        if path and os.path.exists(path):
            return path
        # Если путь не существует, пытаемся найти заново
        new_path = self.detect_sigur_path()
        if new_path:
            self.set('sigur_path', new_path)
            return new_path
        return path or r"C:\Program Files (x86)\SIGUR Access Management"
    
    def get_theme(self):
        """Получает выбранную тему"""
        return self.get('theme', 'dark')
    
    def set_theme(self, theme_name):
        """Устанавливает тему"""
        self.set('theme', theme_name)


# Глобальный экземпляр настроек
_settings = None

def get_settings():
    """Получает глобальный экземпляр настроек"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings

