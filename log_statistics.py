"""Статистика и аналитика по логам"""
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QDateEdit, QGroupBox, QTextEdit, QHeaderView, QAbstractItemView,
    QFileDialog, QTabWidget, QWidget
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QDate
from PyQt6.QtGui import QFont

from sigur_app.constants import TARGET_DIR, ENCODINGS
from sigur_app.themes import get_theme_manager


class StatisticsThread(QThread):
    """Поток для анализа логов"""
    progress = pyqtSignal(str)
    statistics_ready = pyqtSignal(dict)
    finished = pyqtSignal()
    
    def __init__(self, date_from=None, date_to=None):
        super().__init__()
        self.date_from = date_from
        self.date_to = date_to
        
    def run(self):
        """Анализирует логи и собирает статистику"""
        stats = {
            'total_files': 0,
            'total_lines': 0,
            'total_size': 0,
            'error_count': 0,
            'warning_count': 0,
            'info_count': 0,
            'errors_by_file': Counter(),
            'warnings_by_file': Counter(),
            'top_errors': Counter(),
            'top_warnings': Counter(),
            'errors_by_hour': defaultdict(int),
            'errors_by_date': defaultdict(int),
            'file_sizes': [],
            'recent_errors': []
        }
        
        try:
            # Собираем файлы
            files_to_analyze = []
            for root, _, filenames in os.walk(TARGET_DIR):
                for f in filenames:
                    if f.lower().endswith(('.log', '.txt')):
                        file_path = os.path.join(root, f)
                        
                        # Фильтр по дате модификации
                        if self.date_from or self.date_to:
                            try:
                                mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                                if self.date_from and mtime < self.date_from:
                                    continue
                                if self.date_to and mtime > self.date_to:
                                    continue
                            except:
                                continue
                        
                        files_to_analyze.append(file_path)
            
            stats['total_files'] = len(files_to_analyze)
            self.progress.emit(f"Найдено файлов для анализа: {len(files_to_analyze)}")
            
            # Анализируем каждый файл
            processed = 0
            for file_path in files_to_analyze:
                if self.isInterruptionRequested():
                    break
                    
                processed += 1
                if processed % 10 == 0:
                    self.progress.emit(f"Обработано файлов: {processed}/{len(files_to_analyze)}")
                
                try:
                    file_size = os.path.getsize(file_path)
                    stats['total_size'] += file_size
                    stats['file_sizes'].append((os.path.basename(file_path), file_size))
                    
                    # Определяем кодировку
                    encoding = None
                    for enc in ENCODINGS:
                        try:
                            with open(file_path, 'r', encoding=enc, errors='ignore') as f:
                                f.read(100)
                            encoding = enc
                            break
                        except:
                            continue
                    
                    if encoding is None:
                        encoding = 'utf-8'
                    
                    # Анализируем содержимое
                    with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                        line_num = 0
                        for line in f:
                            line_num += 1
                            stats['total_lines'] += 1
                            
                            line_upper = line.upper()
                            
                            # Подсчет уровней логирования
                            if any(word in line_upper for word in ['ERROR', 'ERR', 'EXCEPTION', 'FATAL', 'CRITICAL']):
                                stats['error_count'] += 1
                                stats['errors_by_file'][os.path.basename(file_path)] += 1
                                
                                # Извлекаем текст ошибки (первые 100 символов)
                                error_text = line.strip()[:100]
                                stats['top_errors'][error_text] += 1
                                
                                # Время ошибки
                                time_match = re.search(r'(\d{4}[-/]\d{2}[-/]\d{2}[\sT]\d{2}:\d{2})', line)
                                if time_match:
                                    try:
                                        time_str = time_match.group(1).replace('T', ' ').replace('/', '-')
                                        dt = datetime.strptime(time_str, '%Y-%m-%d %H:%M')
                                        stats['errors_by_hour'][dt.hour] += 1
                                        stats['errors_by_date'][dt.date()] += 1
                                    except:
                                        pass
                                
                                # Последние ошибки
                                if len(stats['recent_errors']) < 50:
                                    stats['recent_errors'].append({
                                        'file': os.path.basename(file_path),
                                        'line': line_num,
                                        'text': line.strip()[:200]
                                    })
                                    
                            elif any(word in line_upper for word in ['WARN', 'WARNING']):
                                stats['warning_count'] += 1
                                stats['warnings_by_file'][os.path.basename(file_path)] += 1
                                warning_text = line.strip()[:100]
                                stats['top_warnings'][warning_text] += 1
                                
                            elif any(word in line_upper for word in ['INFO', 'INFORMATION']):
                                stats['info_count'] += 1
                                
                except Exception as e:
                    continue
            
            # Сортируем файлы по размеру
            stats['file_sizes'].sort(key=lambda x: x[1], reverse=True)
            
            self.progress.emit("Анализ завершён")
            self.statistics_ready.emit(stats)
            
        except Exception as e:
            self.progress.emit(f"Ошибка анализа: {e}")
            self.statistics_ready.emit({})
        finally:
            self.finished.emit()


class LogStatisticsDialog(QDialog):
    """Диалог статистики и аналитики по логам"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Статистика и аналитика по логам")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 600)
        
        self.theme_manager = get_theme_manager()
        self.statistics = {}
        self.analysis_thread = None
        
        self.setup_ui()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Параметры анализа
        params_group = QGroupBox("Параметры анализа")
        params_layout = QHBoxLayout()
        
        params_layout.addWidget(QLabel("Период:"))
        
        self.date_from = QDateEdit()
        self.date_from.setDate(QDate.currentDate().addDays(-7))
        self.date_from.setCalendarPopup(True)
        params_layout.addWidget(self.date_from)
        
        params_layout.addWidget(QLabel("до"))
        
        self.date_to = QDateEdit()
        self.date_to.setDate(QDate.currentDate())
        self.date_to.setCalendarPopup(True)
        params_layout.addWidget(self.date_to)
        
        self.analyze_btn = QPushButton("📊 Начать анализ")
        self.analyze_btn.clicked.connect(self.start_analysis)
        params_layout.addWidget(self.analyze_btn)
        
        self.stop_btn = QPushButton("⏹ Остановить")
        self.stop_btn.clicked.connect(self.stop_analysis)
        self.stop_btn.setEnabled(False)
        params_layout.addWidget(self.stop_btn)
        
        self.export_btn = QPushButton("💾 Экспорт отчёта")
        self.export_btn.clicked.connect(self.export_report)
        self.export_btn.setEnabled(False)
        params_layout.addWidget(self.export_btn)
        
        params_layout.addStretch()
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Вкладки с результатами
        self.tabs = QTabWidget()
        
        # Общая статистика
        self.overview_tab = self.create_overview_tab()
        self.tabs.addTab(self.overview_tab, "Общая статистика")
        
        # Ошибки
        self.errors_tab = self.create_errors_tab()
        self.tabs.addTab(self.errors_tab, "Ошибки")
        
        # Предупреждения
        self.warnings_tab = self.create_warnings_tab()
        self.tabs.addTab(self.warnings_tab, "Предупреждения")
        
        # Файлы
        self.files_tab = self.create_files_tab()
        self.tabs.addTab(self.files_tab, "Файлы")
        
        layout.addWidget(self.tabs, 1)
        
        # Статус
        self.status_label = QLabel("Готов к анализу")
        layout.addWidget(self.status_label)
        
    def create_overview_tab(self):
        """Создаёт вкладку общей статистики"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        self.overview_text = QTextEdit()
        self.overview_text.setFont(QFont("Consolas", 9))
        self.overview_text.setReadOnly(True)
        self.overview_text.setStyleSheet("background-color: #0d1117; color: #c9d1d9;")
        layout.addWidget(self.overview_text)
        
        return widget
        
    def create_errors_tab(self):
        """Создаёт вкладку с ошибками"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Топ ошибок
        layout.addWidget(QLabel("<b>Топ ошибок:</b>"))
        self.errors_table = QTableWidget()
        self.errors_table.setColumnCount(2)
        self.errors_table.setHorizontalHeaderLabels(["Ошибка", "Количество"])
        self.errors_table.setAlternatingRowColors(True)
        self.errors_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        header = self.errors_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.errors_table, 1)
        
        # Ошибки по файлам
        layout.addWidget(QLabel("<b>Ошибки по файлам:</b>"))
        self.errors_by_file_table = QTableWidget()
        self.errors_by_file_table.setColumnCount(2)
        self.errors_by_file_table.setHorizontalHeaderLabels(["Файл", "Количество ошибок"])
        self.errors_by_file_table.setAlternatingRowColors(True)
        self.errors_by_file_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        header2 = self.errors_by_file_table.horizontalHeader()
        header2.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header2.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.errors_by_file_table, 1)
        
        return widget
        
    def create_warnings_tab(self):
        """Создаёт вкладку с предупреждениями"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        layout.addWidget(QLabel("<b>Топ предупреждений:</b>"))
        self.warnings_table = QTableWidget()
        self.warnings_table.setColumnCount(2)
        self.warnings_table.setHorizontalHeaderLabels(["Предупреждение", "Количество"])
        self.warnings_table.setAlternatingRowColors(True)
        self.warnings_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        header = self.warnings_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.warnings_table, 1)
        
        return widget
        
    def create_files_tab(self):
        """Создаёт вкладку с информацией о файлах"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        layout.addWidget(QLabel("<b>Файлы по размеру:</b>"))
        self.files_table = QTableWidget()
        self.files_table.setColumnCount(2)
        self.files_table.setHorizontalHeaderLabels(["Файл", "Размер"])
        self.files_table.setAlternatingRowColors(True)
        self.files_table.setStyleSheet("""
            QTableWidget {
                background-color: #0d1117;
                alternate-background-color: #161b22;
                gridline-color: #30363d;
            }
        """)
        header = self.files_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.files_table, 1)
        
        return widget
        
    def start_analysis(self):
        """Запуск анализа"""
        date_from = self.date_from.date().toPyDate()
        date_to = self.date_to.date().toPyDate()
        
        date_from_dt = datetime.combine(date_from, datetime.min.time())
        date_to_dt = datetime.combine(date_to, datetime.max.time())
        
        self.analysis_thread = StatisticsThread(date_from_dt, date_to_dt)
        self.analysis_thread.progress.connect(self.status_label.setText)
        self.analysis_thread.statistics_ready.connect(self.on_statistics_ready)
        self.analysis_thread.finished.connect(self.on_analysis_finished)
        self.analysis_thread.start()
        
        self.analyze_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.export_btn.setEnabled(False)
        
    def stop_analysis(self):
        """Остановка анализа"""
        if self.analysis_thread:
            self.analysis_thread.requestInterruption()
            self.analysis_thread.wait()
            self.status_label.setText("Анализ остановлен")
            self.on_analysis_finished()
            
    def on_statistics_ready(self, stats):
        """Обработка результатов анализа"""
        self.statistics = stats
        
        # Общая статистика
        overview_text = f"""
=== ОБЩАЯ СТАТИСТИКА ===

Всего файлов: {stats.get('total_files', 0):,}
Всего строк: {stats.get('total_lines', 0):,}
Общий размер: {self.format_size(stats.get('total_size', 0))}

=== УРОВНИ ЛОГИРОВАНИЯ ===

Ошибки (ERROR): {stats.get('error_count', 0):,}
Предупреждения (WARNING): {stats.get('warning_count', 0):,}
Информация (INFO): {stats.get('info_count', 0):,}

=== РАСПРЕДЕЛЕНИЕ ОШИБОК ПО ЧАСАМ ===
"""
        errors_by_hour = stats.get('errors_by_hour', {})
        if errors_by_hour:
            for hour in sorted(errors_by_hour.keys()):
                overview_text += f"{hour:02d}:00 - {errors_by_hour[hour]} ошибок\n"
        else:
            overview_text += "Нет данных\n"
        
        self.overview_text.setPlainText(overview_text)
        
        # Топ ошибок
        top_errors = stats.get('top_errors', Counter())
        self.errors_table.setRowCount(min(50, len(top_errors)))
        for i, (error, count) in enumerate(top_errors.most_common(50)):
            self.errors_table.setItem(i, 0, QTableWidgetItem(error))
            self.errors_table.setItem(i, 1, QTableWidgetItem(str(count)))
        
        # Ошибки по файлам
        errors_by_file = stats.get('errors_by_file', Counter())
        self.errors_by_file_table.setRowCount(min(50, len(errors_by_file)))
        for i, (file, count) in enumerate(errors_by_file.most_common(50)):
            self.errors_by_file_table.setItem(i, 0, QTableWidgetItem(file))
            self.errors_by_file_table.setItem(i, 1, QTableWidgetItem(str(count)))
        
        # Топ предупреждений
        top_warnings = stats.get('top_warnings', Counter())
        self.warnings_table.setRowCount(min(50, len(top_warnings)))
        for i, (warning, count) in enumerate(top_warnings.most_common(50)):
            self.warnings_table.setItem(i, 0, QTableWidgetItem(warning))
            self.warnings_table.setItem(i, 1, QTableWidgetItem(str(count)))
        
        # Файлы по размеру
        file_sizes = stats.get('file_sizes', [])
        self.files_table.setRowCount(min(100, len(file_sizes)))
        for i, (file, size) in enumerate(file_sizes[:100]):
            self.files_table.setItem(i, 0, QTableWidgetItem(file))
            self.files_table.setItem(i, 1, QTableWidgetItem(self.format_size(size)))
        
        self.status_label.setText("Анализ завершён")
        
    def on_analysis_finished(self):
        """Завершение анализа"""
        self.analyze_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.export_btn.setEnabled(len(self.statistics) > 0)
        
    def export_report(self):
        """Экспорт отчёта"""
        if not self.statistics:
            QMessageBox.warning(self, "Ошибка", "Нет данных для экспорта")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить отчёт",
            f"log_statistics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Текстовые файлы (*.txt);;Все файлы (*.*)"
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write("=" * 80 + "\n")
                    f.write("ОТЧЁТ ПО СТАТИСТИКЕ ЛОГОВ\n")
                    f.write("=" * 80 + "\n\n")
                    f.write(f"Дата создания: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                    f.write(f"Период: {self.date_from.date().toString('yyyy-MM-dd')} - {self.date_to.date().toString('yyyy-MM-dd')}\n\n")
                    
                    f.write("ОБЩАЯ СТАТИСТИКА\n")
                    f.write("-" * 80 + "\n")
                    f.write(f"Всего файлов: {self.statistics.get('total_files', 0):,}\n")
                    f.write(f"Всего строк: {self.statistics.get('total_lines', 0):,}\n")
                    f.write(f"Общий размер: {self.format_size(self.statistics.get('total_size', 0))}\n\n")
                    
                    f.write("УРОВНИ ЛОГИРОВАНИЯ\n")
                    f.write("-" * 80 + "\n")
                    f.write(f"Ошибки: {self.statistics.get('error_count', 0):,}\n")
                    f.write(f"Предупреждения: {self.statistics.get('warning_count', 0):,}\n")
                    f.write(f"Информация: {self.statistics.get('info_count', 0):,}\n\n")
                    
                    f.write("ТОП-20 ОШИБОК\n")
                    f.write("-" * 80 + "\n")
                    for error, count in self.statistics.get('top_errors', Counter()).most_common(20):
                        f.write(f"{count:5d} | {error}\n")
                    
                QMessageBox.information(self, "Готово", f"Отчёт сохранён:\n{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить отчёт:\n{e}")
                
    def format_size(self, size_bytes):
        """Форматирование размера"""
        for unit in ['Б', 'КБ', 'МБ', 'ГБ']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} ТБ"

