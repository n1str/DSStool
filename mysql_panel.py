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
    QListWidgetItem, QMenu, QToolBar, QStatusBar, QPlainTextEdit,
    QSpinBox, QDoubleSpinBox, QDateTimeEdit, QDateEdit, QTimeEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QMimeDatabase, QTimer
from PyQt6.QtGui import QFont, QIcon, QAction, QKeySequence, QShortcut

from sigur_app.constants import TARGET_DIR, MYSQL_PATH, ENCODINGS
from sigur_app.themes import get_theme_manager
from sigur_app.settings import get_settings


class MySQLPanelDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MySQL - Работа с базой данных (DBeaver-like)")
        self.resize(1600, 900)
        self.setMinimumSize(1000, 600)
        
        self.theme_manager = get_theme_manager()
        self.settings = get_settings()
        self.password = None
        self.connected = False
        self.query_history = []
        self.query_bookmarks = []
        self.connections = []
        self.current_connection = None
        self.sql_tabs = {}  # Словарь для хранения вкладок SQL
        self.result_tabs_dict = {}  # Словарь для хранения результатов по вкладкам
        
        # Загружаем сохраненные данные
        self.load_saved_data()
        
        self.setup_ui()
        self.apply_theme()
        self.theme_manager.theme_changed.connect(self.on_theme_changed)

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Параметры подключения
        conn_group = QGroupBox("Параметры подключения")
        conn_layout = QVBoxLayout()
        
        conn_params = QHBoxLayout()
        conn_params.addWidget(QLabel("Хост:"))
        self.host_input = QLineEdit("localhost")
        conn_params.addWidget(self.host_input)
        
        conn_params.addWidget(QLabel("Порт:"))
        self.port_input = QLineEdit("3305")
        conn_params.addWidget(self.port_input)
        
        conn_params.addWidget(QLabel("Пользователь:"))
        self.user_input = QLineEdit("root")
        conn_params.addWidget(self.user_input)
        
        connect_btn = QPushButton("Подключиться")
        connect_btn.clicked.connect(self.connect_to_mysql)
        conn_params.addWidget(connect_btn)
        
        refresh_btn = QPushButton("Обновить")
        refresh_btn.clicked.connect(self.refresh_databases)
        conn_params.addWidget(refresh_btn)
        
        conn_layout.addLayout(conn_params)
        conn_group.setLayout(conn_layout)
        layout.addWidget(conn_group)

        # Основной сплиттер: дерево слева, SQL и результаты справа
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(main_splitter, 1)

        # Левая панель - дерево баз данных и таблиц
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        left_layout.addWidget(QLabel("<b>Базы данных и таблицы:</b>"))
        self.db_tree = QTreeWidget()
        self.db_tree.setHeaderLabel("Структура")
        self.db_tree.itemDoubleClicked.connect(self.on_tree_item_doubleclicked)
        self.db_tree.itemClicked.connect(self.on_tree_item_clicked)
        self.db_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.db_tree.customContextMenuRequested.connect(self.show_tree_context_menu)
        left_layout.addWidget(self.db_tree)
        
        main_splitter.addWidget(left_widget)
        main_splitter.setSizes([300, 1100])

        # Правая панель - SQL редактор с вкладками и результаты
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # Вертикальный сплиттер для SQL и результатов
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        
        # SQL редактор с вкладками
        sql_group = QGroupBox("SQL редактор")
        sql_layout = QVBoxLayout()
        
        # Панель инструментов для SQL
        sql_toolbar = QHBoxLayout()
        
        new_tab_btn = QPushButton("➕ Новый запрос")
        new_tab_btn.clicked.connect(self.create_new_sql_tab)
        sql_toolbar.addWidget(new_tab_btn)
        
        close_tab_btn = QPushButton("❌ Закрыть вкладку")
        close_tab_btn.clicked.connect(self.close_current_sql_tab)
        sql_toolbar.addWidget(close_tab_btn)
        
        sql_toolbar.addStretch()
        
        # Кнопки для истории и закладок
        history_btn = QPushButton("📜 История")
        history_btn.clicked.connect(self.show_query_history)
        sql_toolbar.addWidget(history_btn)
        
        bookmarks_btn = QPushButton("🔖 Закладки")
        bookmarks_btn.clicked.connect(self.show_bookmarks)
        sql_toolbar.addWidget(bookmarks_btn)
        
        sql_toolbar.addStretch()
        
        # Кнопки выполнения
        execute_btn = QPushButton("▶ Выполнить (F5)")
        execute_btn.clicked.connect(self.execute_query)
        sql_toolbar.addWidget(execute_btn)
        
        execute_selected_btn = QPushButton("▶ Выполнить выделенное")
        execute_selected_btn.clicked.connect(self.execute_selected_query)
        sql_toolbar.addWidget(execute_selected_btn)
        
        format_btn = QPushButton("✨ Форматировать")
        format_btn.clicked.connect(self.format_sql)
        sql_toolbar.addWidget(format_btn)
        
        clear_btn = QPushButton("🗑 Очистить")
        clear_btn.clicked.connect(self.clear_current_sql)
        sql_toolbar.addWidget(clear_btn)
        
        sql_layout.addLayout(sql_toolbar)
        
        # Вкладки для SQL запросов
        self.sql_tab_widget = QTabWidget()
        self.sql_tab_widget.setTabsClosable(True)
        self.sql_tab_widget.tabCloseRequested.connect(self.close_sql_tab)
        self.sql_tab_widget.currentChanged.connect(self.on_sql_tab_changed)
        sql_layout.addWidget(self.sql_tab_widget)
        
        sql_group.setLayout(sql_layout)
        right_splitter.addWidget(sql_group)
        
        # Результаты - используем вкладки для табличного и текстового вывода
        result_group = QGroupBox("Результаты")
        result_layout = QVBoxLayout()
        
        # Панель инструментов для результатов
        result_toolbar = QHBoxLayout()
        
        export_btn = QPushButton("💾 Экспорт")
        export_btn.clicked.connect(self.export_results)
        result_toolbar.addWidget(export_btn)
        
        search_label = QLabel("Поиск:")
        result_toolbar.addWidget(search_label)
        
        self.result_search = QLineEdit()
        self.result_search.setPlaceholderText("Поиск в результатах...")
        self.result_search.textChanged.connect(self.filter_results)
        result_toolbar.addWidget(self.result_search)
        
        result_toolbar.addStretch()
        
        result_layout.addLayout(result_toolbar)
        
        self.result_tabs = QTabWidget()
        
        # Вкладка с таблицей
        table_widget = QWidget()
        table_layout = QVBoxLayout(table_widget)
        self.result_table = QTableWidget()
        self.result_table.setFont(QFont("Consolas", 9))
        self.result_table.setAlternatingRowColors(True)
        self.result_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.result_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.SelectedClicked)
        self.result_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.result_table.customContextMenuRequested.connect(self.show_table_context_menu)
        self.result_table.itemChanged.connect(self.on_table_item_changed)
        table_layout.addWidget(self.result_table)
        self.result_tabs.addTab(table_widget, "Таблица")
        
        # Вкладка с текстовым выводом
        text_widget = QWidget()
        text_layout = QVBoxLayout(text_widget)
        self.result_edit = QTextEdit()
        self.result_edit.setFont(QFont("Consolas", 9))
        self.result_edit.setReadOnly(True)
        text_layout.addWidget(self.result_edit)
        self.result_tabs.addTab(text_widget, "Текст")
        
        result_layout.addWidget(self.result_tabs)
        result_group.setLayout(result_layout)
        right_splitter.addWidget(result_group)
        
        right_splitter.setSizes([400, 400])
        right_layout.addWidget(right_splitter, 1)
        
        main_splitter.addWidget(right_widget)
        
        # Создаем первую вкладку SQL
        self.create_new_sql_tab()
        
        # Горячие клавиши
        QShortcut(QKeySequence("F5"), self).activated.connect(self.execute_query)
        QShortcut(QKeySequence("Ctrl+T"), self).activated.connect(self.create_new_sql_tab)
        QShortcut(QKeySequence("Ctrl+W"), self).activated.connect(self.close_current_sql_tab)
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(lambda: self.result_search.setFocus())

        # Кнопки
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.close_dialog)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Статус-бар с расширенной информацией
        status_layout = QHBoxLayout()
        self.status_label = QLabel("Подключитесь к базе данных для начала работы")
        self.status_label.setStyleSheet("padding: 4px;")
        status_layout.addWidget(self.status_label)
        
        self.query_stats_label = QLabel("")
        self.query_stats_label.setStyleSheet("padding: 4px; color: #888;")
        status_layout.addWidget(self.query_stats_label)
        
        status_layout.addStretch()
        layout.addLayout(status_layout)
    
    def close_dialog(self):
        """Закрывает диалог с сохранением данных"""
        self.save_data()
        self.accept()
    
    def closeEvent(self, event):
        """Обработчик закрытия окна"""
        self.save_data()
        event.accept()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
    
    def on_theme_changed(self, theme):
        """Обработчик изменения темы"""
        self.apply_theme()
    
    def load_saved_data(self):
        """Загружает сохраненные данные (история, закладки, соединения)"""
        try:
            app_dir = Path(__file__).parent.parent
            data_file = app_dir / "mysql_data.json"
            if data_file.exists():
                with open(data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.query_history = data.get('query_history', [])
                    self.query_bookmarks = data.get('query_bookmarks', [])
                    self.connections = data.get('connections', [])
        except Exception as e:
            print(f"Ошибка загрузки данных: {e}")
    
    def save_data(self):
        """Сохраняет данные (история, закладки, соединения)"""
        try:
            app_dir = Path(__file__).parent.parent
            data_file = app_dir / "mysql_data.json"
            data = {
                'query_history': self.query_history[-100:],  # Сохраняем последние 100 запросов
                'query_bookmarks': self.query_bookmarks,
                'connections': self.connections
            }
            with open(data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Ошибка сохранения данных: {e}")
    
    def connect_to_mysql(self):
        """Подключается к MySQL и загружает список баз данных"""
        host = self.host_input.text().strip() or "localhost"
        port = self.port_input.text().strip() or "3305"
        user = self.user_input.text().strip() or "root"
        
        # Запрашиваем пароль
        from PyQt6.QtWidgets import QInputDialog
        password, ok = QInputDialog.getText(
            self, "Пароль MySQL", 
            f"Введите пароль для пользователя {user}:",
            QLineEdit.EchoMode.Password
        )
        
        if not ok:
            return
        
        self.password = password
        self.status_label.setText("Подключение к MySQL...")
        
        # Проверяем подключение и загружаем базы данных
        if self.test_connection(host, port, user, password):
            self.connected = True
            self.status_label.setText("Подключено. Загрузка баз данных...")
            self.refresh_databases()
        else:
            self.connected = False
            self.status_label.setText("Ошибка подключения")
    
    def test_connection(self, host, port, user, password):
        """Проверяет подключение к MySQL"""
        try:
            mysql_exe = MYSQL_PATH
            if not os.path.exists(mysql_exe):
                QMessageBox.critical(self, "Ошибка", 
                                   f"MySQL клиент не найден по пути:\n{mysql_exe}")
                return False
            
            env = os.environ.copy()
            env['MYSQL_PWD'] = password
            
            cmd = [mysql_exe, '-h', host, '-P', port, '-u', user, '-e', 'SELECT 1;']
            
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace',
                env=env
            )
            
            stdout, stderr = process.communicate(timeout=10)
            
            if process.returncode == 0:
                return True
            else:
                QMessageBox.warning(self, "Ошибка подключения", 
                                  f"Не удалось подключиться к MySQL:\n{stderr}")
                return False
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при подключении:\n{e}")
            return False
    
    def refresh_databases(self):
        """Загружает список баз данных и таблиц"""
        if not self.connected:
            QMessageBox.warning(self, "Ошибка", "Сначала подключитесь к MySQL")
            return
        
        self.status_label.setText("Загрузка баз данных...")
        self.db_tree.clear()
        
        host = self.host_input.text().strip() or "localhost"
        port = self.port_input.text().strip() or "3305"
        user = self.user_input.text().strip() or "root"
        
        try:
            # Получаем список баз данных
            databases = self.execute_simple_query(host, port, user, "SHOW DATABASES;")
            
            if not databases:
                self.status_label.setText("Базы данных не найдены")
                return
            
            # Парсим список баз данных (формат --table)
            db_list = []
            lines = databases.strip().split('\n')
            for line in lines:
                line = line.strip()
                # Пропускаем разделители и заголовки
                if not line or line.startswith('+') or line.startswith('-') or 'Database' in line:
                    continue
                # Парсим строку с данными (формат: | database_name |)
                if '|' in line:
                    parts = [p.strip() for p in line.split('|') if p.strip()]
                    if parts:
                        db_name = parts[0]
                        if db_name and db_name not in ['information_schema', 'performance_schema', 'mysql', 'sys', 'Database']:
                            db_list.append(db_name)
            
            # Добавляем базы данных в дерево
            for db_name in sorted(db_list):
                db_item = QTreeWidgetItem(self.db_tree, [db_name])
                db_item.setData(0, Qt.ItemDataRole.UserRole, {'type': 'database', 'name': db_name})
                # Добавляем заглушку для таблиц (будет загружена при раскрытии)
                table_item = QTreeWidgetItem(db_item, ["Загрузка..."])
                table_item.setData(0, Qt.ItemDataRole.UserRole, {'type': 'placeholder'})
            
            self.status_label.setText(f"Загружено баз данных: {len(db_list)}")
            
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при загрузке баз данных:\n{e}")
            self.status_label.setText("Ошибка загрузки")
    
    def show_tree_context_menu(self, position):
        """Показывает контекстное меню для дерева"""
        item = self.db_tree.itemAt(position)
        if not item:
            return
        
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return
        
        menu = QMenu(self)
        
        if data.get('type') == 'table':
            select_action = menu.addAction("📋 SELECT * FROM table")
            describe_action = menu.addAction("📊 Показать структуру")
            count_action = menu.addAction("🔢 Подсчитать строки")
            
            action = menu.exec(self.db_tree.mapToGlobal(position))
            
            if action == select_action:
                db_name = item.parent().data(0, Qt.ItemDataRole.UserRole)['name']
                table_name = data['name']
                query = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT 1000;"
                self.create_new_sql_tab(query)
            elif action == describe_action:
                db_name = item.parent().data(0, Qt.ItemDataRole.UserRole)['name']
                table_name = data['name']
                query = f"DESCRIBE `{db_name}`.`{table_name}`;"
                self.create_new_sql_tab(query)
            elif action == count_action:
                db_name = item.parent().data(0, Qt.ItemDataRole.UserRole)['name']
                table_name = data['name']
                query = f"SELECT COUNT(*) as total FROM `{db_name}`.`{table_name}`;"
                self.create_new_sql_tab(query)
        
        elif data.get('type') == 'database':
            show_tables_action = menu.addAction("📋 Показать таблицы")
            use_db_action = menu.addAction("🔧 USE database")
            
            action = menu.exec(self.db_tree.mapToGlobal(position))
            
            if action == show_tables_action:
                query = f"SHOW TABLES FROM `{data['name']}`;"
                self.create_new_sql_tab(query)
            elif action == use_db_action:
                query = f"USE `{data['name']}`;"
                self.create_new_sql_tab(query)
    
    def on_tree_item_clicked(self, item, column):
        """Обработчик клика по элементу дерева"""
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return
        
        if data.get('type') == 'database':
            # Загружаем таблицы для базы данных
            if item.childCount() == 1 and item.child(0).data(0, Qt.ItemDataRole.UserRole).get('type') == 'placeholder':
                self.load_tables_for_database(item, data['name'])
    
    def on_tree_item_doubleclicked(self, item, column):
        """Обработчик двойного клика по элементу дерева"""
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if not data:
            return
        
        if data.get('type') == 'table':
            # Автоматически выполняем SELECT * FROM table
            db_name = item.parent().data(0, Qt.ItemDataRole.UserRole)['name']
            table_name = data['name']
            query = f"SELECT * FROM `{db_name}`.`{table_name}` LIMIT 1000;"
            sql_edit = self.get_current_sql_editor()
            if sql_edit:
                sql_edit.setPlainText(query)
                self.execute_query()
        
        elif data.get('type') == 'database':
            # Показываем структуру базы данных
            self.show_database_structure(data['name'])
    
    def load_tables_for_database(self, db_item, db_name):
        """Загружает список таблиц для базы данных"""
        host = self.host_input.text().strip() or "localhost"
        port = self.port_input.text().strip() or "3305"
        user = self.user_input.text().strip() or "root"
        
        try:
            # Удаляем заглушку
            db_item.takeChild(0)
            
            # Получаем список таблиц
            tables = self.execute_simple_query(host, port, user, f"USE `{db_name}`; SHOW TABLES;")
            
            if not tables:
                return
            
            # Парсим список таблиц (формат --table)
            table_list = []
            lines = tables.strip().split('\n')
            for line in lines:
                line = line.strip()
                # Пропускаем разделители и заголовки
                if not line or line.startswith('+') or line.startswith('-') or 'Tables_in' in line:
                    continue
                # Парсим строку с данными (формат: | table_name |)
                if '|' in line:
                    parts = [p.strip() for p in line.split('|') if p.strip()]
                    if parts:
                        table_name = parts[0]
                        if table_name:
                            table_list.append(table_name)
            
            # Добавляем таблицы в дерево
            for table_name in sorted(table_list):
                table_item = QTreeWidgetItem(db_item, [table_name])
                table_item.setData(0, Qt.ItemDataRole.UserRole, {'type': 'table', 'name': table_name, 'database': db_name})
            
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Ошибка при загрузке таблиц:\n{e}")
    
    def execute_simple_query(self, host, port, user, query):
        """Выполняет простой запрос и возвращает результат"""
        try:
            mysql_exe = MYSQL_PATH
            if not os.path.exists(mysql_exe):
                return None
            
            env = os.environ.copy()
            env['MYSQL_PWD'] = self.password
            # Устанавливаем кодировку для MySQL клиента
            env['LANG'] = 'ru_RU.CP1251'
            env['LC_ALL'] = 'ru_RU.CP1251'
            
            cmd = [mysql_exe, '-h', host, '-P', port, '-u', user, '--table', '--default-character-set=cp1251']
            
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=False,  # Используем bytes для правильной обработки кодировки
                env=env
            )
            
            stdout_bytes, stderr_bytes = process.communicate(input=query.encode('utf-8'), timeout=10)
            
            # Пробуем разные кодировки для правильного отображения русского языка
            # Приоритет: cp1251 (Windows), затем cp866 (DOS), затем utf-8
            stdout = None
            for encoding in ['cp1251', 'cp866', 'utf-8', 'windows-1251']:
                try:
                    decoded = stdout_bytes.decode(encoding)
                    stdout = decoded
                    break
                except (UnicodeDecodeError, UnicodeError):
                    continue
            
            if stdout is None:
                # Если ничего не подошло, используем cp1251 с заменой ошибок
                stdout = stdout_bytes.decode('cp1251', errors='replace')
            
            stderr = stderr_bytes.decode('utf-8', errors='replace')
            
            if process.returncode == 0:
                return stdout
            else:
                return None
        except:
            return None

    def get_current_sql_editor(self):
        """Получает текущий SQL редактор"""
        current_index = self.sql_tab_widget.currentIndex()
        if current_index >= 0:
            widget = self.sql_tab_widget.widget(current_index)
            if widget:
                return widget.findChild(QTextEdit) or widget.findChild(QPlainTextEdit)
        return None
    
    def create_new_sql_tab(self, query_text=""):
        """Создает новую вкладку SQL"""
        tab_widget = QWidget()
        tab_layout = QVBoxLayout(tab_widget)
        tab_layout.setContentsMargins(0, 0, 0, 0)
        
        sql_edit = QTextEdit()
        sql_edit.setFont(QFont("Consolas", 10))
        sql_edit.setPlaceholderText("Введите SQL запрос здесь...\nНапример: SHOW DATABASES; или SELECT * FROM table_name;")
        if query_text:
            sql_edit.setPlainText(query_text)
        tab_layout.addWidget(sql_edit)
        
        tab_name = f"Запрос {len(self.sql_tabs) + 1}"
        tab_index = self.sql_tab_widget.addTab(tab_widget, tab_name)
        self.sql_tabs[tab_index] = sql_edit
        self.sql_tab_widget.setCurrentIndex(tab_index)
        
        return sql_edit
    
    def close_sql_tab(self, index):
        """Закрывает вкладку SQL"""
        if self.sql_tab_widget.count() <= 1:
            QMessageBox.information(self, "Информация", "Нельзя закрыть последнюю вкладку")
            return
        
        self.sql_tab_widget.removeTab(index)
        if index in self.sql_tabs:
            del self.sql_tabs[index]
        # Перенумеровываем оставшиеся вкладки
        new_tabs = {}
        for i in range(self.sql_tab_widget.count()):
            widget = self.sql_tab_widget.widget(i)
            sql_edit = widget.findChild(QTextEdit) or widget.findChild(QPlainTextEdit)
            if sql_edit:
                new_tabs[i] = sql_edit
        self.sql_tabs = new_tabs
    
    def close_current_sql_tab(self):
        """Закрывает текущую вкладку SQL"""
        current_index = self.sql_tab_widget.currentIndex()
        if current_index >= 0:
            self.close_sql_tab(current_index)
    
    def on_sql_tab_changed(self, index):
        """Обработчик изменения вкладки SQL"""
        pass
    
    def clear_current_sql(self):
        """Очищает текущий SQL редактор"""
        sql_edit = self.get_current_sql_editor()
        if sql_edit:
            sql_edit.clear()
    
    def execute_selected_query(self):
        """Выполняет выделенный текст в SQL редакторе"""
        sql_edit = self.get_current_sql_editor()
        if not sql_edit:
            return
        
        selected_text = sql_edit.textCursor().selectedText()
        if not selected_text:
            QMessageBox.information(self, "Информация", "Выделите текст для выполнения")
            return
        
        # Временно заменяем содержимое на выделенный текст
        original_text = sql_edit.toPlainText()
        sql_edit.setPlainText(selected_text)
        self.execute_query()
        sql_edit.setPlainText(original_text)
    
    def format_sql(self):
        """Форматирует SQL запрос"""
        sql_edit = self.get_current_sql_editor()
        if not sql_edit:
            return
        
        query = sql_edit.toPlainText()
        # Простое форматирование SQL
        formatted = self.simple_sql_format(query)
        sql_edit.setPlainText(formatted)
    
    def simple_sql_format(self, query):
        """Простое форматирование SQL"""
        # Базовая реализация форматирования
        query = query.strip()
        # Добавляем переносы строк после ключевых слов
        keywords = ['SELECT', 'FROM', 'WHERE', 'JOIN', 'INNER JOIN', 'LEFT JOIN', 'RIGHT JOIN', 
                   'GROUP BY', 'ORDER BY', 'HAVING', 'UNION', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'ALTER', 'DROP']
        
        for keyword in keywords:
            query = query.replace(f' {keyword} ', f'\n{keyword} ')
            query = query.replace(f' {keyword.lower()} ', f'\n{keyword.upper()} ')
        
        # Убираем лишние пробелы
        lines = [line.strip() for line in query.split('\n') if line.strip()]
        return '\n'.join(lines)
    
    def show_query_history(self):
        """Показывает историю запросов"""
        dialog = QDialog(self)
        dialog.setWindowTitle("История запросов")
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)
        
        list_widget = QListWidget()
        for i, item in enumerate(reversed(self.query_history[-50:])):  # Последние 50
            query_text = item.get('query', '')[:100]  # Первые 100 символов
            timestamp = item.get('timestamp', '')
            list_item = QListWidgetItem(f"[{timestamp}] {query_text}...")
            list_item.setData(Qt.ItemDataRole.UserRole, item)
            list_widget.addItem(list_item)
        
        layout.addWidget(list_widget)
        
        buttons = QHBoxLayout()
        use_btn = QPushButton("Использовать")
        use_btn.clicked.connect(lambda: self.use_query_from_history(list_widget, dialog))
        buttons.addWidget(use_btn)
        
        delete_btn = QPushButton("Удалить")
        delete_btn.clicked.connect(lambda: self.delete_query_from_history(list_widget))
        buttons.addWidget(delete_btn)
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        buttons.addWidget(close_btn)
        
        layout.addLayout(buttons)
        dialog.exec()
    
    def use_query_from_history(self, list_widget, dialog):
        """Использует запрос из истории"""
        current_item = list_widget.currentItem()
        if current_item:
            data = current_item.data(Qt.ItemDataRole.UserRole)
            query = data.get('query', '')
            self.create_new_sql_tab(query)
            dialog.accept()
    
    def delete_query_from_history(self, list_widget):
        """Удаляет запрос из истории"""
        current_item = list_widget.currentItem()
        if current_item:
            data = current_item.data(Qt.ItemDataRole.UserRole)
            self.query_history = [h for h in self.query_history if h != data]
            list_widget.takeItem(list_widget.currentRow())
            self.save_data()
    
    def show_bookmarks(self):
        """Показывает закладки запросов"""
        dialog = QDialog(self)
        dialog.setWindowTitle("Закладки запросов")
        dialog.resize(800, 600)
        layout = QVBoxLayout(dialog)
        
        list_widget = QListWidget()
        for item in self.query_bookmarks:
            name = item.get('name', 'Без названия')
            query_text = item.get('query', '')[:100]
            list_item = QListWidgetItem(f"{name}: {query_text}...")
            list_item.setData(Qt.ItemDataRole.UserRole, item)
            list_widget.addItem(list_item)
        
        layout.addWidget(list_widget)
        
        buttons = QHBoxLayout()
        use_btn = QPushButton("Использовать")
        use_btn.clicked.connect(lambda: self.use_bookmark(list_widget, dialog))
        buttons.addWidget(use_btn)
        
        add_btn = QPushButton("Добавить текущий")
        add_btn.clicked.connect(lambda: self.add_current_to_bookmarks(list_widget))
        buttons.addWidget(add_btn)
        
        delete_btn = QPushButton("Удалить")
        delete_btn.clicked.connect(lambda: self.delete_bookmark(list_widget))
        buttons.addWidget(delete_btn)
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        buttons.addWidget(close_btn)
        
        layout.addLayout(buttons)
        dialog.exec()
    
    def use_bookmark(self, list_widget, dialog):
        """Использует закладку"""
        current_item = list_widget.currentItem()
        if current_item:
            data = current_item.data(Qt.ItemDataRole.UserRole)
            query = data.get('query', '')
            self.create_new_sql_tab(query)
            dialog.accept()
    
    def add_current_to_bookmarks(self, list_widget):
        """Добавляет текущий запрос в закладки"""
        sql_edit = self.get_current_sql_editor()
        if not sql_edit:
            return
        
        query = sql_edit.toPlainText().strip()
        if not query:
            QMessageBox.warning(self, "Ошибка", "Нет запроса для добавления")
            return
        
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Новая закладка", "Название закладки:")
        if ok and name:
            bookmark = {'name': name, 'query': query, 'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
            self.query_bookmarks.append(bookmark)
            list_item = QListWidgetItem(f"{name}: {query[:100]}...")
            list_item.setData(Qt.ItemDataRole.UserRole, bookmark)
            list_widget.addItem(list_item)
            self.save_data()
    
    def delete_bookmark(self, list_widget):
        """Удаляет закладку"""
        current_item = list_widget.currentItem()
        if current_item:
            data = current_item.data(Qt.ItemDataRole.UserRole)
            self.query_bookmarks = [b for b in self.query_bookmarks if b != data]
            list_widget.takeItem(list_widget.currentRow())
            self.save_data()
    
    def filter_results(self, text):
        """Фильтрует результаты таблицы"""
        if not text:
            # Показываем все строки
            for row in range(self.result_table.rowCount()):
                self.result_table.setRowHidden(row, False)
            return
        
        text_lower = text.lower()
        for row in range(self.result_table.rowCount()):
            match = False
            for col in range(self.result_table.columnCount()):
                item = self.result_table.item(row, col)
                if item and text_lower in item.text().lower():
                    match = True
                    break
            self.result_table.setRowHidden(row, not match)
    
    def on_table_item_changed(self, item):
        """Обработчик изменения элемента таблицы"""
        # Здесь можно добавить логику для обновления данных в БД
        pass
    
    def export_results(self):
        """Экспортирует результаты в различные форматы"""
        if self.result_table.rowCount() == 0:
            QMessageBox.information(self, "Информация", "Нет данных для экспорта")
            return
        
        formats = "CSV файлы (*.csv);;JSON файлы (*.json);;SQL файлы (*.sql);;Все файлы (*)"
        path, selected_filter = QFileDialog.getSaveFileName(
            self, "Экспорт результатов", "mysql_export", formats
        )
        
        if not path:
            return
        
        try:
            if selected_filter.startswith("CSV"):
                self.export_to_csv(path)
            elif selected_filter.startswith("JSON"):
                self.export_to_json(path)
            elif selected_filter.startswith("SQL"):
                self.export_to_sql(path)
            
            QMessageBox.information(self, "Готово", f"Данные экспортированы в:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка экспорта:\n{e}")
    
    def export_to_csv(self, path):
        """Экспортирует в CSV"""
        import csv
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f, delimiter=';')
            # Заголовки
            headers = []
            for col in range(self.result_table.columnCount()):
                header = self.result_table.horizontalHeaderItem(col)
                headers.append(header.text() if header else f"Column{col+1}")
            writer.writerow(headers)
            # Данные
            for row in range(self.result_table.rowCount()):
                row_data = []
                for col in range(self.result_table.columnCount()):
                    item = self.result_table.item(row, col)
                    row_data.append(item.text() if item else "")
                writer.writerow(row_data)
    
    def export_to_json(self, path):
        """Экспортирует в JSON"""
        headers = []
        for col in range(self.result_table.columnCount()):
            header = self.result_table.horizontalHeaderItem(col)
            headers.append(header.text() if header else f"Column{col+1}")
        
        data = []
        for row in range(self.result_table.rowCount()):
            row_dict = {}
            for col in range(self.result_table.columnCount()):
                item = self.result_table.item(row, col)
                row_dict[headers[col]] = item.text() if item else ""
            data.append(row_dict)
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def export_to_sql(self, path):
        """Экспортирует в SQL INSERT statements"""
        headers = []
        for col in range(self.result_table.columnCount()):
            header = self.result_table.horizontalHeaderItem(col)
            headers.append(header.text() if header else f"Column{col+1}")
        
        with open(path, 'w', encoding='utf-8') as f:
            for row in range(self.result_table.rowCount()):
                values = []
                for col in range(self.result_table.columnCount()):
                    item = self.result_table.item(row, col)
                    value = item.text() if item else ""
                    # Экранируем кавычки
                    value = value.replace("'", "''")
                    values.append(f"'{value}'")
                
                columns = ", ".join([f"`{h}`" for h in headers])
                values_str = ", ".join(values)
                f.write(f"INSERT INTO `table_name` ({columns}) VALUES ({values_str});\n")
    
    def execute_query(self):
        """Выполняет SQL запрос через mysql клиент"""
        sql_edit = self.get_current_sql_editor()
        if not sql_edit:
            QMessageBox.warning(self, "Ошибка", "Нет активного SQL редактора")
            return
        
        query = sql_edit.toPlainText().strip()
        if not query:
            QMessageBox.warning(self, "Ошибка", "Введите SQL запрос")
            return

        if not self.connected:
            QMessageBox.warning(self, "Ошибка", "Сначала подключитесь к MySQL")
            return

        host = self.host_input.text().strip() or "localhost"
        port = self.port_input.text().strip() or "3305"
        user = self.user_input.text().strip() or "root"

        self.status_label.setText("Выполнение запроса...")
        self.result_edit.clear()
        self.query_stats_label.setText("")
        
        start_time = time.time()

        # Формируем команду mysql с указанным путём
        mysql_exe = MYSQL_PATH
        if not os.path.exists(mysql_exe):
            QMessageBox.critical(self, "Ошибка", 
                               f"MySQL клиент не найден по пути:\n{mysql_exe}\n\n"
                               "Проверьте правильность пути.")
            self.status_label.setText("MySQL клиент не найден")
            return
        
        cmd = [mysql_exe, '-h', host, '-P', port, '-u', user]

        try:
            # Используем сохранённый пароль
            if not self.password:
                from PyQt6.QtWidgets import QInputDialog
                password, ok = QInputDialog.getText(
                    self, "Пароль MySQL", 
                    f"Введите пароль для пользователя {user}:",
                    QLineEdit.EchoMode.Password
                )
                
                if not ok:
                    self.status_label.setText("Отменено пользователем")
                    return
                self.password = password

            # Выполняем запрос через mysql клиент
            # Используем переменную окружения для пароля (более безопасно, чем командная строка)
            env = os.environ.copy()
            env['MYSQL_PWD'] = self.password
            # Устанавливаем кодировку для MySQL клиента
            env['LANG'] = 'ru_RU.CP1251'
            env['LC_ALL'] = 'ru_RU.CP1251'
            
            # Удаляем параметр -p, так как используем переменную окружения
            cmd = [c for c in cmd if c != '-p']
            
            # Добавляем параметры для табличного вывода и кодировки
            # Используем --table для красивого табличного вывода, который можно парсить
            cmd.extend(['--table', '--default-character-set=cp1251'])
            
            # Передаём SQL запрос через stdin
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=False,  # Используем bytes для правильной обработки кодировки
                env=env
            )
            
            stdout_bytes, stderr_bytes = process.communicate(input=query.encode('utf-8'), timeout=30)
            
            # Пробуем разные кодировки для правильного отображения русского языка
            # Приоритет: cp1251 (Windows), затем cp866 (DOS), затем utf-8
            stdout = None
            for encoding in ['cp1251', 'cp866', 'utf-8', 'windows-1251']:
                try:
                    decoded = stdout_bytes.decode(encoding)
                    stdout = decoded
                    break
                except (UnicodeDecodeError, UnicodeError):
                    continue
            
            if stdout is None:
                # Если ничего не подошло, используем cp1251 с заменой ошибок
                stdout = stdout_bytes.decode('cp1251', errors='replace')
            
            stderr = stderr_bytes.decode('utf-8', errors='replace')
            
            if process.returncode == 0:
                if stdout.strip():
                    # Пытаемся отобразить результаты в таблице
                    if self.parse_and_display_table(stdout, query):
                        # Если удалось распарсить в таблицу, показываем вкладку с таблицей
                        self.result_tabs.setCurrentIndex(0)
                        self.result_edit.setPlainText(stdout)  # Также сохраняем текстовый вывод
                    else:
                        # Если не удалось распарсить, показываем текстовый вывод
                        self.result_edit.setPlainText(stdout)
                        self.result_tabs.setCurrentIndex(1)
                    elapsed_time = time.time() - start_time
                    rows_count = self.result_table.rowCount()
                    self.status_label.setText("Запрос выполнен успешно")
                    self.query_stats_label.setText(f"Время: {elapsed_time:.3f}с | Строк: {rows_count}")
                    
                    # Добавляем в историю
                    self.query_history.append({
                        'query': query,
                        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'rows': rows_count,
                        'time': elapsed_time
                    })
                    self.save_data()
                else:
                    elapsed_time = time.time() - start_time
                    self.result_edit.setPlainText("Запрос выполнен успешно (нет результатов)")
                    self.result_table.setRowCount(0)
                    self.result_table.setColumnCount(0)
                    self.result_tabs.setCurrentIndex(1)
                    self.status_label.setText("Запрос выполнен успешно")
                    self.query_stats_label.setText(f"Время: {elapsed_time:.3f}с | Строк: 0")
                    
                    # Добавляем в историю
                    self.query_history.append({
                        'query': query,
                        'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        'rows': 0,
                        'time': elapsed_time
                    })
                    self.save_data()
            else:
                error_msg = stderr if stderr else "Неизвестная ошибка"
                self.result_edit.setPlainText(f"ОШИБКА:\n{error_msg}")
                self.result_table.setRowCount(0)
                self.result_table.setColumnCount(0)
                self.result_tabs.setCurrentIndex(1)
                self.status_label.setText("Ошибка выполнения запроса")
                QMessageBox.warning(self, "Ошибка MySQL", f"Ошибка выполнения запроса:\n{error_msg}")
                
        except subprocess.TimeoutExpired:
            process.kill()
            error_msg = "Запрос превысил время ожидания (30 секунд)"
            self.result_edit.setPlainText(f"ОШИБКА:\n{error_msg}")
            self.status_label.setText("Таймаут выполнения запроса")
            QMessageBox.warning(self, "Ошибка", error_msg)
        except FileNotFoundError:
            error_msg = f"MySQL клиент не найден по пути:\n{MYSQL_PATH}"
            self.result_edit.setPlainText(f"ОШИБКА:\n{error_msg}")
            self.result_table.setRowCount(0)
            self.result_table.setColumnCount(0)
            self.result_tabs.setCurrentIndex(1)
            self.status_label.setText("MySQL клиент не найден")
            QMessageBox.critical(self, "Ошибка", error_msg)
        except Exception as e:
            error_msg = f"Ошибка при выполнении запроса: {e}"
            self.result_edit.setPlainText(f"ОШИБКА:\n{error_msg}")
            self.result_table.setRowCount(0)
            self.result_table.setColumnCount(0)
            self.result_tabs.setCurrentIndex(1)
            self.status_label.setText("Ошибка выполнения")
            QMessageBox.critical(self, "Ошибка", error_msg)

    def parse_and_display_table(self, output, query):
        """Парсит вывод MySQL и отображает в таблице"""
        # Используем формат --table, который включает заголовки
        return self.parse_table_format(output)
    
    def parse_table_format(self, output):
        """Парсит вывод в формате --table"""
        try:
            lines = [line for line in output.strip().split('\n') if line.strip()]
            if len(lines) < 2:
                return False
            
            # В формате --table структура:
            # +----+----+----+  (разделитель)
            # | col1 | col2 |  (заголовки)
            # +----+----+----+  (разделитель)
            # | val1 | val2 |  (данные)
            # +----+----+----+  (разделитель в конце)
            
            headers = None
            data_start_idx = 0
            
            # Ищем строку с заголовками (первая строка с |, которая не начинается с +)
            for i, line in enumerate(lines):
                line_stripped = line.strip()
                if '|' in line_stripped and not line_stripped.startswith('+') and not line_stripped.startswith('-'):
                    # Это строка с данными или заголовками
                    # Разделяем по | и убираем пустые элементы по краям
                    parts = [p.strip() for p in line_stripped.split('|')]
                    # Убираем пустые элементы в начале и конце (из-за | в начале и конце строки)
                    parts = [p for p in parts if p]
                    
                    if headers is None and len(parts) > 0:
                        headers = parts
                        # Ищем следующую строку с разделителем, после неё начинаются данные
                        for j in range(i + 1, len(lines)):
                            if lines[j].strip().startswith('+') or lines[j].strip().startswith('-'):
                                data_start_idx = j + 1
                                break
                        break
            
            if headers is None or len(headers) == 0:
                return False
            
            # Парсим данные
            data_rows = []
            for line in lines[data_start_idx:]:
                line_stripped = line.strip()
                # Пропускаем разделители
                if line_stripped.startswith('+') or line_stripped.startswith('-') or not line_stripped:
                    continue
                
                if '|' in line_stripped:
                    parts = [p.strip() for p in line_stripped.split('|')]
                    parts = [p for p in parts if p]  # Убираем пустые
                    
                    # Проверяем, что количество колонок совпадает
                    if len(parts) == len(headers):
                        data_rows.append(parts)
                    elif len(parts) > 0:
                        # Если колонок больше или меньше, всё равно добавляем (может быть NULL или длинные значения)
                        # Дополняем или обрезаем до нужного количества
                        while len(parts) < len(headers):
                            parts.append("")
                        if len(parts) > len(headers):
                            parts = parts[:len(headers)]
                        data_rows.append(parts)
            
            if not data_rows:
                # Если нет данных, но есть заголовки, показываем пустую таблицу
                self.result_table.setColumnCount(len(headers))
                self.result_table.setHorizontalHeaderLabels(headers)
                self.result_table.setRowCount(0)
                self.status_label.setText("Запрос выполнен успешно. Найдено строк: 0")
                return True
            
            # Заполняем таблицу
            self.result_table.setColumnCount(len(headers))
            self.result_table.setHorizontalHeaderLabels(headers)
            self.result_table.setRowCount(len(data_rows))
            
            for row_idx, row_data in enumerate(data_rows):
                for col_idx in range(min(len(row_data), len(headers))):
                    value = str(row_data[col_idx]) if col_idx < len(row_data) else ""
                    item = QTableWidgetItem(value)
                    self.result_table.setItem(row_idx, col_idx, item)
            
            # Настраиваем размеры колонок
            self.result_table.resizeColumnsToContents()
            
            # Обновляем статус с количеством строк
            self.status_label.setText(f"Запрос выполнен успешно. Найдено строк: {len(data_rows)}")
            
            return True
            
        except Exception as e:
            # Если не удалось распарсить, возвращаем False
            return False
    
    def get_column_headers(self, query):
        """Получает заголовки колонок для SELECT запроса"""
        try:
            # Извлекаем SELECT часть и получаем имена колонок
            # Это упрощённый подход - для сложных запросов может не работать
            query_upper = query.upper().strip()
            if not query_upper.startswith('SELECT'):
                return None
            
            # Пытаемся получить DESCRIBE для определения структуры
            # Но это сложно без знания таблицы, поэтому просто возвращаем None
            # и используем номера колонок
            return None
        except:
            return None
    
    def show_table_context_menu(self, position):
        """Показывает контекстное меню для таблицы результатов"""
        menu = QMenu(self)
        
        copy_cell_action = menu.addAction("📋 Копировать ячейку")
        copy_row_action = menu.addAction("📋 Копировать строку")
        copy_all_action = menu.addAction("📋 Копировать всё")
        menu.addSeparator()
        export_action = menu.addAction("💾 Экспорт результатов")
        menu.addSeparator()
        show_structure_action = menu.addAction("📊 Показать структуру")
        
        action = menu.exec(self.result_table.mapToGlobal(position))
        
        if action == copy_cell_action:
            self.copy_selected_cell()
        elif action == copy_row_action:
            self.copy_selected_row()
        elif action == copy_all_action:
            self.copy_all_table()
        elif action == export_action:
            self.export_results()
        elif action == show_structure_action:
            self.show_table_structure()
    
    def show_table_structure(self):
        """Показывает структуру таблицы из результатов"""
        # Пытаемся определить таблицу из последнего запроса
        sql_edit = self.get_current_sql_editor()
        if sql_edit:
            query = sql_edit.toPlainText().upper()
            # Простая попытка извлечь имя таблицы
            if 'FROM' in query:
                parts = query.split('FROM')
                if len(parts) > 1:
                    table_part = parts[1].split()[0].strip('`')
                    # Показываем диалог со структурой
                    self.show_table_info_dialog(table_part)
    
    def show_table_info_dialog(self, table_name):
        """Показывает информацию о таблице"""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Структура таблицы: {table_name}")
        dialog.resize(900, 600)
        layout = QVBoxLayout(dialog)
        
        # Выполняем DESCRIBE для получения структуры
        query = f"DESCRIBE `{table_name}`;"
        host = self.host_input.text().strip() or "localhost"
        port = self.port_input.text().strip() or "3305"
        user = self.user_input.text().strip() or "root"
        
        result = self.execute_simple_query(host, port, user, query)
        if result:
            table = QTableWidget()
            table.setColumnCount(6)
            table.setHorizontalHeaderLabels(["Поле", "Тип", "Null", "Ключ", "По умолчанию", "Дополнительно"])
            
            # Парсим результат DESCRIBE
            lines = [line for line in result.strip().split('\n') if line.strip()]
            headers = None
            data_start = 0
            
            for i, line in enumerate(lines):
                if '|' in line and not line.strip().startswith('+'):
                    parts = [p.strip() for p in line.split('|') if p.strip()]
                    if headers is None and len(parts) >= 6:
                        headers = parts
                        data_start = i + 2
                        break
            
            if headers:
                data_rows = []
                for line in lines[data_start:]:
                    if '|' in line and not line.strip().startswith('+'):
                        parts = [p.strip() for p in line.split('|') if p.strip()]
                        if len(parts) >= 6:
                            data_rows.append(parts[:6])
                
                table.setRowCount(len(data_rows))
                for row_idx, row_data in enumerate(data_rows):
                    for col_idx in range(min(len(row_data), 6)):
                        item = QTableWidgetItem(row_data[col_idx])
                        table.setItem(row_idx, col_idx, item)
                
                table.resizeColumnsToContents()
                layout.addWidget(table)
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        
        dialog.exec()
    
    def show_database_structure(self, db_name):
        """Показывает структуру базы данных"""
        # Создаем новую вкладку с информацией о БД
        query = f"SHOW TABLES FROM `{db_name}`;"
        self.create_new_sql_tab(query)
    
    def copy_selected_cell(self):
        """Копирует выбранную ячейку в буфер обмена"""
        current_item = self.result_table.currentItem()
        if current_item:
            clipboard = QApplication.clipboard()
            clipboard.setText(current_item.text())
    
    def copy_selected_row(self):
        """Копирует выбранную строку в буфер обмена"""
        current_row = self.result_table.currentRow()
        if current_row >= 0:
            row_data = []
            for col in range(self.result_table.columnCount()):
                item = self.result_table.item(current_row, col)
                value = item.text() if item else ""
                row_data.append(value)
            clipboard = QApplication.clipboard()
            clipboard.setText("\t".join(row_data))
    
    def copy_all_table(self):
        """Копирует всю таблицу в буфер обмена"""
        if self.result_table.rowCount() == 0:
            return
        
        # Копируем заголовки
        headers = []
        for col in range(self.result_table.columnCount()):
            headers.append(self.result_table.horizontalHeaderItem(col).text() if self.result_table.horizontalHeaderItem(col) else f"Колонка {col+1}")
        
        lines = ["\t".join(headers)]
        
        # Копируем данные
        for row in range(self.result_table.rowCount()):
            row_data = []
            for col in range(self.result_table.columnCount()):
                item = self.result_table.item(row, col)
                value = item.text() if item else ""
                row_data.append(value)
            lines.append("\t".join(row_data))
        
        clipboard = QApplication.clipboard()
        clipboard.setText("\n".join(lines))

