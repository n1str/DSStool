"""Управление темами приложения"""
from PyQt6.QtCore import QObject, pyqtSignal


class ThemeManager(QObject):
    """Менеджер тем приложения"""
    
    theme_changed = pyqtSignal(dict)
    
    def __init__(self):
        super().__init__()
        self.current_theme = "dark"
        self.themes = {
            "dark": {
                "name": "🌙 Тёмная",
                "main_bg": "#1e1e1e",
                "secondary_bg": "#2d2d2d",
                "tertiary_bg": "#3e3e3e",
                "text_color": "#ffffff",
                "secondary_text": "#cccccc",
                "accent_color": "#0078d4",
                "accent_hover": "#106ebe",
                "border_color": "#444444",
                "success_color": "#107c10",
                "warning_color": "#ff8c00",
                "error_color": "#d83b01",
                "table_bg": "#252526",
                "table_header_bg": "#2d2d2d",
                "table_alternate_bg": "#2a2a2a",
                "button_bg": "#0078d4",
                "button_hover": "#106ebe",
                "input_bg": "#3c3c3c",
                "input_border": "#555555",
                "scrollbar_bg": "#404040",
                "scrollbar_handle": "#606060",
                "highlight_bg": "#264f78",
                "shadow": "rgba(0, 0, 0, 0.3)"
            },
            "light": {
                "name": "☀ Светлая",
                "main_bg": "#ffffff",
                "secondary_bg": "#f5f5f5",
                "tertiary_bg": "#e8e8e8",
                "text_color": "#000000",
                "secondary_text": "#666666",
                "accent_color": "#0078d4",
                "accent_hover": "#106ebe",
                "border_color": "#d0d0d0",
                "success_color": "#107c10",
                "warning_color": "#ff8c00",
                "error_color": "#d83b01",
                "table_bg": "#ffffff",
                "table_header_bg": "#f0f0f0",
                "table_alternate_bg": "#f9f9f9",
                "button_bg": "#0078d4",
                "button_hover": "#106ebe",
                "input_bg": "#ffffff",
                "input_border": "#d0d0d0",
                "scrollbar_bg": "#f0f0f0",
                "scrollbar_handle": "#c0c0c0",
                "highlight_bg": "#e3f2fd",
                "shadow": "rgba(0, 0, 0, 0.1)"
            },
            "blue": {
                "name": "💙 Синяя",
                "main_bg": "#0d1117",
                "secondary_bg": "#161b22",
                "tertiary_bg": "#21262d",
                "text_color": "#c9d1d9",
                "secondary_text": "#8b949e",
                "accent_color": "#58a6ff",
                "accent_hover": "#79c0ff",
                "border_color": "#30363d",
                "success_color": "#3fb950",
                "warning_color": "#d29922",
                "error_color": "#f85149",
                "table_bg": "#161b22",
                "table_header_bg": "#21262d",
                "table_alternate_bg": "#1c2128",
                "button_bg": "#238636",
                "button_hover": "#2ea043",
                "input_bg": "#0d1117",
                "input_border": "#30363d",
                "scrollbar_bg": "#161b22",
                "scrollbar_handle": "#30363d",
                "highlight_bg": "#1c3a5e",
                "shadow": "rgba(0, 0, 0, 0.4)"
            },
            "green": {
                "name": "💚 Зелёная",
                "main_bg": "#0f1419",
                "secondary_bg": "#1a1f2e",
                "tertiary_bg": "#252b3a",
                "text_color": "#d4edda",
                "secondary_text": "#a8d5ba",
                "accent_color": "#28a745",
                "accent_hover": "#34ce57",
                "border_color": "#2d3e3d",
                "success_color": "#28a745",
                "warning_color": "#ffc107",
                "error_color": "#dc3545",
                "table_bg": "#1a1f2e",
                "table_header_bg": "#252b3a",
                "table_alternate_bg": "#1f2532",
                "button_bg": "#28a745",
                "button_hover": "#34ce57",
                "input_bg": "#0f1419",
                "input_border": "#2d3e3d",
                "scrollbar_bg": "#1a1f2e",
                "scrollbar_handle": "#2d3e3d",
                "highlight_bg": "#1e3a2e",
                "shadow": "rgba(0, 0, 0, 0.4)"
            },
            "purple": {
                "name": "💜 Фиолетовая",
                "main_bg": "#1a0d2e",
                "secondary_bg": "#25143e",
                "tertiary_bg": "#2f1a4e",
                "text_color": "#e9d5ff",
                "secondary_text": "#c4b5fd",
                "accent_color": "#a855f7",
                "accent_hover": "#c084fc",
                "border_color": "#3b2a4e",
                "success_color": "#10b981",
                "warning_color": "#f59e0b",
                "error_color": "#ef4444",
                "table_bg": "#25143e",
                "table_header_bg": "#2f1a4e",
                "table_alternate_bg": "#2a1644",
                "button_bg": "#a855f7",
                "button_hover": "#c084fc",
                "input_bg": "#1a0d2e",
                "input_border": "#3b2a4e",
                "scrollbar_bg": "#25143e",
                "scrollbar_handle": "#3b2a4e",
                "highlight_bg": "#4c1d5e",
                "shadow": "rgba(0, 0, 0, 0.4)"
            },
            "orange": {
                "name": "🧡 Оранжевая",
                "main_bg": "#1f1a0f",
                "secondary_bg": "#2d2414",
                "tertiary_bg": "#3b2e19",
                "text_color": "#ffe5d4",
                "secondary_text": "#ffd4b3",
                "accent_color": "#ff8c42",
                "accent_hover": "#ffa366",
                "border_color": "#4a3d2e",
                "success_color": "#4caf50",
                "warning_color": "#ff9800",
                "error_color": "#f44336",
                "table_bg": "#2d2414",
                "table_header_bg": "#3b2e19",
                "table_alternate_bg": "#2a2116",
                "button_bg": "#ff8c42",
                "button_hover": "#ffa366",
                "input_bg": "#1f1a0f",
                "input_border": "#4a3d2e",
                "scrollbar_bg": "#2d2414",
                "scrollbar_handle": "#4a3d2e",
                "highlight_bg": "#5e3d1e",
                "shadow": "rgba(0, 0, 0, 0.4)"
            },
            "red": {
                "name": "❤ Красная",
                "main_bg": "#1f0f0f",
                "secondary_bg": "#2d1414",
                "tertiary_bg": "#3b1919",
                "text_color": "#ffe5e5",
                "secondary_text": "#ffcccc",
                "accent_color": "#e63946",
                "accent_hover": "#ff4757",
                "border_color": "#4a2e2e",
                "success_color": "#4caf50",
                "warning_color": "#ff9800",
                "error_color": "#e63946",
                "table_bg": "#2d1414",
                "table_header_bg": "#3b1919",
                "table_alternate_bg": "#2a1111",
                "button_bg": "#e63946",
                "button_hover": "#ff4757",
                "input_bg": "#1f0f0f",
                "input_border": "#4a2e2e",
                "scrollbar_bg": "#2d1414",
                "scrollbar_handle": "#4a2e2e",
                "highlight_bg": "#5e1e1e",
                "shadow": "rgba(0, 0, 0, 0.4)"
            },
            "cyber": {
                "name": "🤖 Кибер",
                "main_bg": "#0a0e27",
                "secondary_bg": "#0f1629",
                "tertiary_bg": "#141b2b",
                "text_color": "#00ff88",
                "secondary_text": "#00cc6a",
                "accent_color": "#00ff88",
                "accent_hover": "#33ffaa",
                "border_color": "#1a2332",
                "success_color": "#00ff88",
                "warning_color": "#ffaa00",
                "error_color": "#ff0044",
                "table_bg": "#0f1629",
                "table_header_bg": "#141b2b",
                "table_alternate_bg": "#0d1325",
                "button_bg": "#00ff88",
                "button_hover": "#33ffaa",
                "input_bg": "#0a0e27",
                "input_border": "#1a2332",
                "scrollbar_bg": "#0f1629",
                "scrollbar_handle": "#1a2332",
                "highlight_bg": "#002211",
                "shadow": "rgba(0, 255, 136, 0.2)"
            },
            "sigur": {
                "name": "🔐 SIGUR",
                "main_bg": "#1a2332",
                "secondary_bg": "#243447",
                "tertiary_bg": "#2d4059",
                "text_color": "#e8f4f8",
                "secondary_text": "#a8c5d1",
                "accent_color": "#0066cc",
                "accent_hover": "#0080ff",
                "border_color": "#3a4d66",
                "success_color": "#00b359",
                "warning_color": "#ff9900",
                "error_color": "#e63946",
                "table_bg": "#243447",
                "table_header_bg": "#2d4059",
                "table_alternate_bg": "#1f2e3f",
                "button_bg": "#0066cc",
                "button_hover": "#0080ff",
                "input_bg": "#1a2332",
                "input_border": "#3a4d66",
                "scrollbar_bg": "#243447",
                "scrollbar_handle": "#3a4d66",
                "highlight_bg": "#003d7a",
                "shadow": "rgba(0, 102, 204, 0.3)"
            }
        }
    
    def get_current_theme(self):
        """Возвращает текущую тему"""
        return self.themes[self.current_theme]
    
    def set_theme(self, theme_name):
        """Устанавливает тему"""
        if theme_name in self.themes:
            self.current_theme = theme_name
            self.theme_changed.emit(self.themes[theme_name])
            return True
        return False
    
    def get_theme_names(self):
        """Возвращает список доступных тем"""
        return list(self.themes.keys())
    
    def get_theme_by_name(self, theme_name):
        """Возвращает тему по имени"""
        return self.themes.get(theme_name)
    
    def get_theme_list(self):
        """Возвращает список тем с их названиями"""
        return [(key, self.themes[key]['name']) for key in self.themes.keys()]
    
    def generate_stylesheet(self, theme=None):
        """Генерирует CSS стили для темы"""
        if theme is None:
            theme = self.get_current_theme()
        
        return f"""
        QMainWindow {{
            background-color: {theme['main_bg']};
            color: {theme['text_color']};
        }}
        
        QWidget {{
            background-color: {theme['main_bg']};
            color: {theme['text_color']};
            font-family: 'Segoe UI', Arial, sans-serif;
            font-size: 10pt;
        }}
        
        QPushButton {{
            background-color: {theme['button_bg']};
            color: white;
            border: 1px solid {theme['button_bg']};
            border-radius: 4px;
            padding: 4px 12px;
            font-weight: 500;
            min-height: 24px;
            max-height: 28px;
            font-size: 9pt;
        }}
        
        QPushButton:hover {{
            background-color: {theme['button_hover']};
            border-color: {theme['button_hover']};
        }}
        
        QPushButton:pressed {{
            background-color: {theme['accent_hover']};
            border-color: {theme['accent_hover']};
        }}
        
        QPushButton:disabled {{
            background-color: {theme['tertiary_bg']};
            color: {theme['secondary_text']};
            border-color: {theme['border_color']};
            opacity: 0.6;
        }}
        
        QLineEdit {{
            background-color: {theme['input_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['input_border']};
            border-radius: 4px;
            padding: 6px 10px;
            selection-background-color: {theme['accent_color']};
            selection-color: white;
            font-size: 10pt;
            min-height: 28px;
        }}
        
        QLineEdit:focus {{
            border: 2px solid {theme['accent_color']};
            background-color: {theme['input_bg']};
        }}
        
        QTextEdit, QPlainTextEdit {{
            background-color: {theme['input_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['input_border']};
            border-radius: 4px;
            padding: 6px 10px;
            selection-background-color: {theme['accent_color']};
            selection-color: white;
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 10pt;
        }}
        
        QTextEdit:focus, QPlainTextEdit:focus {{
            border: 2px solid {theme['accent_color']};
            background-color: {theme['input_bg']};
        }}
        
        QTableWidget {{
            background-color: {theme['table_bg']};
            alternate-background-color: {theme['table_alternate_bg']};
            gridline-color: {theme['border_color']};
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            selection-background-color: {theme['highlight_bg']};
        }}
        
        QTableWidget::item {{
            padding: 6px 10px;
            border: none;
            font-size: 10pt;
        }}
        
        QTableWidget::item:selected {{
            background-color: {theme['highlight_bg']};
            color: white;
        }}
        
        QTableWidget::item:hover {{
            background-color: {theme['tertiary_bg']};
        }}
        
        QHeaderView::section {{
            background-color: {theme['table_header_bg']};
            color: {theme['text_color']};
            padding: 8px 12px;
            border: none;
            border-bottom: 2px solid {theme['accent_color']};
            border-right: 1px solid {theme['border_color']};
            font-weight: 600;
            font-size: 10pt;
        }}
        
        QHeaderView::section:first {{
            border-top-left-radius: 4px;
        }}
        
        QHeaderView::section:last {{
            border-top-right-radius: 4px;
            border-right: none;
        }}
        
        QGroupBox {{
            font-weight: 600;
            font-size: 11pt;
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            margin-top: 12px;
            padding-top: 14px;
            background-color: {theme['secondary_bg']};
        }}
        
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 2px 8px 2px 8px;
            color: {theme['accent_color']};
            background-color: {theme['main_bg']};
            border-radius: 2px;
            font-weight: 600;
        }}
        
        QProgressBar {{
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            text-align: center;
            background-color: {theme['secondary_bg']};
            height: 24px;
            font-weight: 500;
            font-size: 10pt;
        }}
        
        QProgressBar::chunk {{
            background-color: {theme['accent_color']};
            border-radius: 3px;
        }}
        
        QComboBox {{
            background-color: {theme['input_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['input_border']};
            border-radius: 4px;
            padding: 6px 10px;
            min-height: 28px;
            font-size: 10pt;
        }}
        
        QComboBox:hover {{
            border: 1px solid {theme['accent_color']};
        }}
        
        QComboBox:focus {{
            border: 2px solid {theme['accent_color']};
        }}
        
        QComboBox::drop-down {{
            border: none;
            width: 25px;
            border-left: 1px solid {theme['border_color']};
        }}
        
        QComboBox::down-arrow {{
            image: none;
            border-left: 4px solid transparent;
            border-right: 4px solid transparent;
            border-top: 5px solid {theme['secondary_text']};
            width: 0;
            height: 0;
        }}
        
        QComboBox QAbstractItemView {{
            background-color: {theme['secondary_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['accent_color']};
            border-radius: 4px;
            selection-background-color: {theme['highlight_bg']};
            selection-color: white;
            font-size: 10pt;
        }}
        
        QCheckBox {{
            spacing: 5px;
        }}
        
        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            border: 2px solid {theme['border_color']};
            border-radius: 4px;
            background-color: {theme['input_bg']};
        }}
        
        QCheckBox::indicator:hover {{
            border-color: {theme['accent_color']};
        }}
        
        QCheckBox::indicator:checked {{
            background-color: {theme['accent_color']};
            border-color: {theme['accent_color']};
        }}
        
        QCheckBox::indicator:checked::after {{
            content: "✓";
            color: white;
            font-weight: bold;
            font-size: 12pt;
        }}
        
        QTabWidget::pane {{
            border: 1px solid {theme['border_color']};
            background-color: {theme['main_bg']};
            border-radius: 4px;
            top: -1px;
        }}
        
        QTabBar::tab {{
            background-color: {theme['secondary_bg']};
            color: {theme['secondary_text']};
            padding: 8px 16px;
            margin-right: 2px;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            border: 1px solid transparent;
            border-bottom: none;
            font-weight: 500;
            font-size: 10pt;
        }}
        
        QTabBar::tab:selected {{
            background-color: {theme['main_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['border_color']};
            border-bottom: 2px solid {theme['accent_color']};
            font-weight: 600;
        }}
        
        QTabBar::tab:hover:!selected {{
            background-color: {theme['tertiary_bg']};
            color: {theme['text_color']};
        }}
        
        QScrollBar:vertical {{
            background-color: {theme['scrollbar_bg']};
            width: 14px;
            border-radius: 7px;
            margin: 0;
        }}
        
        QScrollBar::handle:vertical {{
            background-color: {theme['scrollbar_handle']};
            border-radius: 7px;
            min-height: 30px;
            margin: 2px;
        }}
        
        QScrollBar::handle:vertical:hover {{
            background-color: {theme['accent_color']};
        }}
        
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        
        QScrollBar:horizontal {{
            background-color: {theme['scrollbar_bg']};
            height: 14px;
            border-radius: 7px;
            margin: 0;
        }}
        
        QScrollBar::handle:horizontal {{
            background-color: {theme['scrollbar_handle']};
            border-radius: 7px;
            min-width: 30px;
            margin: 2px;
        }}
        
        QScrollBar::handle:horizontal:hover {{
            background-color: {theme['accent_color']};
        }}
        
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}
        
        QLabel {{
            color: {theme['text_color']};
            font-size: 10pt;
            font-weight: 400;
        }}
        
        QSplitter::handle {{
            background-color: {theme['border_color']};
        }}
        
        QSplitter::handle:horizontal {{
            width: 2px;
        }}
        
        QSplitter::handle:vertical {{
            height: 2px;
        }}
        
        QMenu {{
            background-color: {theme['secondary_bg']};
            color: {theme['text_color']};
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            padding: 4px;
        }}
        
        QMenu::item {{
            padding: 8px 20px;
            border-radius: 3px;
            font-size: 10pt;
        }}
        
        QMenu::item:selected {{
            background-color: {theme['highlight_bg']};
            color: white;
        }}
        
        QStatusBar {{
            background-color: {theme['secondary_bg']};
            color: {theme['secondary_text']};
            border-top: 1px solid {theme['border_color']};
            padding: 4px;
            font-size: 9pt;
        }}
        
        QDialog {{
            background-color: {theme['main_bg']};
            color: {theme['text_color']};
        }}
        
        QMessageBox {{
            background-color: {theme['main_bg']};
            color: {theme['text_color']};
        }}
        
        QMessageBox QLabel {{
            color: {theme['text_color']};
        }}
        
        QMessageBox QPushButton {{
            min-width: 90px;
            min-height: 32px;
        }}
        
        QTreeWidget {{
            background-color: {theme['table_bg']};
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            font-size: 10pt;
        }}
        
        QTreeWidget::item {{
            padding: 4px;
            border-radius: 2px;
        }}
        
        QTreeWidget::item:selected {{
            background-color: {theme['highlight_bg']};
            color: white;
        }}
        
        QTreeWidget::item:hover {{
            background-color: {theme['tertiary_bg']};
        }}
        
        QListWidget {{
            background-color: {theme['table_bg']};
            border: 1px solid {theme['border_color']};
            border-radius: 4px;
            font-size: 10pt;
        }}
        
        QListWidget::item {{
            padding: 6px;
            border-radius: 2px;
        }}
        
        QListWidget::item:selected {{
            background-color: {theme['highlight_bg']};
            color: white;
        }}
        
        QListWidget::item:hover {{
            background-color: {theme['tertiary_bg']};
        }}
        
        QCheckBox::indicator {{
            border-radius: 3px;
        }}
        
        QCheckBox::indicator:checked {{
            background-color: {theme['accent_color']};
        }}
        """


# Глобальный экземпляр менеджера тем
_theme_manager = None

def get_theme_manager():
    """Получает глобальный экземпляр менеджера тем"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager