"""Расширенный поиск с регулярными выражениями и фильтрами"""
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QCheckBox, QGroupBox, QMessageBox, QLineEdit,
    QDateEdit, QTimeEdit, QComboBox, QSpinBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QDate, QTime
from PyQt6.QtGui import QFont, QTextCharFormat, QColor

from sigur_app.constants import TARGET_DIR, ENCODINGS
from sigur_app.themes import get_theme_manager


class AdvancedSearchThread(QThread):
    """Поток для расширенного поиска"""
    results_ready = pyqtSignal(list)
    progress = pyqtSignal(str)
    finished = pyqtSignal()
    
    def __init__(self, search_params):
        super().__init__()
        self.search_params = search_params
        
    def run(self):
        """Выполняет поиск"""
        results = []
        total_files = 0
        processed_files = 0
        
        try:
            # Собираем список файлов для поиска
            files_to_search = []
            for root, _, filenames in os.walk(TARGET_DIR):
                for f in filenames:
                    if f.lower().endswith(('.log', '.txt')):
                        files_to_search.append(os.path.join(root, f))
            
            total_files = len(files_to_search)
            self.progress.emit(f"Найдено файлов для поиска: {total_files}")
            
            # Компилируем регулярное выражение
            pattern = self.search_params.get('pattern', '')
            use_regex = self.search_params.get('use_regex', False)
            case_sensitive = self.search_params.get('case_sensitive', False)
            
            if use_regex:
                try:
                    flags = 0 if case_sensitive else re.IGNORECASE
                    regex = re.compile(pattern, flags)
                except re.error as e:
                    self.progress.emit(f"Ошибка в регулярном выражении: {e}")
                    self.results_ready.emit([])
                    self.finished.emit()
                    return
            else:
                # Простой поиск
                pattern_lower = pattern.lower() if not case_sensitive else pattern
                regex = None
            
            # Фильтры по дате
            date_from = self.search_params.get('date_from')
            date_to = self.search_params.get('date_to')
            filter_by_date = self.search_params.get('filter_by_date', False)
            
            # Фильтры по размеру файла
            min_size = self.search_params.get('min_size', 0)
            max_size = self.search_params.get('max_size', 0)
            filter_by_size = self.search_params.get('filter_by_size', False)
            
            # Максимальное количество результатов
            max_results = self.search_params.get('max_results', 10000)
            
            # Поиск по файлам
            for file_path in files_to_search:
                if self.isInterruptionRequested():
                    break
                    
                processed_files += 1
                if processed_files % 10 == 0:
                    self.progress.emit(f"Обработано файлов: {processed_files}/{total_files}, найдено совпадений: {len(results)}")
                
                # Проверка размера файла
                if filter_by_size:
                    try:
                        file_size = os.path.getsize(file_path)
                        if min_size > 0 and file_size < min_size:
                            continue
                        if max_size > 0 and file_size > max_size:
                            continue
                    except:
                        continue
                
                # Проверка даты модификации
                if filter_by_date:
                    try:
                        mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                        if date_from and mtime < date_from:
                            continue
                        if date_to and mtime > date_to:
                            continue
                    except:
                        continue
                
                # Поиск в файле
                try:
                    encoding = None
                    for enc in ENCODINGS:
                        try:
                            with open(file_path, 'r', encoding=enc, errors='ignore') as f:
                                # Читаем только первые N строк для проверки кодировки
                                f.read(100)
                            encoding = enc
                            break
                        except:
                            continue
                    
                    if encoding is None:
                        encoding = 'utf-8'
                    
                    with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                        line_num = 0
                        for line in f:
                            line_num += 1
                            
                            if len(results) >= max_results:
                                break
                            
                            # Поиск
                            found = False
                            if use_regex:
                                if regex.search(line):
                                    found = True
                            else:
                                if case_sensitive:
                                    if pattern in line:
                                        found = True
                                else:
                                    if pattern_lower in line.lower():
                                        found = True
                            
                            if found:
                                # Извлекаем контекст
                                context_before = ""
                                context_after = ""
                                
                                # Сохраняем позицию
                                pos = f.tell()
                                
                                # Читаем предыдущие строки для контекста
                                if self.search_params.get('show_context', False):
                                    context_lines = self.search_params.get('context_lines', 2)
                                    # Для простоты, используем текущую строку
                                    context_before = line[:200] if len(line) > 200 else line
                                
                                results.append({
                                    'file': file_path,
                                    'line': line_num,
                                    'text': line.rstrip('\n\r'),
                                    'context_before': context_before,
                                    'context_after': context_after
                                })
                                
                except Exception as e:
                    continue
            
            self.progress.emit(f"Поиск завершён. Найдено совпадений: {len(results)}")
            self.results_ready.emit(results)
            
        except Exception as e:
            self.progress.emit(f"Ошибка поиска: {e}")
            self.results_ready.emit([])
        finally:
            self.finished.emit()


class AdvancedSearchDialog(QDialog):
    """Диалог расширенного поиска"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Расширенный поиск")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 600)
        
        self.theme_manager = get_theme_manager()
        self.search_thread = None
        self.results = []
        
        self.setup_ui()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Параметры поиска
        search_group = QGroupBox("Параметры поиска")
        search_layout = QVBoxLayout()
        
        # Строка поиска
        pattern_layout = QHBoxLayout()
        pattern_layout.addWidget(QLabel("Поисковый запрос:"))
        self.pattern_input = QLineEdit()
        self.pattern_input.setPlaceholderText("Введите текст или регулярное выражение...")
        pattern_layout.addWidget(self.pattern_input, 1)
        
        self.use_regex_check = QCheckBox("Регулярные выражения")
        pattern_layout.addWidget(self.use_regex_check)
        
        self.case_sensitive_check = QCheckBox("Учитывать регистр")
        pattern_layout.addWidget(self.case_sensitive_check)
        
        search_layout.addLayout(pattern_layout)
        
        # Фильтры
        filters_layout = QHBoxLayout()
        
        # Фильтр по дате
        date_group = QGroupBox("Фильтр по дате модификации")
        date_layout = QHBoxLayout()
        
        self.filter_date_check = QCheckBox("Включить фильтр")
        date_layout.addWidget(self.filter_date_check)
        
        date_layout.addWidget(QLabel("От:"))
        self.date_from = QDateEdit()
        self.date_from.setDate(QDate.currentDate().addDays(-30))
        self.date_from.setCalendarPopup(True)
        date_layout.addWidget(self.date_from)
        
        date_layout.addWidget(QLabel("До:"))
        self.date_to = QDateEdit()
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setCalendarPopup(True)
        date_layout.addWidget(self.date_to)
        
        date_group.setLayout(date_layout)
        filters_layout.addWidget(date_group)
        
        # Фильтр по размеру
        size_group = QGroupBox("Фильтр по размеру файла")
        size_layout = QHBoxLayout()
        
        self.filter_size_check = QCheckBox("Включить фильтр")
        size_layout.addWidget(self.filter_size_check)
        
        size_layout.addWidget(QLabel("От (КБ):"))
        self.min_size = QSpinBox()
        self.min_size.setRange(0, 1000000)
        self.min_size.setValue(0)
        size_layout.addWidget(self.min_size)
        
        size_layout.addWidget(QLabel("До (КБ):"))
        self.max_size = QSpinBox()
        self.max_size.setRange(0, 1000000)
        self.max_size.setValue(0)
        size_layout.addWidget(self.max_size)
        
        size_group.setLayout(size_layout)
        filters_layout.addWidget(size_group)
        
        # Дополнительные опции
        options_layout = QHBoxLayout()
        
        self.show_context_check = QCheckBox("Показывать контекст")
        options_layout.addWidget(self.show_context_check)
        
        options_layout.addWidget(QLabel("Строк контекста:"))
        self.context_lines = QSpinBox()
        self.context_lines.setRange(0, 10)
        self.context_lines.setValue(2)
        options_layout.addWidget(self.context_lines)
        
        options_layout.addWidget(QLabel("Макс. результатов:"))
        self.max_results = QSpinBox()
        self.max_results.setRange(100, 100000)
        self.max_results.setValue(10000)
        options_layout.addWidget(self.max_results)
        
        options_layout.addStretch()
        
        search_layout.addLayout(filters_layout)
        search_layout.addLayout(options_layout)
        search_group.setLayout(search_layout)
        layout.addWidget(search_group)
        
        # Кнопки управления
        buttons_layout = QHBoxLayout()
        
        self.search_btn = QPushButton("🔍 Начать поиск")
        self.search_btn.clicked.connect(self.start_search)
        buttons_layout.addWidget(self.search_btn)
        
        self.stop_btn = QPushButton("⏹ Остановить")
        self.stop_btn.clicked.connect(self.stop_search)
        self.stop_btn.setEnabled(False)
        buttons_layout.addWidget(self.stop_btn)
        
        self.export_btn = QPushButton("💾 Экспорт результатов")
        self.export_btn.clicked.connect(self.export_results)
        self.export_btn.setEnabled(False)
        buttons_layout.addWidget(self.export_btn)
        
        buttons_layout.addStretch()
        
        layout.addLayout(buttons_layout)
        
        # Результаты
        results_group = QGroupBox("Результаты поиска")
        results_layout = QVBoxLayout()
        
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(4)
        self.results_table.setHorizontalHeaderLabels(["Файл", "Строка", "Текст", "Путь"])
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.itemDoubleClicked.connect(self.on_result_double_clicked)
        self.results_table.setStyleSheet("""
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
        
        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        
        results_layout.addWidget(self.results_table)
        results_group.setLayout(results_layout)
        layout.addWidget(results_group, 1)
        
        # Статус
        self.status_label = QLabel("Готов к поиску")
        layout.addWidget(self.status_label)
        
    def start_search(self):
        """Запуск поиска"""
        pattern = self.pattern_input.text().strip()
        if not pattern:
            QMessageBox.warning(self, "Ошибка", "Введите поисковый запрос")
            return
        
        # Собираем параметры
        search_params = {
            'pattern': pattern,
            'use_regex': self.use_regex_check.isChecked(),
            'case_sensitive': self.case_sensitive_check.isChecked(),
            'filter_by_date': self.filter_date_check.isChecked(),
            'date_from': None,
            'date_to': None,
            'filter_by_size': self.filter_size_check.isChecked(),
            'min_size': self.min_size.value() * 1024 if self.filter_size_check.isChecked() else 0,
            'max_size': self.max_size.value() * 1024 if self.filter_size_check.isChecked() and self.max_size.value() > 0 else 0,
            'show_context': self.show_context_check.isChecked(),
            'context_lines': self.context_lines.value(),
            'max_results': self.max_results.value()
        }
        
        if search_params['filter_by_date']:
            date_from = self.date_from.date().toPyDate()
            time_from = QTime(0, 0, 0)
            search_params['date_from'] = datetime.combine(date_from, time_from.toPyTime())
            
            date_to = self.date_to.date().toPyDate()
            time_to = QTime(23, 59, 59)
            search_params['date_to'] = datetime.combine(date_to, time_to.toPyTime())
        
        # Очищаем предыдущие результаты
        self.results_table.setRowCount(0)
        self.results = []
        
        # Запускаем поиск
        self.search_thread = AdvancedSearchThread(search_params)
        self.search_thread.results_ready.connect(self.on_results_ready)
        self.search_thread.progress.connect(self.status_label.setText)
        self.search_thread.finished.connect(self.on_search_finished)
        self.search_thread.start()
        
        self.search_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.export_btn.setEnabled(False)
        
    def stop_search(self):
        """Остановка поиска"""
        if self.search_thread:
            self.search_thread.requestInterruption()
            self.search_thread.wait()
            self.status_label.setText("Поиск остановлен")
            self.on_search_finished()
            
    def on_results_ready(self, results):
        """Обработка результатов поиска"""
        self.results.extend(results)
        
        # Обновляем таблицу
        start_row = self.results_table.rowCount()
        self.results_table.setRowCount(start_row + len(results))
        
        for i, result in enumerate(results):
            row = start_row + i
            
            # Файл
            file_name = os.path.basename(result['file'])
            file_item = QTableWidgetItem(file_name)
            file_item.setData(Qt.ItemDataRole.UserRole, result['file'])
            self.results_table.setItem(row, 0, file_item)
            
            # Строка
            line_item = QTableWidgetItem(str(result['line']))
            self.results_table.setItem(row, 1, line_item)
            
            # Текст (обрезаем до 200 символов)
            text = result['text']
            if len(text) > 200:
                text = text[:200] + "..."
            text_item = QTableWidgetItem(text)
            self.results_table.setItem(row, 2, text_item)
            
            # Путь
            path_item = QTableWidgetItem(result['file'])
            self.results_table.setItem(row, 3, path_item)
            
        self.status_label.setText(f"Найдено совпадений: {len(self.results)}")
        
    def on_search_finished(self):
        """Завершение поиска"""
        self.search_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.export_btn.setEnabled(len(self.results) > 0)
        
    def on_result_double_clicked(self, item):
        """Обработка двойного клика по результату"""
        row = item.row()
        file_path = self.results_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        line_num = int(self.results_table.item(row, 1).text())
        
        # Показываем файл в текстовом редакторе
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Файл: {os.path.basename(file_path)}")
        dialog.resize(1000, 700)
        dialog.setMinimumSize(700, 500)
        
        layout = QVBoxLayout(dialog)
        
        text_edit = QTextEdit()
        text_edit.setFont(QFont("Consolas", 9))
        text_edit.setReadOnly(True)
        text_edit.setStyleSheet("background-color: #0d1117; color: #c9d1d9;")
        
        # Читаем файл
        try:
            encoding = None
            for enc in ENCODINGS:
                try:
                    with open(file_path, 'r', encoding=enc, errors='ignore') as f:
                        content = f.read()
                    encoding = enc
                    break
                except:
                    continue
            
            if encoding is None:
                encoding = 'utf-8'
            
            with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content = f.read()
                text_edit.setPlainText(content)
                
                # Прокручиваем к нужной строке
                cursor = text_edit.textCursor()
                lines = content.split('\n')
                if line_num <= len(lines):
                    # Подсчитываем позицию
                    pos = sum(len(line) + 1 for line in lines[:line_num-1])
                    cursor.setPosition(pos)
                    text_edit.setTextCursor(cursor)
                    text_edit.ensureCursorVisible()
                    
        except Exception as e:
            text_edit.setPlainText(f"Ошибка чтения файла: {e}")
        
        layout.addWidget(text_edit)
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        
        dialog.exec()
        
    def export_results(self):
        """Экспорт результатов в файл"""
        if not self.results:
            QMessageBox.warning(self, "Ошибка", "Нет результатов для экспорта")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить результаты",
            f"search_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Текстовые файлы (*.txt);;CSV файлы (*.csv);;Все файлы (*.*)"
        )
        
        if file_path:
            try:
                if file_path.endswith('.csv'):
                    # CSV формат
                    import csv
                    with open(file_path, 'w', newline='', encoding='utf-8') as f:
                        writer = csv.writer(f, delimiter=';')
                        writer.writerow(['Файл', 'Строка', 'Текст', 'Путь'])
                        for result in self.results:
                            writer.writerow([
                                os.path.basename(result['file']),
                                result['line'],
                                result['text'],
                                result['file']
                            ])
                else:
                    # Текстовый формат
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write(f"Результаты поиска\n")
                        f.write(f"Запрос: {self.pattern_input.text()}\n")
                        f.write(f"Найдено совпадений: {len(self.results)}\n")
                        f.write(f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                        f.write("=" * 80 + "\n\n")
                        
                        for result in self.results:
                            f.write(f"Файл: {result['file']}\n")
                            f.write(f"Строка: {result['line']}\n")
                            f.write(f"Текст: {result['text']}\n")
                            f.write("-" * 80 + "\n")
                
                QMessageBox.information(self, "Готово", f"Результаты сохранены:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")

