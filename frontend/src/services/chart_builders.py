from __future__ import annotations

from typing import Literal

from services.formatters import format_bytes, format_timestamp
from services.models import Graph, Statistics, Timeline

GraphLayout = Literal["force", "circular"]


def build_protocol_chart_options(stats: Statistics) -> dict[str, object]:
    """Build ECharts horizontal bar options for protocol packet and byte counts."""
    protocols = [row.protocol for row in stats.protocols]
    packet_counts = [row.packet_count for row in stats.protocols]
    byte_counts = [row.byte_count for row in stats.protocols]
    return {
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"data": ["Packets", "Bytes"]},
        "grid": {"left": "15%", "right": "8%", "top": 36, "bottom": 24},
        "xAxis": {"type": "value"},
        "yAxis": {"type": "category", "data": protocols, "inverse": True},
        "series": [
            {"name": "Packets", "type": "bar", "data": packet_counts},
            {"name": "Bytes", "type": "bar", "data": byte_counts},
        ],
    }


def build_timeline_chart_options(timeline: Timeline) -> dict[str, object]:
    """Build ECharts bar options for timestamped traffic buckets."""
    labels = [
        f"{format_timestamp(b.start_timestamp)} → {format_timestamp(b.end_timestamp)}"
        for b in timeline.buckets
    ]
    packet_counts = [b.packet_count for b in timeline.buckets]
    byte_counts = [b.byte_count for b in timeline.buckets]
    return {
        "tooltip": {"trigger": "axis"},
        "legend": {"data": ["Packets", "Bytes"]},
        "grid": {"left": "8%", "right": "8%", "top": 40, "bottom": 56},
        "xAxis": {
            "type": "category",
            "data": labels,
            "axisLabel": {"hideOverlap": True},
        },
        "yAxis": [
            {"type": "value", "name": "Packets"},
            {"type": "value", "name": "Bytes"},
        ],
        "series": [
            {"name": "Packets", "type": "bar", "data": packet_counts, "yAxisIndex": 0},
            {"name": "Bytes", "type": "line", "data": byte_counts, "yAxisIndex": 1},
        ],
    }


def build_graph_chart_options(
    graph: Graph,
    *,
    layout: GraphLayout = "force",
) -> dict[str, object]:
    """Build ECharts graph series options from endpoints and aggregated edges."""
    if layout not in ("force", "circular"):
        raise ValueError(f"Unsupported graph layout: {layout}")

    max_bytes = max(
        (ep.sent.byte_count + ep.received.byte_count for ep in graph.nodes),
        default=0,
    )
    nodes = []
    for ep in graph.nodes:
        total_bytes = ep.sent.byte_count + ep.received.byte_count
        total_packets = ep.sent.packet_count + ep.received.packet_count
        scale = (total_bytes / max_bytes) if max_bytes > 0 else 0.0
        nodes.append(
            {
                "name": ep.address,
                "kind": ep.kind,
                "value": total_bytes,
                "packet_count": total_packets,
                "symbolSize": round(20 + scale * 28),
                "label": {"show": True},
            }
        )

    links = [
        {
            "source": edge.source,
            "target": edge.target,
            "value": edge.byte_count,
            "packet_count": edge.packet_count,
            "protocols": list(edge.protocols),
            "lineStyle": {"width": max(1.5, min(6.0, 1.0 + edge.packet_count / 2))},
            "tooltip": {
                "formatter": (
                    f"{edge.source} ↔ {edge.target}<br/>"
                    f"{edge.packet_count} pkts · {format_bytes(edge.byte_count)}<br/>"
                    f"Protocols: {', '.join(edge.protocols) or '—'}"
                )
            },
        }
        for edge in graph.edges
    ]

    series_item: dict[str, object] = {
        "type": "graph",
        "layout": layout,
        "roam": True,
        "draggable": True,
        "data": nodes,
        "links": links,
        "edgeSymbol": ["none", "none"],
        "emphasis": {"focus": "adjacency"},
    }
    if layout == "force":
        series_item["force"] = {"repulsion": 220, "edgeLength": [80, 160]}

    return {
        "tooltip": {"trigger": "item"},
        "series": [series_item],
    }
