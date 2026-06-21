import ast
import builtins
import io
import keyword
import re
import sys
import tokenize


class Minifier:
    def __init__(self):
        self.stats = {
            "comments_removed": 0,
            "empty_lines_removed": 0,
            "docstrings_removed": 0,
            "renamed": {},
            "syntax_error": False,
        }

    def minify(self, code):
        raise NotImplementedError

    def get_stats(self):
        return self.stats


class PythonMinifier(Minifier):
    def __init__(self):
        super().__init__()
        self.builtins = set(dir(builtins)) | set(keyword.kwlist)
        self.name_map = {}
        self.counter = 0
        self._forbidden_names = self.builtins

    def _generate_short_name(self):
        while True:
            name = ""
            n = self.counter
            while True:
                name = chr(97 + n % 26) + name
                n = n // 26 - 1
                if n < 0:
                    break
            self.counter += 1
            if name not in self._forbidden_names:
                return name

    def _remove_comments(self, code):
        result = []
        try:
            g = tokenize.generate_tokens(io.StringIO(code).readline)
            for toknum, tokval, _, _, _ in g:
                if toknum == tokenize.COMMENT:
                    self.stats["comments_removed"] += 1
                else:
                    result.append((toknum, tokval))
        except tokenize.TokenError:
            return code
        try:
            new_code = tokenize.untokenize(result)
            if isinstance(new_code, bytes):
                new_code = new_code.decode("utf-8")
        except (tokenize.TokenError, ValueError, UnicodeDecodeError):
            new_code = code
        return new_code

    class Cleaner(ast.NodeTransformer):
        def __init__(self, stats):
            self.stats = stats

        def _is_docstring(self, node):
            if isinstance(node, ast.Expr):
                val = node.value
                if isinstance(val, ast.Constant) and isinstance(val.value, str):
                    return True
            return False

        def _process_body(self, body):
            new_body = []
            for stmt in body:
                if self._is_docstring(stmt):
                    self.stats["docstrings_removed"] += 1
                    continue
                new_body.append(stmt)
            if not new_body:
                new_body.append(ast.Pass())
            return new_body

        def visit_Module(self, node):
            node.body = self._process_body(node.body)
            self.generic_visit(node)
            return node

        def visit_FunctionDef(self, node):
            node.body = self._process_body(node.body)
            self.generic_visit(node)
            return node

        def visit_AsyncFunctionDef(self, node):
            node.body = self._process_body(node.body)
            self.generic_visit(node)
            return node

        def visit_ClassDef(self, node):
            node.body = self._process_body(node.body)
            self.generic_visit(node)
            return node

    class VariableCollector(ast.NodeVisitor):
        def __init__(self, builtins):
            self.names = set()
            self.builtins = builtins

        def _add_name(self, name):
            if name not in self.builtins and len(name) > 6:
                self.names.add(name)

        def visit_Name(self, node):
            if isinstance(node.ctx, (ast.Store, ast.Del)):
                self._add_name(node.id)
            self.generic_visit(node)

        def visit_FunctionDef(self, node):
            for arg in node.args.args:
                self._add_name(arg.arg)
            if node.args.vararg:
                self._add_name(node.args.vararg.arg)
            if node.args.kwarg:
                self._add_name(node.args.kwarg.arg)
            self.generic_visit(node)

        def visit_AsyncFunctionDef(self, node):
            for arg in node.args.args:
                self._add_name(arg.arg)
            if node.args.vararg:
                self._add_name(node.args.vararg.arg)
            if node.args.kwarg:
                self._add_name(node.args.kwarg.arg)
            self.generic_visit(node)

        def visit_ClassDef(self, node):
            self.generic_visit(node)

        def visit_arg(self, node):
            self._add_name(node.arg)
            self.generic_visit(node)

        def visit_ExceptHandler(self, node):
            if node.name:
                self._add_name(node.name)
            self.generic_visit(node)

        def visit_ListComp(self, node):
            for gen in node.generators:
                self._collect_comprehension_target(gen.target)
            self.generic_visit(node)

        def visit_SetComp(self, node):
            for gen in node.generators:
                self._collect_comprehension_target(gen.target)
            self.generic_visit(node)

        def visit_DictComp(self, node):
            for gen in node.generators:
                self._collect_comprehension_target(gen.target)
            self.generic_visit(node)

        def visit_GeneratorExp(self, node):
            for gen in node.generators:
                self._collect_comprehension_target(gen.target)
            self.generic_visit(node)

        def _collect_comprehension_target(self, target):
            if isinstance(target, ast.Name):
                self._add_name(target.id)
            elif isinstance(target, (ast.Tuple, ast.List)):
                for elt in target.elts:
                    self._collect_comprehension_target(elt)

        def visit_NamedExpr(self, node):
            if isinstance(node.target, ast.Name):
                self._add_name(node.target.id)
            self.generic_visit(node)

        def visit_MatchAs(self, node):
            if node.name:
                self._add_name(node.name)
            self.generic_visit(node)

        def visit_MatchStar(self, node):
            if node.name:
                self._add_name(node.name)
            self.generic_visit(node)

        def visit_MatchMapping(self, node):
            if node.rest:
                self._add_name(node.rest)
            self.generic_visit(node)

        def visit_Import(self, node):
            for alias in node.names:
                name = alias.asname or alias.name
                self._add_name(name)
            self.generic_visit(node)

        def visit_ImportFrom(self, node):
            for alias in node.names:
                name = alias.asname or alias.name
                self._add_name(name)
            self.generic_visit(node)

        def visit_Global(self, node):
            for name in node.names:
                self._add_name(name)
            self.generic_visit(node)

        def visit_Nonlocal(self, node):
            for name in node.names:
                self._add_name(name)
            self.generic_visit(node)

    class NameReplacer(ast.NodeTransformer):
        def __init__(self, name_map):
            self.name_map = name_map

        def _replace(self, name):
            return self.name_map.get(name, name)

        def visit_Name(self, node):
            node.id = self._replace(node.id)
            return node

        def visit_FunctionDef(self, node):
            node.name = self._replace(node.name)
            for arg in node.args.args:
                arg.arg = self._replace(arg.arg)
            if node.args.vararg:
                node.args.vararg.arg = self._replace(node.args.vararg.arg)
            if node.args.kwarg:
                node.args.kwarg.arg = self._replace(node.args.kwarg.arg)
            self.generic_visit(node)
            return node

        def visit_AsyncFunctionDef(self, node):
            node.name = self._replace(node.name)
            for arg in node.args.args:
                arg.arg = self._replace(arg.arg)
            if node.args.vararg:
                node.args.vararg.arg = self._replace(node.args.vararg.arg)
            if node.args.kwarg:
                node.args.kwarg.arg = self._replace(node.args.kwarg.arg)
            self.generic_visit(node)
            return node

        def visit_ClassDef(self, node):
            node.name = self._replace(node.name)
            self.generic_visit(node)
            return node

        def visit_arg(self, node):
            node.arg = self._replace(node.arg)
            return node

        def visit_ExceptHandler(self, node):
            if node.name:
                node.name = self._replace(node.name)
            self.generic_visit(node)
            return node

        def visit_ListComp(self, node):
            for gen in node.generators:
                self._replace_comprehension_target(gen.target)
            self.generic_visit(node)
            return node

        def visit_SetComp(self, node):
            for gen in node.generators:
                self._replace_comprehension_target(gen.target)
            self.generic_visit(node)
            return node

        def visit_DictComp(self, node):
            for gen in node.generators:
                self._replace_comprehension_target(gen.target)
            self.generic_visit(node)
            return node

        def visit_GeneratorExp(self, node):
            for gen in node.generators:
                self._replace_comprehension_target(gen.target)
            self.generic_visit(node)
            return node

        def _replace_comprehension_target(self, target):
            if isinstance(target, ast.Name):
                target.id = self._replace(target.id)
            elif isinstance(target, (ast.Tuple, ast.List)):
                for elt in target.elts:
                    self._replace_comprehension_target(elt)

        def visit_NamedExpr(self, node):
            if isinstance(node.target, ast.Name):
                node.target.id = self._replace(node.target.id)
            self.generic_visit(node)
            return node

        def visit_Global(self, node):
            node.names = [self._replace(name) for name in node.names]
            return node

        def visit_Nonlocal(self, node):
            node.names = [self._replace(name) for name in node.names]
            return node

        def visit_MatchAs(self, node):
            if node.name:
                node.name = self._replace(node.name)
            self.generic_visit(node)
            return node

        def visit_MatchStar(self, node):
            if node.name:
                node.name = self._replace(node.name)
            self.generic_visit(node)
            return node

        def visit_MatchMapping(self, node):
            if node.rest:
                node.rest = self._replace(node.rest)
            self.generic_visit(node)
            return node

        def visit_Import(self, node):
            for alias in node.names:
                if alias.asname:
                    alias.asname = self._replace(alias.asname)
                else:
                    alias.name = self._replace(alias.name)
            self.generic_visit(node)
            return node

        def visit_ImportFrom(self, node):
            for alias in node.names:
                if alias.asname:
                    alias.asname = self._replace(alias.asname)
                else:
                    alias.name = self._replace(alias.name)
            self.generic_visit(node)
            return node

    def minify(self, code):
        self.stats = {
            "comments_removed": 0,
            "empty_lines_removed": 0,
            "docstrings_removed": 0,
            "renamed": {},
            "syntax_error": False,
        }
        self.name_map = {}
        self.counter = 0

        code_no_comments = self._remove_comments(code)

        # Считаем пустые строки ДО ast.parse (т.к. unparse сам их удаляет)
        empty_count = sum(1 for line in code_no_comments.splitlines() if line.strip() == "")
        self.stats["empty_lines_removed"] = empty_count

        try:
            tree = ast.parse(code_no_comments)
        except SyntaxError:
            self.stats["syntax_error"] = True
            return self._remove_empty_lines(code_no_comments)

        cleaner = self.Cleaner(self.stats)
        tree = cleaner.visit(tree)
        if tree is None:
            return self._remove_empty_lines(code_no_comments)
        ast.fix_missing_locations(tree)

        collector = self.VariableCollector(self.builtins)
        collector.visit(tree)
        names_to_replace = collector.names

        for name in sorted(names_to_replace):
            short = self._generate_short_name()
            self.name_map[name] = short
            self.stats["renamed"][name] = short

        replacer = self.NameReplacer(self.name_map)
        tree = replacer.visit(tree)
        ast.fix_missing_locations(tree)

        try:
            new_code = ast.unparse(tree)
        except (TypeError, ValueError, SyntaxError) as e:
            self.stats["syntax_error"] = True
            return self._remove_empty_lines(code_no_comments)

        if not new_code.strip():
            return self._remove_empty_lines(code_no_comments)

        final_code = self._remove_empty_lines(new_code)
        return final_code

    def _remove_empty_lines(self, code):
        try:
            lines = code.splitlines()
            non_empty = [line for line in lines if line.strip() != ""]
            return "\n".join(non_empty)
        except Exception as e:
            self.stats["syntax_error"] = True
            return code


class GenericMinifier(Minifier):
    def __init__(self, language):
        super().__init__()
        self.language = language
        self.comment_patterns = {
            "html": (r"<!--.*?-->", re.DOTALL),
            "java": (r"//.*?$|/\*.*?\*/", re.MULTILINE | re.DOTALL),
            "c": (r"//.*?$|/\*.*?\*/", re.MULTILINE | re.DOTALL),
            "cpp": (r"//.*?$|/\*.*?\*/", re.MULTILINE | re.DOTALL),
            "cs": (r"//.*?$|/\*.*?\*/", re.MULTILINE | re.DOTALL),
            "ruby": (r"#.*?$|^=begin.*?^=end", re.MULTILINE | re.DOTALL),
        }
        self.pattern = self.comment_patterns.get(language, (r"", 0))

    def _remove_comments(self, code):
        if not self.pattern[0]:
            return code
        pattern, flags = self.pattern
        try:
            new_code, count = re.subn(pattern, "", code, flags=flags)
            self.stats["comments_removed"] += count
            return new_code
        except Exception as e:
            self.stats["syntax_error"] = True
            return code

    def _remove_empty_lines(self, code):
        try:
            lines = code.splitlines()
            non_empty = [line for line in lines if line.strip() != ""]
            self.stats["empty_lines_removed"] = len(lines) - len(non_empty)
            return "\n".join(non_empty)
        except Exception as e:
            self.stats["syntax_error"] = True
            return code

    def minify(self, code):
        self.stats = {
            "comments_removed": 0,
            "empty_lines_removed": 0,
            "docstrings_removed": 0,
            "renamed": {},
            "syntax_error": False,
        }
        try:
            code_no_comments = self._remove_comments(code)
            final_code = self._remove_empty_lines(code_no_comments)
        except Exception as e:
            self.stats["syntax_error"] = True
            final_code = code
        return final_code
