import ast
import re

THIRD_PARTY = {"flask": "flask", "docx": "python-docx", "anthropic": "anthropic"}


def _requirements():
    names = set()
    for line in open("requirements.txt").read().splitlines():
        line = line.split("#")[0].strip()
        if line:
            names.add(re.split(r"[<>=!~\[ ]", line, maxsplit=1)[0].lower().replace("_", "-"))
    return names


def _imports(path):
    tree = ast.parse(open(path).read())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module.split(".")[0])
    return found


def test_requirements_lists_what_the_app_imports():
    have = _requirements()
    for path in ("app.py", "checker.py", "docview.py", "annotate.py", "numbering.py", "suggest.py", "template_rules.py"):
        for mod in _imports(path):
            if mod in THIRD_PARTY:
                assert THIRD_PARTY[mod] in have, (path, mod)


def test_requirements_includes_the_production_server():
    assert "gunicorn" in _requirements()


def test_requirements_are_pinned_to_a_minimum_version():
    for line in open("requirements.txt").read().splitlines():
        line = line.split("#")[0].strip()
        if line:
            assert re.search(r"(>=|==)\d", line), line


def test_procfile_runs_gunicorn_on_the_flask_app():
    assert open("Procfile").read().strip() == "web: gunicorn app:app --bind 0.0.0.0:${PORT:-8000} --workers 2 --timeout 60"


def test_runtime_dependencies_are_not_test_only_tools():
    have = _requirements()
    assert "pytest" not in have and "playwright" not in have
