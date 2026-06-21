import os
import re
import subprocess
import platform
import webbrowser
import filecmp
import shutil
from datetime import datetime
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager
from kivy.uix.scrollview import ScrollView

from kivymd.app import MDApp
from kivymd.uix.button import MDFlatButton
from kivymd.uix.card import MDCard
from kivymd.uix.dialog import MDDialog
from kivymd.uix.label import MDLabel
from kivymd.uix.list import MDList, OneLineListItem
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.screen import MDScreen
from kivymd.uix.tab import MDTabsBase
from kivymd.uix.textfield import MDTextField

from core.project_manager import ProjectManager
from utils import check_program_available

LANGUAGES = [
    ("Python", "python"),
    ("HTML", "html"),
    ("Java", "java"),
    ("C", "c"),
    ("C++", "cpp"),
    ("C#", "cs"),
    ("Ruby", "ruby"),
    ("Мультиязычный", "multi"),
]


class LanguageTab(MDTabsBase, BoxLayout):
    def __init__(self, lang_code, **kwargs):
        super().__init__(**kwargs)
        self.lang_code = lang_code

    def on_kv_post(self, base_widget):
        if hasattr(self.ids, "content_list"):
            self.content_list = self.ids.content_list
        elif not hasattr(self, "content_list"):
            self.content_list = None


class MainScreen(MDScreen):
    def on_kv_post(self, base_widget):
        self._build_tabs()
        Clock.schedule_once(lambda dt: self.refresh_all_tabs(), 0.1)

    def on_enter(self):
        if hasattr(self.ids, "tabs"):
            Clock.schedule_once(lambda dt: self.refresh_all_tabs(), 0.05)

    def _build_tabs(self):
        tabs = self.ids.tabs
        try:
            if tabs.get_slides():
                return
        except AttributeError:
            pass
        for display_name, lang_code in LANGUAGES:
            tab = LanguageTab(title=display_name, lang_code=lang_code)
            tabs.add_widget(tab)

    def refresh_all_tabs(self):
        app = App.get_running_app()
        for tab in self.ids.tabs.get_slides():
            if not hasattr(tab, "content_list") or tab.content_list is None:
                continue
            mdlist = tab.content_list
            mdlist.clear_widgets()
            lang_code = tab.lang_code
            projects = app.manager.list_projects(language=lang_code)
            for proj_name in projects:
                card = self._create_project_card(proj_name, lang_code)
                mdlist.add_widget(card)

    def _create_project_card(self, project_name, lang_code):
        app = App.get_running_app()
        meta = app.manager.get_project_meta(project_name)
        versions = app.manager.list_versions(project_name)

        card = MDCard(
            orientation="vertical",
            padding="16dp",
            size_hint_y=None,
            height=dp(120),
            spacing="8dp",
        )

        row = BoxLayout(orientation="horizontal", spacing="12dp")

        info_col = BoxLayout(orientation="vertical", spacing="2dp", size_hint_x=0.6)
        name_label = MDLabel(
            text=project_name,
            font_style="H6",
            theme_text_color="Primary",
            size_hint_y=None,
            height=dp(28),
        )
        date_str = meta.get("created", "")[:10]
        meta_label = MDLabel(
            text=f"Создан: {date_str}",
            theme_text_color="Secondary",
            font_style="Caption",
            size_hint_y=None,
            height=dp(18),
        )
        ver_label = MDLabel(
            text=f"Версий: {len(versions)}",
            theme_text_color="Secondary",
            font_style="Caption",
            size_hint_y=None,
            height=dp(18),
        )
        info_col.add_widget(name_label)
        info_col.add_widget(meta_label)
        info_col.add_widget(ver_label)

        btn_col = BoxLayout(
            orientation="vertical", spacing="4dp", size_hint_x=0.4
        )
        open_btn = MDFlatButton(
            text="Открыть",
            on_release=lambda x: app.open_project(project_name, lang_code),
        )
        delete_btn = MDFlatButton(
            text="Удалить",
            theme_text_color="Custom",
            text_color=(1, 0.32, 0.29, 1),
            on_release=lambda x: self._delete_project(project_name),
        )
        btn_col.add_widget(open_btn)
        btn_col.add_widget(delete_btn)

        row.add_widget(info_col)
        row.add_widget(btn_col)
        card.add_widget(row)
        return card

    def _delete_project(self, project_name):
        app = App.get_running_app()
        dialog = MDDialog(
            title="Удаление проекта",
            text=f"Удалить проект '{project_name}'?",
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="УДАЛИТЬ",
                    theme_text_color="Custom",
                    text_color=(1, 0.32, 0.29, 1),
                    on_release=lambda x: (
                        app.manager.delete_project(project_name),
                        dialog.dismiss(),
                        self.refresh_all_tabs(),
                    ),
                ),
            ],
        )
        dialog.open()


class ProjectScreen(MDScreen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._project_name = None
        self._language_code = None

    @property
    def project_name(self):
        return self._project_name

    @project_name.setter
    def project_name(self, value):
        self._project_name = value
        self.ids.toolbar.title = value or ""

    def show_project(self, project_name, language_code):
        self._project_name = project_name
        self._language_code = language_code
        self.ids.toolbar.title = project_name
        self._refresh_versions()

    def _refresh_versions(self):
        app = App.get_running_app()
        mdlist = self.ids.version_list
        mdlist.clear_widgets()

        if not self._project_name:
            return

        versions = app.manager.list_versions(self._project_name)
        if not versions:
            hint = MDLabel(
                text="Нет версий. Нажмите 'Добавить версию'.",
                theme_text_color="Secondary",
                halign="center",
                size_hint_y=None,
                height=dp(60),
                padding=[dp(20), dp(20), dp(20), dp(20)],
            )
            mdlist.add_widget(hint)
            return

        for ver in versions:
            card = self._create_version_card(ver)
            mdlist.add_widget(card)

    def _create_version_card(self, version_meta):
        app = App.get_running_app()
        files = version_meta.get("files", [])
        is_multi = self._language_code == "multi"

        height = dp(260)
        if is_multi:
            height = dp(220) + dp(50) * len(files)

        card = MDCard(
            orientation="vertical",
            padding="12dp",
            size_hint_y=None,
            height=height,
            spacing="8dp",
        )

        created_str = version_meta.get("created", "")
        if created_str:
            try:
                dt = datetime.fromisoformat(created_str)
                title_str = dt.strftime("%d.%m.%Y %H:%M")
            except (ValueError, TypeError):
                title_str = created_str[:16]
        else:
            title_str = "Неизвестная дата"

        header = MDLabel(
            text=f"Версия от {title_str}",
            font_style="H6",
            theme_text_color="Primary",
            size_hint_y=None,
            height=dp(24),
        )
        card.add_widget(header)

        orig_size = version_meta["original_size"]
        min_size = version_meta["minified_size"]
        saved = orig_size - min_size
        ratio = (1 - min_size / orig_size) * 100 if orig_size else 0

        info_text = (
            f"Оригинал: {orig_size} байт | Минифицировано: {min_size} байт "
            f"| Сэкономлено: {saved} байт ({ratio:.1f}%)"
        )
        info = MDLabel(
            text=info_text,
            theme_text_color="Secondary",
            font_style="Caption",
            size_hint_y=None,
            height=dp(18),
        )
        card.add_widget(info)

        if is_multi:
            card.add_widget(
                MDLabel(
                    text=f"Файлов: {len(files)}",
                    theme_text_color="Secondary",
                    font_style="Caption",
                    size_hint_y=None,
                    height=dp(18),
                )
            )
            for file_info in files:
                file_row = self._create_file_row(file_info, version_meta)
                card.add_widget(file_row)

            btn_row = BoxLayout(
                orientation="horizontal",
                spacing="8dp",
                size_hint_y=None,
                height=dp(36),
            )
            run_btn = MDFlatButton(
                text="Запустить",
                on_release=lambda x: self._run_version(version_meta),
            )
            log_btn = MDFlatButton(
                text="Лог",
                on_release=lambda x: self._show_log(version_meta),
            )
            delete_btn = MDFlatButton(
                text="Удалить версию",
                theme_text_color="Custom",
                text_color=(1, 0.32, 0.29, 1),
                on_release=lambda x: self._delete_version(version_meta),
            )
            btn_row.add_widget(run_btn)
            btn_row.add_widget(log_btn)
            btn_row.add_widget(delete_btn)
            card.add_widget(btn_row)
        else:
            file_info = files[0] if files else None
            if file_info:
                card.add_widget(
                    MDLabel(
                        text=file_info["original_filename"],
                        theme_text_color="Secondary",
                        font_style="Caption",
                        size_hint_y=None,
                        height=dp(18),
                    )
                )
                rows_box = BoxLayout(
                    orientation="horizontal", spacing="12dp",
                    size_hint_y=None, height=dp(140),
                )

                orig_col = BoxLayout(
                    orientation="vertical", spacing="4dp",
                    size_hint_x=0.3,
                )
                orig_col.add_widget(
                    MDLabel(
                        text="Оригинал",
                        theme_text_color="Primary",
                        font_style="Subtitle2",
                        size_hint_y=None,
                        height=dp(20),
                    )
                )
                orig_col.add_widget(
                    MDFlatButton(
                        text="Скачать",
                        on_release=lambda x: self._download_file(
                            file_info, version_meta, "original"
                        ),
                    )
                )
                orig_col.add_widget(
                    MDFlatButton(
                        text="Открыть",
                        on_release=lambda x: self._open_file_dialog(
                            file_info, version_meta, "original"
                        ),
                    )
                )

                min_col = BoxLayout(
                    orientation="vertical", spacing="4dp",
                    size_hint_x=0.35,
                )
                min_col.add_widget(
                    MDLabel(
                        text="Минифицирован",
                        theme_text_color="Primary",
                        font_style="Subtitle2",
                        size_hint_y=None,
                        height=dp(20),
                    )
                )
                min_col.add_widget(
                    MDFlatButton(
                        text="Скачать",
                        on_release=lambda x: self._download_file(
                            file_info, version_meta, "minified"
                        ),
                    )
                )
                min_col.add_widget(
                    MDFlatButton(
                        text="Открыть",
                        on_release=lambda x: self._open_file_dialog(
                            file_info, version_meta, "minified"
                        ),
                    )
                )

                action_col = BoxLayout(
                    orientation="vertical", spacing="4dp",
                    size_hint_x=0.35,
                )
                action_col.add_widget(
                    MDLabel(
                        text="Действия",
                        theme_text_color="Primary",
                        font_style="Subtitle2",
                        size_hint_y=None,
                        height=dp(20),
                    )
                )
                action_col.add_widget(
                    MDFlatButton(
                        text="Редактировать",
                        on_release=lambda x: self._edit_file(file_info, version_meta),
                    )
                )
                action_col.add_widget(
                    MDFlatButton(
                        text="Лог",
                        on_release=lambda x: self._show_log(version_meta),
                    )
                )
                action_col.add_widget(
                    MDFlatButton(
                        text="Удалить",
                        theme_text_color="Custom",
                        text_color=(1, 0.32, 0.29, 1),
                        on_release=lambda x: self._delete_version(version_meta),
                    )
                )

                rows_box.add_widget(orig_col)
                rows_box.add_widget(min_col)
                rows_box.add_widget(action_col)
                card.add_widget(rows_box)

        return card

    def _create_file_row(self, file_info, version_meta):
        app = App.get_running_app()
        row = BoxLayout(
            orientation="horizontal",
            spacing="8dp",
            size_hint_y=None,
            height=dp(36),
        )
        name_label = MDLabel(
            text=f"{file_info['original_filename']} ({file_info['language']})",
            size_hint_x=0.3,
        )
        row.add_widget(name_label)

        dl_btn = MDFlatButton(
            text="Скачать",
            on_release=lambda x: self._download_file(
                file_info, version_meta, "original"
            ),
        )
        row.add_widget(dl_btn)

        open_btn = MDFlatButton(
            text="Открыть",
            on_release=lambda x: self._open_file_dialog(
                file_info, version_meta, "original"
            ),
        )
        row.add_widget(open_btn)

        edit_btn = MDFlatButton(
            text="Редактировать",
            on_release=lambda x: self._edit_file_in_multi(file_info, version_meta),
        )
        row.add_widget(edit_btn)

        delete_btn = MDFlatButton(
            text="Удалить",
            theme_text_color="Custom",
            text_color=(1, 0.32, 0.29, 1),
            on_release=lambda x: self._remove_file_from_version(
                file_info, version_meta
            ),
        )
        row.add_widget(delete_btn)

        return row

    def _get_file_path(self, file_info, version_meta, file_type):
        app = App.get_running_app()
        version_path = app.manager.get_version_path(
            self._project_name, version_meta["timestamp"]
        )
        idx = file_info.get("index", 0)
        ext = file_info.get("ext", "txt")
        return version_path / f"{file_type}_{idx}.{ext}"

    def _download_file(self, file_info, version_meta, file_type):
        file_path = self._get_file_path(file_info, version_meta, file_type)
        if not file_path.exists():
            self._show_error("Файл не найден")
            return

        if file_type == "original":
            default_name = file_info["original_filename"]
        else:
            default_name = file_info.get(
                "minified_filename", f"minified_{file_info['original_filename']}"
            )

        app = App.get_running_app()
        app.save_file_dialog(str(file_path), default_name)

    def _open_file_dialog(self, file_info, version_meta, file_type):
        file_path = self._get_file_path(file_info, version_meta, file_type)
        if not file_path.exists():
            self._show_error("Файл не найден")
            return

        language = file_info["language"]
        suggested = []
        if language == "python":
            suggested = [
                ("IDLE", "idle"),
                ("PyCharm", "pycharm"),
                ("VS Code", "code"),
                ("Sublime Text", "subl"),
                ("Notepad++", "notepad++"),
            ]
        elif language == "html":
            suggested = [
                ("Firefox", "firefox"),
                ("Chrome", "chrome"),
                ("VS Code", "code"),
                ("Sublime Text", "subl"),
                ("Notepad++", "notepad++"),
            ]
        elif language in ("java", "c", "cpp", "cs"):
            suggested = [
                ("VS Code", "code"),
                ("Sublime Text", "subl"),
                ("Notepad++", "notepad++"),
            ]
        elif language == "ruby":
            suggested = [
                ("VS Code", "code"),
                ("Sublime Text", "subl"),
            ]
        else:
            suggested = [
                ("VS Code", "code"),
                ("Sublime Text", "subl"),
                ("Notepad++", "notepad++"),
            ]

        content = BoxLayout(orientation="vertical", spacing="4dp", size_hint_y=None)
        content.bind(minimum_height=content.setter("height"))

        file_label = MDLabel(
            text=f"Файл: {file_info['original_filename']}",
            theme_text_color="Secondary",
            font_style="Caption",
            size_hint_y=None,
            height=dp(24),
        )
        content.add_widget(file_label)

        for name, cmd in suggested:
            prog_path = shutil.which(cmd)
            available = prog_path is not None
            btn = MDFlatButton(
                text=name,
                disabled=not available,
                size_hint_y=None,
                height=dp(40),
                on_release=lambda x, p=prog_path, fp=file_path: (
                    self._launch_program(p, fp),
                    dialog.dismiss(),
                ),
            )
            content.add_widget(btn)

        scroll = ScrollView(size_hint=(1, None), height=dp(min(320, len(suggested) * 48 + 24)))
        scroll.add_widget(content)

        dialog = MDDialog(
            title="Открыть с помощью...",
            type="custom",
            content_cls=scroll,
            buttons=[
                MDFlatButton(
                    text="Другая...",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._choose_program(file_path),
                    ),
                ),
                MDFlatButton(
                    text="ЗАКРЫТЬ",
                    on_release=lambda x: dialog.dismiss(),
                ),
            ],
        )
        dialog.open()

    def _launch_program(self, program, file_path):
        try:
            if not program:
                self._show_error("Программа не найдена")
                return
            if platform.system() == "Windows":
                subprocess.Popen([str(program), str(file_path)])
            else:
                subprocess.Popen([program, str(file_path)])
        except Exception as e:
            self._show_error(f"Не удалось открыть файл: {e}")

    def _choose_program(self, file_path):
        app = App.get_running_app()
        app.choose_program_dialog(file_path)

    def _show_log(self, version_meta):
        log_data = version_meta.get("log", {})
        text = f"Комментариев удалено: {log_data.get('comments_removed', 0)}\n"
        text += f"Пустых строк удалено: {log_data.get('empty_lines_removed', 0)}\n"
        docstrings = log_data.get("docstrings_removed", 0)
        if docstrings > 0:
            text += f"Docstring'ов удалено: {docstrings}\n"
        if log_data.get("syntax_error", False):
            text += (
                "ВНИМАНИЕ: исходный код содержит синтаксические ошибки. "
                "Удалены только комментарии и пустые строки.\n"
            )
        renamed = log_data.get("renamed", {})
        if renamed:
            text += "Переименования переменных:\n"
            for old, new in renamed.items():
                text += f"  {old} -> {new}\n"
        else:
            text += "Переименований переменных нет.\n"

        dialog = MDDialog(
            title="Лог минификации",
            text=text,
            buttons=[
                MDFlatButton(
                    text="ЗАКРЫТЬ",
                    on_release=lambda x: dialog.dismiss(),
                )
            ],
        )
        dialog.open()

    def _delete_version(self, version_meta):
        app = App.get_running_app()
        dialog = MDDialog(
            title="Удаление версии",
            text="Вы уверены, что хотите удалить эту версию?",
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="УДАЛИТЬ",
                    theme_text_color="Custom",
                    text_color=(1, 0.32, 0.29, 1),
                    on_release=lambda x: (
                        app.manager.delete_version(
                            self._project_name, version_meta["timestamp"]
                        ),
                        dialog.dismiss(),
                        self._refresh_versions(),
                    ),
                ),
            ],
        )
        dialog.open()

    def _edit_file(self, file_info, version_meta):
        app = App.get_running_app()
        original_path = self._get_file_path(file_info, version_meta, "original")
        if not original_path.exists():
            self._show_error("Original file not found")
            return

        project_path = app.manager.projects_dir / self._project_name
        temp_dir = project_path / "temp_edit"
        temp_dir.mkdir(exist_ok=True)
        ext = file_info.get("ext", "txt")
        temp_file = (
            temp_dir
            / f"edit_{version_meta['timestamp']}_{file_info['index']}.{ext}"
        )
        shutil.copy(original_path, temp_file)

        self._launch_system_default(str(temp_file))

        dialog = MDDialog(
            title="Создать новую версию?",
            text="После редактирования нажмите 'Да' для создания новой версии из изменённого файла.",
            buttons=[
                MDFlatButton(
                    text="НЕТ",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._cleanup_temp(temp_file),
                    ),
                ),
                MDFlatButton(
                    text="ДА",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._create_edited_version(
                            file_info, version_meta, original_path, temp_file
                        ),
                    ),
                ),
            ],
        )
        dialog.open()

    def _create_edited_version(
        self, file_info, version_meta, original_path, temp_file
    ):
        app = App.get_running_app()
        if not temp_file.exists():
            self._show_error("Временный файл не найден")
            return

        if filecmp.cmp(original_path, temp_file, shallow=False):
            self._show_info("Изменений нет. Новая версия не создана.")
            self._cleanup_temp(temp_file)
            return

        orig_name = file_info["original_filename"]
        p = Path(orig_name)
        base = p.stem
        ext = p.suffix

        m = re.search(r"^(.*?)(?:_(\d+))?$", base)
        clean_base = m.group(1) if m and m.group(2) else base

        versions = app.manager.list_versions(self._project_name)
        max_num = 0
        for v in versions:
            for f in v.get("files", []):
                vname = f["original_filename"]
                match = re.search(
                    rf"{re.escape(clean_base)}_(\d+){re.escape(ext)}$", vname
                )
                if match:
                    num = int(match.group(1))
                    max_num = max(max_num, num)
        next_num = max_num + 1
        new_name = f"{clean_base}_{next_num}{ext}"

        try:
            app.manager.add_version(self._project_name, [temp_file], [new_name])
            self._refresh_versions()
        except Exception as e:
            self._show_error(str(e))
        finally:
            self._cleanup_temp(temp_file)

    def _edit_file_in_multi(self, file_info, version_meta):
        app = App.get_running_app()
        original_path = self._get_file_path(file_info, version_meta, "original")
        if not original_path.exists():
            self._show_error("Original file not found")
            return

        project_path = app.manager.projects_dir / self._project_name
        temp_dir = project_path / "temp_edit"
        temp_dir.mkdir(exist_ok=True)
        ext = file_info.get("ext", "txt")
        temp_file = (
            temp_dir
            / f"edit_{version_meta['timestamp']}_{file_info['index']}.{ext}"
        )
        shutil.copy(original_path, temp_file)

        self._launch_system_default(str(temp_file))

        dialog = MDDialog(
            title="Создать новую версию?",
            text="После редактирования нажмите 'Да' для создания новой версии.",
            buttons=[
                MDFlatButton(
                    text="НЕТ",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._cleanup_temp(temp_file),
                    ),
                ),
                MDFlatButton(
                    text="ДА",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._create_edited_multi_version(
                            file_info, version_meta, original_path, temp_file
                        ),
                    ),
                ),
            ],
        )
        dialog.open()

    def _create_edited_multi_version(
        self, file_info, version_meta, original_path, temp_file
    ):
        app = App.get_running_app()
        if not temp_file.exists():
            self._show_error("Temp file not found")
            return

        if filecmp.cmp(original_path, temp_file, shallow=False):
            self._show_info("No changes made. New version not created.")
            self._cleanup_temp(temp_file)
            return

        old_files = []
        for f in version_meta["files"]:
            if f["index"] == file_info["index"]:
                old_files.append(temp_file)
            else:
                old_path = self._get_file_path(f, version_meta, "original")
                old_files.append(old_path)

        new_names = [f["original_filename"] for f in version_meta["files"]]
        p = Path(file_info["original_filename"])
        base = p.stem
        ext = p.suffix
        m = re.search(r"^(.*?)(?:_(\d+))?$", base)
        clean_base = m.group(1) if m and m.group(2) else base
        versions = app.manager.list_versions(self._project_name)
        max_num = 0
        for v in versions:
            for f in v.get("files", []):
                vname = f["original_filename"]
                match = re.search(
                    rf"{re.escape(clean_base)}_(\d+){re.escape(ext)}$", vname
                )
                if match:
                    num = int(match.group(1))
                    max_num = max(max_num, num)
        next_num = max_num + 1
        new_name = f"{clean_base}_{next_num}{ext}"
        new_names[file_info["index"]] = new_name

        try:
            app.manager.add_version(self._project_name, old_files, new_names)
            self._refresh_versions()
        except Exception as e:
            self._show_error(str(e))
        finally:
            self._cleanup_temp(temp_file)

    def _remove_file_from_version(self, file_info, version_meta):
        app = App.get_running_app()
        dialog = MDDialog(
            title="Удаление файла из версии",
            text=f"Удалить {file_info['original_filename']}? Будет создана новая версия.",
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="УДАЛИТЬ",
                    theme_text_color="Custom",
                    text_color=(1, 0.32, 0.29, 1),
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._do_remove_file(file_info, version_meta),
                    ),
                ),
            ],
        )
        dialog.open()

    def _do_remove_file(self, file_info, version_meta):
        app = App.get_running_app()
        old_files = []
        new_names = []
        for f in version_meta["files"]:
            if f["index"] != file_info["index"]:
                old_path = self._get_file_path(f, version_meta, "original")
                old_files.append(old_path)
                new_names.append(f["original_filename"])

        if not old_files:
            self._show_error(
                "Нельзя удалить последний файл. Удалите версию целиком."
            )
            return

        try:
            app.manager.add_version(self._project_name, old_files, new_names)
            self._refresh_versions()
        except Exception as e:
            self._show_error(str(e))

    def _run_version(self, version_meta):
        files = version_meta.get("files", [])
        if not files:
            return

        priority = {
            "html": 1,
            "python": 2,
            "ruby": 3,
            "java": 4,
            "c": 5,
            "cpp": 6,
            "cs": 7,
        }
        sorted_files = sorted(
            files, key=lambda f: priority.get(f["language"], 999)
        )

        if len(sorted_files) == 1:
            self._run_file(sorted_files[0], version_meta)
        else:
            items = [
                f"{f['original_filename']} ({f['language']})" for f in sorted_files
            ]
            buttons = []
            for f in sorted_files:
                label = f"{f['original_filename']} ({f['language']})"
                btn = MDFlatButton(
                    text=label,
                    on_release=lambda x, fi=f: (
                        dialog.dismiss(),
                        self._run_file(fi, version_meta),
                    ),
                )
                buttons.append(btn)
            buttons.append(
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                )
            )
            dialog = MDDialog(
                title="Выберите файл для запуска",
                buttons=buttons,
            )
            dialog.open()

    def _run_file(self, file_info, version_meta):
        file_path = self._get_file_path(file_info, version_meta, "original")
        if not file_path.exists():
            self._show_error("Файл не найден")
            return

        language = file_info["language"]
        try:
            if language == "python":
                if check_program_available("python"):
                    subprocess.Popen(["python", str(file_path)])
                else:
                    self._show_error("Python не найден в системе")
            elif language == "html":
                webbrowser.open(str(file_path))
            elif language == "java":
                self._show_info(
                    "Java файлы требуют компиляции. Откройте в IDE."
                )
            elif language in ("c", "cpp"):
                self._show_info(
                    "C/C++ файлы требуют компиляции. Откройте в IDE."
                )
            elif language == "cs":
                self._show_info(
                    "C# файлы требуют компиляции. Откройте в IDE."
                )
            elif language == "ruby":
                if check_program_available("ruby"):
                    subprocess.Popen(["ruby", str(file_path)])
                else:
                    self._show_error("Ruby не найден в системе")
            else:
                self._show_info("Запуск этого языка не поддерживается.")
        except Exception as e:
            self._show_error(f"Не удалось запустить файл: {e}")

    def _launch_system_default(self, filepath):
        try:
            if platform.system() == "Windows":
                os.startfile(filepath)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", filepath])
            else:
                subprocess.Popen(["xdg-open", filepath])
        except Exception:
            pass

    def _cleanup_temp(self, temp_file):
        try:
            if temp_file.exists():
                temp_file.unlink()
        except Exception:
            pass

    def _show_error(self, message):
        dialog = MDDialog(
            title="Ошибка",
            text=message,
            buttons=[
                MDFlatButton(
                    text="ОК",
                    on_release=lambda x: dialog.dismiss(),
                )
            ],
        )
        dialog.open()

    def _show_info(self, message):
        dialog = MDDialog(
            title="Информация",
            text=message,
            buttons=[
                MDFlatButton(
                    text="ОК",
                    on_release=lambda x: dialog.dismiss(),
                )
            ],
        )
        dialog.open()


class MinifyApp(MDApp):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.manager = ProjectManager()
        self.sm = None
        self._pending_file_callback = None
        self._refreshing = False

    def build(self):
        self.theme_cls.theme_style = "Dark"
        self.theme_cls.primary_palette = "Blue"

        self.sm = ScreenManager()
        self.sm.add_widget(MainScreen(name="main"))
        self.sm.add_widget(ProjectScreen(name="project"))
        return self.sm

    def go_back(self, *args):
        self.sm.current = "main"

    def open_project(self, project_name, language_code):
        project_screen = self.sm.get_screen("project")
        project_screen.show_project(project_name, language_code)
        self.sm.current = "project"

    def new_project(self):
        items = [display for display, code in LANGUAGES if code != "multi"]

        content = BoxLayout(orientation="vertical", spacing="12dp", size_hint_y=None)
        content.height = dp(200)
        text_field = MDTextField(hint_text="Имя проекта")
        content.add_widget(text_field)

        lang_label = MDLabel(
            text="Выберите язык:",
            theme_text_color="Secondary",
            size_hint_y=None,
            height=dp(24),
        )
        content.add_widget(lang_label)

        lang_menu_btn = MDFlatButton(
            text=items[0],
        )

        def set_lang(text_item):
            lang_menu_btn.text = text_item
            menu.dismiss()

        menu_items = [
            {
                "text": item,
                "viewclass": "OneLineListItem",
                "on_release": lambda x=item: set_lang(x),
            }
            for item in items
        ]
        menu = MDDropdownMenu(
            caller=lang_menu_btn,
            items=menu_items,
            width_mult=4,
        )
        lang_menu_btn.bind(on_release=lambda x: menu.open())

        content.add_widget(lang_menu_btn)

        dialog = MDDialog(
            title="Новый проект",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="СОЗДАТЬ",
                    on_release=lambda x: (
                        self._do_create_project(
                            text_field.text.strip(), self._get_lang_code(lang_menu_btn.text)
                        ),
                        dialog.dismiss(),
                    ),
                ),
            ],
        )
        dialog.open()

    def _get_lang_code(self, display_name):
        for display, code in LANGUAGES:
            if display == display_name:
                return code
        return "python"

    def _do_create_project(self, name, lang_code):
        if not name:
            self._show_dialog("Ошибка", "Имя проекта не может быть пустым")
            return
        try:
            self.manager.create_project(name, lang_code)
            self._refresh_main_screen()
        except FileExistsError:
            self._show_dialog("Ошибка", f"Проект '{name}' уже существует")
        except Exception as e:
            self._show_dialog("Ошибка", str(e))

    def new_multi_project(self):
        content = BoxLayout(orientation="vertical", spacing="12dp", size_hint_y=None)
        content.height = dp(100)
        text_field = MDTextField(hint_text="Имя проекта")
        content.add_widget(text_field)

        dialog = MDDialog(
            title="Новый мультиязычный проект",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="СОЗДАТЬ",
                    on_release=lambda x: (
                        self._do_create_project(
                            text_field.text.strip(), "multi"
                        ),
                        dialog.dismiss(),
                    ),
                ),
            ],
        )
        dialog.open()

    def add_version(self):
        project_screen = self.sm.get_screen("project")
        project_name = project_screen.project_name
        if not project_name:
            return
        meta = self.manager.get_project_meta(project_name)
        is_multi = meta.get("language") == "multi"

        if is_multi:
            self._add_multi_version(project_name)
        else:
            self._add_single_version(project_name, meta.get("language", "python"))

    def _add_single_version(self, project_name, language):
        file_paths = self._native_file_dialog("Выберите файл", multiselect=False)
        if not file_paths:
            return
        file_path = file_paths[0]
        default_name = Path(file_path).name

        content2 = BoxLayout(
            orientation="vertical", spacing="12dp", size_hint_y=None
        )
        content2.height = dp(80)
        name_field = MDTextField(text=default_name, hint_text="Имя файла")
        content2.add_widget(name_field)

        name_dialog = MDDialog(
            title="Имя файла",
            type="custom",
            content_cls=content2,
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: name_dialog.dismiss(),
                ),
                MDFlatButton(
                    text="ОК",
                    on_release=lambda x: (
                        name_dialog.dismiss(),
                        self._do_add_version(
                            project_name,
                            [file_path],
                            [name_field.text or default_name],
                        ),
                    ),
                ),
            ],
        )
        name_dialog.open()

    def _add_multi_version(self, project_name):
        selection = self._native_file_dialog(
            "Выберите файлы", multiselect=True
        )
        if selection:
            self._prompt_multi_names(project_name, selection)

    def _prompt_multi_names(self, project_name, file_paths):
        if not file_paths:
            return

        content = BoxLayout(
            orientation="vertical",
            spacing="8dp",
            size_hint_y=None,
        )
        content.height = dp(min(400, len(file_paths) * 60 + 40))

        fields = []
        for fp in file_paths:
            default = Path(fp).name
            row = BoxLayout(orientation="horizontal", spacing="8dp", size_hint_y=None, height=dp(50))
            label = MDLabel(
                text=Path(fp).name,
                size_hint_x=0.4,
                theme_text_color="Secondary",
                font_style="Caption",
            )
            field = MDTextField(text=default, size_hint_x=0.6)
            fields.append((fp, field))
            row.add_widget(label)
            row.add_widget(field)
            content.add_widget(row)

        dialog = MDDialog(
            title="Имена файлов",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="ОК",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._do_add_version(
                            project_name,
                            [fp for fp, _ in fields],
                            [f.text or Path(fp).name for fp, f in fields],
                        ),
                    ),
                ),
            ],
        )
        dialog.open()

    def _do_add_version(self, project_name, file_paths, custom_names):
        try:
            self.manager.add_version(project_name, file_paths, custom_names)
            project_screen = self.sm.get_screen("project")
            project_screen._refresh_versions()
        except Exception as e:
            self._show_dialog("Ошибка", str(e))

    def open_project_folder(self):
        project_screen = self.sm.get_screen("project")
        project_name = project_screen.project_name
        if not project_name:
            return
        project_path = self.manager.projects_dir / project_name
        try:
            if platform.system() == "Windows":
                os.startfile(project_path)
            elif platform.system() == "Darwin":
                subprocess.Popen(["open", project_path])
            else:
                subprocess.Popen(["xdg-open", project_path])
        except Exception as e:
            self._show_dialog("Ошибка", f"Не удалось открыть папку: {e}")

    def _native_file_dialog(self, title, multiselect=False):
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            root.update()
            if multiselect:
                files = filedialog.askopenfilenames(title=title)
                root.destroy()
                return list(files) if files else []
            else:
                file = filedialog.askopenfilename(title=title)
                root.destroy()
                return [file] if file else []
        except Exception:
            return []

    def save_file_dialog(self, source_path, default_name):
        content = BoxLayout(orientation="vertical", spacing="12dp", size_hint_y=None)
        content.height = dp(80)
        field = MDTextField(
            text=default_name,
            hint_text="Имя файла",
        )
        content.add_widget(field)

        dialog = MDDialog(
            title="Сохранить как",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(
                    text="ОТМЕНА",
                    on_release=lambda x: dialog.dismiss(),
                ),
                MDFlatButton(
                    text="СОХРАНИТЬ",
                    on_release=lambda x: (
                        dialog.dismiss(),
                        self._do_save_file(source_path, field.text or default_name),
                    ),
                ),
            ],
        )
        dialog.open()

    def _do_save_file(self, source_path, filename):
        save_dir = Path.home() / "Downloads"
        save_path = save_dir / filename
        try:
            shutil.copy(source_path, save_path)
            self._show_dialog("Успешно", f"Файл сохранён как {save_path}")
        except Exception as e:
            self._show_dialog("Ошибка", f"Не удалось сохранить файл: {e}")

    def choose_program_dialog(self, file_path):
        default_path = "C:\\Program Files" if platform.system() == "Windows" else "/usr/bin"
        content = FileChooserListView(
            multiselect=False,
            filters=["*.exe", "*.cmd", "*.bat"],
            path=default_path,
        )
        popup = Popup(
            title="Выберите программу",
            content=content,
            size_hint=(0.95, 0.85),
        )

        def on_submit(instance, selection, touch):
            popup.dismiss()
            if selection:
                project_screen = self.sm.get_screen("project")
                project_screen._launch_program(selection[0], file_path)

        content.bind(on_submit=on_submit)
        popup.open()

    def _refresh_main_screen(self):
        if self._refreshing:
            return
        self._refreshing = True
        try:
            main_screen = self.sm.get_screen("main")
            main_screen.refresh_all_tabs()
        finally:
            self._refreshing = False

    def _show_dialog(self, title, text):
        dialog = MDDialog(
            title=title,
            text=text,
            buttons=[
                MDFlatButton(
                    text="ОК",
                    on_release=lambda x: dialog.dismiss(),
                )
            ],
        )
        dialog.open()

    def on_tab_switch(self, *args):
        if not self._refreshing:
            self._refresh_main_screen()
