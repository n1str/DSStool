"""Точка входа в приложение SIGUR Log Parser (модульная версия)"""
import sys
import os
from pathlib import Path

# Добавляем родительскую директорию в путь для импортов
sys.path.insert(0, str(Path(__file__).parent.parent))

from PyQt6.QtWidgets import QApplication

# Используем абсолютные импорты
from sigur_app.main_window import MainWindow
from sigur_app.settings import get_settings
from sigur_app.themes import get_theme_manager

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # красивый стиль
    
    # Загружаем сохраненную тему
    settings = get_settings()
    theme_manager = get_theme_manager()
    saved_theme = settings.get_theme()
    if saved_theme:
        theme_manager.set_theme(saved_theme)
    
    # Применяем тему к приложению
    theme = theme_manager.get_current_theme()
    stylesheet = theme_manager.generate_stylesheet(theme)
    app.setStyleSheet(stylesheet)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
