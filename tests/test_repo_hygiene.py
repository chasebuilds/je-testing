from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EM_DASH = chr(0x2014)
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".ruff_cache", "out", "build", ".venv"}


def _text_files():
    for p in ROOT.rglob("*"):
        if p.is_file() and not (set(p.relative_to(ROOT).parts) & SKIP_DIRS) and p.suffix in {
            ".py", ".md", ".toml", ".yml", ".html", ".txt", ".csv", ""}:
            yield p


def test_no_em_dashes():
    bad = [str(p.relative_to(ROOT)) for p in _text_files() if EM_DASH in p.read_text(encoding="utf-8", errors="ignore")]
    assert bad == []


def test_no_external_urls_in_report_template():
    src = (ROOT / "src" / "je_testing" / "html_report.py").read_text(encoding="utf-8")
    assert "http://" not in src and "https://" not in src
