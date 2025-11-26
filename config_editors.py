"""Редакторы конфигурационных файлов"""
import os
import tempfile
import time
import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QTextEdit, QMessageBox
)
from PyQt6.QtGui import QFont

from sigur_app.constants import CONFIG_DIR, CONFIG_FILES, RABBITMQ_CONFIG_DIR, RABBITMQ_WEB_CONFIG_DIR, ENCODINGS
from sigur_app.themes import get_theme_manager

class ConfigEditorDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Редактор конфигов")
        self.resize(900, 700)
        self.setMinimumSize(700, 500)
        
        self.theme_manager = get_theme_manager()
        self.current_file = None
        self.setup_ui()
        self.load_config_list()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Выбор файла
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("Конфиг:"))
        self.file_combo = QComboBox()
        self.file_combo.currentTextChanged.connect(self.on_file_selected)
        file_layout.addWidget(self.file_combo, 1)
        layout.addLayout(file_layout)

        # Редактор
        self.text_edit = QTextEdit()
        self.text_edit.setFont(QFont("Consolas", 10))
        self.text_edit.setReadOnly(False)
        layout.addWidget(QLabel("Содержимое:"))
        layout.addWidget(self.text_edit, 1)

        # Кнопки
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.load_btn = QPushButton("Загрузить")
        self.load_btn.clicked.connect(self.load_file)
        button_layout.addWidget(self.load_btn)

        self.save_btn = QPushButton("Сохранить")
        self.save_btn.clicked.connect(self.save_file)
        button_layout.addWidget(self.save_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Статус
        self.status_label = QLabel("Выберите файл для редактирования")
        layout.addWidget(self.status_label)

    def load_config_list(self):
        """Загружает список доступных конфигов"""
        self.file_combo.clear()
        for config_file in CONFIG_FILES:
            config_path = os.path.join(CONFIG_DIR, config_file)
            if os.path.exists(config_path):
                self.file_combo.addItem(config_file, config_path)
            else:
                self.file_combo.addItem(f"{config_file} (не найден)", config_path)

    def on_file_selected(self, text):
        """Обработчик выбора файла"""
        index = self.file_combo.currentIndex()
        if index >= 0:
            self.current_file = self.file_combo.itemData(index)
            self.status_label.setText(f"Выбран: {text}")

    def load_file(self):
        """Загружает выбранный конфиг"""
        if not self.current_file:
            QMessageBox.warning(self, "Ошибка", "Выберите файл")
            return

        if not os.path.exists(self.current_file):
            QMessageBox.warning(self, "Ошибка", f"Файл не найден:\n{self.current_file}")
            return

        try:
            content = None
            for enc in ENCODINGS:
                try:
                    with open(self.current_file, 'r', encoding=enc) as f:
                        content = f.read()
                    self.status_label.setText(f"Загружен: {os.path.basename(self.current_file)} [{enc}]")
                    break
                except UnicodeDecodeError:
                    continue
                except PermissionError:
                    QMessageBox.warning(self, "Ошибка доступа", 
                                     "Нет прав для чтения файла.\n"
                                     "Запустите программу от имени администратора.")
                    return
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка", f"Не удалось прочитать файл:\n{e}")
                    return

            if content is None:
                QMessageBox.warning(self, "Ошибка", "Не удалось определить кодировку файла")
                return

            self.text_edit.setPlainText(content)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при загрузке файла:\n{e}")

    def save_file(self):
        """Сохраняет конфиг с правами администратора"""
        if not self.current_file:
            QMessageBox.warning(self, "Ошибка", "Выберите файл")
            return

        content = self.text_edit.toPlainText()
        
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Сохранить изменения в файл?\n\n{os.path.basename(self.current_file)}\n\n"
            "Будет запрошено подтверждение прав администратора.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.status_label.setText("Сохранение файла...")
        self.save_btn.setEnabled(False)

        # Пробуем сохранить напрямую (если уже есть права)
        try:
            with open(self.current_file, 'w', encoding='utf-8') as f:
                f.write(content)
            self.status_label.setText(f"Файл успешно сохранён: {os.path.basename(self.current_file)}")
            QMessageBox.information(self, "Готово", f"Файл успешно сохранён:\n{os.path.basename(self.current_file)}")
            self.save_btn.setEnabled(True)
            return
        except PermissionError:
            # Если нет прав, используем метод с правами администратора
            pass
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
            self.save_btn.setEnabled(True)
            return

        # Сохранение через PowerShell с правами администратора
        try:
            # Создаём временный файл с содержимым
            temp_file = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.tmp')
            temp_file.write(content)
            temp_file.close()
            temp_path = temp_file.name
            target_path = self.current_file

            # Экранируем пути для PowerShell
            temp_path_escaped = temp_path.replace('\\', '\\\\').replace('"', '`"')
            target_path_escaped = target_path.replace('\\', '\\\\').replace('"', '`"')

            # PowerShell скрипт для сохранения с правами администратора
            ps_script = f'''
$tempFile = "{temp_path_escaped}"
$targetFile = "{target_path_escaped}"
try {{
    $content = Get-Content $tempFile -Raw -Encoding UTF8
    Set-Content -Path $targetFile -Value $content -Encoding UTF8 -Force
}} catch {{
    Write-Host "ERROR: $($_.Exception.Message)"
    exit 1
}} finally {{
    if (Test-Path $tempFile) {{
        Remove-Item $tempFile -ErrorAction SilentlyContinue
    }}
}}
'''
            ps_file = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.ps1')
            ps_file.write(ps_script)
            ps_file.close()

            # Запускаем PowerShell с правами администратора через Start-Process
            try:
                # Используем более простой подход - запускаем PowerShell скрипт с правами администратора
                process = subprocess.Popen(
                    ['powershell', '-ExecutionPolicy', 'Bypass', '-Command',
                     f'Start-Process powershell -ArgumentList "-ExecutionPolicy Bypass -File \\"{ps_file.name}\\" -WindowStyle Hidden" -Verb RunAs -Wait'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                process.wait()
                
                # Даём немного времени на выполнение
                time.sleep(1)
            except Exception as proc_error:
                QMessageBox.warning(self, "Ошибка", 
                                  f"Не удалось запустить процесс сохранения:\n{proc_error}\n\n"
                                  "Попробуйте запустить программу от имени администратора.")
                self.status_label.setText("Ошибка запуска процесса")
                try:
                    os.unlink(ps_file.name)
                    if os.path.exists(temp_path):
                        os.unlink(temp_path)
                except:
                    pass
                self.save_btn.setEnabled(True)
                return

            # Проверяем результат
            if os.path.exists(self.current_file):
                # Проверяем, что содержимое совпадает
                try:
                    with open(self.current_file, 'r', encoding='utf-8') as f:
                        saved_content = f.read()
                    if saved_content == content:
                        self.status_label.setText(f"Файл успешно сохранён: {os.path.basename(self.current_file)}")
                        QMessageBox.information(self, "Готово", 
                                              f"Файл успешно сохранён:\n{os.path.basename(self.current_file)}\n\n"
                                              "Изменения применены.")
                    else:
                        self.status_label.setText("Файл сохранён, но содержимое может отличаться")
                        QMessageBox.warning(self, "Внимание", 
                                          "Файл был сохранён, но содержимое может отличаться.\n"
                                          "Проверьте файл вручную.")
                except Exception as check_error:
                    self.status_label.setText("Файл сохранён (не удалось проверить содержимое)")
                    QMessageBox.information(self, "Готово", 
                                          f"Файл сохранён:\n{os.path.basename(self.current_file)}\n\n"
                                          "Проверьте содержимое файла.")
            else:
                QMessageBox.warning(self, "Ошибка", 
                                  "Не удалось сохранить файл.\n"
                                  "Возможно, был отклонён запрос прав администратора.\n\n"
                                  "Попробуйте запустить программу от имени администратора.")
                self.status_label.setText("Ошибка сохранения")

            # Удаляем временный PowerShell скрипт
            try:
                if os.path.exists(ps_file.name):
                    os.unlink(ps_file.name)
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except:
                pass

        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при сохранении файла:\n{e}")
            self.status_label.setText(f"Ошибка: {e}")

        self.save_btn.setEnabled(True)


class RabbitMQConfigDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Редактор конфигов RabbitMQ")
        self.resize(900, 700)
        self.setMinimumSize(700, 500)
        
        self.theme_manager = get_theme_manager()
        self.current_file = None
        self.setup_ui()
        self.scan_rabbitmq_configs()
        self.apply_theme()
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)

    def setup_ui(self):
        layout = QVBoxLayout(self)

        # Выбор файла
        file_layout = QHBoxLayout()
        file_layout.addWidget(QLabel("Конфиг RabbitMQ:"))
        self.file_combo = QComboBox()
        self.file_combo.currentTextChanged.connect(self.on_file_selected)
        file_layout.addWidget(self.file_combo, 1)
        
        refresh_btn = QPushButton("Обновить список")
        refresh_btn.clicked.connect(self.scan_rabbitmq_configs)
        file_layout.addWidget(refresh_btn)
        
        layout.addLayout(file_layout)

        # Редактор
        self.text_edit = QTextEdit()
        self.text_edit.setFont(QFont("Consolas", 10))
        self.text_edit.setReadOnly(False)
        layout.addWidget(QLabel("Содержимое:"))
        layout.addWidget(self.text_edit, 1)

        # Кнопки
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        self.load_btn = QPushButton("Загрузить")
        self.load_btn.clicked.connect(self.load_file)
        button_layout.addWidget(self.load_btn)

        self.save_btn = QPushButton("Сохранить")
        self.save_btn.clicked.connect(self.save_file)
        button_layout.addWidget(self.save_btn)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

        # Статус
        self.status_label = QLabel("Сканирование конфигов RabbitMQ...")
        layout.addWidget(self.status_label)

    def scan_rabbitmq_configs(self):
        """Сканирует директории на наличие .properties файлов"""
        self.file_combo.clear()
        self.status_label.setText("Поиск .properties файлов...")
        config_files = []
        
        # Список директорий для сканирования
        scan_dirs = [
            (RABBITMQ_CONFIG_DIR, "Основная"),
            (RABBITMQ_WEB_CONFIG_DIR, "Web Services")
        ]
        
        try:
            for base_dir, dir_label in scan_dirs:
                if not os.path.exists(base_dir):
                    continue
                    
                try:
                    for root, _, filenames in os.walk(base_dir):
                        for f in filenames:
                            if f.lower().endswith('.properties'):
                                path = os.path.join(root, f)
                                try:
                                    # Получаем относительный путь
                                    rel_path = Path(path).relative_to(base_dir).as_posix()
                                    config_files.append({
                                        'path': path,
                                        'name': f,
                                        'rel_path': f"[{dir_label}] {rel_path}",
                                        'dir_label': dir_label
                                    })
                                except (ValueError, OSError):
                                    # Если не удалось получить относительный путь, используем полный
                                    config_files.append({
                                        'path': path,
                                        'name': f,
                                        'rel_path': f"[{dir_label}] {path}",
                                        'dir_label': dir_label
                                    })
                except Exception as dir_error:
                    # Пропускаем директорию, если нет доступа
                    continue
                    
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Ошибка при сканировании:\n{e}")
            self.status_label.setText(f"Ошибка: {e}")
            return

        if not config_files:
            self.status_label.setText("Конфиги .properties не найдены")
            self.file_combo.addItem("Конфиги не найдены", None)
        else:
            # Сортируем по директории, затем по имени
            for cfg in sorted(config_files, key=lambda x: (x['dir_label'], x['name'])):
                display_name = f"{cfg['name']} ({cfg['rel_path']})"
                self.file_combo.addItem(display_name, cfg['path'])
            self.status_label.setText(f"Найдено конфигов: {len(config_files)}")

    def on_file_selected(self, text):
        """Обработчик выбора файла"""
        index = self.file_combo.currentIndex()
        if index >= 0:
            self.current_file = self.file_combo.itemData(index)
            if self.current_file:
                self.status_label.setText(f"Выбран: {text}")

    def load_file(self):
        """Загружает выбранный конфиг"""
        if not self.current_file:
            QMessageBox.warning(self, "Ошибка", "Выберите файл")
            return

        if not os.path.exists(self.current_file):
            QMessageBox.warning(self, "Ошибка", f"Файл не найден:\n{self.current_file}")
            return

        try:
            content = None
            for enc in ENCODINGS:
                try:
                    with open(self.current_file, 'r', encoding=enc) as f:
                        content = f.read()
                    self.status_label.setText(f"Загружен: {os.path.basename(self.current_file)} [{enc}]")
                    break
                except UnicodeDecodeError:
                    continue
                except PermissionError:
                    QMessageBox.warning(self, "Ошибка доступа", 
                                     "Нет прав для чтения файла.\n"
                                     "Запустите программу от имени администратора.")
                    return
                except Exception as e:
                    QMessageBox.critical(self, "Ошибка", f"Не удалось прочитать файл:\n{e}")
                    return

            if content is None:
                QMessageBox.warning(self, "Ошибка", "Не удалось определить кодировку файла")
                return

            self.text_edit.setPlainText(content)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при загрузке файла:\n{e}")

    def save_file(self):
        """Сохраняет конфиг с правами администратора"""
        if not self.current_file:
            QMessageBox.warning(self, "Ошибка", "Выберите файл")
            return

        content = self.text_edit.toPlainText()
        
        reply = QMessageBox.question(
            self, "Подтверждение",
            f"Сохранить изменения в файл?\n\n{os.path.basename(self.current_file)}\n\n"
            "Будет запрошено подтверждение прав администратора.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return

        self.status_label.setText("Сохранение файла...")
        self.save_btn.setEnabled(False)

        # Пробуем сохранить напрямую (если уже есть права)
        try:
            with open(self.current_file, 'w', encoding='utf-8') as f:
                f.write(content)
            self.status_label.setText(f"Файл успешно сохранён: {os.path.basename(self.current_file)}")
            QMessageBox.information(self, "Готово", f"Файл успешно сохранён:\n{os.path.basename(self.current_file)}")
            self.save_btn.setEnabled(True)
            return
        except PermissionError:
            # Если нет прав, используем метод с правами администратора
            pass
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сохранить файл:\n{e}")
            self.save_btn.setEnabled(True)
            return

        # Сохранение через PowerShell с правами администратора (копируем логику из ConfigEditorDialog)
        try:
            temp_file = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.tmp')
            temp_file.write(content)
            temp_file.close()
            temp_path = temp_file.name
            target_path = self.current_file

            temp_path_escaped = temp_path.replace('\\', '\\\\').replace('"', '`"')
            target_path_escaped = target_path.replace('\\', '\\\\').replace('"', '`"')

            ps_script = f'''
$tempFile = "{temp_path_escaped}"
$targetFile = "{target_path_escaped}"
try {{
    $content = Get-Content $tempFile -Raw -Encoding UTF8
    Set-Content -Path $targetFile -Value $content -Encoding UTF8 -Force
}} catch {{
    Write-Host "ERROR: $($_.Exception.Message)"
    exit 1
}} finally {{
    if (Test-Path $tempFile) {{
        Remove-Item $tempFile -ErrorAction SilentlyContinue
    }}
}}
'''
            ps_file = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.ps1')
            ps_file.write(ps_script)
            ps_file.close()

            try:
                process = subprocess.Popen(
                    ['powershell', '-ExecutionPolicy', 'Bypass', '-Command',
                     f'Start-Process powershell -ArgumentList "-ExecutionPolicy Bypass -File \\"{ps_file.name}\\" -WindowStyle Hidden" -Verb RunAs -Wait'],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                process.wait()
                time.sleep(1)
            except Exception as proc_error:
                QMessageBox.warning(self, "Ошибка", 
                                  f"Не удалось запустить процесс сохранения:\n{proc_error}\n\n"
                                  "Попробуйте запустить программу от имени администратора.")
                self.status_label.setText("Ошибка запуска процесса")
                try:
                    os.unlink(ps_file.name)
                    if os.path.exists(temp_path):
                        os.unlink(temp_path)
                except:
                    pass
                self.save_btn.setEnabled(True)
                return

            if os.path.exists(self.current_file):
                try:
                    with open(self.current_file, 'r', encoding='utf-8') as f:
                        saved_content = f.read()
                    if saved_content == content:
                        self.status_label.setText(f"Файл успешно сохранён: {os.path.basename(self.current_file)}")
                        QMessageBox.information(self, "Готово", 
                                              f"Файл успешно сохранён:\n{os.path.basename(self.current_file)}\n\n"
                                              "Изменения применены.")
                    else:
                        self.status_label.setText("Файл сохранён, но содержимое может отличаться")
                        QMessageBox.warning(self, "Внимание", 
                                          "Файл был сохранён, но содержимое может отличаться.\n"
                                          "Проверьте файл вручную.")
                except:
                    self.status_label.setText("Файл сохранён (не удалось проверить содержимое)")
                    QMessageBox.information(self, "Готово", 
                                          f"Файл сохранён:\n{os.path.basename(self.current_file)}\n\n"
                                          "Проверьте содержимое файла.")
            else:
                QMessageBox.warning(self, "Ошибка", 
                                  "Не удалось сохранить файл.\n"
                                  "Возможно, был отклонён запрос прав администратора.\n\n"
                                  "Попробуйте запустить программу от имени администратора.")
                self.status_label.setText("Ошибка сохранения")

            try:
                if os.path.exists(ps_file.name):
                    os.unlink(ps_file.name)
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except:
                pass

        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Ошибка при сохранении файла:\n{e}")
            self.status_label.setText(f"Ошибка: {e}")

        self.save_btn.setEnabled(True)
