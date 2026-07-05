---
description: Generate a shareable single-file HTML summary (charts inlined, fonts inlined).
---

Take the latest report Markdown and embed all charts as base64-encoded data URIs, producing a self-contained HTML file at `reports/<dataset>-share-<ISO-timestamp>.html` (where `<dataset>` is the input file's stem).

Print the path. The file is openable in any browser without external assets.
