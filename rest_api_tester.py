"""Диалог для тестирования REST API с интеграцией Swagger UI"""
import json
import webbrowser
try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    WEBENGINE_AVAILABLE = True
except ImportError:
    WEBENGINE_AVAILABLE = False

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QLineEdit, QComboBox, QGroupBox, QMessageBox,
    QTabWidget, QWidget, QSplitter, QHeaderView, QTableWidget,
    QTableWidgetItem, QCheckBox, QPlainTextEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl
from PyQt6.QtGui import QFont

from sigur_app.themes import get_theme_manager


class RestApiRequestThread(QThread):
    """Поток для выполнения HTTP запросов"""
    response_ready = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, method: str, url: str, headers: str, body: str, timeout: int = 30):
        super().__init__()
        self.method = method
        self.url = url
        self.headers = headers
        self.body = body
        self.timeout = timeout
        
    def run(self):
        """Выполняет HTTP запрос"""
        if not REQUESTS_AVAILABLE:
            self.error.emit("Библиотека requests не установлена")
            return
        
        try:
            # Парсим headers
            headers_dict = {}
            if self.headers and self.headers.strip():
                for line in self.headers.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, value = line.split(':', 1)
                        headers_dict[key.strip()] = value.strip()
            
            # Парсим body
            data = None
            json_data = None
            if self.body and self.body.strip():
                try:
                    json_data = json.loads(self.body.strip())
                    if 'Content-Type' not in headers_dict:
                        headers_dict['Content-Type'] = 'application/json'
                except json.JSONDecodeError:
                    data = self.body.strip()
            
            # Подготавливаем параметры запроса
            request_kwargs = {
                'method': self.method,
                'url': self.url,
                'timeout': self.timeout,
                'verify': False  # Отключаем проверку SSL для тестирования
            }
            
            # Добавляем headers если есть
            if headers_dict:
                request_kwargs['headers'] = headers_dict
            
            # Добавляем body только если есть данные
            if json_data is not None:
                request_kwargs['json'] = json_data
            elif data is not None:
                request_kwargs['data'] = data
            
            # Выполняем запрос
            response = requests.request(**request_kwargs)
            
            # Формируем ответ
            result = {
                'status_code': response.status_code,
                'headers': dict(response.headers),
                'body': response.text,
                'time': response.elapsed.total_seconds()
            }
            
            self.response_ready.emit(result)
            
        except requests.exceptions.Timeout:
            self.error.emit("Превышено время ожидания запроса")
        except requests.exceptions.ConnectionError:
            self.error.emit("Ошибка подключения к серверу")
        except Exception as e:
            self.error.emit(f"Ошибка выполнения запроса: {str(e)}")


class RestApiTesterDialog(QDialog):
    """Диалог для тестирования REST API с Swagger UI"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Тестирование REST API")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 700)
        
        if not REQUESTS_AVAILABLE:
            QMessageBox.warning(
                None, 
                "Библиотека не установлена", 
                "Для работы тестера REST API необходимо установить библиотеку requests:\npip install requests"
            )
        
        self.theme_manager = get_theme_manager()
        self.request_thread = None
        self.swagger_url = "http://localhost:9500/webjars/swagger-ui/index.html"
        
        self.setup_ui()
        self.apply_theme()
        
        # Проверяем доступность requests после создания UI
        if not REQUESTS_AVAILABLE:
            if hasattr(self, 'send_btn'):
                self.send_btn.setEnabled(False)
                self.send_btn.setToolTip("Установите библиотеку requests: pip install requests")
    
    def apply_theme(self):
        """Применяет текущую тему к диалогу"""
        theme = self.theme_manager.get_current_theme()
        stylesheet = self.theme_manager.generate_stylesheet(theme)
        self.setStyleSheet(stylesheet)
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Вкладки: Swagger UI и Ручной тестер
        self.tabs = QTabWidget()
        
        # Вкладка Swagger UI
        if WEBENGINE_AVAILABLE:
            swagger_widget = self.create_swagger_tab()
            self.tabs.addTab(swagger_widget, "🌐 Swagger UI")
        else:
            swagger_widget = self.create_swagger_fallback_tab()
            self.tabs.addTab(swagger_widget, "🌐 Swagger UI (внешний браузер)")
        
        # Вкладка ручного тестера
        manual_widget = self.create_manual_tester_tab()
        self.tabs.addTab(manual_widget, "✏️ Ручной тестер")
        
        layout.addWidget(self.tabs, 1)
        
        # Кнопки
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        buttons_layout.addWidget(close_btn)
        
        layout.addLayout(buttons_layout)
    
    def create_swagger_tab(self):
        """Создаёт вкладку с встроенным браузером Swagger UI"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Панель управления
        control_panel = QHBoxLayout()
        control_panel.addWidget(QLabel("URL Swagger UI:"))
        
        self.swagger_url_input = QLineEdit()
        self.swagger_url_input.setText(self.swagger_url)
        self.swagger_url_input.setPlaceholderText("http://localhost:9500/webjars/swagger-ui/index.html")
        control_panel.addWidget(self.swagger_url_input, 2)
        
        reload_btn = QPushButton("🔄 Обновить")
        reload_btn.clicked.connect(self.reload_swagger)
        control_panel.addWidget(reload_btn)
        
        open_browser_btn = QPushButton("🌐 Открыть в браузере")
        open_browser_btn.clicked.connect(self.open_swagger_in_browser)
        control_panel.addWidget(open_browser_btn)
        
        layout.addLayout(control_panel)
        
        # Встроенный браузер
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl(self.swagger_url))
        layout.addWidget(self.web_view, 1)
        
        return widget
    
    def create_swagger_fallback_tab(self):
        """Создаёт вкладку с кнопкой открытия Swagger в браузере (если WebEngine недоступен)"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        info_label = QLabel(
            "<b>Встроенный браузер недоступен</b><br><br>"
            "Для использования встроенного браузера установите PyQt6 WebEngine:<br>"
            "<code>pip install PyQt6-WebEngine</code><br><br>"
            "Или используйте кнопку ниже для открытия Swagger UI в системном браузере."
        )
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        # Панель управления
        control_panel = QHBoxLayout()
        control_panel.addWidget(QLabel("URL Swagger UI:"))
        
        self.swagger_url_input = QLineEdit()
        self.swagger_url_input.setText(self.swagger_url)
        self.swagger_url_input.setPlaceholderText("http://localhost:9500/webjars/swagger-ui/index.html")
        control_panel.addWidget(self.swagger_url_input, 2)
        
        open_browser_btn = QPushButton("🌐 Открыть в браузере")
        open_browser_btn.clicked.connect(self.open_swagger_in_browser)
        control_panel.addWidget(open_browser_btn)
        
        layout.addLayout(control_panel)
        layout.addStretch()
        
        return widget
    
    def create_manual_tester_tab(self):
        """Создаёт вкладку для ручного тестирования API"""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Верхняя панель - базовый URL и метод
        top_panel = QHBoxLayout()
        
        top_panel.addWidget(QLabel("Базовый URL:"))
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("http://localhost:9500")
        self.base_url_input.setText("http://localhost:9500")
        top_panel.addWidget(self.base_url_input, 2)
        
        top_panel.addWidget(QLabel("Метод:"))
        self.method_combo = QComboBox()
        self.method_combo.addItems(["GET", "POST", "PUT", "DELETE", "PATCH"])
        top_panel.addWidget(self.method_combo)
        
        self.send_btn = QPushButton("▶ Отправить запрос")
        self.send_btn.clicked.connect(self.send_request)
        top_panel.addWidget(self.send_btn)
        
        layout.addLayout(top_panel)
        
        # Основной сплиттер
        main_splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Левая панель - настройки запроса
        left_widget = QWidget()
        left_widget.setMinimumWidth(400)
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # URL запроса
        url_group = QGroupBox("URL запроса")
        url_layout = QVBoxLayout()
        
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("/api/v1/endpoint")
        url_layout.addWidget(self.url_input)
        
        url_group.setLayout(url_layout)
        left_layout.addWidget(url_group)
        
        # Headers
        headers_group = QGroupBox("Headers")
        headers_layout = QVBoxLayout()
        
        self.headers_edit = QPlainTextEdit()
        self.headers_edit.setPlaceholderText("Authorization: Bearer {token}\nContent-Type: application/json")
        self.headers_edit.setMaximumHeight(100)
        headers_layout.addWidget(self.headers_edit)
        
        headers_group.setLayout(headers_layout)
        left_layout.addWidget(headers_group)
        
        # Body
        body_group = QGroupBox("Body (JSON)")
        body_layout = QVBoxLayout()
        
        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText('{\n  "key": "value"\n}')
        self.body_edit.setFont(QFont("Consolas", 10))
        body_layout.addWidget(self.body_edit, 1)
        
        body_group.setLayout(body_layout)
        left_layout.addWidget(body_group, 1)
        
        main_splitter.addWidget(left_widget)
        
        # Правая панель - ответ
        right_widget = QWidget()
        right_widget.setMinimumWidth(500)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        response_group = QGroupBox("Ответ")
        response_layout = QVBoxLayout()
        
        # Статус и время
        status_layout = QHBoxLayout()
        self.status_label = QLabel("Статус: -")
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        self.time_label = QLabel("Время: -")
        status_layout.addWidget(self.time_label)
        response_layout.addLayout(status_layout)
        
        # Headers ответа
        response_headers_group = QGroupBox("Headers ответа")
        response_headers_layout = QVBoxLayout()
        
        self.response_headers_edit = QPlainTextEdit()
        self.response_headers_edit.setReadOnly(True)
        self.response_headers_edit.setMaximumHeight(100)
        response_headers_layout.addWidget(self.response_headers_edit)
        
        response_headers_group.setLayout(response_headers_layout)
        response_layout.addWidget(response_headers_group)
        
        # Body ответа
        response_body_group = QGroupBox("Body ответа")
        response_body_layout = QVBoxLayout()
        
        self.response_body_edit = QPlainTextEdit()
        self.response_body_edit.setReadOnly(True)
        self.response_body_edit.setFont(QFont("Consolas", 10))
        response_body_layout.addWidget(self.response_body_edit, 1)
        
        response_body_group.setLayout(response_body_layout)
        response_layout.addWidget(response_body_group, 1)
        
        response_group.setLayout(response_layout)
        right_layout.addWidget(response_group)
        
        main_splitter.addWidget(right_widget)
        main_splitter.setSizes([500, 700])
        
        layout.addWidget(main_splitter, 1)
        
        return widget
    
    def reload_swagger(self):
        """Обновляет Swagger UI"""
        if WEBENGINE_AVAILABLE and hasattr(self, 'web_view'):
            url = self.swagger_url_input.text().strip()
            if url:
                self.web_view.setUrl(QUrl(url))
        else:
            self.open_swagger_in_browser()
    
    def open_swagger_in_browser(self):
        """Открывает Swagger UI в системном браузере"""
        url = self.swagger_url_input.text().strip() or self.swagger_url
        try:
            webbrowser.open(url)
        except Exception as e:
            QMessageBox.warning(self, "Ошибка", f"Не удалось открыть браузер:\n{e}")
    
    def send_request(self):
        """Отправляет HTTP запрос"""
        if not REQUESTS_AVAILABLE:
            QMessageBox.warning(
                self, 
                "Библиотека не установлена", 
                "Для работы тестера REST API необходимо установить библиотеку requests:\npip install requests"
            )
            return
        
        base_url = self.base_url_input.text().strip()
        url_path = self.url_input.text().strip()
        
        if not base_url or not url_path:
            QMessageBox.warning(self, "Ошибка", "Укажите базовый URL и путь запроса")
            return
        
        # Формируем полный URL
        if url_path.startswith('/'):
            full_url = base_url.rstrip('/') + url_path
        else:
            full_url = base_url.rstrip('/') + '/' + url_path
        
        method = self.method_combo.currentText()
        headers = self.headers_edit.toPlainText()
        body = self.body_edit.toPlainText()
        
        # Очищаем предыдущий ответ
        self.status_label.setText("Статус: Отправка запроса...")
        self.time_label.setText("Время: -")
        self.response_headers_edit.clear()
        self.response_body_edit.clear()
        
        # Отключаем кнопку отправки
        self.send_btn.setEnabled(False)
        self.send_btn.setText("⏳ Отправка...")
        
        # Создаем и запускаем поток
        self.request_thread = RestApiRequestThread(method, full_url, headers, body)
        self.request_thread.response_ready.connect(self.on_response_ready)
        self.request_thread.error.connect(self.on_error)
        self.request_thread.start()
    
    def on_response_ready(self, response):
        """Обработка ответа"""
        status_code = response['status_code']
        headers = response['headers']
        body = response['body']
        time = response['time']
        
        # Обновляем статус
        status_color = "#6bcf7f" if 200 <= status_code < 300 else "#ff6b6b" if status_code >= 400 else "#ffd93d"
        self.status_label.setText(f'<span style="color: {status_color};">Статус: {status_code}</span>')
        self.time_label.setText(f"Время: {time:.3f}с")
        
        # Обновляем headers
        headers_text = "\n".join([f"{k}: {v}" for k, v in headers.items()])
        self.response_headers_edit.setPlainText(headers_text)
        
        # Обновляем body
        try:
            # Пытаемся форматировать JSON
            json_body = json.loads(body)
            formatted_body = json.dumps(json_body, indent=2, ensure_ascii=False)
            self.response_body_edit.setPlainText(formatted_body)
        except:
            self.response_body_edit.setPlainText(body)
        
        # Включаем кнопку
        self.send_btn.setEnabled(True)
        self.send_btn.setText("▶ Отправить запрос")
    
    def on_error(self, error_msg):
        """Обработка ошибки"""
        self.status_label.setText(f'<span style="color: #ff6b6b;">Ошибка: {error_msg}</span>')
        self.time_label.setText("Время: -")
        self.response_headers_edit.clear()
        self.response_body_edit.setPlainText(f"Ошибка: {error_msg}")
        
        QMessageBox.warning(self, "Ошибка запроса", error_msg)
        
        # Включаем кнопку
        self.send_btn.setEnabled(True)
        self.send_btn.setText("▶ Отправить запрос")
