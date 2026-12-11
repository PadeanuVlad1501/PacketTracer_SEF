# Implementation backlog

| Task | Owner | Status | Acceptance evidence or dependency |
| --- | --- | --- | --- |
| Backend app, configuration, and error handling | Vlad | Implemented | Health, OpenAPI, and error-schema tests |
| Capture input, validation, and header extraction | Vlad | Implemented | Both capture formats, malformed records, byte and packet budgets |
| Endpoint, flow, statistics, timeline, and graph analysis | Vlad | Implemented | Fixture-based counter, timing, and grouping tests |
| Query API and capture lifecycle | Vlad | Implemented | Upload through deletion, with pagination and filters |
| Synthetic fixtures, backend CI, and integration guide | Vlad | Implemented locally | Reproducible captures and local test run. Remote workflow run remains outstanding. |
| Upload client and loading, empty, and error states | Octav | Frontend handoff | Can start against API examples and synthetic files |
| Packet, endpoint, and flow tables | Octav | Frontend handoff | Can start against paginated example payloads |
| Statistics, timeline, and graph views | Octav | Frontend handoff | Can start against independent statistics, timeline, and graph endpoints |
| End-to-end demo and contract feedback | Vlad and Octav | Pending frontend integration | Upload both formats in the browser, compare expected results, and delete the capture |
| Verify official FIS deliverables and assemble evidence | Vlad and Octav | Pending assignment brief | Map verified course requirements to project evidence |
| Expand parser compatibility and benchmark larger inputs | Vlad | Proposed follow-up | Prioritize link types and capture sizes based on demo feedback |
