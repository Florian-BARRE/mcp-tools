# Documentation

Each document, who it is for, and whether it is **living** (kept true with the code) or **dated**
(history).

| Document | For | Status |
|---|---|---|
| [`architecture.md`](architecture.md) | anyone changing the code: projects, layers, data, CI, delivery | living |
| [`decisions.md`](decisions.md) | anyone: the design decisions of the project and their reasons, by theme | living |
| [`guides/`](guides/) | step-by-step operation: | living |
| [`guides/new-server.md`](guides/new-server.md) | a developer adding an MCP server | living |
| [`guides/release.md`](guides/release.md) | a maintainer: tagging a server, the image release | living |
| [`guides/install.md`](guides/install.md) | an operator: installing a pinned server with uv | living |
| [`guides/docker.md`](guides/docker.md) | an operator: the image, host folders, an example Compose service | living |

Each project has its own `docs/README.md` (for common: [`../common/docs/api.md`](../common/docs/api.md)).
