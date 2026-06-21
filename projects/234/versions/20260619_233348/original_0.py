import pytest
import tempfile
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils import check_program_available, get_icon_for_program
from core.minifier import PythonMinifier, GenericMinifier
from core.project_manager import ProjectManager


class TestUtils:
    def test_get_icon_known(self):
        assert get_icon_for_program("python") == "language-python"
        assert get_icon_for_program("code") == "code-braces"
        assert get_icon_for_program("firefox") == "firefox"

    def test_get_icon_unknown(self):
        assert get_icon_for_program("nonexistent") == "file-document"

    def test_get_icon_default(self):
        assert get_icon_for_program("default") == "file-document"

    def test_check_program_available(self):
        python = check_program_available("python")
        assert isinstance(python, bool)


class TestPythonMinifier:
    def test_empty_code(self):
        m = PythonMinifier()
        result = m.minify("")
        assert result == "pass"

    def test_simple_code(self):
        m = PythonMinifier()
        code = "x = 1\n"
        result = m.minify(code)
        assert "x = 1" in result

    def test_comment_removal(self):
        m = PythonMinifier()
        code = "x = 1\n# comment\ny = 2\n"
        result = m.minify(code)
        assert "# comment" not in result
        assert m.get_stats()["comments_removed"] > 0

    def test_docstring_removal(self):
        m = PythonMinifier()
        code = '"""docstring"""\nx = 1\n'
        result = m.minify(code)
        assert "docstring" not in result
        assert m.get_stats()["docstrings_removed"] > 0

    def test_empty_line_removal(self):
        m = PythonMinifier()
        code = "x = 1\n\n\ny = 2\n"
        result = m.minify(code)
        lines = [l for l in result.split("\n") if l.strip()]
        assert len(lines) == 2

    def test_variable_renaming(self):
        m = PythonMinifier()
        code = "long_variable_name = 42\nprint(long_variable_name)\n"
        result = m.minify(code)
        assert "long_variable_name" not in result
        stats = m.get_stats()
        assert len(stats["renamed"]) > 0

    def test_syntax_error_fallback(self):
        m = PythonMinifier()
        code = "x = 1 +\n"
        result = m.minify(code)
        assert m.get_stats()["syntax_error"] is True

    def test_minify_preserves_semantics(self):
        m = PythonMinifier()
        code = "def add(a, b):\n    return a + b\n\nresult = add(1, 2)\n"
        result = m.minify(code)
        namespace = {}
        exec(result, namespace)
        assert namespace["result"] == 3


class TestGenericMinifier:
    @pytest.mark.parametrize("lang", ["html", "java", "c", "cpp", "cs", "ruby"])
    def test_comment_removal_all_languages(self, lang):
        m = GenericMinifier(lang)
        if lang == "html":
            code = "<!-- comment --><tag></tag>"
        elif lang == "ruby":
            code = "# comment\nx = 1"
        else:
            code = "// comment\nx = 1"
        result = m.minify(code)
        assert m.get_stats()["comments_removed"] > 0

    def test_empty_line_removal_generic(self):
        m = GenericMinifier("text")
        code = "a\n\n\nb\n"
        result = m.minify(code)
        assert result == "a\nb"

    def test_no_comment_pattern(self):
        m = GenericMinifier("text")
        code = "some text\n"
        result = m.minify(code)
        assert result == "some text"

    def test_stats_reset(self):
        m = GenericMinifier("java")
        m.minify("// comment\nx = 1\n")
        stats1 = m.get_stats()
        m.minify("y = 2\n")
        stats2 = m.get_stats()
        assert stats2["comments_removed"] == 0
        assert stats2["empty_lines_removed"] == 0


class TestProjectManager:
    @pytest.fixture
    def pm(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_minify.db"
            pm = ProjectManager(projects_dir=tmpdir, db_path=db_path)
            yield pm
            pm.close()

    def test_create_project(self, pm):
        result = pm.create_project("testproj", "python")
        assert result is True
        assert "testproj" in pm.list_projects()

    def test_create_duplicate_project(self, pm):
        pm.create_project("testproj", "python")
        with pytest.raises(FileExistsError):
            pm.create_project("testproj", "python")

    def test_list_projects_empty(self, pm):
        assert pm.list_projects() == []

    def test_list_projects_filter(self, pm):
        pm.create_project("pyproj", "python")
        pm.create_project("htmlproj", "html")
        py_projects = pm.list_projects(language="python")
        assert "pyproj" in py_projects
        assert "htmlproj" not in py_projects

    def test_get_project_meta(self, pm):
        pm.create_project("testproj", "python")
        meta = pm.get_project_meta("testproj")
        assert meta["name"] == "testproj"
        assert meta["language"] == "python"
        assert "created" in meta

    def test_get_project_meta_missing(self, pm):
        meta = pm.get_project_meta("nonexistent")
        assert meta["language"] == "unknown"

    def test_delete_project(self, pm):
        pm.create_project("testproj", "python")
        assert pm.delete_project("testproj") is True
        assert "testproj" not in pm.list_projects()

    def test_delete_project_nonexistent(self, pm):
        assert pm.delete_project("nonexistent") is False

    def test_add_version(self, pm):
        pm.create_project("testproj", "python")
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write("x = 1\n")
            tmp_path = f.name
        try:
            version = pm.add_version("testproj", [tmp_path])
            assert "timestamp" in version
            assert len(version["files"]) == 1
            assert version["files"][0]["language"] == "python"
        finally:
            os.unlink(tmp_path)

    def test_list_versions(self, pm):
        pm.create_project("testproj", "python")
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write("x = 1\n")
            tmp_path = f.name
        try:
            pm.add_version("testproj", [tmp_path])
            versions = pm.list_versions("testproj")
            assert len(versions) == 1
        finally:
            os.unlink(tmp_path)

    def test_delete_version(self, pm):
        pm.create_project("testproj", "python")
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write("x = 1\n")
            tmp_path = f.name
        try:
            version = pm.add_version("testproj", [tmp_path])
            assert pm.delete_version("testproj", version["timestamp"]) is True
            assert pm.list_versions("testproj") == []
        finally:
            os.unlink(tmp_path)

    def test_add_version_wrong_language(self, pm):
        pm.create_project("testproj", "python")
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".java", delete=False, encoding="utf-8"
        ) as f:
            f.write("class A {}\n")
            tmp_path = f.name
        try:
            with pytest.raises(Exception):
                pm.add_version("testproj", [tmp_path])
        finally:
            os.unlink(tmp_path)
