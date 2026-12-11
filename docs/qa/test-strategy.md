# Backend test strategy

Use small synthetic captures so every analyzer result is repeatable and contains no live traffic. The same deterministic packet sequence is available as PCAP and PCAPNG. It includes TCP in both directions, a DNS query and reply, ARP, IPv6/ICMPv6, IPv4/ICMP, and an Ethernet frame without IP.

From `backend/`:

```bash
python -m pytest --cov=app --cov-report=term-missing
python ../tests/fixtures/generate_captures.py --output /tmp/packet-detective-fixtures
cmp ../tests/fixtures/sample.pcap /tmp/packet-detective-fixtures/sample.pcap
cmp ../tests/fixtures/sample.pcapng /tmp/packet-detective-fixtures/sample.pcapng
```

- Parser tests cover both formats, byte order, timestamp resolution and offset, multiple sections, missing timestamps, truncated containers, unsupported link types, and capture limits.
- Analysis tests cover directional traffic, flow keys, time bounds, broadcast ARP, protocol distribution, timeline boundaries, and graph aggregation.
- API tests exercise upload, retrieval, filtering, pagination, browser preflight, malformed input, resource limits, deletion, and OpenAPI through the ASGI app.
- [Backend CI](../../.github/workflows/backend.yml) checks dependencies, compiles Python source, compares regenerated fixtures byte-for-byte, and runs pytest with branch-aware coverage.

A local smoke test should upload one fixture via the running Uvicorn process and fetch its statistics and graph, then delete it. Once the frontend is ready, repeat the same workflow through the browser.
