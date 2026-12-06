"""Figures for the initial data analysis (assignment requirement 1).

Run AFTER `pathoshift inspect` (it reads outputs/eda/image_stats.csv):

    uv run python scripts/eda_report.py

Writes to outputs/eda/:
    class_distribution.png   images per class (train and validation)
    examples_by_class.png    a few random tiles of every class
    color_quality_by_class.png  colour and quality descriptors per class
    class_summary.csv        mean of every descriptor per class
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pathoshift import LABELS, images, manifests


def class_distribution(train: pd.DataFrame, validation: pd.DataFrame | None, output: Path) -> None:
    figure, axis = plt.subplots(figsize=(8, 3.8))
    positions = np.arange(len(LABELS))
    sets = [("treino", train)] + ([("validação", validation)] if validation is not None else [])
    width = 0.8 / len(sets)
    for index, (name, frame) in enumerate(sets):
        counts = frame["label"].value_counts()
        values = [int(counts.get(label, 0)) for label in LABELS]
        bars = axis.bar(positions + index * width - 0.4 + width / 2, values, width, label=name)
        axis.bar_label(bars, fontsize=7)
    axis.set_xticks(positions)
    axis.set_xticklabels(LABELS)
    axis.set_ylabel("imagens")
    axis.set_title("Distribuição de classes")
    axis.legend()
    axis.grid(axis="y", alpha=0.3)
    figure.tight_layout()
    figure.savefig(output, dpi=160)
    plt.close(figure)


def examples_by_class(frame: pd.DataFrame, root: Path | None, per_class: int, seed: int, output: Path) -> None:
    figure, axes = plt.subplots(len(LABELS), per_class, figsize=(per_class * 1.9, len(LABELS) * 1.9))
    for row_index, label in enumerate(LABELS):
        group = frame[frame["label"] == label]
        chosen = group.sample(n=min(per_class, len(group)), random_state=seed)
        for column in range(per_class):
            axis = axes[row_index, column]
            axis.axis("off")
            if column < len(chosen):
                record = chosen.iloc[column]
                axis.imshow(images.load_from_manifest(record["path"], root))
            if column == 0:
                axis.text(-0.08, 0.5, label, transform=axis.transAxes, ha="right", va="center",
                          fontsize=11, fontweight="bold")
    figure.suptitle("Exemplos por classe (amostra aleatória, seed fixa)", y=0.995)
    figure.tight_layout(rect=(0.03, 0, 1, 0.985))
    figure.savefig(output, dpi=130)
    plt.close(figure)


def color_quality(stats: pd.DataFrame, output: Path) -> pd.DataFrame:
    numeric = stats.select_dtypes(include=[np.number]).columns.drop(["height", "width", "channels"], errors="ignore")
    summary = stats.groupby("label")[list(numeric)].mean().reindex(list(LABELS))
    figure, axes = plt.subplots(2, 2, figsize=(11, 7))

    positions = np.arange(len(LABELS))
    for offset, (column, color) in enumerate([("mean_r", "tab:red"), ("mean_g", "tab:green"), ("mean_b", "tab:blue")]):
        axes[0, 0].bar(positions + (offset - 1) * 0.27, summary[column], 0.27, color=color, label=column[-1].upper())
    axes[0, 0].set_title("Média por canal RGB")
    axes[0, 0].legend(ncol=3, fontsize=8)

    axes[0, 1].bar(positions - 0.2, summary["mean_saturation"], 0.4, label="saturação (HSV)")
    axes[0, 1].bar(positions + 0.2, summary["mean_value"], 0.4, label="valor/brilho (HSV)")
    axes[0, 1].set_title("Saturação e brilho médios (HSV, 0–255)")
    axes[0, 1].legend(fontsize=8)

    data = [stats.loc[stats["label"] == label, "focus_laplacian"].to_numpy() for label in LABELS]
    axes[1, 0].boxplot(data, showfliers=False)
    axes[1, 0].set_yscale("log")
    axes[1, 0].set_xticks(np.arange(1, len(LABELS) + 1))
    axes[1, 0].set_xticklabels(LABELS)
    axes[1, 0].set_title("Foco (variância do Laplaciano, escala log)")

    axes[1, 1].bar(positions, summary["background_fraction"], color="tab:gray")
    axes[1, 1].set_title("Fração de fundo (pixels claros e sem cor)")

    for index, axis in enumerate(axes.ravel()):
        if index != 2:
            axis.set_xticks(positions)
            axis.set_xticklabels(LABELS)
        axis.grid(axis="y", alpha=0.3)
    figure.suptitle("Cor e qualidade por classe", y=0.995)
    figure.tight_layout()
    figure.savefig(output, dpi=150)
    plt.close(figure)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stats", default="outputs/eda/image_stats.csv")
    parser.add_argument("--manifest", default="data/raw/train.csv")
    parser.add_argument("--validation", default="data/raw/validation.csv")
    parser.add_argument("--images-root", default="data/raw/images")
    parser.add_argument("--output", default="outputs/eda")
    parser.add_argument("--per-class", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    root = Path(args.images_root) if args.images_root else None

    train = manifests.read_manifest(args.manifest)
    validation = manifests.read_manifest(args.validation) if Path(args.validation).is_file() else None
    stats = pd.read_csv(args.stats)

    class_distribution(train, validation, output / "class_distribution.png")
    examples_by_class(train, root, args.per_class, args.seed, output / "examples_by_class.png")
    summary = color_quality(stats, output / "color_quality_by_class.png")
    summary.round(3).to_csv(output / "class_summary.csv", encoding="utf-8")

    print(f"imagens analisadas nas estatísticas: {len(stats)}")
    heights = [int(v) for v in sorted(stats["height"].unique())]
    widths = [int(v) for v in sorted(stats["width"].unique())]
    channels = [int(v) for v in sorted(stats["channels"].unique())]
    print(f"dimensões (altura x largura): {heights} x {widths}, canais: {channels}")
    print("\nMédia por classe:")
    print(summary[["mean_r", "mean_g", "mean_b", "mean_saturation", "mean_value",
                   "focus_laplacian", "background_fraction"]].round(2).to_string())
    print(f"\nFiguras e tabela salvas em {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
