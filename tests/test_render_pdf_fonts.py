"""render_pdf font portability + end-to-end smoke.

Guards the cross-platform font fix: resolution must never depend on
C:\\Windows\\Fonts existing, because matplotlib's bundled DejaVu is always
available. Also renders a tiny report so the whole pipeline is exercised
after the font refactor.
"""

from __future__ import annotations

import pytest

import render_pdf


def test_resolve_fonts_returns_existing_ttfs():
    fonts = render_pdf._resolve_fonts()
    assert set(fonts) == {"", "B", "I", "BI", "mono"}
    for style, path in fonts.items():
        assert path.is_file(), f"{style} -> {path} missing"


def test_dejavu_fallback_is_present():
    dj = render_pdf._dejavu_dir()
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf",
                 "DejaVuSans-Oblique.ttf", "DejaVuSansMono.ttf"):
        assert (dj / name).is_file(), f"matplotlib missing {name}"


def test_env_override_wins(monkeypatch):
    dj = render_pdf._dejavu_dir()
    override = dj / "DejaVuSans.ttf"
    monkeypatch.setenv("PIPELINE_PDF_FONT_REGULAR", str(override))
    assert render_pdf._resolve_fonts()[""] == override


def test_resolution_does_not_require_windows_fonts(monkeypatch):
    # Force the native-OS candidates to miss; DejaVu must still satisfy all.
    real = render_pdf._first_existing

    def only_dejavu(*candidates):
        ttf = render_pdf._dejavu_dir()
        kept = [c for c in candidates if c and str(ttf) in str(c)]
        return real(*kept)

    monkeypatch.setattr(render_pdf, "_first_existing", only_dejavu)
    fonts = render_pdf._resolve_fonts()
    assert all(p.is_file() for p in fonts.values())


def test_end_to_end_render(tmp_path):
    pytest.importorskip("matplotlib")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    charts = tmp_path / "charts"
    charts.mkdir()
    fig = plt.figure()
    plt.plot([1, 2, 3], [3, 1, 2])
    fig.savefig(charts / "c.png")
    plt.close(fig)

    md = tmp_path / "r.md"
    md.write_text(
        "# Sample Report\n\n"
        "**Dataset:** demo\n\n"
        "## Overview\n\n"
        "A short paragraph with a non-ASCII char: café — ∪.\n\n"
        "| a | b |\n| - | - |\n| 1 | 2 |\n\n"
        "## Charts\n\n"
        "![chart](charts/c.png)\n",
        encoding="utf-8",
    )
    out = tmp_path / "r.pdf"
    info = render_pdf.render(md, out, charts)
    assert out.is_file()
    assert info["pages"] >= 2
    assert info["charts"] == 1
    assert out.stat().st_size > 1000
