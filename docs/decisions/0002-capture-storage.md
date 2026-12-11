# ADR 0002 · Bounded capture uploads and in-memory results

**Status** Accepted for Phase 1.

Use a binary HTTP request body for uploads and a server-generated capture ID for subsequent reads. A browser can send a selected File directly. Streaming and validating this body allows byte limits to apply before analysis and avoids multipart parsing and additional dependencies.

Write uploads to temporary files. Use Scapy to read and dissect one packet record at a time after a strict container boundary pass. Keep bounded metadata snapshots in the application process. A synchronous upload response gives the demo a clear completion point, with no need for background jobs or a database.

Run one server worker to keep capture IDs consistent across requests. Captures expire on service restart or explicit deletion. The API rejects uploads when storage capacity is full. Revisit persistence or job-based processing if measured capture sizes or demo workflows exceed these bounds.
