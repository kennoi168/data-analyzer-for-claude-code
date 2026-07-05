---
description: Show current pipeline state — which phases have completed.
---

Read `logs/status.json` and print a compact status table:

```
Phase  Name                     Status     Last run
1      profile                  ✓ done     2026-05-09T14:21
2      quality                  ✓ done     2026-05-09T14:23
3      clean                    ✓ done     2026-05-09T14:28
4      eda                      ◔ pending  —
...
```
