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
    QGroupBox, QTabWidget, QTreeWidget, QTreeWidgetItem
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QMimeDatabase
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont, QIcon

from sigur_app.constants import TARGET_DIR
from sigur_app.themes import get_theme_manager


class NetworkToolsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Сетевые инструменты")
        self.resize(1000, 700)
        self.setMinimumSize(800, 500)
        
        self.theme_manager = get_theme_manager()
        self.setup_ui()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Вкладки для разных инструментов
        self.tabs = QTabWidget()
        
        # Вкладка ARP
        arp_widget = self.create_arp_tab()
        self.tabs.addTab(arp_widget, "ARP таблица")
        
        # Вкладка Ping
        ping_widget = self.create_ping_tab()
        self.tabs.addTab(ping_widget, "Ping")
        
        # Вкладка tcpdump
        tcpdump_widget = self.create_tcpdump_tab()
        self.tabs.addTab(tcpdump_widget, "tcpdump")
        
        # Вкладка отправки пакетов
        packet_sender_widget = self.create_packet_sender_tab()
        self.tabs.addTab(packet_sender_widget, "Отправка пакетов")
        
        layout.addWidget(self.tabs)
        
        # Кнопка закрытия
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        layout.addLayout(button_layout)
    
    def create_arp_tab(self):
        """Создаёт вкладку для ARP таблицы"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Кнопки управления
        button_layout = QHBoxLayout()
        refresh_btn = QPushButton("Обновить ARP таблицу")
        refresh_btn.clicked.connect(self.refresh_arp_table)
        button_layout.addWidget(refresh_btn)
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        # Таблица ARP
        self.arp_table = QTableWidget()
        self.arp_table.setColumnCount(4)
        self.arp_table.setHorizontalHeaderLabels(["IP адрес", "Физический адрес", "Тип", "Интерфейс"])
        self.arp_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.arp_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.arp_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.arp_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.arp_table.setAlternatingRowColors(True)
        layout.addWidget(self.arp_table)
        
        # Статус
        self.arp_status = QLabel("Нажмите 'Обновить ARP таблицу' для загрузки данных")
        layout.addWidget(self.arp_status)
        
        return widget
    
    def create_ping_tab(self):
        """Создаёт вкладку для Ping"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Параметры ping
        params_layout = QHBoxLayout()
        params_layout.addWidget(QLabel("Хост/IP:"))
        self.ping_host = QLineEdit()
        self.ping_host.setPlaceholderText("например: 8.8.8.8 или google.com")
        params_layout.addWidget(self.ping_host, 1)
        
        params_layout.addWidget(QLabel("Количество пакетов:"))
        self.ping_count = QLineEdit("4")
        self.ping_count.setMaximumWidth(80)
        params_layout.addWidget(self.ping_count)
        
        ping_btn = QPushButton("Ping")
        ping_btn.clicked.connect(self.execute_ping)
        params_layout.addWidget(ping_btn)
        
        stop_btn = QPushButton("Остановить")
        stop_btn.clicked.connect(self.stop_ping)
        stop_btn.setEnabled(False)
        self.ping_stop_btn = stop_btn
        params_layout.addWidget(stop_btn)
        
        layout.addLayout(params_layout)
        
        # Вывод ping
        self.ping_output = QTextEdit()
        self.ping_output.setFont(QFont("Consolas", 9))
        self.ping_output.setReadOnly(True)
        layout.addWidget(self.ping_output)
        
        # Статус
        self.ping_status = QLabel("Готов к выполнению ping")
        layout.addWidget(self.ping_status)
        
        self.ping_process = None
        return widget
    
    def create_tcpdump_tab(self):
        """Создаёт вкладку для tcpdump"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Информация
        info_label = QLabel(
            "<b>Примечание:</b> На Windows tcpdump недоступен по умолчанию.\n"
            "Используется альтернатива: pktmon (Windows 10/11), netsh trace или Wireshark tshark (если установлен)."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        # Параметры захвата
        params_layout = QVBoxLayout()
        
        interface_layout = QHBoxLayout()
        interface_layout.addWidget(QLabel("Интерфейс:"))
        self.tcpdump_interface = QComboBox()
        self.tcpdump_interface.setEditable(True)
        self.tcpdump_interface.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.tcpdump_interface.addItem("Все интерфейсы")
        refresh_interfaces_btn = QPushButton("Обновить список")
        refresh_interfaces_btn.clicked.connect(self.refresh_interfaces_list)
        interface_layout.addWidget(self.tcpdump_interface, 1)
        interface_layout.addWidget(refresh_interfaces_btn)
        params_layout.addLayout(interface_layout)
        
        # Загружаем список интерфейсов при создании
        self.refresh_interfaces_list()
        
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("Фильтр:"))
        self.tcpdump_filter = QLineEdit()
        self.tcpdump_filter.setPlaceholderText("например: host 8.8.8.8 или port 80")
        filter_layout.addWidget(self.tcpdump_filter, 1)
        params_layout.addLayout(filter_layout)
        
        count_layout = QHBoxLayout()
        count_layout.addWidget(QLabel("Количество пакетов:"))
        self.tcpdump_count = QLineEdit("100")
        count_layout.addWidget(self.tcpdump_count)
        count_layout.addWidget(QLabel("(0 = без ограничения)"))
        count_layout.addStretch()
        params_layout.addLayout(count_layout)
        
        layout.addLayout(params_layout)
        
        # Кнопки управления
        button_layout = QHBoxLayout()
        start_btn = QPushButton("Начать захват")
        start_btn.clicked.connect(self.start_tcpdump)
        button_layout.addWidget(start_btn)
        
        stop_btn = QPushButton("Остановить")
        stop_btn.clicked.connect(self.stop_tcpdump)
        stop_btn.setEnabled(False)
        self.tcpdump_stop_btn = stop_btn
        button_layout.addWidget(stop_btn)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        # Вывод tcpdump
        self.tcpdump_output = QTextEdit()
        self.tcpdump_output.setFont(QFont("Consolas", 9))
        self.tcpdump_output.setReadOnly(True)
        layout.addWidget(self.tcpdump_output, 1)
        
        # Статус
        self.tcpdump_status = QLabel("Готов к захвату трафика")
        layout.addWidget(self.tcpdump_status)
        
        self.tcpdump_process = None
        return widget
    
    def create_packet_sender_tab(self):
        """Создаёт вкладку для отправки UDP/TCP пакетов"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Параметры отправки
        params_group = QGroupBox("Параметры отправки")
        params_layout = QVBoxLayout()
        
        # IP адрес и порт
        ip_port_layout = QHBoxLayout()
        ip_port_layout.addWidget(QLabel("IP адрес:"))
        self.packet_ip = QLineEdit()
        self.packet_ip.setPlaceholderText("например: 8.8.8.8 или 192.168.1.1")
        ip_port_layout.addWidget(self.packet_ip, 1)
        
        ip_port_layout.addWidget(QLabel("Порт:"))
        self.packet_port = QLineEdit()
        self.packet_port.setPlaceholderText("например: 80")
        self.packet_port.setMaximumWidth(100)
        ip_port_layout.addWidget(self.packet_port)
        params_layout.addLayout(ip_port_layout)
        
        # Тип протокола
        protocol_layout = QHBoxLayout()
        protocol_layout.addWidget(QLabel("Протокол:"))
        self.packet_protocol = QComboBox()
        self.packet_protocol.addItems(["TCP", "UDP"])
        protocol_layout.addWidget(self.packet_protocol)
        
        protocol_layout.addWidget(QLabel("Количество пакетов:"))
        self.packet_count = QLineEdit("1")
        self.packet_count.setMaximumWidth(80)
        protocol_layout.addWidget(self.packet_count)
        
        protocol_layout.addStretch()
        params_layout.addLayout(protocol_layout)
        
        # Данные для отправки
        data_layout = QHBoxLayout()
        data_layout.addWidget(QLabel("Данные (опционально):"))
        self.packet_data = QLineEdit()
        self.packet_data.setPlaceholderText("Текст для отправки в пакете")
        data_layout.addWidget(self.packet_data, 1)
        params_layout.addLayout(data_layout)
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Кнопки управления
        button_layout = QHBoxLayout()
        send_btn = QPushButton("Отправить пакет(ы)")
        send_btn.clicked.connect(self.send_packet)
        button_layout.addWidget(send_btn)
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        # Вывод результатов
        self.packet_output = QTextEdit()
        self.packet_output.setFont(QFont("Consolas", 9))
        self.packet_output.setReadOnly(True)
        layout.addWidget(self.packet_output, 1)
        
        # Статус
        self.packet_status = QLabel("Готов к отправке пакетов")
        layout.addWidget(self.packet_status)
        
        return widget
    
    def send_packet(self):
        """Отправляет UDP или TCP пакет"""
        ip = self.packet_ip.text().strip()
        port_text = self.packet_port.text().strip()
        protocol = self.packet_protocol.currentText()
        count_text = self.packet_count.text().strip()
        data = self.packet_data.text().strip()
        
        if not ip:
            QMessageBox.warning(self, "Ошибка", "Введите IP адрес")
            return
        
        if not port_text:
            QMessageBox.warning(self, "Ошибка", "Введите порт")
            return
        
        try:
            port = int(port_text)
            if port < 1 or port > 65535:
                raise ValueError("Порт должен быть от 1 до 65535")
        except ValueError as e:
            QMessageBox.warning(self, "Ошибка", f"Неверный порт: {e}")
            return
        
        try:
            count = int(count_text) if count_text else 1
            if count < 1:
                count = 1
            if count > 100:
                QMessageBox.warning(self, "Предупреждение", "Количество пакетов ограничено 100. Будет отправлено 100 пакетов.")
                count = 100
        except ValueError:
            count = 1
        
        self.packet_output.clear()
        self.packet_status.setText(f"Отправка {count} {protocol} пакет(ов) на {ip}:{port}...")
        
        try:
            import socket
            
            # Создаём сокет в зависимости от протокола
            if protocol == "TCP":
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5)
            else:  # UDP
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.settimeout(5)
            
            # Подготавливаем данные
            packet_data_bytes = data.encode('utf-8') if data else b''
            if not packet_data_bytes:
                packet_data_bytes = b'Test packet'
            
            success_count = 0
            error_count = 0
            
            for i in range(count):
                try:
                    if protocol == "TCP":
                        # Для TCP нужно подключиться
                        try:
                            sock.connect((ip, port))
                            sock.send(packet_data_bytes)
                            response = sock.recv(1024)
                            sock.close()
                            success_count += 1
                            self.packet_output.append(f"[{i+1}/{count}] TCP пакет отправлен на {ip}:{port}")
                            if response:
                                self.packet_output.append(f"  Ответ: {response[:100]}")
                        except socket.timeout:
                            error_count += 1
                            self.packet_output.append(f"[{i+1}/{count}] TCP: Таймаут подключения к {ip}:{port}")
                        except ConnectionRefusedError:
                            error_count += 1
                            self.packet_output.append(f"[{i+1}/{count}] TCP: Подключение отклонено {ip}:{port}")
                        except Exception as e:
                            error_count += 1
                            self.packet_output.append(f"[{i+1}/{count}] TCP ошибка: {e}")
                        # Создаём новый сокет для следующего пакета
                        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        sock.settimeout(5)
                    else:  # UDP
                        # Для UDP просто отправляем
                        sock.sendto(packet_data_bytes, (ip, port))
                        success_count += 1
                        self.packet_output.append(f"[{i+1}/{count}] UDP пакет отправлен на {ip}:{port} ({len(packet_data_bytes)} байт)")
                    
                    QApplication.processEvents()
                    time.sleep(0.1)  # Небольшая задержка между пакетами
                    
                except Exception as e:
                    error_count += 1
                    self.packet_output.append(f"[{i+1}/{count}] Ошибка: {e}")
                    QApplication.processEvents()
            
            # Закрываем сокет
            try:
                sock.close()
            except:
                pass
            
            self.packet_status.setText(f"Отправка завершена. Успешно: {success_count}, Ошибок: {error_count}")
            
        except Exception as e:
            self.packet_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при отправке пакетов:\n{e}")
            self.packet_output.append(f"Ошибка: {e}")
    
    def refresh_interfaces_list(self):
        """Обновляет список сетевых интерфейсов"""
        self.tcpdump_interface.clear()
        self.tcpdump_interface.addItem("Все интерфейсы")
        
        interfaces = []
        
        try:
            # Получаем список интерфейсов через netsh (более надёжный способ)
            netsh_process = subprocess.Popen(
                ['netsh', 'interface', 'show', 'interface'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='cp866',
                errors='replace'
            )
            netsh_stdout, _ = netsh_process.communicate(timeout=5)
            
            if netsh_stdout:
                lines = netsh_stdout.split('\n')
                for line in lines[3:]:  # Пропускаем заголовки
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split()
                    if len(parts) >= 4:
                        # Формат: Admin State    State          Type             Interface Name
                        interface_name = ' '.join(parts[3:])
                        if interface_name and interface_name not in interfaces:
                            interfaces.append(interface_name)
        except:
            pass
        
        # Также пробуем получить через ipconfig для дополнительных интерфейсов
        try:
            process = subprocess.Popen(
                ['ipconfig', '/all'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='cp866',
                errors='replace'
            )
            
            stdout, stderr = process.communicate(timeout=10)
            
            if process.returncode == 0:
                lines = stdout.split('\n')
                current_adapter = None
                
                for i, line in enumerate(lines):
                    line = line.strip()
                    # Ищем строки с адаптером (например: "Адаптер Ethernet Ethernet:")
                    if ('адаптер' in line.lower() or 'adapter' in line.lower()) and ':' in line:
                        # Извлекаем название интерфейса
                        adapter_name = line.split(':')[0].strip()
                        # Убираем слово "Адаптер" или "Adapter"
                        adapter_name = adapter_name.replace('Адаптер', '').replace('Adapter', '').strip()
                        if adapter_name and adapter_name not in interfaces:
                            interfaces.append(adapter_name)
        except:
            pass
        
        # Добавляем интерфейсы в список
        for interface in sorted(set(interfaces)):
            if interface and len(interface) > 0:
                self.tcpdump_interface.addItem(interface)
                        
        if len(interfaces) == 0:
            QMessageBox.warning(self, "Предупреждение", "Не удалось загрузить список интерфейсов.\nИспользуйте 'Все интерфейсы'.")
    
    def refresh_arp_table(self):
        """Обновляет ARP таблицу"""
        self.arp_status.setText("Загрузка ARP таблицы...")
        self.arp_table.setRowCount(0)
        
        try:
            # Выполняем команду arp -a
            process = subprocess.Popen(
                ['arp', '-a'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='cp866',  # Кодировка консоли Windows
                errors='replace'
            )
            
            stdout, stderr = process.communicate(timeout=10)
            
            if process.returncode == 0:
                # Парсим вывод ARP таблицы
                lines = stdout.strip().split('\n')
                rows = []
                current_interface = None
                
                for line in lines:
                    line = line.strip()
                    if not line:
                        continue
                    
                    # Определяем интерфейс
                    if line.startswith('Интерфейс:') or line.startswith('Interface:'):
                        # Извлекаем IP адрес интерфейса
                        parts = line.split()
                        if len(parts) > 1:
                            current_interface = parts[-1]
                        continue
                    
                    # Парсим строки ARP записей
                    # Формат: IP адрес    Физический адрес    Тип
                    parts = line.split()
                    if len(parts) >= 3:
                        ip = parts[0]
                        mac = parts[1]
                        arp_type = parts[2] if len(parts) > 2 else "динамический"
                        
                        rows.append({
                            'ip': ip,
                            'mac': mac,
                            'type': arp_type,
                            'interface': current_interface or "Неизвестно"
                        })
                
                # Заполняем таблицу
                self.arp_table.setRowCount(len(rows))
                for i, row in enumerate(rows):
                    self.arp_table.setItem(i, 0, QTableWidgetItem(row['ip']))
                    self.arp_table.setItem(i, 1, QTableWidgetItem(row['mac']))
                    self.arp_table.setItem(i, 2, QTableWidgetItem(row['type']))
                    self.arp_table.setItem(i, 3, QTableWidgetItem(row['interface']))
                
                self.arp_status.setText(f"Загружено записей: {len(rows)}")
            else:
                self.arp_status.setText(f"Ошибка: {stderr}")
                QMessageBox.warning(self, "Ошибка", f"Не удалось получить ARP таблицу:\n{stderr}")
                
        except Exception as e:
            self.arp_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при выполнении команды arp:\n{e}")
    
    def execute_ping(self):
        """Выполняет ping"""
        host = self.ping_host.text().strip()
        if not host:
            QMessageBox.warning(self, "Ошибка", "Введите хост или IP адрес")
            return
        
        count = self.ping_count.text().strip() or "4"
        try:
            count_int = int(count)
        except ValueError:
            count_int = 4
        
        self.ping_output.clear()
        self.ping_status.setText(f"Выполняется ping {host}...")
        self.ping_stop_btn.setEnabled(True)
        
        try:
            # Запускаем ping
            self.ping_process = subprocess.Popen(
                ['ping', '-n', str(count_int), host],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='cp866',  # Кодировка консоли Windows
                errors='replace'
            )
            
            # Читаем вывод в реальном времени
            def read_output():
                try:
                    for line in iter(self.ping_process.stdout.readline, ''):
                        if not line:
                            break
                        self.ping_output.append(line.strip())
                        QApplication.processEvents()
                    
                    self.ping_process.wait()
                    if self.ping_process.returncode == 0:
                        self.ping_status.setText(f"Ping {host} завершён успешно")
                    else:
                        self.ping_status.setText(f"Ping {host} завершён с ошибками")
                    self.ping_stop_btn.setEnabled(False)
                except Exception as e:
                    self.ping_status.setText(f"Ошибка: {e}")
                    self.ping_stop_btn.setEnabled(False)
            
            from threading import Thread
            thread = Thread(target=read_output, daemon=True)
            thread.start()
            
        except Exception as e:
            self.ping_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при выполнении ping:\n{e}")
            self.ping_stop_btn.setEnabled(False)
    
    def stop_ping(self):
        """Останавливает ping"""
        if self.ping_process:
            try:
                self.ping_process.terminate()
                self.ping_process = None
                self.ping_status.setText("Ping остановлен")
                self.ping_stop_btn.setEnabled(False)
            except:
                pass
    
    def start_tcpdump(self):
        """Начинает захват трафика"""
        interface = self.tcpdump_interface.currentText().strip()
        if interface == "Все интерфейсы":
            interface = ""
        filter_text = self.tcpdump_filter.text().strip()
        count_text = self.tcpdump_count.text().strip()
        
        try:
            count = int(count_text) if count_text else 0
        except ValueError:
            count = 100
        
        self.tcpdump_output.clear()
        self.tcpdump_status.setText("Проверка доступных инструментов...")
        
        # Проверяем наличие pktmon (Windows 10/11)
        pktmon_available = False
        try:
            result = subprocess.run(['pktmon', '--version'], 
                                  capture_output=True, 
                                  timeout=5)
            if result.returncode == 0 or 'pktmon' in result.stderr.decode('utf-8', errors='ignore').lower():
                pktmon_available = True
        except:
            pass
        
        # Проверяем наличие tshark (Wireshark)
        tshark_path = None
        try:
            result = subprocess.run(['tshark', '--version'], 
                                  capture_output=True, 
                                  timeout=5)
            if result.returncode == 0:
                tshark_path = 'tshark'
        except:
            pass
        
        # Приоритет: pktmon > tshark > netsh trace
        if pktmon_available:
            self.tcpdump_status.setText("Используется pktmon (Windows)")
            self.start_pktmon(interface, filter_text, count)
        elif tshark_path:
            self.tcpdump_status.setText("Используется tshark (Wireshark)")
            self.start_tshark(interface, filter_text, count)
        else:
            self.tcpdump_status.setText("Используется netsh trace (встроенный инструмент Windows)")
            self.start_netsh_trace(interface, filter_text, count)
    
    def start_pktmon(self, interface, filter_text, count):
        """Запускает pktmon для захвата трафика"""
        try:
            # Останавливаем предыдущий захват, если был
            try:
                subprocess.run(['pktmon', 'stop'], capture_output=True, timeout=2)
            except:
                pass
            
            # Очищаем предыдущие фильтры
            try:
                subprocess.run(['pktmon', 'filter', 'remove', '--all'], capture_output=True, timeout=2)
            except:
                pass
            
            # Настраиваем фильтры, если указаны
            if filter_text:
                try:
                    # Простой фильтр по IP
                    if 'host' in filter_text.lower():
                        ip = filter_text.lower().replace('host', '').strip()
                        subprocess.run(['pktmon', 'filter', 'add', '-i', ip], capture_output=True, timeout=2)
                    # Фильтр по порту
                    elif 'port' in filter_text.lower():
                        port = filter_text.lower().replace('port', '').strip()
                        subprocess.run(['pktmon', 'filter', 'add', '-p', port], capture_output=True, timeout=2)
                except:
                    pass
            
            # Запускаем захват (pktmon start не выводит пакеты напрямую)
            # Используем --pkt-size 0 для захвата полных пакетов
            # Убираем --comp none, так как это вызывает ошибку
            cmd = ['pktmon', 'start', '--etw', '--pkt-size', '0']
            
            if count > 0:
                cmd.extend(['-c', str(count)])
            
            # Запускаем процесс захвата (он работает в фоне)
            start_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            stdout, stderr = start_process.communicate(timeout=5)
            
            if start_process.returncode != 0 and 'already' not in stderr.lower():
                raise Exception(f"Не удалось запустить pktmon: {stderr}")
            
            self.tcpdump_output.append("Захват трафика начат (pktmon)...")
            self.tcpdump_output.append("Просмотр пакетов в реальном времени...")
            self.tcpdump_output.append("")
            
            # Создаём фиктивный процесс для отслеживания состояния
            self.tcpdump_process = subprocess.Popen(
                ['cmd', '/c', 'timeout', '/t', '999999'],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Запускаем мониторинг пакетов в реальном времени
            def monitor_packets():
                try:
                    time.sleep(2)  # Даём время на запуск захвата
                    packet_count = 0
                    
                    while self.tcpdump_process and self.tcpdump_process.poll() is None:
                        try:
                            # Используем pktmon log для просмотра захваченных пакетов
                            # Используем текстовый формат для более простого парсинга
                            log_process = subprocess.Popen(
                                ['pktmon', 'log', '--etw'],
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,
                                text=True,
                                encoding='utf-8',
                                errors='replace'
                            )
                            stdout, stderr = log_process.communicate(timeout=2)
                            
                            if stdout and stdout.strip():
                                # Парсим текстовый вывод pktmon
                                lines = stdout.strip().split('\n')
                                for line in lines:
                                    line = line.strip()
                                    if not line:
                                        continue
                                    
                                    # Показываем строки с информацией о пакетах
                                    # pktmon выводит информацию в формате с IP адресами, портами и т.д.
                                    if any(keyword in line.lower() for keyword in ['tcp', 'udp', 'ipv4', 'ipv6', 'ethernet', '->', 'bytes']):
                                        packet_count += 1
                                        self.tcpdump_output.append(f"[{packet_count}] {line}")
                                        QApplication.processEvents()
                                    elif 'packet' in line.lower() or 'frame' in line.lower():
                                        packet_count += 1
                                        self.tcpdump_output.append(f"[{packet_count}] {line}")
                                        QApplication.processEvents()
                            
                            # Если указано количество пакетов и достигли лимита
                            if count > 0 and packet_count >= count:
                                break
                                
                        except subprocess.TimeoutExpired:
                            log_process.kill()
                        except:
                            pass
                        
                        time.sleep(1)  # Проверяем каждую секунду
                        
                except Exception as e:
                    self.tcpdump_output.append(f"Ошибка мониторинга: {e}")
            
            from threading import Thread
            monitor_thread = Thread(target=monitor_packets, daemon=True)
            monitor_thread.start()
            
            self.tcpdump_status.setText("Захват трафика активен (pktmon)")
            self.tcpdump_stop_btn.setEnabled(True)
            
        except Exception as e:
            self.tcpdump_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при запуске pktmon:\n{e}")
    
    def start_netsh_trace(self, interface, filter_text, count):
        """Запускает netsh trace для захвата трафика"""
        try:
            # Создаём временный файл для сохранения трассировки
            trace_file = tempfile.NamedTemporaryFile(delete=False, suffix='.etl')
            trace_file.close()
            self.trace_file_path = trace_file.name
            
            cmd = ['netsh', 'trace', 'start', 'capture=yes', f'file={self.trace_file_path}']
            
            if interface:
                cmd.append(f'provider=Microsoft-Windows-TCPIP')
            
            self.tcpdump_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='cp866',
                errors='replace'
            )
            
            self.tcpdump_output.append("Захват трафика начат (netsh trace)...")
            self.tcpdump_output.append(f"Файл трассировки: {self.trace_file_path}")
            self.tcpdump_output.append("Нажмите 'Остановить' для завершения захвата и просмотра результатов.")
            self.tcpdump_output.append("")
            self.tcpdump_output.append("Примечание: netsh trace сохраняет данные в файл .etl.")
            self.tcpdump_output.append("Для просмотра пакетов в реальном времени используйте pktmon или tshark.")
            
            self.tcpdump_status.setText("Захват трафика активен (netsh trace)")
            self.tcpdump_stop_btn.setEnabled(True)
            
        except Exception as e:
            self.tcpdump_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при запуске netsh trace:\n{e}")
    
    def start_tshark(self, interface, filter_text, count):
        """Запускает tshark для захвата трафика"""
        try:
            cmd = ['tshark']
            
            # Интерфейс
            if interface:
                cmd.extend(['-i', interface])
            else:
                cmd.extend(['-i', 'any'])
            
            # Фильтр
            if filter_text:
                cmd.extend(['-f', filter_text])
            
            # Количество пакетов
            if count > 0:
                cmd.extend(['-c', str(count)])
            
            # Параметры для вывода в читаемом формате
            cmd.extend(['-T', 'text'])
            
            self.tcpdump_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace'
            )
            
            self.tcpdump_output.append("Захват трафика начат (tshark)...")
            self.tcpdump_output.append("")
            
            # Читаем вывод в реальном времени
            def read_output():
                try:
                    for line in iter(self.tcpdump_process.stdout.readline, ''):
                        if not line:
                            break
                        self.tcpdump_output.append(line.strip())
                        QApplication.processEvents()
                    
                    self.tcpdump_process.wait()
                    self.tcpdump_status.setText("Захват трафика завершён")
                    self.tcpdump_stop_btn.setEnabled(False)
                except Exception as e:
                    self.tcpdump_status.setText(f"Ошибка: {e}")
                    self.tcpdump_stop_btn.setEnabled(False)
            
            from threading import Thread
            thread = Thread(target=read_output, daemon=True)
            thread.start()
            
            self.tcpdump_status.setText("Захват трафика активен (tshark)")
            self.tcpdump_stop_btn.setEnabled(True)
            
        except Exception as e:
            self.tcpdump_status.setText(f"Ошибка: {e}")
            QMessageBox.critical(self, "Ошибка", f"Ошибка при запуске tshark:\n{e}")
    
    def stop_tcpdump(self):
        """Останавливает захват трафика"""
        if self.tcpdump_process:
            try:
                # Определяем тип процесса по команде или по наличию timeout
                process_args = str(getattr(self.tcpdump_process, 'args', ''))
                
                # Для pktmon (используется timeout как индикатор)
                if 'timeout' in process_args or 'cmd' in process_args:
                    # Останавливаем pktmon
                    try:
                        stop_process = subprocess.Popen(
                            ['pktmon', 'stop'],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                            text=True,
                            encoding='utf-8',
                            errors='replace'
                        )
                        stdout, stderr = stop_process.communicate(timeout=5)
                        if stdout:
                            self.tcpdump_output.append("")
                            self.tcpdump_output.append("Захват остановлен.")
                            self.tcpdump_output.append(stdout)
                    except:
                        pass
                    
                    # Завершаем процесс мониторинга
                    try:
                        self.tcpdump_process.terminate()
                        self.tcpdump_process.wait(timeout=2)
                    except:
                        try:
                            self.tcpdump_process.kill()
                        except:
                            pass
                    
                # Для netsh trace нужно остановить трассировку
                elif 'netsh' in process_args:
                    # Останавливаем netsh trace
                    stop_process = subprocess.Popen(
                        ['netsh', 'trace', 'stop'],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding='cp866',
                        errors='replace'
                    )
                    stop_process.wait()
                    
                    self.tcpdump_output.append("")
                    self.tcpdump_output.append("Захват трафика остановлен.")
                    self.tcpdump_output.append(f"Файл трассировки сохранён: {getattr(self, 'trace_file_path', 'неизвестно')}")
                    self.tcpdump_output.append("Для просмотра используйте Windows Performance Analyzer или конвертируйте .etl в другой формат.")
                else:
                    # Для tshark просто завершаем процесс
                    self.tcpdump_process.terminate()
                    self.tcpdump_process.wait()
                
                self.tcpdump_process = None
                self.tcpdump_status.setText("Захват трафика остановлен")
                self.tcpdump_stop_btn.setEnabled(False)
            except Exception as e:
                self.tcpdump_status.setText(f"Ошибка при остановке: {e}")
