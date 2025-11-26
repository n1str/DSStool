"""Управление сервисами Windows"""
import subprocess
import re
from datetime import datetime

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QLineEdit,
    QHeaderView, QAbstractItemView, QGroupBox, QTextEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QColor

from sigur_app.constants import TARGET_DIR
from sigur_app.themes import get_theme_manager


class ServiceRefreshThread(QThread):
    """Поток для обновления списка сервисов"""
    services_ready = pyqtSignal(list)
    error = pyqtSignal(str)
    
    def __init__(self, filter_text=""):
        super().__init__()
        self.filter_text = filter_text.lower()
        
    def run(self):
        """Получает список сервисов через sc query"""
        try:
            # Получаем список всех сервисов
            result = subprocess.run(
                ['sc', 'query', 'type=', 'service', 'state=', 'all'],
                capture_output=True,
                text=True,
                encoding='cp866',
                errors='ignore'
            )
            
            services = []
            current_service = {}
            
            for line in result.stdout.split('\n'):
                line = line.strip()
                
                # Начало нового сервиса
                if line.startswith('SERVICE_NAME:'):
                    if current_service:
                        if not self.filter_text or self.filter_text in current_service.get('name', '').lower():
                            services.append(current_service)
                    current_service = {'name': line.split(':', 1)[1].strip()}
                    
                elif line.startswith('DISPLAY_NAME:'):
                    current_service['display_name'] = line.split(':', 1)[1].strip()
                    
                elif line.startswith('STATE:'):
                    state_part = line.split(':', 1)[1].strip()
                    # Извлекаем состояние (например, "1  RUNNING" -> "RUNNING")
                    state_match = re.search(r'(\d+)\s+(\w+)', state_part)
                    if state_match:
                        current_service['state'] = state_match.group(2)
                        current_service['state_code'] = state_match.group(1)
                    else:
                        current_service['state'] = state_part
                        
                elif line.startswith('PID:'):
                    pid_part = line.split(':', 1)[1].strip()
                    current_service['pid'] = pid_part if pid_part else "N/A"
                    
            # Добавляем последний сервис
            if current_service:
                if not self.filter_text or self.filter_text in current_service.get('name', '').lower():
                    services.append(current_service)
            
            # Сортируем по имени
            services.sort(key=lambda x: x.get('display_name', x.get('name', '')))
            self.services_ready.emit(services)
            
        except Exception as e:
            self.error.emit(f"Ошибка получения списка сервисов: {e}")


class ServiceManagerDialog(QDialog):
    """Диалог управления сервисами Windows"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Управление сервисами Windows")
        self.resize(1400, 800)
        self.setMinimumSize(1000, 600)
        
        self.theme_manager = get_theme_manager()
        self.selected_service = None
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_services)
        self.auto_refresh = False
        
        self.setup_ui()
        self.apply_theme()
        self.refresh_services()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Панель управления
        controls = QHBoxLayout()
        
        # Поиск
        controls.addWidget(QLabel("Поиск:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Фильтр по имени сервиса...")
        self.search_input.textChanged.connect(self.on_search_changed)
        controls.addWidget(self.search_input, 1)
        
        # Кнопки
        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self.refresh_services)
        controls.addWidget(refresh_btn)
        
        self.auto_refresh_btn = QPushButton("Автообновление: ВЫКЛ")
        self.auto_refresh_btn.clicked.connect(self.toggle_auto_refresh)
        controls.addWidget(self.auto_refresh_btn)
        
        layout.addLayout(controls)
        
        # Таблица сервисов
        self.services_table = QTableWidget()
        self.services_table.setColumnCount(4)
        self.services_table.setHorizontalHeaderLabels(["Имя сервиса", "Отображаемое имя", "Состояние", "PID"])
        self.services_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.services_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.services_table.itemSelectionChanged.connect(self.on_service_selected)
        self.services_table.setAlternatingRowColors(True)
        self.services_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #21262d;
                padding: 5px;
                border: none;
            }
        """)
        
        header = self.services_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        
        layout.addWidget(self.services_table, 1)
        
        # Панель управления выбранным сервисом
        service_controls_group = QGroupBox("Управление сервисом")
        service_controls_layout = QHBoxLayout()
        
        self.selected_label = QLabel("Выберите сервис из таблицы")
        service_controls_layout.addWidget(self.selected_label, 1)
        
        self.start_btn = QPushButton("▶ Запустить")
        self.start_btn.clicked.connect(self.start_service)
        self.start_btn.setEnabled(False)
        service_controls_layout.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ Остановить")
        self.stop_btn.clicked.connect(self.stop_service)
        self.stop_btn.setEnabled(False)
        service_controls_layout.addWidget(self.stop_btn)
        
        self.restart_btn = QPushButton("↻ Перезапустить")
        self.restart_btn.clicked.connect(self.restart_service)
        self.restart_btn.setEnabled(False)
        service_controls_layout.addWidget(self.restart_btn)
        
        self.status_btn = QPushButton("ℹ Статус")
        self.status_btn.clicked.connect(self.show_service_status)
        self.status_btn.setEnabled(False)
        service_controls_layout.addWidget(self.status_btn)
        
        service_controls_group.setLayout(service_controls_layout)
        layout.addWidget(service_controls_group)
        
        # Лог операций
        log_group = QGroupBox("Лог операций")
        log_layout = QVBoxLayout()
        
        self.log_output = QTextEdit()
        self.log_output.setFont(QFont("Consolas", 9))
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumHeight(150)
        self.log_output.setStyleSheet("background-color: #0d1117; color: #c9d1d9;")
        log_layout.addWidget(self.log_output)
        
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)
        
        # Статус
        self.status_label = QLabel("Готов")
        layout.addWidget(self.status_label)
        
    def on_search_changed(self, text):
        """Обработка изменения поискового запроса"""
        # Обновляем список с фильтром
        QTimer.singleShot(300, self.refresh_services)  # Задержка для избежания частых обновлений
        
    def refresh_services(self):
        """Обновление списка сервисов"""
        self.status_label.setText("Обновление списка сервисов...")
        self.services_table.setRowCount(0)
        
        filter_text = self.search_input.text()
        self.refresh_thread = ServiceRefreshThread(filter_text)
        self.refresh_thread.services_ready.connect(self.on_services_ready)
        self.refresh_thread.error.connect(self.on_error)
        self.refresh_thread.start()
        
    def on_services_ready(self, services):
        """Обработка полученного списка сервисов"""
        self.services_table.setRowCount(len(services))
        
        for row, service in enumerate(services):
            # Имя сервиса
            name_item = QTableWidgetItem(service.get('name', 'N/A'))
            name_item.setData(Qt.ItemDataRole.UserRole, service.get('name'))
            self.services_table.setItem(row, 0, name_item)
            
            # Отображаемое имя
            display_name = service.get('display_name', service.get('name', 'N/A'))
            display_item = QTableWidgetItem(display_name)
            self.services_table.setItem(row, 1, display_item)
            
            # Состояние
            state = service.get('state', 'UNKNOWN')
            state_item = QTableWidgetItem(state)
            
            # Цветовое выделение состояния
            if state == 'RUNNING':
                state_item.setForeground(QColor('#6bcf7f'))
            elif state == 'STOPPED':
                state_item.setForeground(QColor('#ff6b6b'))
            elif state == 'START_PENDING' or state == 'STOP_PENDING':
                state_item.setForeground(QColor('#ffd93d'))
            else:
                state_item.setForeground(QColor('#95a5a6'))
                
            self.services_table.setItem(row, 2, state_item)
            
            # PID
            pid_item = QTableWidgetItem(service.get('pid', 'N/A'))
            self.services_table.setItem(row, 3, pid_item)
            
        self.status_label.setText(f"Найдено сервисов: {len(services)}")
        
    def on_service_selected(self):
        """Обработка выбора сервиса"""
        selected_items = self.services_table.selectedItems()
        if selected_items:
            service_name = selected_items[0].data(Qt.ItemDataRole.UserRole)
            if service_name:
                self.selected_service = service_name
                display_name = selected_items[1].text()
                self.selected_label.setText(f"Выбран: {display_name} ({service_name})")
                
                # Определяем состояние для активации кнопок
                state_item = self.services_table.item(selected_items[0].row(), 2)
                state = state_item.text() if state_item else "UNKNOWN"
                
                self.start_btn.setEnabled(state != 'RUNNING')
                self.stop_btn.setEnabled(state == 'RUNNING')
                self.restart_btn.setEnabled(state == 'RUNNING')
                self.status_btn.setEnabled(True)
                
    def start_service(self):
        """Запуск сервиса"""
        if not self.selected_service:
            return
            
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Запустить сервис {self.selected_service}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.log(f"Запуск сервиса: {self.selected_service}")
            self.execute_service_command('start', self.selected_service)
            
    def stop_service(self):
        """Остановка сервиса"""
        if not self.selected_service:
            return
            
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Остановить сервис {self.selected_service}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.log(f"Остановка сервиса: {self.selected_service}")
            self.execute_service_command('stop', self.selected_service)
            
    def restart_service(self):
        """Перезапуск сервиса"""
        if not self.selected_service:
            return
            
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Перезапустить сервис {self.selected_service}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.log(f"Перезапуск сервиса: {self.selected_service}")
            # Сначала останавливаем, потом запускаем
            self.execute_service_command('stop', self.selected_service)
            # Запуск через 2 секунды
            QTimer.singleShot(2000, lambda: self.execute_service_command('start', self.selected_service))
            
    def show_service_status(self):
        """Показ детального статуса сервиса"""
        if not self.selected_service:
            return
            
        try:
            result = subprocess.run(
                ['sc', 'qc', self.selected_service],
                capture_output=True,
                text=True,
                encoding='cp866',
                errors='ignore'
            )
            
            result2 = subprocess.run(
                ['sc', 'query', self.selected_service],
                capture_output=True,
                text=True,
                encoding='cp866',
                errors='ignore'
            )
            
            status_text = f"=== Статус сервиса: {self.selected_service} ===\n\n"
            status_text += "Конфигурация:\n"
            status_text += result.stdout + "\n\n"
            status_text += "Текущее состояние:\n"
            status_text += result2.stdout
            
            # Показываем в отдельном диалоге
            dialog = QDialog(self)
            dialog.setWindowTitle(f"Статус сервиса: {self.selected_service}")
            dialog.resize(700, 500)
            dialog.setMinimumSize(600, 400)
            
            layout = QVBoxLayout(dialog)
            text_edit = QTextEdit()
            text_edit.setFont(QFont("Consolas", 9))
            text_edit.setReadOnly(True)
            text_edit.setPlainText(status_text)
            text_edit.setStyleSheet("background-color: #0d1117; color: #c9d1d9;")
            layout.addWidget(text_edit)
            
            close_btn = QPushButton("Закрыть")
            close_btn.clicked.connect(dialog.accept)
            layout.addWidget(close_btn)
            
            dialog.exec()
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось получить статус:\n{e}")
            
    def execute_service_command(self, command, service_name):
        """Выполнение команды управления сервисом"""
        try:
            # Используем sc для управления сервисом
            result = subprocess.run(
                ['sc', command, service_name],
                capture_output=True,
                text=True,
                encoding='cp866',
                errors='ignore'
            )
            
            if result.returncode == 0:
                self.log(f"✓ Команда '{command}' выполнена успешно")
                self.status_label.setText(f"Команда '{command}' выполнена")
                # Обновляем список через 1 секунду
                QTimer.singleShot(1000, self.refresh_services)
            else:
                error_msg = result.stderr or result.stdout
                self.log(f"✗ Ошибка выполнения команды: {error_msg}")
                QMessageBox.warning(self, "Ошибка", f"Не удалось выполнить команду:\n{error_msg}")
                
        except Exception as e:
            error_msg = f"Ошибка выполнения команды: {e}"
            self.log(f"✗ {error_msg}")
            QMessageBox.critical(self, "Ошибка", error_msg)
            
    def toggle_auto_refresh(self):
        """Переключение автоматического обновления"""
        self.auto_refresh = not self.auto_refresh
        
        if self.auto_refresh:
            self.refresh_timer.start(5000)  # Обновление каждые 5 секунд
            self.auto_refresh_btn.setText("Автообновление: ВКЛ")
        else:
            self.refresh_timer.stop()
            self.auto_refresh_btn.setText("Автообновление: ВЫКЛ")
            
    def log(self, message):
        """Добавление сообщения в лог"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_output.append(f"[{timestamp}] {message}")
        # Прокрутка вниз
        scrollbar = self.log_output.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        
    def on_error(self, error_msg):
        """Обработка ошибок"""
        self.status_label.setText(f"Ошибка: {error_msg}")
        QMessageBox.warning(self, "Ошибка", error_msg)
        
    def closeEvent(self, event):
        """Остановка таймера при закрытии"""
        self.refresh_timer.stop()
        event.accept()

