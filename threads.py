"""Потоки для асинхронных операций"""
import os
import zipfile
from pathlib import Path
from datetime import datetime

from PyQt6.QtCore import QThread, pyqtSignal

from sigur_app.constants import TARGET_DIR, ENCODINGS


class ScanThread(QThread):
    files_found = pyqtSignal(list)
    progress = pyqtSignal(str)

    def run(self):
        files = []
        total = 0
        try:
            for root, _, filenames in os.walk(TARGET_DIR):
                for f in filenames:
                    if f.lower().endswith(('.log', '.txt')):
                        path = os.path.join(root, f)
                        try:
                            stat = os.stat(path)
                            files.append({
                                'path': path,
                                'name': os.path.basename(path),
                                'size': stat.st_size,
                                'mtime': datetime.fromtimestamp(stat.st_mtime)
                            })
                            total += 1
                            if total % 50 == 0:
                                self.progress.emit(f"Найдено файлов: {total}")
                        except OSError:
                            continue
        except Exception as e:
            self.progress.emit(f"Ошибка доступа: {e}")
        self.files_found.emit(files)
        self.progress.emit(f"Готово. Найдено файлов: {len(files)}")


class SearchThread(QThread):
    results_ready = pyqtSignal(list)
    progress = pyqtSignal(str)

    def __init__(self, files, query):
        super().__init__()
        self.files = files
        self.query = query.lower()

    def run(self):
        results = []
        total_files = len(self.files)
        for idx, file_info in enumerate(self.files):
            path = file_info['path']
            self.progress.emit(f"Поиск... {idx+1}/{total_files}: {file_info['name']}")

            try:
                content = None
                for enc in ENCODINGS:
                    try:
                        with open(path, 'r', encoding=enc) as f:
                            content = f.read()
                        break
                    except UnicodeDecodeError:
                        continue
                    except:
                        break

                if content:
                    lines = content.splitlines()
                    for line_no, line in enumerate(lines, 1):
                        if self.query in line.lower():
                            results.append({
                                'file': Path(path).relative_to(TARGET_DIR).as_posix(),
                                'line': line_no,
                                'text': line[:500]  # обрезаем очень длинные строки
                            })
            except:
                continue

        self.results_ready.emit(results)


class ArchiveThread(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(str)

    def __init__(self, files, archive_path):
        super().__init__()
        self.files = files
        self.archive_path = archive_path

    def run(self):
        try:
            with zipfile.ZipFile(self.archive_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                total = len(self.files)
                for idx, file_info in enumerate(self.files):
                    file_path = file_info['path']
                    self.progress.emit(f"Архивирование... {idx+1}/{total}: {file_info['name']}")
                    try:
                        # Сохраняем относительный путь в архиве
                        arcname = Path(file_path).relative_to(TARGET_DIR).as_posix()
                        zipf.write(file_path, arcname)
                    except Exception as e:
                        self.progress.emit(f"Ошибка при добавлении {file_info['name']}: {e}")
            self.finished.emit(f"Архив успешно создан: {self.archive_path}")
        except Exception as e:
            self.finished.emit(f"Ошибка создания архива: {e}")

