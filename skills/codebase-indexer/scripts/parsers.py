"""Structural extraction. Never persist source bodies, comments or string literals."""

import ast
from importlib import import_module, metadata
import re
import sys

GRAMMARS = {
    ".php": ("php", "language_php"),
    ".java": ("java", "language"),
    ".kt": ("kotlin", "language"),
    ".kts": ("kotlin", "language"),
    ".ts": ("typescript", "language_typescript"),
    ".tsx": ("typescript", "language_tsx"),
}
DECLARATIONS = {
    "class_declaration": "class", "class_definition": "class",
    "interface_declaration": "interface", "trait_declaration": "trait",
    "enum_declaration": "enum", "object_declaration": "object",
    "function_declaration": "function", "function_definition": "function",
    "method_declaration": "method", "constructor_declaration": "constructor",
}
CALLS = {
    "call_expression", "function_call_expression", "member_call_expression",
    "scoped_call_expression", "method_invocation", "object_creation_expression",
}
STRUCTURAL_TEXT = re.compile(r"[\w\s\\.$:<>,?\[\]|&*+/-]{1,240}\Z")


def parse_python(data):
    result = {"symbols": [], "imports": [], "package": "", "error": False}
    try:
        tree = ast.parse(data)
    except (SyntaxError, ValueError, RecursionError):
        result["error"] = True
        return result

    def annotation(node):
        if node is None or any(isinstance(part, ast.Constant) and part.value is not None
                               for part in ast.walk(node)):
            return None
        value = ast.unparse(node)
        return value if STRUCTURAL_TEXT.fullmatch(value) else None

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.scope = []

        def declaration(self, node, kind, params=None, returns=None, bases=None):
            symbol = {
                "name": node.name, "qualified": ".".join(
                    [item["name"] for item in self.scope] + [node.name]),
                "kind": kind, "line": node.lineno, "parameters": params or [],
                "returns": returns, "bases": bases or [], "calls": [],
            }
            result["symbols"].append(symbol)
            self.scope.append(symbol)
            for statement in node.body:
                self.visit(statement)
            self.scope.pop()

        def visit_ClassDef(self, node):
            self.declaration(node, "class", bases=list(filter(None, map(annotation, node.bases))))

        def visit_FunctionDef(self, node):
            args = node.args
            parameters = args.posonlyargs + args.args + args.kwonlyargs
            parameters += [arg for arg in (args.vararg, args.kwarg) if arg]
            kind = "method" if self.scope and self.scope[-1]["kind"] == "class" else "function"
            self.declaration(node, kind, [
                {"name": arg.arg, "type": annotation(arg.annotation)} for arg in parameters
            ], annotation(node.returns))

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Import(self, node):
            result["imports"].extend(alias.name for alias in node.names)

        def visit_ImportFrom(self, node):
            result["imports"].append("." * node.level + (node.module or ""))
            if not node.module:
                result["imports"].extend("." * node.level + alias.name for alias in node.names)

        def visit_Call(self, node):
            name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
            if self.scope and name:
                self.scope[-1]["calls"].append(name)
            self.generic_visit(node)

    Visitor().visit(tree)
    return result


def available_parsers():
    parsers = {".py": parse_python, ".pyi": parse_python}
    versions = {"python-ast": sys.version.split()[0]}
    for extension, (language, factory) in GRAMMARS.items():
        package = f"tree_sitter_{language}"
        try:
            tree_sitter = import_module("tree_sitter")
            grammar = import_module(package)
            parser = tree_sitter.Parser(tree_sitter.Language(getattr(grammar, factory)()))
            versions[extension] = [metadata.version("tree-sitter"), metadata.version(package)]
        except (ImportError, AttributeError, TypeError, ValueError):
            continue
        parsers[extension] = lambda data, parser=parser, extension=extension: parse_tree(
            parser, data, extension)
    return parsers, versions


def parse_tree(parser, data, extension):
    root = parser.parse(data).root_node
    result = {"symbols": [], "imports": [], "package": "", "error": root.has_error}

    def raw(node):
        return data[node.start_byte:node.end_byte].decode("utf-8", errors="replace") if node else ""

    def syntax(node):
        value = raw(node).strip().lstrip(":").strip()
        return value if STRUCTURAL_TEXT.fullmatch(value) else None

    pending = [(root, ())]
    while pending:
        node, scope = pending.pop()
        kind = DECLARATIONS.get(node.type)
        if (node.type == "method_definition" and node.parent.type == "class_body"
                and node.parent.parent.type == "class_declaration"):
            kind = "method"
        name_node = node.child_by_field_name("name")
        if kind and name_node is None:
            name_node = next((child for child in node.named_children
                              if child.type in {"identifier", "simple_identifier", "type_identifier"}), None)
        name = syntax(name_node)
        if kind and name:
            prefix = [result["package"]] if result["package"] else []
            if kind == "function" and scope and scope[-1]["kind"] in {"class", "interface", "trait", "object", "enum"}:
                kind = "method"
            parameters = node.child_by_field_name("parameters")
            if parameters is None:
                parameters = next((child for child in node.named_children
                                   if child.type == "function_value_parameters"), None)
            returns = node.child_by_field_name("return_type")
            if returns is None and kind in {"method", "function"}:
                returns = node.child_by_field_name("type")
            if returns is None and extension in {".kt", ".kts"} and kind in {"function", "method"}:
                returns = next((child for child in node.named_children if child.type in {
                    "type", "user_type", "nullable_type", "function_type"
                }), None)
            if extension in {".kt", ".kts"} and kind == "class":
                tokens = {child.type for child in node.children}
                if "interface" in tokens:
                    kind = "interface"
                elif "enum_class_body" in tokens:
                    kind = "enum"
            bases = [node.child_by_field_name(field) for field in ("superclass", "interfaces")]
            bases += [child for child in node.named_children if child.type in {
                "base_clause", "class_interface_clause", "class_heritage", "delegation_specifiers"
            }]
            symbol = {
                "name": name, "qualified": ".".join(prefix + [p["name"] for p in scope] + [name]),
                "kind": kind, "line": node.start_point.row + 1,
                "parameters": [
                    {"name": syntax(p.child_by_field_name("name") or p.child_by_field_name("pattern")
                                    or next((c for c in p.named_children if c.type in {
                                        "identifier", "simple_identifier", "variable_name"
                                    }), None)),
                     "type": syntax(p.child_by_field_name("type") or next(
                         (c for c in p.named_children if c.type in {"type", "user_type", "nullable_type", "function_type"}), None))}
                    for p in (parameters.named_children if parameters else [])
                ],
                "returns": syntax(returns), "bases": list(dict.fromkeys(filter(None, map(syntax, bases)))),
                "calls": [],
            }
            result["symbols"].append(symbol)
            scope = (*scope, symbol)
        elif node.type in {"namespace_definition", "package_declaration", "package_header"}:
            package = name or next((syntax(c) for c in node.named_children if c.type in {
                "qualified_identifier", "scoped_identifier", "identifier", "namespace_name"
            }), None)
            if package:
                result["package"] = package
        elif node.type in {"import_statement", "import_declaration", "import_header", "import", "namespace_use_declaration"}:
            source = node.child_by_field_name("source")
            if source:
                value = raw(source).strip("'\042")
                if STRUCTURAL_TEXT.fullmatch(value):
                    result["imports"].append(value)
            else:
                value = re.fullmatch(r"(?:import|use)\s+(?:static\s+)?([\w.\\$*]+)(?:\s+as\s+\w+)?;?", raw(node).strip())
                if value:
                    result["imports"].append(value[1])
        elif node.type in CALLS and scope:
            target = (name_node or node.child_by_field_name("function")
                      or node.child_by_field_name("type") or next(iter(node.named_children), None))
            if target:
                identifiers = re.findall(r"[\w$]+", raw(target))
                if identifiers:
                    scope[-1]["calls"].append(identifiers[-1])
        pending.extend((child, scope) for child in reversed(node.named_children))
    return result
