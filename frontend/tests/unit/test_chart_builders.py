from __future__ import annotations

import pytest

from services.chart_builders import (
    build_graph_chart_options,
    build_protocol_chart_options,
    build_timeline_chart_options,
)
from services.models import Graph, Statistics, Timeline
from tests.fixtures_data import (
    EMPTY_STATISTICS,
    SAMPLE_GRAPH,
    SAMPLE_STATISTICS,
    SAMPLE_TIMELINE,
)


def test_build_protocol_chart_options_with_data_and_empty() -> None:
    stats = Statistics.model_validate(SAMPLE_STATISTICS)
    options = build_protocol_chart_options(stats)

    assert options["yAxis"]["data"] == ["TCP", "DNS"]
    assert options["series"][0]["data"] == [3, 2]
    assert options["series"][1]["data"] == [162, 130]

    empty_stats = Statistics.model_validate(EMPTY_STATISTICS)
    empty_options = build_protocol_chart_options(empty_stats)
    assert empty_options["yAxis"]["data"] == []
    assert empty_options["series"][0]["data"] == []


def test_build_timeline_chart_options() -> None:
    timeline = Timeline.model_validate(SAMPLE_TIMELINE)
    options = build_timeline_chart_options(timeline)

    assert len(options["xAxis"]["data"]) == 1
    assert "2023-11-14" in options["xAxis"]["data"][0]
    assert options["series"][0]["data"] == [10]
    assert options["series"][1]["data"] == [582]

    empty = Timeline.model_validate(
        {"buckets": [], "untimestamped": {"packet_count": 0, "byte_count": 0}}
    )
    empty_options = build_timeline_chart_options(empty)
    assert empty_options["xAxis"]["data"] == []
    assert empty_options["series"][0]["data"] == []


def test_build_graph_chart_options_force_and_circular() -> None:
    graph = Graph.model_validate(SAMPLE_GRAPH)

    force_opts = build_graph_chart_options(graph, layout="force")
    series = force_opts["series"][0]
    assert series["type"] == "graph"
    assert series["layout"] == "force"
    assert len(series["data"]) == 2
    assert series["data"][0]["name"] == "192.0.2.10"
    assert series["data"][0]["symbolSize"] >= 18
    assert len(series["links"]) == 1
    assert series["links"][0]["source"] == "192.0.2.10"
    assert series["links"][0]["target"] == "192.0.2.20"
    assert series["links"][0]["protocols"] == ["ICMP", "IPv4", "TCP"]

    circular_opts = build_graph_chart_options(graph, layout="circular")
    assert circular_opts["series"][0]["layout"] == "circular"

    with pytest.raises(ValueError, match="layout"):
        build_graph_chart_options(graph, layout="grid")  # type: ignore[arg-type]
