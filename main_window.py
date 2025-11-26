import os
import sys
import zipfile
import ctypes
import tempfile
import shutil
import time
import subprocess
import platform
import psutil
import json
import socket
import threading
from pathlib import Path
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QTextEdit, QPushButton, QLabel,
    QLineEdit, QFileDialog, QMessageBox, QProgressBar, QSplitter,
    QHeaderView, QAbstractItemView, QCheckBox, QDialog, QComboBox,
    QGroupBox, QTabWidget, QTreeWidget, QTreeWidgetItem, QListWidget,
    QListWidgetItem, QFrame, QScrollArea
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QMimeDatabase, QTimer
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont, QIcon, QAction, QPalette

from sigur_app.constants import TARGET_DIR, CONFIG_DIR, CONFIG_FILES, RABBITMQ_CONFIG_DIR, RABBITMQ_WEB_CONFIG_DIR, MYSQL_PATH, ENCODINGS, update_paths
from sigur_app.settings_dialog import SettingsDialog
from sigur_app.threads import ScanThread, SearchThread, ArchiveThread
from sigur_app.config_editors import ConfigEditorDialog, RabbitMQConfigDialog
from sigur_app.mysql_panel import MySQLPanelDialog
from sigur_app.network_tools import NetworkToolsDialog
from sigur_app.log_monitor import LogMonitorDialog
from sigur_app.service_manager import ServiceManagerDialog
from sigur_app.config_backup import ConfigBackupDialog
from sigur_app.advanced_search import AdvancedSearchDialog
from sigur_app.log_statistics import LogStatisticsDialog
from sigur_app.system_monitor import SystemMonitorDialog
from sigur_app.rest_api_tester import RestApiTesterDialog
from sigur_app.themes import get_theme_manager
from sigur_app.favorites_manager import get_favorites_manager, get_search_history_manager


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SIGUR Log Parser")
        self.resize(1300, 800)
        self.setMinimumSize(800, 600)  # Минимальный размер окна
        
        self.theme_manager = get_theme_manager()
        self.found_files = []
        self.setup_ui()
        self.apply_theme()
        self.theme_manager.theme_changed.connect(self.on_theme_changed)
        self.start_scan()
    
    def apply_theme(self):
        """Применяет текущую тему к главному окну"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
    
    def on_theme_changed(self, theme):
        """Обработчик изменения темы"""
        self.apply_theme()

    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Верхняя панель
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)
        folder_label = QLabel(f"<b>Папка:</b> {TARGET_DIR}")
        folder_label.setMinimumWidth(200)
        top_bar.addWidget(folder_label)
        top_bar.addStretch()
        
        # Группируем кнопки для лучшего отображения
        config_btn = QPushButton("Редактировать конфиги")
        config_btn.setMinimumWidth(140)
        config_btn.clicked.connect(self.open_config_editor)
        top_bar.addWidget(config_btn)
        backup_btn = QPushButton("Бэкап конфигов")
        backup_btn.setMinimumWidth(120)
        backup_btn.clicked.connect(self.open_config_backup)
        top_bar.addWidget(backup_btn)
        rabbitmq_btn = QPushButton("Конфиги RabbitMQ")
        rabbitmq_btn.setMinimumWidth(140)
        rabbitmq_btn.clicked.connect(self.open_rabbitmq_editor)
        top_bar.addWidget(rabbitmq_btn)
        mysql_btn = QPushButton("MySQL")
        mysql_btn.setMinimumWidth(80)
        mysql_btn.clicked.connect(self.open_mysql_panel)
        top_bar.addWidget(mysql_btn)
        network_btn = QPushButton("Сетевые инструменты")
        network_btn.setMinimumWidth(150)
        network_btn.clicked.connect(self.open_network_tools)
        top_bar.addWidget(network_btn)
        monitor_btn = QPushButton("Мониторинг логов")
        monitor_btn.setMinimumWidth(130)
        monitor_btn.clicked.connect(self.open_log_monitor)
        top_bar.addWidget(monitor_btn)
        services_btn = QPushButton("Управление сервисами")
        services_btn.setMinimumWidth(160)
        services_btn.clicked.connect(self.open_service_manager)
        top_bar.addWidget(services_btn)
        statistics_btn = QPushButton("📊 Статистика логов")
        statistics_btn.setMinimumWidth(150)
        statistics_btn.clicked.connect(self.open_log_statistics)
        top_bar.addWidget(statistics_btn)
        system_monitor_btn = QPushButton("📈 Мониторинг системы")
        system_monitor_btn.setMinimumWidth(160)
        system_monitor_btn.clicked.connect(self.open_system_monitor)
        top_bar.addWidget(system_monitor_btn)
        rest_api_btn = QPushButton("🌐 REST API")
        rest_api_btn.setMinimumWidth(100)
        rest_api_btn.clicked.connect(self.open_rest_api_tester)
        top_bar.addWidget(rest_api_btn)
        settings_btn = QPushButton("⚙ Настройки")
        settings_btn.setMinimumWidth(110)
        settings_btn.clicked.connect(self.open_settings)
        top_bar.addWidget(settings_btn)
        refresh_btn = QPushButton("Пересканировать")
        refresh_btn.setMinimumWidth(130)
        refresh_btn.clicked.connect(self.start_scan)
        top_bar.addWidget(refresh_btn)
        layout.addLayout(top_bar)

        # Поиск
        search_bar = QHBoxLayout()
        search_label = QLabel("Поиск:")
        search_label.setMinimumWidth(60)
        search_bar.addWidget(search_label)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Введите текст для поиска по всем файлам...")
        self.search_input.returnPressed.connect(self.start_search)
        search_bar.addWidget(self.search_input, 1)

        search_btn = QPushButton("Найти")
        search_btn.setMinimumWidth(80)
        search_btn.clicked.connect(self.start_search)
        search_bar.addWidget(search_btn)

        advanced_search_btn = QPushButton("🔍 Расширенный поиск")
        advanced_search_btn.setMinimumWidth(150)
        advanced_search_btn.clicked.connect(self.open_advanced_search)
        search_bar.addWidget(advanced_search_btn)

        export_btn = QPushButton("Экспорт в CSV")
        export_btn.setMinimumWidth(120)
        export_btn.clicked.connect(self.export_results)
        search_bar.addWidget(export_btn)

        layout.addLayout(search_bar)

        # Основной сплиттер
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter, 1)

        # Левая часть — таблица файлов
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)

        # Кнопка создания архива
        archive_controls = QHBoxLayout()
        self.archive_btn = QPushButton("Создать архив из выбранных")
        self.archive_btn.clicked.connect(self.create_archive)
        self.archive_btn.setEnabled(False)
        archive_controls.addWidget(self.archive_btn)
        archive_controls.addStretch()
        left_layout.addLayout(archive_controls)

        self.table = QTableWidget()
        self.table.setColumnCount(4)  # Добавили колонку для чекбоксов
        self.table.setHorizontalHeaderLabels(["", "Файл", "Размер", "Изменён"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.itemDoubleClicked.connect(self.on_file_doubleclick)
        self.table.itemSelectionChanged.connect(self.on_file_selected)

        left_layout.addWidget(QLabel("Найденные LOG и TXT файлы:"))
        left_layout.addWidget(self.table)
        splitter.addWidget(left_widget)

        # Правая часть — содержимое файла
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.addWidget(QLabel("Содержимое файла:"))
        self.text_edit = QTextEdit()
        self.text_edit.setFont(QFont("Consolas", 10))
        self.text_edit.setReadOnly(True)
        right_layout.addWidget(self.text_edit)
        splitter.addWidget(right_widget)

        splitter.setSizes([400, 900])

        # Панель с техническими характеристиками
        system_info_group = QGroupBox("Технические характеристики компьютера")
        system_info_layout = QHBoxLayout()
        
        # Получаем системную информацию
        sys_info = self.get_system_info()
        
        # Левая колонка
        left_col = QVBoxLayout()
        left_col.addWidget(QLabel(f"<b>ОС:</b> {sys_info['os']}"))
        left_col.addWidget(QLabel(f"<b>Версия ОС:</b> {sys_info['os_version']}"))
        left_col.addWidget(QLabel(f"<b>Архитектура:</b> {sys_info['architecture']}"))
        left_col.addWidget(QLabel(f"<b>Процессор:</b> {sys_info['processor']}"))
        system_info_layout.addLayout(left_col)
        
        # Средняя колонка
        middle_col = QVBoxLayout()
        middle_col.addWidget(QLabel(f"<b>ОЗУ:</b> {sys_info['ram']}"))
        middle_col.addWidget(QLabel(f"<b>Доступно ОЗУ:</b> {sys_info['ram_available']}"))
        middle_col.addWidget(QLabel(f"<b>Использовано ОЗУ:</b> {sys_info['ram_used']}"))
        middle_col.addWidget(QLabel(f"<b>Загрузка CPU:</b> {sys_info['cpu_percent']}%"))
        system_info_layout.addLayout(middle_col)
        
        # Правая колонка
        right_col = QVBoxLayout()
        right_col.addWidget(QLabel(f"<b>Диски:</b>"))
        for disk_info in sys_info['disks']:
            right_col.addWidget(QLabel(f"  {disk_info}"))
        system_info_layout.addLayout(right_col)
        
        system_info_group.setLayout(system_info_layout)
        layout.addWidget(system_info_group)

        # Прогресс и статус
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_label = QLabel("Готов")
        layout.addWidget(self.status_label)

    def start_scan(self):
        self.status_label.setText("Сканирование директории...")
        self.progress_bar.setVisible(True)
        self.table.setRowCount(0)
        self.text_edit.clear()
        self.archive_btn.setEnabled(False)

        self.scan_thread = ScanThread()
        self.scan_thread.files_found.connect(self.on_scan_finished)
        self.scan_thread.progress.connect(self.status_label.setText)
        self.scan_thread.start()

    def on_scan_finished(self, files):
        self.found_files = files
        self.progress_bar.setVisible(False)
        self.table.setRowCount(len(files))

        for row, f in enumerate(files):
            # Чекбокс в первой колонке
            checkbox = QCheckBox()
            checkbox.stateChanged.connect(self.on_checkbox_changed)
            self.table.setCellWidget(row, 0, checkbox)
            
            # Остальные колонки
            self.table.setItem(row, 1, QTableWidgetItem(f['name']))
            self.table.setItem(row, 2, QTableWidgetItem(f"{f['size']:,} Б".replace(",", " ")))
            self.table.setItem(row, 3, QTableWidgetItem(f['mtime'].strftime("%Y-%m-%d %H:%M")))

        self.status_label.setText(f"Найдено файлов: {len(files)}")
        self.update_archive_button_state()

    def on_checkbox_changed(self):
        self.update_archive_button_state()

    def update_archive_button_state(self):
        selected_count = self.get_selected_files_count()
        self.archive_btn.setEnabled(selected_count > 0)
        if selected_count > 0:
            self.archive_btn.setText(f"Создать архив из выбранных ({selected_count})")
        else:
            self.archive_btn.setText("Создать архив из выбранных")

    def get_selected_files(self):
        selected_files = []
        for row in range(self.table.rowCount()):
            checkbox = self.table.cellWidget(row, 0)
            if checkbox and checkbox.isChecked():
                selected_files.append(self.found_files[row])
        return selected_files

    def get_selected_files_count(self):
        count = 0
        for row in range(self.table.rowCount()):
            checkbox = self.table.cellWidget(row, 0)
            if checkbox and checkbox.isChecked():
                count += 1
        return count

    def create_archive(self):
        selected_files = self.get_selected_files()
        if not selected_files:
            QMessageBox.warning(self, "Архив", "Выберите файлы для архивирования")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить архив", "sigur_files.zip",
            "ZIP архивы (*.zip);;Все файлы (*)"
        )
        if not path:
            return

        if not path.endswith('.zip'):
            path += '.zip'

        self.progress_bar.setVisible(True)
        self.status_label.setText("Создание архива...")
        self.archive_btn.setEnabled(False)

        self.archive_thread = ArchiveThread(selected_files, path)
        self.archive_thread.progress.connect(self.status_label.setText)
        self.archive_thread.finished.connect(self.on_archive_finished)
        self.archive_thread.start()

    def on_archive_finished(self, message):
        self.progress_bar.setVisible(False)
        self.status_label.setText(message)
        self.update_archive_button_state()
        if "успешно" in message.lower():
            QMessageBox.information(self, "Готово", message)

    def on_file_selected(self):
        rows = self.table.selectedItems()
        if not rows:
            return
        row = rows[0].row()
        file_path = self.found_files[row]['path']
        self.load_file(file_path)

    def on_file_doubleclick(self, item):
        row = item.row()
        file_path = self.found_files[row]['path']
        self.load_file(file_path)

    def load_file(self, path):
        self.status_label.setText(f"Открытие {os.path.basename(path)}...")
        content = "Файл не удалось прочитать."

        for enc in ENCODINGS:
            try:
                with open(path, 'r', encoding=enc) as f:
                    content = f.read()
                self.status_label.setText(f"Открыт: {os.path.basename(path)} [{enc}]")
                break
            except UnicodeDecodeError:
                continue
            except Exception as e:
                content = f"Ошибка чтения: {e}"
                break

        self.text_edit.setPlainText(content)

    def start_search(self):
        query = self.search_input.text().strip()
        if not query:
            QMessageBox.warning(self, "Поиск", "Введите текст для поиска")
            return

        if not self.found_files:
            QMessageBox.information(self, "Поиск", "Сначала дождитесь завершения сканирования")
            return

        self.progress_bar.setVisible(True)
        self.status_label.setText("Поиск в файлах...")

        self.search_thread = SearchThread(self.found_files, query)
        self.search_thread.results_ready.connect(self.show_search_results)
        self.search_thread.progress.connect(self.status_label.setText)
        self.search_thread.start()

    def show_search_results(self, results):
        self.progress_bar.setVisible(False)
        if not results:
            QMessageBox.information(self, "Результат", "Ничего не найдено")
            self.status_label.setText("Поиск завершён — совпадений нет")
            return

        from PyQt6.QtWidgets import QDialog, QTableWidget, QVBoxLayout, QPushButton

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Найдено совпадений: {len(results)}")
        dialog.resize(1000, 600)

        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["Файл", "Строка", "Текст"])
        table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setRowCount(len(results))

        for i, r in enumerate(results):
            table.setItem(i, 0, QTableWidgetItem(r['file']))
            table.setItem(i, 1, QTableWidgetItem(str(r['line'])))
            table.setItem(i, 2, QTableWidgetItem(r['text']))

        layout = QVBoxLayout(dialog)
        layout.addWidget(table)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)

        self.last_search_results = results
        self.status_label.setText(f"Найдено совпадений: {len(results)}")
        dialog.exec()

    def export_results(self):
        if not hasattr(self, 'last_search_results') or not self.last_search_results:
            QMessageBox.information(self, "Экспорт", "Нет результатов для экспорта")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить как CSV", "sigur_search_results.csv",
            "CSV файлы (*.csv);;Все файлы (*)"
        )
        if path:
            try:
                import csv
                with open(path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(["Файл", "Строка", "Текст"])
                    for r in self.last_search_results:
                        writer.writerow([r['file'], r['line'], r['text']])
                QMessageBox.information(self, "Готово", f"Сохранено:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить:\n{e}")

    def open_config_editor(self):
        """Открывает диалог для редактирования конфигов"""
        dialog = ConfigEditorDialog(self)
        dialog.exec()

    def open_rabbitmq_editor(self):
        """Открывает диалог для редактирования конфигов RabbitMQ"""
        dialog = RabbitMQConfigDialog(self)
        dialog.exec()

    def open_mysql_panel(self):
        """Открывает панель для работы с MySQL"""
        dialog = MySQLPanelDialog(self)
        dialog.exec()
    
    def open_network_tools(self):
        """Открывает панель сетевых инструментов"""
        dialog = NetworkToolsDialog(self)
        dialog.exec()
    
    def open_log_monitor(self):
        """Открывает мониторинг логов в реальном времени"""
        dialog = LogMonitorDialog(self)
        dialog.exec()
    
    def open_service_manager(self):
        """Открывает управление сервисами Windows"""
        dialog = ServiceManagerDialog(self)
        dialog.exec()
    
    def open_config_backup(self):
        """Открывает управление резервными копиями конфигов"""
        dialog = ConfigBackupDialog(self)
        dialog.exec()
    
    def open_advanced_search(self):
        """Открывает диалог расширенного поиска"""
        dialog = AdvancedSearchDialog(self)
        dialog.exec()
    
    def open_log_statistics(self):
        """Открывает диалог статистики логов"""
        dialog = LogStatisticsDialog(self)
        dialog.exec()
    
    def open_system_monitor(self):
        """Открывает мониторинг производительности системы"""
        dialog = SystemMonitorDialog(self)
        dialog.exec()
    
    def open_rest_api_tester(self):
        """Открывает тестер REST API"""
        dialog = RestApiTesterDialog(self)
        dialog.exec()
    
    def open_settings(self):
        """Открывает диалог настроек"""
        dialog = SettingsDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Обновляем пути после сохранения настроек
            update_paths()
            # Обновляем отображение пути в интерфейсе
            self.update_ui_paths()
            # Применяем новую тему, если она была изменена
            self.apply_theme()
            QMessageBox.information(
                self,
                "Настройки сохранены",
                "Настройки сохранены.\n\n"
                "Рекомендуется перезапустить приложение для полного применения изменений."
            )
    
    def update_ui_paths(self):
        """Обновляет отображаемые пути в интерфейсе"""
        from sigur_app.constants import TARGET_DIR
        # Обновляем метку с путём
        for i in range(self.layout().count()):
            item = self.layout().itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if isinstance(widget, QHBoxLayout):
                    for j in range(widget.count()):
                        child = widget.itemAt(j)
                        if child and child.widget() and isinstance(child.widget(), QLabel):
                            label = child.widget()
                            if "Папка:" in label.text():
                                label.setText(f"<b>Папка:</b> {TARGET_DIR}")
                                break
    
    def get_system_info(self):
        """Получает технические характеристики компьютера"""
        info = {}
        
        try:
            # Информация об ОС
            info['os'] = platform.system()
            info['os_version'] = platform.version()
            info['architecture'] = platform.machine()
            processor = platform.processor()
            info['processor'] = processor if processor else "Не определен"
            
            # Информация об ОЗУ
            try:
                ram_total = psutil.virtual_memory().total / (1024**3)  # GB
                ram_available = psutil.virtual_memory().available / (1024**3)  # GB
                ram_used = psutil.virtual_memory().used / (1024**3)  # GB
                info['ram'] = f"{ram_total:.2f} GB"
                info['ram_available'] = f"{ram_available:.2f} GB"
                info['ram_used'] = f"{ram_used:.2f} GB"
            except:
                info['ram'] = "Недоступно"
                info['ram_available'] = "Недоступно"
                info['ram_used'] = "Недоступно"
            
            # Информация о CPU
            try:
                cpu_percent = psutil.cpu_percent(interval=0.1)
                cpu_count = psutil.cpu_count()
                info['cpu_percent'] = f"{cpu_percent:.1f} ({cpu_count} ядер)"
            except:
                info['cpu_percent'] = "Недоступно"
            
            # Информация о дисках
            try:
                disks = []
                for partition in psutil.disk_partitions():
                    try:
                        usage = psutil.disk_usage(partition.mountpoint)
                        total_gb = usage.total / (1024**3)
                        used_gb = usage.used / (1024**3)
                        free_gb = usage.free / (1024**3)
                        percent = (usage.used / usage.total) * 100
                        disk_label = partition.device.replace('\\', '')
                        disks.append(f"{disk_label}: {total_gb:.1f} GB (свободно: {free_gb:.1f} GB, {percent:.1f}% использовано)")
                    except PermissionError:
                        continue
                info['disks'] = disks if disks else ["Недоступно"]
            except:
                info['disks'] = ["Недоступно"]
                
        except Exception as e:
            # Если psutil недоступен, используем только platform
            info['os'] = platform.system()
            info['os_version'] = platform.version()
            info['architecture'] = platform.machine()
            processor = platform.processor()
            info['processor'] = processor if processor else "Не определен"
            info['ram'] = "Требуется psutil"
            info['ram_available'] = "Требуется psutil"
            info['ram_used'] = "Требуется psutil"
            info['cpu_percent'] = "Требуется psutil"
            info['disks'] = ["Требуется psutil"]
        
        return info

