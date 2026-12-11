from app.models.schemas import Endpoint, Flow, Graph, GraphEdge


def aggregate_edges(flows: list[Flow]) -> list[GraphEdge]:
    totals: dict[tuple[str, str], GraphEdge] = {}
    protocols: dict[tuple[str, str], set[str]] = {}
    for flow in flows:
        pair = (flow.a.address, flow.b.address)
        edge = totals.setdefault(pair, GraphEdge(source=pair[0], target=pair[1], protocols=[]))
        edge.packet_count += flow.total.packet_count
        edge.byte_count += flow.total.byte_count
        protocols.setdefault(pair, set()).update(flow.protocols)
    for pair, edge in totals.items():
        edge.protocols = sorted(protocols[pair])
    return sorted(totals.values(), key=lambda edge: (-edge.byte_count, edge.source, edge.target))


def graph_page(endpoints: list[Endpoint], edges: list[GraphEdge], offset: int, limit: int) -> Graph:
    selected = edges[offset:offset + limit]
    addresses = {address for edge in selected for address in (edge.source, edge.target)}
    return Graph(nodes=[endpoint for endpoint in endpoints if endpoint.address in addresses],
                 edges=selected, total_edges=len(edges), offset=offset, limit=limit)
