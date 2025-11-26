"""Управление избранными файлами и историей поиска"""
import os
import json
from pathlib import Path
from typing import List, Dict, Any
from PyQt6.QtCore import QObject, pyqtSignal


class FavoritesManager(QObject):
    """Менеджер избранных файлов и папок"""
    
    favorites_changed = pyqtSignal(list)
    
    def __init__(self):
        super().__init__()
        self.favorites_file = Path(__file__).parent.parent / "favorites.json"
        self.favorites = self.load_favorites()
    
    def load_favorites(self) -> List[Dict[str, Any]]:
        """Загружает избранные файлы из файла"""
        if self.favorites_file.exists():
            try:
                with open(self.favorites_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return []
    
    def save_favorites(self) -> bool:
        """Сохраняет избранные файлы в файл"""
        try:
            with open(self.favorites_file, 'w', encoding='utf-8') as f:
                json.dump(self.favorites, f, indent=2, ensure_ascii=False)
            return True
        except:
            return False
    
    def add_favorite(self, file_path: str, file_type: str = "file") -> bool:
        """Добавляет файл/папку в избранные"""
        if not os.path.exists(file_path):
            return False
        
        # Проверяем, нет ли уже в избранном
        for fav in self.favorites:
            if fav['path'] == file_path:
                return False
        
        favorite = {
            'path': file_path,
            'name': os.path.basename(file_path),
            'type': file_type,  # 'file' или 'folder'
            'added_at': str(Path(file_path).stat().st_mtime)
        }
        
        self.favorites.append(favorite)
        self.save_favorites()
        self.favorites_changed.emit(self.favorites)
        return True
    
    def remove_favorite(self, file_path: str) -> bool:
        """Удаляет файл/папку из избранных"""
        original_length = len(self.favorites)
        self.favorites = [fav for fav in self.favorites if fav['path'] != file_path]
        
        if len(self.favorites) < original_length:
            self.save_favorites()
            self.favorites_changed.emit(self.favorites)
            return True
        return False
    
    def get_favorites(self) -> List[Dict[str, Any]]:
        """Возвращает список избранных файлов"""
        return self.favorites.copy()
    
    def is_favorite(self, file_path: str) -> bool:
        """Проверяет, находится ли файл в избранном"""
        return any(fav['path'] == file_path for fav in self.favorites)


class SearchHistoryManager(QObject):
    """Менеджер истории поиска"""
    
    history_changed = pyqtSignal(list)
    
    def __init__(self, max_history: int = 50):
        super().__init__()
        self.max_history = max_history
        self.history_file = Path(__file__).parent.parent / "search_history.json"
        self.history = self.load_history()
    
    def load_history(self) -> List[Dict[str, Any]]:
        """Загружает историю поиска из файла"""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return []
    
    def save_history(self) -> bool:
        """Сохраняет историю поиска в файл"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, indent=2, ensure_ascii=False)
            return True
        except:
            return False
    
    def add_search(self, query: str, results_count: int = 0) -> None:
        """Добавляет поисковый запрос в историю"""
        if not query.strip():
            return
        
        # Удаляем дубликаты из истории
        self.history = [item for item in self.history if item['query'] != query]
        
        # Добавляем новый запрос в начало
        search_item = {
            'query': query,
            'timestamp': str(Path().stat().st_mtime),
            'results_count': results_count
        }
        
        self.history.insert(0, search_item)
        
        # Ограничиваем размер истории
        if len(self.history) > self.max_history:
            self.history = self.history[:self.max_history]
        
        self.save_history()
        self.history_changed.emit(self.history)
    
    def get_history(self) -> List[Dict[str, Any]]:
        """Возвращает историю поиска"""
        return self.history.copy()
    
    def clear_history(self) -> None:
        """Очищает историю поиска"""
        self.history = []
        self.save_history()
        self.history_changed.emit(self.history)
    
    def remove_search(self, query: str) -> bool:
        """Удаляет конкретный поисковый запрос из истории"""
        original_length = len(self.history)
        self.history = [item for item in self.history if item['query'] != query]
        
        if len(self.history) < original_length:
            self.save_history()
            self.history_changed.emit(self.history)
            return True
        return False


# Глобальные экземпляры
_favorites_manager = None
_search_history_manager = None

def get_favorites_manager():
    """Получает глобальный экземпляр менеджера избранных"""
    global _favorites_manager
    if _favorites_manager is None:
        _favorites_manager = FavoritesManager()
    return _favorites_manager

def get_search_history_manager():
    """Получает глобальный экземпляр менеджера истории поиска"""
    global _search_history_manager
    if _search_history_manager is None:
        _search_history_manager = SearchHistoryManager()
    return _search_history_manager