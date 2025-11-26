"""Мониторинг производительности системы в реальном времени"""
import os
import psutil
import time
from datetime import datetime
from collections import deque

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QGroupBox, QMessageBox,
    QHeaderView, QAbstractItemView, QComboBox, QSpinBox,
    QCheckBox, QTabWidget, QWidget
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer
from PyQt6.QtGui import QFont, QColor, QPen
from PyQt6.QtWidgets import QApplication

try:
    from PyQt6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis, QDateTimeAxis
    CHARTS_AVAILABLE = True
except ImportError:
    CHARTS_AVAILABLE = False

from sigur_app.constants import TARGET_DIR
from sigur_app.themes import get_theme_manager


class SystemMonitorThread(QThread):
    """Поток для мониторинга системы"""
    data_ready = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, monitor_processes=False, process_filter=""):
        super().__init__()
        self.monitor_processes = monitor_processes
        self.process_filter = process_filter.lower()
        self.running = True
        
    def run(self):
        """Собирает данные о системе"""
        while self.running:
            try:
                data = {
                    'timestamp': datetime.now(),
                    'cpu_percent': psutil.cpu_percent(interval=0.1),
                    'cpu_count': psutil.cpu_count(),
                    'memory': {
                        'total': psutil.virtual_memory().total,
                        'available': psutil.virtual_memory().available,
                        'used': psutil.virtual_memory().used,
                        'percent': psutil.virtual_memory().percent
                    },
                    'disk': {},
                    'processes': []
                }
                
                # Информация о дисках
                for partition in psutil.disk_partitions():
                    try:
                        usage = psutil.disk_usage(partition.mountpoint)
                        data['disk'][partition.device] = {
                            'total': usage.total,
                            'used': usage.used,
                            'free': usage.free,
                            'percent': (usage.used / usage.total) * 100
                        }
                    except:
                        continue
                
                # Информация о процессах
                if self.monitor_processes:
                    # Сначала получаем PID процессов из служб Windows
                    service_pids = self.get_service_processes()
                    
                    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info', 'memory_percent']):
                        try:
                            pinfo = proc.info
                            name = pinfo['name'].lower()
                            pid = pinfo['pid']
                            
                            # Фильтр по имени процесса
                            if self.process_filter and self.process_filter not in name:
                                continue
                            
                            # Фильтр процессов SIGUR и служб
                            sigur_keywords = ['sigur', 'sphinx', 'mysql', 'rabbitmq', 'local-agent', 'localagent']
                            is_sigur_process = any(keyword in name for keyword in sigur_keywords)
                            
                            # Также проверяем, является ли процесс службой
                            is_service_process = pid in service_pids.values()
                            
                            if not is_sigur_process and not is_service_process:
                                continue
                            
                            # Определяем тип процесса
                            process_type = 'service' if is_service_process else 'process'
                            service_name = None
                            for svc_name, svc_pid in service_pids.items():
                                if svc_pid == pid:
                                    service_name = svc_name
                                    break
                            
                            data['processes'].append({
                                'pid': pid,
                                'name': pinfo['name'],
                                'service_name': service_name,
                                'type': process_type,
                                'cpu': pinfo['cpu_percent'] or 0,
                                'memory_mb': pinfo['memory_info'].rss / (1024 * 1024),
                                'memory_percent': pinfo['memory_percent'] or 0
                            })
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            continue
                    
                    # Сортируем по использованию CPU
                    data['processes'].sort(key=lambda x: x['cpu'], reverse=True)
                    data['processes'] = data['processes'][:30]  # Топ-30
                
                self.data_ready.emit(data)
                time.sleep(1)  # Обновление каждую секунду
                
            except Exception as e:
                self.error.emit(f"Ошибка мониторинга: {e}")
                time.sleep(5)
    
    def get_service_processes(self):
        """Получает PID процессов из служб Windows"""
        service_pids = {}
        try:
            import subprocess
            # Получаем информацию о службах через sc query
            result = subprocess.run(
                ['sc', 'query', 'type=', 'service', 'state=', 'all'],
                capture_output=True,
                text=True,
                encoding='cp866',
                errors='ignore',
                timeout=5
            )
            
            current_service = None
            for line in result.stdout.split('\n'):
                line = line.strip()
                
                # Начало нового сервиса
                if line.startswith('SERVICE_NAME:'):
                    current_service = line.split(':', 1)[1].strip()
                    
                # PID процесса
                elif line.startswith('PID:') and current_service:
                    pid_part = line.split(':', 1)[1].strip()
                    # Проверяем, что это службы SIGUR
                    if current_service and ('local-agent' in current_service.lower() or 
                                          'rabbitmq' in current_service.lower() or
                                          'sigur' in current_service.lower()):
                        try:
                            pid = int(pid_part)
                            service_pids[current_service] = pid
                        except ValueError:
                            pass
                            
        except Exception:
            # Если не удалось получить через sc, пробуем через psutil
            try:
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        name = proc.info['name'].lower()
                        if 'local-agent' in name or 'localagent' in name:
                            service_pids['local-agent'] = proc.info['pid']
                        elif 'rabbitmq' in name:
                            service_pids['RabbitMQ'] = proc.info['pid']
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
            except Exception:
                pass
                
        return service_pids
    
    def stop(self):
        """Останавливает мониторинг"""
        self.running = False


class SystemMonitorDialog(QDialog):
    """Диалог мониторинга производительности системы"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Мониторинг производительности системы")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 600)
        
        self.theme_manager = get_theme_manager()
        self.monitor_thread = None
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_display)
        
        # Данные для графиков
        self.cpu_history = deque(maxlen=60)
        self.memory_history = deque(maxlen=60)
        self.timestamps = deque(maxlen=60)
        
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
        
        self.start_btn = QPushButton("▶ Начать мониторинг")
        self.start_btn.clicked.connect(self.start_monitoring)
        controls.addWidget(self.start_btn)
        
        self.stop_btn = QPushButton("⏹ Остановить")
        self.stop_btn.clicked.connect(self.stop_monitoring)
        self.stop_btn.setEnabled(False)
        controls.addWidget(self.stop_btn)
        
        controls.addWidget(QLabel("Интервал обновления (сек):"))
        self.update_interval = QSpinBox()
        self.update_interval.setRange(1, 60)
        self.update_interval.setValue(1)
        controls.addWidget(self.update_interval)
        
        self.monitor_processes_check = QCheckBox("Мониторить процессы SIGUR")
        self.monitor_processes_check.setChecked(True)
        controls.addWidget(self.monitor_processes_check)
        
        controls.addStretch()
        
        layout.addLayout(controls)
        
        # Вкладки
        self.tabs = QTabWidget()
        
        # Общая информация
        self.overview_tab = self.create_overview_tab()
        self.tabs.addTab(self.overview_tab, "Общая информация")
        
        # Процессы
        self.processes_tab = self.create_processes_tab()
        self.tabs.addTab(self.processes_tab, "Процессы SIGUR")
        
        # Диски
        self.disks_tab = self.create_disks_tab()
        self.tabs.addTab(self.disks_tab, "Диски")
        
        layout.addWidget(self.tabs, 1)
        
        # Статус
        self.status_label = QLabel("Готов к мониторингу")
        layout.addWidget(self.status_label)
        
    def create_overview_tab(self):
        """Создаёт вкладку общей информации"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # CPU
        cpu_group = QGroupBox("Процессор (CPU)")
        cpu_layout = QVBoxLayout()
        
        self.cpu_label = QLabel("CPU: 0%")
        self.cpu_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        cpu_layout.addWidget(self.cpu_label)
        
        self.cpu_progress = QLabel()  # Будем использовать как текстовый индикатор
        cpu_layout.addWidget(self.cpu_progress)
        
        cpu_group.setLayout(cpu_layout)
        layout.addWidget(cpu_group)
        
        # Память
        memory_group = QGroupBox("Память (RAM)")
        memory_layout = QVBoxLayout()
        
        self.memory_label = QLabel("Память: 0%")
        self.memory_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        memory_layout.addWidget(self.memory_label)
        
        self.memory_details = QLabel()
        memory_layout.addWidget(self.memory_details)
        
        memory_group.setLayout(memory_layout)
        layout.addWidget(memory_group)
        
        layout.addStretch()
        
        return widget
        
    def create_processes_tab(self):
        """Создаёт вкладку процессов"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.processes_table = QTableWidget()
        self.processes_table.setColumnCount(6)
        self.processes_table.setHorizontalHeaderLabels(["Тип", "Служба", "PID", "Имя процесса", "CPU %", "Память (МБ)"])
        self.processes_table.setAlternatingRowColors(True)
        self.processes_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        
        header = self.processes_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        
        layout.addWidget(self.processes_table)
        
        return widget
        
    def create_disks_tab(self):
        """Создаёт вкладку дисков"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.disks_table = QTableWidget()
        self.disks_table.setColumnCount(5)
        self.disks_table.setHorizontalHeaderLabels(["Диск", "Всего", "Использовано", "Свободно", "Использование %"])
        self.disks_table.setAlternatingRowColors(True)
        self.disks_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        
        header = self.disks_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        
        layout.addWidget(self.disks_table)
        
        return widget
        
    def start_monitoring(self):
        """Запуск мониторинга"""
        self.monitor_thread = SystemMonitorThread(
            monitor_processes=self.monitor_processes_check.isChecked(),
            process_filter=""
        )
        self.monitor_thread.data_ready.connect(self.on_data_ready)
        self.monitor_thread.error.connect(self.on_error)
        self.monitor_thread.start()
        
        self.update_timer.start(self.update_interval.value() * 1000)
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.status_label.setText("Мониторинг активен...")
        
    def stop_monitoring(self):
        """Остановка мониторинга"""
        if self.monitor_thread:
            self.monitor_thread.stop()
            self.monitor_thread.wait()
            self.monitor_thread = None
        
        self.update_timer.stop()
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status_label.setText("Мониторинг остановлен")
        
    def on_data_ready(self, data):
        """Обработка данных мониторинга"""
        # Сохраняем данные для графиков
        self.cpu_history.append(data['cpu_percent'])
        self.memory_history.append(data['memory']['percent'])
        self.timestamps.append(data['timestamp'])
        
        # Обновляем отображение
        self.update_display_with_data(data)
        
    def update_display_with_data(self, data):
        """Обновляет отображение с новыми данными"""
        # CPU
        cpu_percent = data['cpu_percent']
        self.cpu_label.setText(f"CPU: {cpu_percent:.1f}% ({data['cpu_count']} ядер)")
        
        # Визуальный индикатор CPU
        bar_length = 50
        filled = int(bar_length * cpu_percent / 100)
        bar = "█" * filled + "░" * (bar_length - filled)
        color = "#6bcf7f" if cpu_percent < 50 else "#ffd93d" if cpu_percent < 80 else "#ff6b6b"
        self.cpu_progress.setText(f'<span style="color: {color};">{bar}</span>')
        
        # Память
        memory = data['memory']
        memory_percent = memory['percent']
        self.memory_label.setText(f"Память: {memory_percent:.1f}%")
        
        total_gb = memory['total'] / (1024**3)
        used_gb = memory['used'] / (1024**3)
        available_gb = memory['available'] / (1024**3)
        
        self.memory_details.setText(
            f"Всего: {total_gb:.2f} ГБ | "
            f"Использовано: {used_gb:.2f} ГБ | "
            f"Доступно: {available_gb:.2f} ГБ"
        )
        
        # Процессы
        processes = data.get('processes', [])
        self.processes_table.setRowCount(len(processes))
        if processes:
            for row, proc in enumerate(processes):
                # Тип процесса
                type_item = QTableWidgetItem(proc.get('type', 'process').upper())
                if proc.get('type') == 'service':
                    type_item.setForeground(QColor('#6bcf7f'))
                    type_item.setFont(QFont("Arial", 9, QFont.Weight.Bold))
                self.processes_table.setItem(row, 0, type_item)
                
                # Имя службы
                service_name = proc.get('service_name', '')
                service_item = QTableWidgetItem(service_name if service_name else '-')
                if service_name:
                    service_item.setForeground(QColor('#95a5a6'))
                self.processes_table.setItem(row, 1, service_item)
                
                # PID
                self.processes_table.setItem(row, 2, QTableWidgetItem(str(proc['pid'])))
                
                # Имя процесса
                name_item = QTableWidgetItem(proc['name'])
                # Выделяем важные процессы
                if 'local-agent' in proc['name'].lower() or 'rabbitmq' in proc['name'].lower():
                    name_item.setFont(QFont("Arial", 9, QFont.Weight.Bold))
                    name_item.setForeground(QColor('#ffd93d'))
                self.processes_table.setItem(row, 3, name_item)
                
                # CPU
                cpu_item = QTableWidgetItem(f"{proc['cpu']:.1f}")
                if proc['cpu'] > 50:
                    cpu_item.setForeground(QColor('#ff6b6b'))
                elif proc['cpu'] > 20:
                    cpu_item.setForeground(QColor('#ffd93d'))
                self.processes_table.setItem(row, 4, cpu_item)
                
                # Память
                self.processes_table.setItem(row, 5, QTableWidgetItem(f"{proc['memory_mb']:.1f}"))
        
        # Диски
        disks = data.get('disk', {})
        self.disks_table.setRowCount(len(disks))
        if disks:
            for row, (device, usage) in enumerate(disks.items()):
                self.disks_table.setItem(row, 0, QTableWidgetItem(device.replace('\\', '')))
                self.disks_table.setItem(row, 1, QTableWidgetItem(self.format_size(usage['total'])))
                self.disks_table.setItem(row, 2, QTableWidgetItem(self.format_size(usage['used'])))
                self.disks_table.setItem(row, 3, QTableWidgetItem(self.format_size(usage['free'])))
                
                percent_item = QTableWidgetItem(f"{usage['percent']:.1f}%")
                if usage['percent'] > 90:
                    percent_item.setForeground(QColor('#ff6b6b'))
                elif usage['percent'] > 75:
                    percent_item.setForeground(QColor('#ffd93d'))
                self.disks_table.setItem(row, 4, percent_item)
            
    def update_display(self):
        """Обновление отображения (вызывается таймером)"""
        # Метод для периодического обновления, если нужно
        pass
        
    def on_error(self, error_msg):
        """Обработка ошибок"""
        self.status_label.setText(f"Ошибка: {error_msg}")
        QMessageBox.warning(self, "Ошибка мониторинга", error_msg)
        
    def format_size(self, size_bytes):
        """Форматирование размера"""
        for unit in ['Б', 'КБ', 'МБ', 'ГБ']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} ТБ"
        
    def closeEvent(self, event):
        """Остановка мониторинга при закрытии"""
        self.stop_monitoring()
        event.accept()

