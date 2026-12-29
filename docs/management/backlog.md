# Implementation backlog

| Task | Owner | Status | Acceptance evidence or dependency |
| --- | --- | --- | --- |
| Backend app, configuration, and error handling | Vlad | Implemented | Health, OpenAPI, and error-schema tests |
| Capture input, validation, and header extraction | Vlad | Implemented | Both capture formats, malformed records, byte and packet budgets |
| Endpoint, flow, statistics, timeline, and graph analysis | Vlad | Implemented | Fixture-based counter, timing, and grouping tests |
| Query API and capture lifecycle | Vlad | Implemented | Upload through deletion, with pagination and filters |
| Synthetic fixtures, backend CI, and integration guide | Vlad | Implemented locally | Reproducible captures and local test run. Remote workflow run remains outstanding. |
| Upload client and loading, empty, and error states | Octav | Implemented locally | Unit + NiceGUI `User` UI tests covering `429`, `409`, `404`, and deletion |
| Packet, endpoint, and flow tables | Octav | Implemented locally | Paginated tables, filters, packet detail dialog, and cross-filtering UI tests |
| Statistics, timeline, and graph views | Octav | Implemented locally | Chart builder unit tests and NiceGUI `User` visualization tests |
| End-to-end demo and contract feedback | Vlad and Octav | Verified locally | Playwright E2E passes for both `sample.pcap` and `sample.pcapng` |
| Verify official FIS deliverables and assemble evidence | Vlad and Octav | Pending assignment brief | Map verified course requirements to project evidence |
| Expand parser compatibility and benchmark larger inputs | Vlad | Proposed follow-up | Prioritize link types and capture sizes based on demo feedback |
