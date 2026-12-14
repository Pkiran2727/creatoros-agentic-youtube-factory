from __future__ import annotations

import ast
from typing import Any


def audit_python_examples(content: dict[str, Any]) -> list[dict[str, Any]]:
    """Syntax/AST-only check. It deliberately does not execute untrusted model-generated code."""
    findings: list[dict[str, Any]] = []
    examples = content.get("code_examples") or []
    for index, example in enumerate(examples, start=1):
        if not isinstance(example, dict):
            findings.append({"severity": "major", "issue": f"Code example {index} is not an object", "fix": "Return a code example object with language and code fields."})
            continue
        language = str(example.get("language", "python")).lower()
        snippet = example.get("code") or example.get("snippet") or example.get("python_code")
        if language not in {"python", "py"} or not snippet:
            continue
        try:
            tree = ast.parse(str(snippet))
            compile(tree, filename=f"<episode-code-{index}>", mode="exec")
        except SyntaxError as exc:
            findings.append({
                "severity": "major",
                "issue": f"Python code example {index} has a syntax error at line {exc.lineno}: {exc.msg}",
                "fix": "Correct the snippet and run the syntax audit again.",
            })
    return findings
