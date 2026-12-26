"""Guards for the layering rules: domain and engineering code stays free of frameworks."""

import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[2] / "app"
FORBIDDEN = ("fastapi", "starlette", "sqlalchemy", "alembic", "reportlab", "openpyxl", "ezdxf")


def _imports(path: pathlib.Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def _pure_files() -> list[pathlib.Path]:
    files = list((APP / "engineering").rglob("*.py"))
    for domain in (APP / "modules").glob("*/domain"):
        files += list(domain.rglob("*.py"))
    return files


def test_engineering_and_domain_code_imports_no_framework():
    assert len(_pure_files()) >= 6
    for f in _pure_files():
        for name in _imports(f):
            assert not name.startswith(FORBIDDEN), f"{f.relative_to(APP)} imports {name}"


def test_engineering_kernel_does_not_depend_on_modules():
    for f in (APP / "engineering").rglob("*.py"):
        for name in _imports(f):
            assert not name.startswith("app.modules") and not name.startswith("app.core"), f"{f.name} imports {name}"


# The element registry assembles every discipline's engines (D93): it alone may reach another module's domain, and only its domain.
REGISTRY = APP / "modules" / "structural" / "domain" / "registry.py"


def test_domain_code_reaches_only_the_kernel_and_its_own_module():
    for domain in (APP / "modules").glob("*/domain"):
        module = domain.parent.name
        for f in domain.rglob("*.py"):
            for name in _imports(f):
                if not name.startswith("app."):
                    continue
                if f == REGISTRY and name.startswith("app.modules.") and name.split(".")[3:4] == ["domain"]:
                    continue
                assert name.startswith(("app.engineering", f"app.modules.{module}.domain")), f"{f.name} imports {name}"


def test_only_the_registry_reaches_another_disciplines_engines():
    reaching = {f for domain in (APP / "modules").glob("*/domain") for f in domain.rglob("*.py")
                if any(n.startswith("app.modules.") and not n.startswith(f"app.modules.{domain.parent.name}.") for n in _imports(f))}
    assert reaching == {REGISTRY}


# Contexts reach each other's tables only through services. The user is the actor every service takes, so identity's models are
# shared. Dashboard (read models) and transfer (copies a project's rows as they are, D35) are the sanctioned exceptions.
SHARED_MODELS = {"app.modules.identity.models"}
READ_ANY_TABLE = {"dashboard", "transfer"}
# The project register counts each project's designs; structural depends on projects, so a call the other way would be circular.
# Files notices a project being deleted (a session event), so the contents of its files leave the store once that is committed.
KNOWN_READS = {("projects", "app.modules.structural.models"), ("files", "app.modules.projects.models")}


def test_contexts_reach_each_others_tables_only_through_services():
    for module in (APP / "modules").iterdir():
        if not module.is_dir() or module.name in READ_ANY_TABLE:
            continue
        for f in module.rglob("*.py"):
            for name in _imports(f):
                if name.startswith("app.modules.") and name.endswith(".models") and name not in SHARED_MODELS:
                    owner = name.split(".")[2]
                    assert owner == module.name or (module.name, name) in KNOWN_READS, f"{f.relative_to(APP)} imports {name}"
