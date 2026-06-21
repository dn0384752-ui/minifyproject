import sqlite3
import json
from pathlib import Path
from datetime import datetime
import tempfile
import os
import threading

from core.minifier import PythonMinifier, GenericMinifier

class ProjectManager:
    _local = threading.local()
    
    def __init__(self, db_path=None, projects_dir=None):
        if db_path is None:
            db_path = Path(__file__).resolve().parent.parent / "minify.db"
        self.db_path = Path(db_path).resolve()
        
        # Keep file system for backward compatibility
        if projects_dir is None:
            projects_dir = Path(__file__).resolve().parent.parent / "projects"
        self.projects_dir = Path(projects_dir).resolve()
        self.projects_dir.mkdir(exist_ok=True)
        
        # Create connection and tables immediately
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._create_tables()
    
    @property
    def conn(self):
        return self._conn
    
    def close(self):
        """Close the database connection."""
        if hasattr(self, '_conn') and self._conn:
            self._conn.close()
            self._conn = None
    
    def _create_tables(self):
        cursor = self.conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                language TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                backup_count INTEGER DEFAULT 0
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                timestamp TEXT NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                original_size INTEGER,
                minified_size INTEGER,
                FOREIGN KEY (project_id) REFERENCES projects(id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                minified_filename TEXT NOT NULL,
                language TEXT NOT NULL,
                original_size INTEGER,
                minified_size INTEGER,
                FOREIGN KEY (version_id) REFERENCES versions(id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version_id INTEGER NOT NULL,
                comments_removed INTEGER DEFAULT 0,
                empty_lines_removed INTEGER DEFAULT 0,
                docstrings_removed INTEGER DEFAULT 0,
                syntax_error BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (version_id) REFERENCES versions(id)
            )
        ''')
        
        self.conn.commit()
    
    def create_project(self, name, language):
        cursor = self.conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO projects (name, language)
                VALUES (?, ?)
            ''', (name, language))
            
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            raise FileExistsError(f"Проект '{name}' уже существует")
    
    def list_projects(self, language=None):
        cursor = self.conn.cursor()
        
        if language:
            cursor.execute('''
                SELECT name
                FROM projects
                WHERE language = ?
                ORDER BY created_at DESC
            ''', (language,))
        else:
            cursor.execute('''
                SELECT name
                FROM projects
                ORDER BY created_at DESC
            ''')
        
        return [row['name'] for row in cursor.fetchall()]
    
    def get_project_meta(self, name):
        cursor = self.conn.cursor()
        
        cursor.execute('''
            SELECT name, language, created_at as created, backup_count
            FROM projects
            WHERE name = ?
        ''', (name,))
        
        project = cursor.fetchone()
        
        if project:
            return dict(project)
        else:
            return {
                "name": name,
                "language": "unknown",
                "created": datetime.now().isoformat(),
                "backup_count": 0
            }
    
    def add_version(self, project_name, file_paths, custom_names=None):
        cursor = self.conn.cursor()
        
        try:
            # Получить project_id
            cursor.execute('SELECT id FROM projects WHERE name = ?', (project_name,))
            project = cursor.fetchone()
            
            if not project:
                raise FileNotFoundError(f"Проект '{project_name}' не найден")
            
            project_id = project['id']
            
            # Создать версию
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            cursor.execute('''
                INSERT INTO versions (project_id, timestamp, original_size, minified_size)
                VALUES (?, ?, ?, ?)
            ''', (project_id, timestamp, 0, 0))
            
            version_id = cursor.lastrowid
            
            # Обработать каждый файл
            total_original_size = 0
            total_minified_size = 0
            total_comments = 0
            total_empty = 0
            total_docstrings = 0
            total_syntax = False
            
            for i, file_path in enumerate(file_paths):
                # Определить язык файла
                ext = Path(file_path).suffix.lower()
                lang_by_ext = {
                    ".py": "python",
                    ".html": "html",
                    ".htm": "html",
                    ".java": "java",
                    ".c": "c",
                    ".cpp": "cpp",
                    ".cc": "cpp",
                    ".cxx": "cpp",
                    ".cs": "cs",
                    ".rb": "ruby",
                    ".txt": "text",
                }
                file_language = lang_by_ext.get(ext, "text")
                
                # Проверить совместимость языков с проектом
                cursor.execute('SELECT language FROM projects WHERE id = ?', (project_id,))
                project = cursor.fetchone()
                if project:
                    project_language = project['language']
                    if project_language != "multi" and file_language != project_language and file_language != "text":
                        if project_language != "text":
                            raise Exception(
                                f"File {Path(file_path).name} has language {file_language}, "
                                f"but project is for {project_language}"
                            )
                
                # Выбрать минимизатор
                if file_language == "python":
                    minifier = PythonMinifier()
                elif file_language == "text":
                    minifier = GenericMinifier("text")
                else:
                    minifier = GenericMinifier(file_language)
                
                # Прочитать и минифицировать файл
                with open(file_path, 'r', encoding='utf-8') as f:
                    original_code = f.read()
                
                minified_code = minifier.minify(original_code)
                stats = minifier.get_stats()
                
                # Определить имена файлов
                original_filename = custom_names[i] if custom_names and i < len(custom_names) and custom_names[i] else Path(file_path).name
                minified_filename = f"minified_{original_filename}"
                
                # Сохранить метаданные файла
                cursor.execute('''
                    INSERT INTO files (version_id, original_filename, minified_filename, language, original_size, minified_size)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (version_id, original_filename, minified_filename, file_language, 
                      len(original_code.encode('utf-8')), len(minified_code.encode('utf-8'))))
                
                # Сохранить статистику (агрегированную)
                total_comments += stats['comments_removed']
                total_empty += stats['empty_lines_removed']
                total_docstrings += stats['docstrings_removed']
                total_syntax = total_syntax or stats['syntax_error']
                
                total_original_size += len(original_code.encode('utf-8'))
                total_minified_size += len(minified_code.encode('utf-8'))
                
                # Записать файлы на диск (для обратной совместимости)
                version_path = self.projects_dir / project_name / "versions" / timestamp
                version_path.mkdir(parents=True, exist_ok=True)
                
                # Определить расширение файла
                lang_to_ext = {
                    "python": ".py",
                    "html": ".html",
                    "java": ".java",
                    "c": ".c",
                    "cpp": ".cpp",
                    "cs": ".cs",
                    "ruby": ".rb",
                    "text": ".txt",
                }
                file_ext = lang_to_ext.get(file_language, ".txt")
                
                # Записать оригинальный файл
                with open(version_path / f"original_{i}{file_ext}", 'w', encoding='utf-8') as f:
                    f.write(original_code)
                
                # Записать минифицированный файл
                with open(version_path / f"minified_{i}{file_ext}", 'w', encoding='utf-8') as f:
                    f.write(minified_code)
            
            # Сохранить агрегированную статистику
            cursor.execute('''
                INSERT INTO stats (version_id, comments_removed, empty_lines_removed, docstrings_removed, syntax_error)
                VALUES (?, ?, ?, ?, ?)
            ''', (version_id, total_comments, total_empty, total_docstrings, total_syntax))

            # Обновить размер версии
            cursor.execute('''
                UPDATE versions 
                SET original_size = ?, minified_size = ?
                WHERE id = ?
            ''', (total_original_size, total_minified_size, version_id))
            
            # Увеличить счетчик бэкапов проекта
            cursor.execute('''
                UPDATE projects 
                SET backup_count = backup_count + 1
                WHERE id = ?
            ''', (project_id,))
            
            self.conn.commit()
            
            # Получить метаданные версии
            return self._get_version_meta(version_id)
            
        except Exception as e:
            self.conn.rollback()
            raise e
    
    def _get_version_meta(self, version_id):
        cursor = self.conn.cursor()
        
        # Получить метаданные версии
        cursor.execute('''
            SELECT id, timestamp, created_at, original_size, minified_size
            FROM versions
            WHERE id = ?
        ''', (version_id,))
        
        version = cursor.fetchone()
        if not version:
            raise ValueError(f"Версия {version_id} не найдена")
        
        version_dict = dict(version)
        
        # Получить файлы версии
        cursor.execute('''
            SELECT original_filename, minified_filename, language, original_size, minified_size
            FROM files
            WHERE version_id = ?
            ORDER BY id
        ''', (version_id,))

        lang_to_ext = {
            "python": "py",
            "html": "html",
            "java": "java",
            "c": "c",
            "cpp": "cpp",
            "cs": "cs",
            "ruby": "rb",
            "text": "txt",
        }
        files = []
        for idx, row in enumerate(cursor.fetchall()):
            file_dict = dict(row)
            file_dict['index'] = idx
            file_dict['ext'] = lang_to_ext.get(file_dict['language'], 'txt')
            files.append(file_dict)
        
        # Получить статистику версии
        cursor.execute('''
            SELECT comments_removed, empty_lines_removed, docstrings_removed, syntax_error
            FROM stats
            WHERE version_id = ?
        ''', (version_id,))
        
        stats_row = cursor.fetchone()
        stats = dict(stats_row) if stats_row else {}
        
        # Объединить данные
        version_dict['files'] = files
        version_dict['log'] = stats
        
        return version_dict
    
    def list_versions(self, project_name):
        cursor = self.conn.cursor()
        
        cursor.execute('''
            SELECT v.id, v.timestamp, v.created_at, v.original_size, v.minified_size
            FROM versions v
            JOIN projects p ON v.project_id = p.id
            WHERE p.name = ?
            ORDER BY v.created_at DESC
        ''', (project_name,))
        
        versions = []
        for row in cursor.fetchall():
            version_dict = dict(row)
            version_dict['files'] = self._get_version_files(version_dict['id'])
            version_dict['log'] = self._get_version_stats(version_dict['id'])
            versions.append(version_dict)
        
        return versions
    
    def _get_version_files(self, version_id):
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT original_filename, minified_filename, language, original_size, minified_size
            FROM files
            WHERE version_id = ?
            ORDER BY id
        ''', (version_id,))

        lang_to_ext = {
            "python": "py",
            "html": "html",
            "java": "java",
            "c": "c",
            "cpp": "cpp",
            "cs": "cs",
            "ruby": "rb",
            "text": "txt",
        }
        files = []
        for idx, row in enumerate(cursor.fetchall()):
            file_dict = dict(row)
            file_dict['index'] = idx
            file_dict['ext'] = lang_to_ext.get(file_dict['language'], 'txt')
            files.append(file_dict)

        return files
    
    def _get_version_stats(self, version_id):
        cursor = self.conn.cursor()
        
        cursor.execute('''
            SELECT comments_removed, empty_lines_removed, docstrings_removed, syntax_error
            FROM stats
            WHERE version_id = ?
        ''', (version_id,))
        
        stats = cursor.fetchone()
        return dict(stats) if stats else {}
    
    def get_version_path(self, project_name, timestamp):
        return self.projects_dir / project_name / "versions" / timestamp
    
    def delete_version(self, project_name, timestamp):
        cursor = self.conn.cursor()

        try:
            # Получить version_id и project_id
            cursor.execute('''
                SELECT v.id, v.project_id
                FROM versions v
                JOIN projects p ON v.project_id = p.id
                WHERE p.name = ? AND v.timestamp = ?
            ''', (project_name, timestamp))

            version = cursor.fetchone()
            if not version:
                raise ValueError(f"Версия {timestamp} не найдена")

            version_id = version['id']
            project_id = version['project_id']

            # Удалить статистику версии
            cursor.execute('DELETE FROM stats WHERE version_id = ?', (version_id,))

            # Удалить файлы версии
            cursor.execute('DELETE FROM files WHERE version_id = ?', (version_id,))

            # Удалить версию
            cursor.execute('DELETE FROM versions WHERE id = ?', (version_id,))

            # Уменьшить счетчик бэкапов проекта
            cursor.execute('''
                UPDATE projects 
                SET backup_count = CASE 
                    WHEN backup_count > 0 THEN backup_count - 1 
                    ELSE 0 
                END
                WHERE id = ?
            ''', (project_id,))

            # Удалить файлы с диска
            version_path = self.get_version_path(project_name, timestamp)
            if version_path.exists():
                import shutil
                shutil.rmtree(version_path)

            self.conn.commit()
            return True

        except Exception as e:
            self.conn.rollback()
            raise e
    
    def delete_project(self, name):
        cursor = self.conn.cursor()
        
        try:
            # Получить project_id
            cursor.execute('SELECT id FROM projects WHERE name = ?', (name,))
            project = cursor.fetchone()
            
            if not project:
                return False
            
            project_id = project['id']
            
            # Удалить статистику всех версий проекта
            cursor.execute('DELETE FROM stats WHERE version_id IN (SELECT id FROM versions WHERE project_id = ?)', (project_id,))
            
            # Удалить файлы всех версий проекта
            cursor.execute('DELETE FROM files WHERE version_id IN (SELECT id FROM versions WHERE project_id = ?)', (project_id,))
            
            # Удалить версии проекта
            cursor.execute('DELETE FROM versions WHERE project_id = ?', (project_id,))
            
            # Удалить проект
            cursor.execute('DELETE FROM projects WHERE id = ?', (project_id,))
            
            # Удалить файлы проекта с диска
            project_path = self.projects_dir / name
            if project_path.exists():
                import shutil
                shutil.rmtree(project_path)
            
            self.conn.commit()
            return True
            
        except Exception as e:
            self.conn.rollback()
            raise e

# Экспортируем класс
__all__ = ['ProjectManager']
