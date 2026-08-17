"""Estilo visual compartido — paleta validada (dataviz skill), aplicada de forma
consistente en todos los gráficos del proyecto (notebook narrativo y pipeline/).
"""
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

# Paleta categórica validada (orden fijo — nunca se reordena por serie).
BLUE = "#2a78d6"      # slot 1 — identidad primaria (el score / lo nuestro)
ORANGE = "#eb6834"    # slot 2 — comparación / referencia naive
AQUA = "#1baf7a"       # slot 3
BLUE_LIGHT = "#9ec5f4"  # paso 200 de la rampa secuencial de blue — para "referencia/otros"

# Estado (reservado — solo cuando el color significa bien/mal, nunca como serie).
GOOD = "#0ca30c"
CRITICAL = "#d03b3b"

# Tinta de texto — las etiquetas y ejes nunca usan el color de la serie.
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRIDLINE = "#e1e0d9"
BASELINE = "#c3c2b7"

SURFACE = "#fcfcfb"


def setup_style():
    """Aplica tipografía, spines y grid consistentes a todo el proyecto."""
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
        "font.size": 10.5,
        "text.color": INK_PRIMARY,
        "axes.edgecolor": BASELINE,
        "axes.labelcolor": INK_SECONDARY,
        "axes.titlecolor": INK_PRIMARY,
        "axes.titleweight": "bold",
        "axes.titlesize": 12.5,
        "axes.labelsize": 10,
        "axes.linewidth": 0.9,
        "axes.grid": False,
        "xtick.color": INK_MUTED,
        "ytick.color": INK_MUTED,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "legend.frameon": False,
        "legend.fontsize": 9.5,
    })


def clean_axes(ax, hide=("top", "right")):
    """Deja solo los spines necesarios, en color recesivo (baseline, no negro)."""
    for spine in hide:
        ax.spines[spine].set_visible(False)
    for spine in set(["top", "right", "left", "bottom"]) - set(hide):
        ax.spines[spine].set_color(BASELINE)
        ax.spines[spine].set_linewidth(0.9)


def hairline_grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRIDLINE, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)


def pct_formatter(ax, axis="y"):
    fmt = mticker.PercentFormatter(xmax=100, decimals=0)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def add_source_note(fig, text, y=-0.02):
    fig.text(0.01, y, text, fontsize=7.5, color=INK_MUTED, ha="left", va="top")
