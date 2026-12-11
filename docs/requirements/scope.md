# Project scope

Packet Detective is a web-based PCAP and PCAPNG traffic analyzer. It exposes packet metadata, observed endpoints, bidirectional flows, traffic statistics, a communication graph, and a timeline for recorded traffic.

Vlad owns the backend, API, analysis, test suite, and backend CI. Octav owns the frontend and visualization. The API contract is the integration boundary.

Phase 1 targets a local, single-server demonstration with synthetic or authorized captures. Analysis is based on observable headers. Payload inspection, stream reconstruction, live capture, and long-term storage are outside the current backend scope. Network simulation, virtual routers, AI integration, MCP, authentication, and cloud infrastructure are excluded from this phase.

The official FIS grading rubric, milestones, and submission requirements were unavailable for this implementation. The scope describes product and engineering decisions. Update it with any verified course requirements and their acceptance evidence when the assignment brief becomes available.
