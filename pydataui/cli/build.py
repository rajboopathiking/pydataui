"""Production CSS compiler for PyDataUI (`pydataui build` / `pydataui build-css`)."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Iterable, Optional, Set


_CLASS_TOKEN_RE = re.compile(r"""(?:class(?:_name)?\s*[=:]\s*['"]([^'"]+)['"])""")


def scan_python_classes(project_dir: Path) -> Set[str]:
    """Scan Python files in ``project_dir`` for Tailwind utility class tokens."""
    tokens: Set[str] = set()
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".pytest_cache"}
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fname in files:
            if not fname.endswith(".py"):
                continue
            fpath = Path(root) / fname
            try:
                text = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for match in _CLASS_TOKEN_RE.findall(text):
                for tok in match.split():
                    if "{" not in tok and "<" not in tok:
                        tokens.add(tok)
    return tokens


def _find_tailwind_binary(explicit_bin: Optional[str] = None) -> Optional[str]:
    """Locate a standalone Tailwind CSS CLI binary if installed locally (zero Node.js)."""
    candidates: Iterable[Optional[str]] = (
        explicit_bin,
        shutil.which("tailwindcss"),
        str(Path.home() / ".pydataui" / "bin" / "tailwindcss"),
    )
    for cand in candidates:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def _pure_python_purge_css(used_tokens: Set[str]) -> str:
    """Extract base framework CSS and matching utility rules from pydataui.css."""
    pkg_css = Path(__file__).resolve().parent.parent / "styling" / "css" / "pydataui.css"
    if not pkg_css.is_file():
        return ""
    raw = pkg_css.read_text(encoding="utf-8", errors="ignore")
    marker = "/* 18. Complete Offline Layout, Grid, Responsive & Surface Utilities */"
    if marker not in raw:
        return raw

    base_part, util_part = raw.split(marker, 1)
    if not used_tokens:
        return base_part

    kept_lines = [base_part.strip(), f"/* Compiled utilities ({len(used_tokens)} scanned tokens) */"]
    for line in util_part.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("/*"):
            continue
        if stripped.startswith("@media") or stripped == "}":
            kept_lines.append(stripped)
            continue
        # Keep rule if any scanned token appears in the selector
        selector = stripped.split("{", 1)[0]
        norm_sel = selector.replace("\\:", ":").replace("\\/", "/").replace("\\.", ".")
        if any(tok in norm_sel for tok in used_tokens) or stripped.startswith(("*", "body", "html", ":root", ".dark")):
            kept_lines.append(stripped)
    return "\n".join(kept_lines) + "\n"


def compile_tailwind_css(
    project_dir: str | Path = ".",
    output_path: str | Path = "static/app.css",
    *,
    tailwind_bin: Optional[str] = None,
) -> Path:
    """
    Compile a purged production CSS bundle (``static/app.css``) for a PyDataUI project.
    Uses a standalone ``tailwindcss`` binary if present, otherwise falls back cleanly
    to pure-Python utility purging from ``pydataui.css``.
    """
    proj = Path(project_dir).resolve()
    out = Path(output_path)
    if not out.is_absolute():
        out = proj / out
    out.parent.mkdir(parents=True, exist_ok=True)

    tw_bin = _find_tailwind_binary(tailwind_bin)
    if tw_bin:
        in_css = out.parent / ".pydataui_input.css"
        in_css.write_text('@import "tailwindcss";\n', encoding="utf-8")
        try:
            res = subprocess.run(
                [tw_bin, "-i", str(in_css), "-o", str(out), "--minify", "--cwd", str(proj)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if res.returncode == 0 and out.is_file():
                return out
        except Exception:
            pass
        finally:
            if in_css.exists():
                in_css.unlink()

    tokens = scan_python_classes(proj)
    compiled = _pure_python_purge_css(tokens)
    out.write_text(compiled, encoding="utf-8")
    return out


def build_islands(project_dir: str | Path = ".", *, npx_bin: Optional[str] = None) -> Optional[Path]:
    """Build Vite/JS client islands when ``islands/`` and ``package.json`` exist."""
    from ..islands import build_islands as _build_islands

    return _build_islands(project_dir, npx_bin=npx_bin)
