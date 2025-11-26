"""Мониторинг логов в реальном времени"""
import os
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QComboBox, QCheckBox, QGroupBox, QMessageBox,
    QFileDialog, QSpinBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QTextCharFormat, QColor

from sigur_app.constants import TARGET_DIR, ENCODINGS
from sigur_app.themes import get_theme_manager


class LogMonitorThread(QThread):
    """Поток для мониторинга изменений в логах"""
    new_line = pyqtSignal(str, str)  # строка, уровень
    error = pyqtSignal(str)
    
    def __init__(self, file_path, last_position=0):
        super().__init__()
        self.file_path = file_path
        self.last_position = last_position
        self.running = True
        
    def run(self):
        """Читает новые строки из файла"""
        try:
            if not os.path.exists(self.file_path):
                self.error.emit(f"Файл не найден: {self.file_path}")
                return
                
            # Пробуем разные кодировки
            encoding = None
            for enc in ENCODINGS:
                try:
                    with open(self.file_path, 'r', encoding=enc) as f:
                        f.read(1)
                    encoding = enc
                    break
                except (UnicodeDecodeError, UnicodeError):
                    continue
                    
            if encoding is None:
                encoding = 'utf-8'
            
            while self.running:
                try:
                    with open(self.file_path, 'r', encoding=encoding, errors='ignore') as f:
                        f.seek(self.last_position)
                        new_lines = f.readlines()
                        
                        if new_lines:
                            for line in new_lines:
                                line = line.rstrip('\n\r')
                                if line:
                                    # Определяем уровень логирования
                                    level = self.detect_log_level(line)
                                    self.new_line.emit(line, level)
                                    
                            # Обновляем позицию
                            self.last_position = f.tell()
                            
                    time.sleep(0.5)  # Проверяем каждые 0.5 секунды
                    
                except Exception as e:
                    self.error.emit(f"Ошибка чтения: {e}")
                    time.sleep(1)
                    
        except Exception as e:
            self.error.emit(f"Критическая ошибка: {e}")
    
    def detect_log_level(self, line):
        """Определяет уровень логирования по строке"""
        line_upper = line.upper()
        if any(word in line_upper for word in ['ERROR', 'ERR', 'EXCEPTION', 'FATAL', 'CRITICAL']):
            return 'ERROR'
        elif any(word in line_upper for word in ['WARN', 'WARNING']):
            return 'WARNING'
        elif any(word in line_upper for word in ['INFO', 'INFORMATION']):
            return 'INFO'
        elif any(word in line_upper for word in ['DEBUG', 'TRACE']):
            return 'DEBUG'
        return 'INFO'
    
    def stop(self):
        """Останавливает мониторинг"""
        self.running = False


class LogMonitorDialog(QDialog):
    """Диалог мониторинга логов в реальном времени"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Мониторинг логов в реальном времени")
        self.resize(1200, 800)
        self.setMinimumSize(900, 600)
        
        self.theme_manager = get_theme_manager()
        self.monitor_thread = None
        self.monitored_file = None
        self.last_position = 0
        self.max_lines = 1000
        
        # Форматы для разных уровней
        self.formats = {
            'ERROR': QTextCharFormat(),
            'WARNING': QTextCharFormat(),
            'INFO': QTextCharFormat(),
            'DEBUG': QTextCharFormat()
        }
        theme = self.theme_manager.get_current_theme()
        self.formats['ERROR'].setForeground(QColor(theme['error_color']))
        self.formats['WARNING'].setForeground(QColor(theme['warning_color']))
        self.formats['INFO'].setForeground(QColor(theme['success_color']))
        self.formats['DEBUG'].setForeground(QColor(theme['secondary_text']))
        
        self.setup_ui()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Панель управления
        controls = QHBoxLayout()
        
        # Выбор файла
        controls.addWidget(QLabel("Файл:"))
        self.file_label = QLabel("Не выбран")
        self.file_label.setStyleSheet("padding: 5px; background-color: #2d2d2d; border-radius: 3px;")
        controls.addWidget(self.file_label, 1)
        
        select_btn = QPushButton("Выбрать файл")
        select_btn.clicked.connect(self.select_file)
        controls.addWidget(select_btn)
        
        # Кнопки управления
        self.start_btn = QPushButton("▶ Начать мониторинг")
        self.start_btn.clicked.connect(self.start_monitoring)
        self.start_btn.setEnabled(False)
        controls.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ Остановить")
        self.stop_btn.clicked.connect(self.stop_monitoring)
        self.stop_btn.setEnabled(False)
        controls.addWidget(self.stop_btn)
        
        clear_btn = QPushButton("Очистить")
        clear_btn.clicked.connect(self.clear_log)
        controls.addWidget(clear_btn)
        
        save_btn = QPushButton("Сохранить лог")
        save_btn.clicked.connect(self.save_log)
        controls.addWidget(save_btn)
        
        layout.addLayout(controls)
        
        # Фильтры
        filters_group = QGroupBox("Фильтры")
        filters_layout = QHBoxLayout()
        
        self.filter_error = QCheckBox("ERROR")
        self.filter_error.setChecked(True)
        filters_layout.addWidget(self.filter_error)
        
        self.filter_warning = QCheckBox("WARNING")
        self.filter_warning.setChecked(True)
        filters_layout.addWidget(self.filter_warning)
        
        self.filter_info = QCheckBox("INFO")
        self.filter_info.setChecked(True)
        filters_layout.addWidget(self.filter_info)
        
        self.filter_debug = QCheckBox("DEBUG")
        self.filter_debug.setChecked(False)
        filters_layout.addWidget(self.filter_debug)
        
        filters_layout.addStretch()
        
        filters_layout.addWidget(QLabel("Макс. строк:"))
        self.max_lines_spin = QSpinBox()
        self.max_lines_spin.setRange(100, 10000)
        self.max_lines_spin.setValue(1000)
        self.max_lines_spin.valueChanged.connect(self.on_max_lines_changed)
        filters_layout.addWidget(self.max_lines_spin)
        
        filters_group.setLayout(filters_layout)
        layout.addWidget(filters_group)
        
        # Область вывода логов
        self.log_output = QTextEdit()
        self.log_output.setFont(QFont("Consolas", 9))
        self.log_output.setReadOnly(True)
        self.log_output.setStyleSheet("background-color: #0d1117; color: #c9d1d9;")
        layout.addWidget(self.log_output, 1)
        
        # Статус
        self.status_label = QLabel("Готов к работе")
        layout.addWidget(self.status_label)
        
    def select_file(self):
        """Выбор файла для мониторинга"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Выберите файл лога",
            TARGET_DIR,
            "Лог файлы (*.log *.txt);;Все файлы (*.*)"
        )
        
        if file_path:
            self.monitored_file = file_path
            self.file_label.setText(os.path.basename(file_path))
            self.last_position = 0
            
            # Определяем начальную позицию (конец файла)
            try:
                self.last_position = os.path.getsize(file_path)
            except:
                self.last_position = 0
                
            self.start_btn.setEnabled(True)
            self.status_label.setText(f"Файл выбран: {os.path.basename(file_path)}")
            
    def start_monitoring(self):
        """Запуск мониторинга"""
        if not self.monitored_file:
            QMessageBox.warning(self, "Ошибка", "Выберите файл для мониторинга")
            return
            
        if not os.path.exists(self.monitored_file):
            QMessageBox.warning(self, "Ошибка", "Файл не найден")
            return
            
        self.monitor_thread = LogMonitorThread(self.monitored_file, self.last_position)
        self.monitor_thread.new_line.connect(self.on_new_line)
        self.monitor_thread.error.connect(self.on_error)
        self.monitor_thread.start()
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("Мониторинг активен...")
        
    def stop_monitoring(self):
        """Остановка мониторинга"""
        if self.monitor_thread:
            self.monitor_thread.stop()
            self.monitor_thread.wait()
            self.monitor_thread = None
            
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Мониторинг остановлен")
        
    def on_new_line(self, line, level):
        """Обработка новой строки лога"""
        # Проверяем фильтры
        if level == 'ERROR' and not self.filter_error.isChecked():
            return
        if level == 'WARNING' and not self.filter_warning.isChecked():
            return
        if level == 'INFO' and not self.filter_info.isChecked():
            return
        if level == 'DEBUG' and not self.filter_debug.isChecked():
            return
            
        # Добавляем строку с форматированием
        cursor = self.log_output.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        
        # Применяем формат
        cursor.setCharFormat(self.formats.get(level, self.formats['INFO']))
        
        # Добавляем временную метку
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_line = f"[{timestamp}] [{level}] {line}\n"
        cursor.insertText(formatted_line)
        
        # Ограничиваем количество строк
        self.limit_lines()
        
        # Прокручиваем вниз
        self.log_output.verticalScrollBar().setValue(
            self.log_output.verticalScrollBar().maximum()
        )
        
    def limit_lines(self):
        """Ограничивает количество строк в выводе"""
        text = self.log_output.toPlainText()
        lines = text.split('\n')
        
        if len(lines) > self.max_lines:
            # Удаляем старые строки
            new_text = '\n'.join(lines[-self.max_lines:])
            self.log_output.setPlainText(new_text)
            
    def on_max_lines_changed(self, value):
        """Изменение максимального количества строк"""
        self.max_lines = value
        self.limit_lines()
        
    def on_error(self, error_msg):
        """Обработка ошибок"""
        self.status_label.setText(f"Ошибка: {error_msg}")
        QMessageBox.warning(self, "Ошибка мониторинга", error_msg)
        
    def clear_log(self):
        """Очистка вывода"""
        self.log_output.clear()
        
    def save_log(self):
        """Сохранение лога в файл"""
        if not self.log_output.toPlainText():
            QMessageBox.warning(self, "Ошибка", "Нет данных для сохранения")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить лог",
            f"log_monitor_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Текстовые файлы (*.txt);;Все файлы (*.*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(self.log_output.toPlainText())
                QMessageBox.information(self, "Готово", f"Лог сохранён:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
                
    def closeEvent(self, event):
        """Остановка мониторинга при закрытии"""
        self.stop_monitoring()
        event.accept()

