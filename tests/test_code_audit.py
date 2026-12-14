from app.agents.code_audit import audit_python_examples


def test_valid_python_snippet_passes_syntax_audit():
    content = {"code_examples": [{"language": "python", "code": "def add(a, b):\n    return a + b\n"}]}
    assert audit_python_examples(content) == []


def test_invalid_python_snippet_is_flagged():
    content = {"code_examples": [{"language": "python", "code": "def broken(:\n    pass\n"}]}
    findings = audit_python_examples(content)
    assert len(findings) == 1
    assert findings[0]["severity"] == "major"
