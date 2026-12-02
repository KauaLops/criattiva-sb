"""Atualiza docs/API.md com as rotas registradas na aplicação. Uso: python scripts/export_api_docs.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.api.docs import render_markdown  # noqa: E402
from app.main import app  # noqa: E402


def main() -> None:
    target = ROOT / "docs" / "API.md"
    target.parent.mkdir(exist_ok=True)
    target.write_text(render_markdown(app), encoding="utf-8", newline="\n")
    print(f"Gerado: {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
