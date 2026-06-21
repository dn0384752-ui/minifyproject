# MinifyProject

Минификатор кода с графическим интерфейсом (GUI) для множества языков программирования.

## 📋 Описание

MinifyProject — это десктопное приложение на Python (Kivy/KivyMD) для минификации исходного кода. Поддерживает множество языков программирования, сохраняет историю версий в SQLite базе данных и предоставляет удобный графический интерфейс для управления проектами.

## 🐛 Исправленные ошибки

### 1. MDTopAppBar — правильный импорт
- **Проблема:** `AttributeError: module 'kivymd.uix.toolbar' has no attribute 'MDTopAppBar'`
- **Причина:** Неправильное имя класса в KV-файле
- **Решение:** В KivyMD 1.2.0 класс называется `MDTopAppBar` (не `MDToolbar`!)
- **Проверка:** `python -c "import kivymd.uix.toolbar; print(dir(kivymd.uix.toolbar))"`

### 2. Бесконечная рекурсия
- **Проблема:** `RecursionError: maximum recursion depth exceeded`
- **Причина:** `on_tab_switch()` → `_refresh_main_screen()` → `refresh_all_tabs()` → `on_tab_switch()` (бесконечный цикл)
- **Решение:** Добавлен флаг `_refreshing` для предотвращения рекурсии

## ✨ Возможности

### Поддерживаемые языки
- **Python** — полная минификация с удалением комментариев, docstring'ов, пустых строк и переименованием переменных
- **HTML** — удаление комментариев и пустых строк
- **Java** — удаление однострочных и многострочных комментариев
- **C / C++ / C#** — удаление комментариев в стиле C
- **Ruby** — удаление комментариев
- **Plain Text** — только удаление пустых строк

### Функции минификации (Python)
- ✅ Удаление однострочных комментариев (`# comment`)
- ✅ Удаление docstring'ов
- ✅ Удаление пустых строк
- ✅ Переименование длинных имен переменных/функций/классов в короткие (`a`, `b`, `c`...)
- ✅ Сохранение семантики кода (минифицированный код выполняется идентично)

### Управление проектами
- 📁 Создание проектов с выбором языка
- 🌍 Мультиязычные проекты (поддержка нескольких языков в одном проекте)
- 📦 Версионирование — добавление новых версий с автоматическим минифицированием
- 📊 Статистика: удалено комментариев, пустых строк, docstring'ов, переименований
- 💾 Автоматические бэкапы — каждая версия сохраняется в БД и на диск
- 🗑️ Удаление версий и проектов

### Интерфейс
- 🎨 Современный Material Design (KivyMD)
- 📑 Вкладки по языкам для удобного просмотра
- 📋 Карточки проектов с информацией о размере, количестве версий, дате создания
- 🔍 Просмотр деталей версий: оригинальный/минифицированный код, логи, скачивание
- ▶️ Запуск файлов в соответствующих программах (IDLE, PyCharm, VS Code, браузеры, Notepad++)

## 🏗️ Архитектура

```
minifyproject/
├── main.py                 # Точка входа
├── minify.kv               # Kivy разметка UI
├── requirements.txt        # Зависимости
├── core/
│   ├── __init__.py
│   ├── minifier.py         # Ядро минификации (PythonMinifier, GenericMinifier)
│   └── project_manager.py  # Управление проектами + SQLite
├── ui/
│   ├── __init__.py
│   └── app.py              # Основное приложение (KivyMD)
├── utils.py                # Утилиты (иконки, проверка программ)
└── projects/               # Файловое хранилище бэкапов
    └── <project_name>/
        ├── project.json
        └── versions/
            └── <timestamp>/
                ├── meta.json
                ├── original_<n>.<ext>
                └── minified_<n>.<ext>
```

### Ключевые компоненты

| Модуль | Описание |
|--------|----------|
| `PythonMinifier` | AST-базированная минификация Python с переименованием |
| `GenericMinifier` | Regex-базированная минификация для остальных языков |
| `ProjectManager` | CRUD для проектов/версий, работа с SQLite + файлами |
| `MinifyApp` | KivyMD приложение с экранами MainScreen/ProjectScreen |

## 🗄️ База данных (SQLite)

Файл `minify.db` создается автоматически в корне проекта.

### Схема таблиц

```sql
-- Проекты
CREATE TABLE projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    language TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    backup_count INTEGER DEFAULT 0
);

-- Версии проектов
CREATE TABLE versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    timestamp TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    original_size INTEGER,
    minified_size INTEGER,
    FOREIGN KEY (project_id) REFERENCES projects(id)
);

-- Файлы в версиях
CREATE TABLE files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    original_filename TEXT NOT NULL,
    minified_filename TEXT NOT NULL,
    language TEXT NOT NULL,
    original_size INTEGER,
    minified_size INTEGER,
    FOREIGN KEY (version_id) REFERENCES versions(id)
);

-- Статистика минификации
CREATE TABLE stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id INTEGER NOT NULL,
    comments_removed INTEGER DEFAULT 0,
    empty_lines_removed INTEGER DEFAULT 0,
    docstrings_removed INTEGER DEFAULT 0,
    syntax_error BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (version_id) REFERENCES versions(id)
);
```

## 🚀 Установка и запуск

### Требования
- Python 3.8+
- Windows / Linux / macOS

### Установка зависимостей
```bash
pip install -r requirements.txt
```

### Запуск
```bash
python main.py
```

При первом запуске автоматически создастся:
- `minify.db` — SQLite база данных
- `projects/` — директория для файловых бэкапов

## 📖 Использование

### 1. Создание проекта
1. Нажмите **"Новый проект"** (для одного языка) или **"Мульти-проект"** (для нескольких языков)
2. Введите имя проекта
3. Выберите язык (Python, HTML, Java, C, C++, C#, Ruby)
4. Нажмите **"СОЗДАТЬ"**

### 2. Добавление версии
1. Откройте проект (кнопка **"Открыть"**)
2. Нажмите **"Добавить версию"**
3. Выберите файл(ы) через системный диалог
4. При необходимости измените имена файлов
5. Нажмите **"ОК"**

### 3. Работа с версиями
В экране проекта отображаются карточки версий с:
- 📅 Дата создания
- 📏 Размер оригинала / минифицированного / сэкономлено
- 📊 Статистика (логи) — кнопка **"Лог"**
- ⬇️ Скачивание оригинала / минифицированного — кнопки **"Скачать"**
- 📂 Открытие в редакторе — кнопка **"Открыть"** (выбор программы)
- ✏️ Редактирование и создание новой версии — кнопка **"Редактировать"**
- 🗑️ Удаление версии — кнопка **"Удалить версию"**

### 4. Запуск кода
- **Python** — запуск через `python` (если есть в PATH)
- **HTML** — открытие в браузере
- **Остальные** — открытие в выбранной IDE (VS Code, PyCharm, Notepad++, Sublime Text)

## 🧪 Тестирование

### Запуск всех тестов
```bash
# Оригинальные тесты (33 теста)
python run_tests.py

# Тесты исправлений багов
python test_fixes.py

# Тесты языков и многоязычных проектов
python test_languages_multilang.py
```

### Результаты тестирования
```
✅ 33/33 оригинальных тестов проходят
✅ 9/9 тестов исправлений багов
✅ 7/7 тестов языков и многоязычных проектов
```

### Покрытие тестами
- **PythonMinifier**: пустой код, комментарии, docstring'ы, пустые строки, переименование, синтаксические ошибки, сохранение семантики
- **GenericMinifier**: все поддерживаемые языки, пустые строки, отсутствие шаблонов комментариев, сброс статистики
- **ProjectManager**: CRUD проекты/версии, фильтрация по языку, валидация языков, удаление, бэкапы

## 🐛 Исправленные баги

### core/minifier.py
| Баг | Исправление |
|-----|-------------|
| `ast.parse()` вызывался 2 раза | Результат сохраняется и переиспользуется |
| Скрытые ошибки `ast.unparse()` | Добавлено логирование `syntax_error` в статистику |
| Отсутствие обработки ошибок в `_remove_empty_lines` | Добавлены try/except с отслеживанием ошибок |
| GenericMinifier не отслеживал ошибки | Добавлена обработка исключений во всех методах |

### core/project_manager.py
| Баг | Исправление |
|-----|-------------|
| Относительные пути | Использование `.resolve()` для абсолютных путей |
| Дублирование `_create_tables` | Удален дубликат метода |
| `GREATEST()` не работает в SQLite | Заменено на `CASE WHEN` |
| Невалидные транзакции | Убраны лишние `BEGIN TRANSACTION` |
| Отсутствие валидации языка | Добавлена проверка соответствия языку проекта |

### ui/app.py
| Баг | Исправление |
|-----|-------------|
| Жестко заданный путь `C:\Program Files` | Вынесен в переменную |
| Вложенные лямбды с замыканием | Использованы default параметры |
| Ошибка отступов в `_open_file_dialog` | Исправлена индентация |
| Пустой `on_tab_switch` | Реализован вызов `_refresh_main_screen()` |

### utils.py
| Баг | Исправление |
|-----|-------------|
| Регистрозависимый поиск иконок | Добавлен `.lower()` для case-insensitive поиск |

### main.py
| Баг | Исправление |
|-----|-------------|
| Неясный `sys.path.insert` | Добавлен поясняющий комментарий |

## 📁 Структура проекта

```
minifyproject/
├── README.md               # Этот файл
├── main.py                 # Точка входа
├── minify.kv               # Kivy UI разметка
├── requirements.txt        # kivy>=2.1.0, kivymd>=2.0.0
├── run_tests.py            # Запуск оригинальных тестов
├── test_fixes.py           # Тесты исправлений багов
├── test_languages_multilang.py  # Тесты языков
├── init_db.py              # Инициализация БД (опционально)
├── core/
│   ├── __init__.py
│   ├── minifier.py         # ~450 строк — минификация
│   └── project_manager.py  # ~490 строк — проекты + SQLite
├── ui/
│   ├── __init__.py
│   └── app.py              # ~1400 строк — KivyMD приложение
├── utils.py                # Утилиты (иконки, программы)
└── projects/               # Файловое хранилище (автосоздается)
```

## 🔧 Настройка

### Изменение пути к БД
```python
pm = ProjectManager(db_path="/custom/path/my.db")
```

### Изменение директории проектов
```python
pm = ProjectManager(projects_dir="/custom/projects")
```

### Добавление новой программы для открытия файлов
В `utils.py` в функции `get_icon_for_program` добавьте запись в словарь `icons`.

## 📝 Лицензия

Проект создан в учебных целях.

