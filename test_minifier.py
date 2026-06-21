import unittest
import ast
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.minifier import PythonMinifier, GenericMinifier


class TestPythonMinifier(unittest.TestCase):

    def setUp(self):
        self.minifier = PythonMinifier()

    def test_empty_code(self):
        result = self.minifier.minify("")
        self.assertEqual(result, "pass")

    def test_no_comments(self):
        code = "x = 1\ny = 2"
        result = self.minifier.minify(code)
        self.assertIn("x", result)
        self.assertIn("y", result)

    def test_remove_single_line_comment(self):
        code = "x = 1  # this is a comment"
        result = self.minifier.minify(code)
        self.assertNotIn("comment", result)
        self.assertGreater(self.minifier.stats["comments_removed"], 0)

    def test_remove_docstring(self):
        code = '"""docstring"""\nx = 1'
        result = self.minifier.minify(code)
        self.assertNotIn("docstring", result)
        self.assertEqual(self.minifier.stats["docstrings_removed"], 1)

    def test_remove_function_docstring(self):
        code = 'def foo():\n    """fn doc"""\n    pass'
        result = self.minifier.minify(code)
        self.assertNotIn("fn doc", result)
        self.assertEqual(self.minifier.stats["docstrings_removed"], 1)

    def test_remove_class_docstring(self):
        code = 'class Foo:\n    """class doc"""\n    pass'
        result = self.minifier.minify(code)
        self.assertNotIn("class doc", result)
        self.assertEqual(self.minifier.stats["docstrings_removed"], 1)

    def test_remove_empty_lines(self):
        code = "x = 1\n\n\n\ny = 2"
        result = self.minifier.minify(code)
        lines = [l for l in result.split("\n") if l.strip()]
        self.assertEqual(len(lines), 2)

    def test_rename_long_variable(self):
        code = "long_variable_name = 42\nprint(long_variable_name)"
        result = self.minifier.minify(code)
        self.assertNotIn("long_variable_name", result)
        self.assertGreater(len(self.minifier.stats["renamed"]), 0)

    def test_rename_variable_in_function(self):
        code = "def func(long_parameter):\n    return long_parameter"
        result = self.minifier.minify(code)
        self.assertNotIn("long_parameter", result)

    def test_short_names_not_renamed(self):
        code = "a = 1\nb = 2\nprint(a)"
        result = self.minifier.minify(code)
        self.assertEqual(self.minifier.stats["renamed"], {})

    def test_syntax_error_handling(self):
        code = "def foo(:\n    pass"
        result = self.minifier.minify(code)
        self.assertTrue(self.minifier.stats["syntax_error"])

    def test_preserve_semantics(self):
        code = "def add(a, b):\n    return a + b\n\nresult = add(3, 5)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 8)

    def test_preserve_imports(self):
        code = "import math\nresult = math.sqrt(16)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 4.0)

    def test_class_with_methods(self):
        code = """class Calculator:
    def multiply(self, a, b):
        return a * b
    def divide(self, a, b):
        return a / b

calc = Calculator()
result = calc.multiply(6, 7)"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 42)

    def test_string_literals_preserved(self):
        code = 'message = "hello world # not a comment"\nprint(message)'
        result = self.minifier.minify(code)
        self.assertIn("hello world # not a comment", result)
        self.assertEqual(self.minifier.stats["comments_removed"], 0)

    def test_list_comprehension(self):
        code = "result = [x * 2 for x in range(10)]"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], [0, 2, 4, 6, 8, 10, 12, 14, 16, 18])

    def test_try_except(self):
        code = "try:\n    x = 1 / 0\nexcept ZeroDivisionError:\n    x = 0"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["x"], 0)

    def test_lambda(self):
        code = "square = lambda x: x ** 2\nresult = square(5)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 25)

    def test_decorator(self):
        code = """def decorator(func):
    def wrapper():
        return func() + 1
    return wrapper

@decorator
def get_number():
    return 5

result = get_number()"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 6)

    def test_f_string(self):
        code = 'name = "World"\nmessage = f"Hello, {name}!"'
        result = self.minifier.minify(code)
        self.assertIn("Hello", result)
        self.assertIn("name", result)

    def test_async_function(self):
        code = """async def fetch():
    return 42

import asyncio
result = asyncio.run(fetch())"""
        result = self.minifier.minify(code)
        self.assertIn("async", result)
        self.assertNotIn("asyncio", result)

    def test_walrus_operator(self):
        code = "if (n := 10) > 5:\n    result = n"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 10)

    def test_generator(self):
        code = "gen = (x * 2 for x in range(5))\nresult = list(gen)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], [0, 2, 4, 6, 8])

    def test_match_statement(self):
        code = """value = 2
match value:
    case 1:
        result = "one"
    case 2:
        result = "two"
    case _:
        result = "other\""""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], "two")

    def test_nested_functions(self):
        code = """def outer(x):
    def inner(y):
        return y * 2
    return inner(x) + 1

result = outer(5)"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 11)

    def test_global_variable(self):
        code = """counter = 0
def increment():
    global counter
    counter += 1

increment()
increment()
result = counter"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 2)

    def test_type_annotation(self):
        code = "def add(a: int, b: int) -> int:\n    return a + b"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["add"](3, 4), 7)

    def test_kw_only_args(self):
        code = "def func(a, b, *, c):\n    return a + b + c"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["func"](1, 2, c=3), 6)

    def test_var_args(self):
        code = "def func(*args):\n    return sum(args)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["func"](1, 2, 3, 4, 5), 15)

    def test_complex_math(self):
        code = "result = sum(x ** 2 for x in range(1, 11))"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 385)

    def test_recursive_function(self):
        code = """def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

result = factorial(5)"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, local_vars)
        self.assertEqual(local_vars["result"], 120)

    def test_exception_variable_renamed(self):
        code = """try:
    x = 1 / 0
except ZeroDivisionError as error_variable:
    result = str(error_variable)"""
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertIn("division", local_vars["result"])

    def test_import_as_alias(self):
        code = "import math as m\nresult = m.sqrt(25)"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], 5.0)

    def test_set_comprehension(self):
        code = "result = {x % 3 for x in range(10)}"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], {0, 1, 2})

    def test_dict_comprehension(self):
        code = "result = {x: x ** 2 for x in range(5)}"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], {0: 0, 1: 1, 2: 4, 3: 9, 4: 16})

    def test_conditional_expression(self):
        code = "x = 5\nresult = 'even' if x % 2 == 0 else 'odd'"
        result = self.minifier.minify(code)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["result"], "odd")


class TestGenericMinifier(unittest.TestCase):

    def test_html_remove_comments(self):
        m = GenericMinifier("html")
        code = "<h1>Title</h1>\n<!-- comment -->\n<p>Text</p>"
        result = m.minify(code)
        self.assertNotIn("<!--", result)
        self.assertGreater(m.stats["comments_removed"], 0)

    def test_java_remove_comments(self):
        m = GenericMinifier("java")
        code = "int x = 1; // single line\nint y = 2; /* multi\nline */"
        result = m.minify(code)
        self.assertNotIn("//", result)
        self.assertNotIn("/*", result)
        self.assertGreater(m.stats["comments_removed"], 0)

    def test_c_remove_comments(self):
        m = GenericMinifier("c")
        code = "int x = 1; // comment\nint y = 2; /* block */"
        result = m.minify(code)
        self.assertNotIn("//", result)
        self.assertNotIn("/*", result)

    def test_cpp_remove_comments(self):
        m = GenericMinifier("cpp")
        code = "int x = 1; // line\n/* block\ncomment */\nint y = 2;"
        result = m.minify(code)
        self.assertNotIn("//", result)
        self.assertNotIn("/*", result)

    def test_cs_remove_comments(self):
        m = GenericMinifier("cs")
        code = "int x = 1; // comment\nint y = 2;"
        result = m.minify(code)
        self.assertNotIn("//", result)

    def test_ruby_remove_comments(self):
        m = GenericMinifier("ruby")
        code = "x = 1 # comment\ny = 2"
        result = m.minify(code)
        self.assertNotIn("#", result)

    def test_generic_remove_empty_lines(self):
        m = GenericMinifier("python")
        code = "line1\n\n\nline2"
        result = m.minify(code)
        lines = [l for l in result.split("\n") if l.strip()]
        self.assertEqual(len(lines), 2)

    def test_generic_no_comment_pattern(self):
        m = GenericMinifier("unknown")
        code = "x = 1\ny = 2"
        result = m.minify(code)
        self.assertEqual(result.strip(), "x = 1\ny = 2")

    def test_generic_empty_code(self):
        m = GenericMinifier("html")
        result = m.minify("")
        self.assertEqual(result, "")

    def test_generic_stats_reset(self):
        m = GenericMinifier("html")
        m.minify("<!-- a -->")
        first_count = m.stats["comments_removed"]
        m.minify("no comment here")
        self.assertNotEqual(m.stats["comments_removed"], first_count)

    def test_generic_ruby_heredoc_preserved(self):
        m = GenericMinifier("ruby")
        code = "x = 1\ny = 2\nz = 3"
        result = m.minify(code)
        self.assertIn("x", result)
        self.assertIn("y", result)

    def test_generic_mixed_content(self):
        m = GenericMinifier("html")
        code = "<div>\n  <!-- comment -->\n  <p>text</p>\n</div>"
        result = m.minify(code)
        self.assertIn("<div>", result)
        self.assertIn("<p>", result)
        self.assertNotIn("<!--", result)


class TestMinifierEdgeCases(unittest.TestCase):

    def test_python_only_spaces(self):
        m = PythonMinifier()
        result = m.minify("   \n  \n   ")
        self.assertEqual(result.strip(), "pass")

    def test_python_only_comments(self):
        m = PythonMinifier()
        result = m.minify("# comment 1\n# comment 2\n# comment 3")
        self.assertEqual(result.strip(), "pass")

    def test_python_stress(self):
        m = PythonMinifier()
        code = """import os
import sys

# Configuration
DEBUG_MODE = True
MAX_RETRIES = 3

class Application:
    \"\"\"Main application class.\"\"\"

    def __init__(self, name, version):
        self.application_name = name
        self.application_version = version

    def get_display_name(self):
        \"\"\"Return formatted name.\"\"\"
        return f"{self.application_name} v{self.application_version}"

    def process_items(self, item_list):
        \"\"\"Process all items.\"\"\"
        processed_results = []
        for individual_item in item_list:
            processed_item = self._process_single(individual_item)
            processed_results.append(processed_item)
        return processed_results

    def _process_single(self, item):
        return item * 2

def main():
    app = Application("TestApp", "1.0")
    items = [1, 2, 3, 4, 5]
    # Process the items
    results = app.process_items(items)
    print(f"Results: {results}")

if __name__ == "__main__":
    main()"""
        result = m.minify(code)
        self.assertNotIn("docstring", result)
        self.assertNotIn("Configuration", result)
        self.assertNotIn("processed_results", result)
        self.assertGreater(len(m.stats["renamed"]), 3)
        self.assertGreater(m.stats["docstrings_removed"], 0)
        self.assertGreater(m.stats["comments_removed"], 0)

    def test_multiline_string_not_docstring(self):
        m = PythonMinifier()
        code = 'x = """not a docstring"""\ny = 1'
        result = m.minify(code)
        self.assertEqual(m.stats["docstrings_removed"], 0)

    def test_generic_all_languages_have_patterns(self):
        for lang in ["html", "java", "c", "cpp", "cs", "ruby"]:
            m = GenericMinifier(lang)
            self.assertIsNotNone(m.pattern)
            self.assertTrue(m.pattern[0], f"{lang} has no pattern")

    def test_python_preserves_unicode(self):
        m = PythonMinifier()
        code = 'text = "привет мир"\nprint(text)'
        result = m.minify(code)
        self.assertIn("привет мир", result)
        local_vars = {}
        exec(result, {}, local_vars)
        self.assertEqual(local_vars["text"], "привет мир")

    def test_python_many_imports(self):
        m = PythonMinifier()
        code = """import os
import sys
import math
from datetime import datetime
from collections import defaultdict as ddict

result = math.sqrt(16)"""
        result = m.minify(code)
        self.assertIn("import", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
