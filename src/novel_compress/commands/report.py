import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Sequence

import click
import plotly.graph_objects as go


@dataclass
class PacingPoint:
    chapter: int
    title: str
    red_score: float
    red_evidence: str
    blue_score: float
    blue_evidence: str
    emotional_tone: str | None = None


def _resolve_csv_path(volume: str, csv_path: Path | None) -> Path:
    if csv_path:
        return csv_path

    candidate = Path("output") / f"pacing_v{volume}.csv"
    return candidate


def _read_pacing_points(csv_path: Path) -> List[PacingPoint]:
    if not csv_path.exists():
        raise FileNotFoundError(f"未找到节奏数据文件: {csv_path}")

    points: List[PacingPoint] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {
            "Chapter",
            "Title",
            "Red Bar (Plot)",
            "Red Evidence",
            "Blue Bar (Emotion)",
            "Blue Evidence",
        }
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"节奏数据缺少列: {', '.join(sorted(missing))}")

        for row in reader:
            try:
                chapter = int(float(row["Chapter"]))
            except (TypeError, ValueError):
                continue

            def _to_float(value: str) -> float:
                try:
                    return float(value)
                except (TypeError, ValueError):
                    return 0.0

            points.append(
                PacingPoint(
                    chapter=chapter,
                    title=(row.get("Title") or "").strip(),
                    red_score=_to_float(row.get("Red Bar (Plot)", "")),
                    red_evidence=(row.get("Red Evidence") or "").strip(),
                    blue_score=_to_float(row.get("Blue Bar (Emotion)", "")),
                    blue_evidence=(row.get('Blue Evidence') or '').strip(),
                    emotional_tone=(row.get('Emotional Tone') or None),
                )
            )

    points.sort(key=lambda p: p.chapter)
    return points


def _rolling_mean(series: Sequence[float], window: int) -> List[float]:
    if window <= 1 or len(series) <= 1:
        return list(series)

    smoothed: List[float] = []
    half = window // 2
    for idx, _ in enumerate(series):
        start = max(0, idx - half)
        end = min(len(series), idx + half + 1)
        segment = series[start:end]
        smoothed.append(sum(segment) / len(segment))
    return smoothed


def _build_hover_text(points: Sequence[PacingPoint]) -> List[str]:
    texts = []
    for pt in points:
        tone = (pt.emotional_tone or '')
        texts.append(
            "<br>".join(
                [
                    f"第 {pt.chapter} 章：{pt.title}",
                    f"剧情节奏: {pt.red_score:.2f}",
                    f"情感节奏: {pt.blue_score:.2f}",
                    "",
                    f"剧情依据：{pt.red_evidence or '（暂无证据）'}",
                    f"情感依据：{pt.blue_evidence or '（暂无证据）'}",
                ]
            )
        )
    return texts

def _trend_from_tone(tone: str | None) -> str | None:
    if not tone:
        return None
    s = tone.replace('（', '(').replace('）', ')')
    if any(k in s for k in ("上升", "攀升", "推进", "紧张")):
        return "rising"
    if any(k in s for k in ("平稳", "稳定", "停滞", "平淡")):
        return "plateau"
    if any(k in s for k in ("释放", "回落", "缓解", "下降", "舒缓")):
        return "falling"
    return None

def _generate_figure(points: Sequence[PacingPoint], window: int) -> go.Figure:
    chapters = [p.chapter for p in points]
    red_raw = [p.red_score for p in points]
    blue_raw = [p.blue_score for p in points]
    red_smooth = _rolling_mean(red_raw, window)
    blue_smooth = _rolling_mean(blue_raw, window)
    total = [0.6 * r + 0.4 * b for r, b in zip(red_smooth, blue_smooth)]
    hover_text = _build_hover_text(points)

    fig = go.Figure()
    # Emotional tone shading per chapter band
    shapes = []
    for pt in points:
        trend = _trend_from_tone(pt.emotional_tone)
        if not trend:
            continue
        if trend == 'rising':
            fill = 'rgba(255, 215, 0, 0.08)'
        elif trend == 'falling':
            fill = 'rgba(76, 175, 80, 0.08)'
        else:
            fill = 'rgba(120, 120, 120, 0.05)'
        shapes.append(dict(type='rect', xref='x', yref='paper', layer='below',
                           x0=pt.chapter - 0.5, x1=pt.chapter + 0.5, y0=0, y1=1,
                           fillcolor=fill, line=dict(width=0)))
    if shapes:
        fig.update_layout(shapes=shapes)
    fig.add_trace(
        go.Scatter(
            x=chapters,
            y=red_smooth,
            mode="lines+markers",
            name="剧情强度（Red）",
            line=dict(color="#c62828", width=3),
            marker=dict(size=7, color="#ef5350"),
            hovertext=hover_text,
            hoverinfo="text",
            fill="tozeroy",
            fillcolor="rgba(198, 40, 40, 0.15)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=chapters,
            y=blue_smooth,
            mode="lines+markers",
            name="情感强度（Blue）",
            line=dict(color="#1565c0", width=3),
            marker=dict(size=7, color="#42a5f5"),
            hovertext=hover_text,
            hoverinfo="text",
            fill="tozeroy",
            fillcolor="rgba(21, 101, 192, 0.12)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=chapters,
            y=total,
            mode="lines",
            name="综合能量",
            line=dict(color="#424242", width=2, dash="dash"),
            hovertext=hover_text,
            hoverinfo="text",
        )
    )

    fig.update_layout(
        title="剧情起伏报告（Pacing Report）",
        xaxis_title="章节",
        yaxis_title="强度分值（-5 ~ +5）",
        template="plotly_white",
        font=dict(family="Source Han Sans, Microsoft YaHei, sans-serif", size=14),
        xaxis=dict(tickmode="linear", dtick=1, showgrid=True, gridcolor="rgba(0,0,0,0.08)"),
        yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,0.08)"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        margin=dict(l=60, r=40, t=80, b=60),
        plot_bgcolor="rgba(250,250,253,1)",
        paper_bgcolor="white",
    )

    return fig


@click.group()
def report():
    """导出可视化报告与分析。"""


@report.command("pacing")
@click.option("--volume", default="1", show_default=True, help="卷 ID，用于匹配 pacing_v{volume}.csv。")
@click.option("--csv-path", type=click.Path(path_type=Path, dir_okay=False), help="指定节奏 CSV 文件路径。")
@click.option("--window", default=3, show_default=True, type=int, help="平滑窗口大小（奇数更佳）。")
@click.option(
    "--output-html",
    default=Path("output") / "pacing_curve.html",
    show_default=True,
    type=click.Path(path_type=Path, dir_okay=False),
    help="输出的互动 HTML 路径。",
)
@click.option(
    "--output-png",
    default=Path("output") / "pacing_curve.png",
    show_default=True,
    type=click.Path(path_type=Path, dir_okay=False),
    help="输出的静态 PNG 路径。",
)
def pacing_report(volume: str, csv_path: Path | None, window: int, output_html: Path, output_png: Path):
    """根据节奏评分生成剧情起伏曲线图。"""
    target_csv = _resolve_csv_path(volume, csv_path)
    points = _read_pacing_points(target_csv)

    if not points:
        raise click.ClickException(f"节奏文件 {target_csv} 内未找到有效数据。")

    if window < 1:
        window = 1

    fig = _generate_figure(points, window)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(output_html), include_plotlyjs="cdn", full_html=True)
    click.echo(f"已生成互动节奏曲线：{output_html}")

    try:
        fig.write_image(str(output_png), width=1400, height=750, scale=2)
        click.echo(f"已导出静态图片：{output_png}")
    except ValueError:
        click.echo("未检测到图像导出后端（kaleido）。可运行 `pip install kaleido` 激活 PNG 导出。", err=True)






