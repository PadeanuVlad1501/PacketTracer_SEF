# Frontend integration guide for Octav

Start the backend from `backend/` with `python -m uvicorn app.main:app --reload`. Use `http://127.0.0.1:8000/api/v1` as the local API base. The default CORS configuration allows both `localhost:5173` and `127.0.0.1:5173`. Use `PD_CORS_ORIGINS` for another dev-server origin. The [full API contract](../api/contract.md) lists every path, query parameter, status and error code.

## Upload and query workflow

1. Send the selected File or Blob as the request body with `Content-Type: application/octet-stream`. URL-encode the display name in the `filename` query parameter.
2. Keep the upload in a loading state until the server returns `201`. Store the returned capture ID. The server has already analyzed the file at that point.
3. Fetch `/captures/{id}/statistics`, `/graph`, `/timeline`, and the first table pages in parallel. The full graph, tables and timeline URLs are shown below.
4. Paginate by advancing `offset` by `limit`. Reset the offset when filters change. Use `total` or `total_edges` to determine whether there are more results.
5. On explicit deletion, send `DELETE /captures/{id}` and clear the client state after a successful `204`. The server discards captures on restart. If a previously valid ID returns `capture_not_found`, ask the user to upload the file again.

These requests can be run from the repository root:

```bash
curl -i 'http://127.0.0.1:8000/api/v1/captures?filename=sample.pcap' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @tests/fixtures/sample.pcap

# Substitute the returned capture ID.
capture_url=http://127.0.0.1:8000/api/v1/captures/840a2071-37f7-451a-afcc-590e48764bd5
curl "$capture_url"
curl "$capture_url/packets?protocol=TCP&port=443&limit=1"
curl "$capture_url/packets/1"
curl "$capture_url/endpoints?ip=192.0.2.10"
curl "$capture_url/flows?protocol=TCP&port=443&limit=1"
curl "$capture_url/statistics"
curl "$capture_url/graph?limit=1"
curl "$capture_url/timeline?bins=3"
curl -i -X DELETE "$capture_url"
```

### Capture metadata

Both upload and metadata retrieval return this shape. The ID below is illustrative.

```json
{
  "id": "840a2071-37f7-451a-afcc-590e48764bd5",
  "filename": "sample.pcap",
  "format": "pcap",
  "size_bytes": 766,
  "packet_count": 10,
  "first_timestamp": 1700000000,
  "last_timestamp": 1700000009,
  "duration_seconds": 9,
  "endpoint_count": 8,
  "flow_count": 6
}
```

### Packet table

A packet detail request returns the item by itself. Use the packet number as the row ID.

```json
{
  "items": [
    {
      "number": 1,
      "timestamp": 1700000001,
      "source_mac": "02:00:00:00:00:0a",
      "destination_mac": "02:00:00:00:00:14",
      "source_ip": "192.0.2.10",
      "destination_ip": "192.0.2.20",
      "source_port": 43000,
      "destination_port": 443,
      "protocol": "TCP",
      "network_protocol": "IPv4",
      "application_protocol": null,
      "length": 54,
      "captured_length": 54,
      "tcp_flags": "S",
      "arp_operation": null
    }
  ],
  "total": 3,
  "offset": 0,
  "limit": 1
}
```

### Flow table

Use `id` as a row key within a capture. A and B are ordered consistently for aggregation. Either side may have transmitted first.

```json
{
  "items": [
    {
      "id": "f-1",
      "a": {"address": "192.0.2.10", "port": 43000},
      "b": {"address": "192.0.2.20", "port": 443},
      "protocol": "TCP",
      "protocols": ["IPv4", "TCP"],
      "a_to_b": {"packet_count": 2, "byte_count": 108},
      "b_to_a": {"packet_count": 1, "byte_count": 54},
      "total": {"packet_count": 3, "byte_count": 162},
      "first_timestamp": 1700000000,
      "last_timestamp": 1700000002,
      "duration_seconds": 2
    }
  ],
  "total": 1,
  "offset": 0,
  "limit": 1
}
```

### Endpoint and communication graph

An endpoint page uses the same item shape as `nodes` below. Use node `address` as the graph ID. An edge provides its source and target IDs, counters, and protocol labels. The client supplies layout and display styling. An edge represents traffic between the two addresses in either direction.

```json
{
  "nodes": [
    {
      "address": "192.0.2.10",
      "kind": "ipv4",
      "observed_macs": ["02:00:00:00:00:0a"],
      "sent": {"packet_count": 5, "byte_count": 264},
      "received": {"packet_count": 2, "byte_count": 154}
    },
    {
      "address": "192.0.2.20",
      "kind": "ipv4",
      "observed_macs": ["02:00:00:00:00:14"],
      "sent": {"packet_count": 1, "byte_count": 54},
      "received": {"packet_count": 3, "byte_count": 150}
    }
  ],
  "edges": [
    {
      "source": "192.0.2.10",
      "target": "192.0.2.20",
      "protocols": ["ICMP", "IPv4", "TCP"],
      "packet_count": 4,
      "byte_count": 204
    }
  ],
  "total_edges": 5,
  "offset": 0,
  "limit": 1
}
```

### Statistics and timeline

An empty capture returns the following statistics. With traffic, each protocol row contains `protocol`, `packet_count` and `byte_count`. The top lists use the endpoint and flow item shapes above.

```json
{
  "total": {"packet_count": 0, "byte_count": 0},
  "captured_bytes": 0,
  "duration_seconds": 0,
  "protocols": [],
  "top_endpoints": [],
  "top_flows": []
}
```

A single-bin timeline for the sample capture has this shape.

```json
{
  "buckets": [
    {
      "packet_count": 10,
      "byte_count": 582,
      "start_timestamp": 1700000000,
      "end_timestamp": 1700000009
    }
  ],
  "untimestamped": {"packet_count": 0, "byte_count": 0}
}
```

### Error and empty-state behavior

```json
{
  "error": {
    "code": "invalid_capture",
    "message": "The capture is malformed or truncated."
  }
}
```

Show the server message for a rejected upload. Handle connection failures separately because those can have no JSON body. A successful empty packet or flow page can mean the filters matched nothing. A zero-packet capture or an empty graph can be valid. Offer retry on `upload_busy` and deletion of an earlier capture on `capture_capacity`. Render null fields as unavailable and keep valid numeric zeros visible.
