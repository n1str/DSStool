"""Диалог настроек приложения"""
import os
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QFileDialog, QMessageBox, QGroupBox, QPushButton,
    QComboBox, QGridLayout, QFrame
)
from PyQt6.QtCore import Qt

from sigur_app.settings import get_settings
from sigur_app.themes import get_theme_manager


class SettingsDialog(QDialog):
    """Диалог настроек приложения"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки приложения")
        self.resize(800, 600)
        self.setMinimumSize(700, 500)
        
        self.settings = get_settings()
        self.theme_manager = get_theme_manager()
        self.setup_ui()
        self.load_settings()
        self.apply_theme()
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Путь к SIGUR
        sigur_group = QGroupBox("Путь к установке SIGUR Access Management")
        sigur_layout = QVBoxLayout()
        
        sigur_layout.addWidget(QLabel("Укажите путь к директории установки SIGUR Access Management:"))
        
        path_layout = QHBoxLayout()
        self.sigur_path_input = QLineEdit()
        self.sigur_path_input.setPlaceholderText("C:\\Program Files (x86)\\SIGUR Access Management")
        path_layout.addWidget(self.sigur_path_input, 1)
        
        browse_btn = QPushButton("Обзор...")
        browse_btn.clicked.connect(self.browse_sigur_path)
        path_layout.addWidget(browse_btn)
        
        auto_detect_btn = QPushButton("🔍 Автоопределение")
        auto_detect_btn.clicked.connect(self.auto_detect_path)
        path_layout.addWidget(auto_detect_btn)
        
        sigur_layout.addLayout(path_layout)
        
        # Информация о текущем пути
        self.path_status_label = QLabel()
        self.path_status_label.setWordWrap(True)
        sigur_layout.addWidget(self.path_status_label)
        
        sigur_group.setLayout(sigur_layout)
        layout.addWidget(sigur_group)
        
        # Директория бэкапов
        backup_group = QGroupBox("Директория для резервных копий")
        backup_layout = QHBoxLayout()
        
        self.backup_dir_input = QLineEdit()
        backup_layout.addWidget(self.backup_dir_input, 1)
        
        backup_browse_btn = QPushButton("Обзор...")
        backup_browse_btn.clicked.connect(self.browse_backup_dir)
        backup_layout.addWidget(backup_browse_btn)
        
        backup_group.setLayout(backup_layout)
        layout.addWidget(backup_group)
        
        # Выбор темы
        theme_group = QGroupBox("Внешний вид")
        theme_layout = QVBoxLayout()
        
        theme_layout.addWidget(QLabel("Выберите тему оформления:"))
        
        theme_select_layout = QHBoxLayout()
        self.theme_combo = QComboBox()
        self.theme_combo.currentIndexChanged.connect(self.on_theme_changed)
        theme_select_layout.addWidget(QLabel("Тема:"))
        theme_select_layout.addWidget(self.theme_combo, 1)
        theme_layout.addLayout(theme_select_layout)
        
        # Предпросмотр тем
        preview_label = QLabel("Предпросмотр тем:")
        preview_label.setStyleSheet("font-weight: 600; margin-top: 10px;")
        theme_layout.addWidget(preview_label)
        
        # Сетка с предпросмотром тем
        preview_grid = QGridLayout()
        self.theme_previews = {}
        
        theme_list = self.theme_manager.get_theme_list()
        row = 0
        col = 0
        max_cols = 4
        
        for theme_key, theme_name in theme_list:
            preview_frame = QFrame()
            preview_frame.setFrameShape(QFrame.Shape.Box)
            preview_frame.setFixedSize(120, 80)
            preview_frame.setCursor(Qt.CursorShape.PointingHandCursor)
            # Используем замыкание для правильной работы lambda
            def make_click_handler(key):
                return lambda event: self.select_theme_preview(key)
            preview_frame.mousePressEvent = make_click_handler(theme_key)
            
            preview_layout = QVBoxLayout(preview_frame)
            preview_layout.setContentsMargins(5, 5, 5, 5)
            
            # Цветные квадраты для предпросмотра
            color_box = QFrame()
            color_box.setFixedHeight(40)
            theme_data = self.theme_manager.get_theme_by_name(theme_key)
            if theme_data:
                color_box.setStyleSheet(f"background-color: {theme_data['accent_color']}; border-radius: 4px;")
            preview_layout.addWidget(color_box)
            
            name_label = QLabel(theme_name)
            name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_label.setStyleSheet("font-size: 9pt; font-weight: 500;")
            preview_layout.addWidget(name_label)
            
            self.theme_previews[theme_key] = preview_frame
            preview_grid.addWidget(preview_frame, row, col)
            
            col += 1
            if col >= max_cols:
                col = 0
                row += 1
        
        theme_layout.addLayout(preview_grid)
        theme_group.setLayout(theme_layout)
        layout.addWidget(theme_group)
        
        # Кнопки
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        save_btn = QPushButton("💾 Сохранить")
        save_btn.clicked.connect(self.save_settings)
        buttons_layout.addWidget(save_btn)
        
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons_layout.addWidget(cancel_btn)
        
        layout.addLayout(buttons_layout)
        
    def load_settings(self):
        """Загружает настройки в форму"""
        sigur_path = self.settings.get_sigur_path()
        self.sigur_path_input.setText(sigur_path)
        self.check_path_status(sigur_path)
        
        backup_dir = self.settings.get('backup_dir', '')
        self.backup_dir_input.setText(backup_dir)
        
        # Загружаем темы в комбобокс
        theme_list = self.theme_manager.get_theme_list()
        for theme_key, theme_name in theme_list:
            self.theme_combo.addItem(theme_name, theme_key)
        
        # Устанавливаем текущую тему
        current_theme = self.settings.get_theme()
        index = self.theme_combo.findData(current_theme)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
        
        self.update_theme_previews()
        
    def check_path_status(self, path):
        """Проверяет статус пути и обновляет метку"""
        if not path:
            self.path_status_label.setText("⚠ Путь не указан")
            self.path_status_label.setStyleSheet("color: #ffd93d;")
            return
        
        if not os.path.exists(path):
            self.path_status_label.setText(f"❌ Путь не существует: {path}")
            self.path_status_label.setStyleSheet("color: #ff6b6b;")
            return
        
        # Проверяем наличие ключевых директорий
        server_dir = os.path.join(path, "server")
        web_dir = os.path.join(path, "web")
        
        missing = []
        if not os.path.exists(server_dir):
            missing.append("server")
        if not os.path.exists(web_dir):
            missing.append("web")
        
        if missing:
            self.path_status_label.setText(
                f"⚠ Путь найден, но отсутствуют директории: {', '.join(missing)}"
            )
            self.path_status_label.setStyleSheet("color: #ffd93d;")
        else:
            self.path_status_label.setText(f"✓ Путь корректен: {path}")
            self.path_status_label.setStyleSheet("color: #6bcf7f;")
            
    def browse_sigur_path(self):
        """Выбор пути к SIGUR через диалог"""
        current_path = self.sigur_path_input.text()
        if not current_path or not os.path.exists(current_path):
            current_path = "C:\\"
        
        path = QFileDialog.getExistingDirectory(
            self,
            "Выберите директорию установки SIGUR Access Management",
            current_path
        )
        
        if path:
            self.sigur_path_input.setText(path)
            self.check_path_status(path)
            
    def auto_detect_path(self):
        """Автоматическое определение пути"""
        detected_path = self.settings.detect_sigur_path()
        if detected_path:
            self.sigur_path_input.setText(detected_path)
            self.check_path_status(detected_path)
            QMessageBox.information(
                self,
                "Автоопределение",
                f"Найден путь:\n{detected_path}\n\n"
                "Если это неверный путь, выберите его вручную."
            )
        else:
            QMessageBox.warning(
                self,
                "Автоопределение",
                "Не удалось автоматически определить путь к SIGUR Access Management.\n\n"
                "Пожалуйста, укажите путь вручную."
            )
            
    def browse_backup_dir(self):
        """Выбор директории для бэкапов"""
        current_path = self.backup_dir_input.text()
        if not current_path or not os.path.exists(current_path):
            current_path = str(Path(__file__).parent.parent / "backups")
        
        path = QFileDialog.getExistingDirectory(
            self,
            "Выберите директорию для резервных копий",
            current_path
        )
        
        if path:
            self.backup_dir_input.setText(path)
    
    def on_theme_changed(self):
        """Обработчик изменения темы"""
        theme_key = self.theme_combo.currentData()
        if theme_key:
            self.theme_manager.set_theme(theme_key)
            self.apply_theme()
            self.update_theme_previews()
    
    def select_theme_preview(self, theme_key):
        """Выбор темы через клик по предпросмотру"""
        index = self.theme_combo.findData(theme_key)
        if index >= 0:
            self.theme_combo.setCurrentIndex(index)
    
    def update_theme_previews(self):
        """Обновляет визуальное выделение выбранной темы"""
        current_theme = self.theme_combo.currentData()
        theme = self.theme_manager.get_current_theme()
        accent_color = theme.get('accent_color', '#0078d4')
        border_color = theme.get('border_color', '#444444')
        
        for theme_key, preview_frame in self.theme_previews.items():
            if theme_key == current_theme:
                preview_frame.setStyleSheet(f"border: 3px solid {accent_color}; border-radius: 4px;")
            else:
                preview_frame.setStyleSheet(f"border: 1px solid {border_color}; border-radius: 4px;")
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
            
    def save_settings(self):
        """Сохранение настроек"""
        sigur_path = self.sigur_path_input.text().strip()
        backup_dir = self.backup_dir_input.text().strip()
        
        # Проверка пути к SIGUR
        if not sigur_path:
            QMessageBox.warning(self, "Ошибка", "Укажите путь к установке SIGUR Access Management")
            return
        
        if not os.path.exists(sigur_path):
            reply = QMessageBox.question(
                self,
                "Подтверждение",
                f"Указанный путь не существует:\n{sigur_path}\n\n"
                "Всё равно сохранить?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        
        # Сохраняем настройки
        self.settings.set('sigur_path', sigur_path)
        self.settings.set('backup_dir', backup_dir)
        
        # Сохраняем выбранную тему
        theme_key = self.theme_combo.currentData()
        if theme_key:
            self.settings.set_theme(theme_key)
            self.theme_manager.set_theme(theme_key)
        
        QMessageBox.information(
            self,
            "Готово",
            "Настройки сохранены.\n\n"
            "⚠ ВНИМАНИЕ: Для применения изменений может потребоваться перезапуск приложения."
        )
        
        self.accept()

