#!/usr/bin/env python3
"""CI check of every notebook in the suite (31): valid nbformat, and every code cell parses as Python.

Does NOT execute any notebook - the notebooks run only on a machine with the real Kaggle data. IPython magic and
shell lines (starting with % or !) are skipped before parsing. Exit code 0 = all notebooks pass.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parent.parent


def notebooks() -> list[Path]:
    found = sorted(ROOT.glob("0*_mega_project_*/notebooks/*.ipynb")) + sorted(
        ROOT.glob("00_executive_rollup_report/*.ipynb")
    )
    return found


def check(path: Path) -> list[str]:
    try:
        nb = nbformat.read(str(path), as_version=4)
        nbformat.validate(nb)
    except Exception as exc:  # noqa: BLE001
        return [f"invalid notebook: {exc}"]
    errors = []
    for i, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        src = "\n".join(ln for ln in str(cell.source).splitlines() if not ln.lstrip().startswith(("%", "!")))
        try:
            ast.parse(src)
        except SyntaxError as exc:
            errors.append(f"cell {i}: SyntaxError: {exc}")
    return errors


def main() -> int:
    paths = notebooks()
    failed = 0
    for p in paths:
        errs = check(p)
        print(f"{'OK  ' if not errs else 'FAIL'} {p.relative_to(ROOT)}")
        for err in errs:
            print(f"     {err}")
        failed += bool(errs)
    print(f"\n{len(paths) - failed}/{len(paths)} notebooks pass")
    return 1 if failed or len(paths) != 31 else 0


if __name__ == "__main__":
    sys.exit(main())
