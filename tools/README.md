# tools/

These tools run from a clone of the repository, with nothing to build.

## `audit-viewer.html`

This page shows what is on a workspace's audit log and checks its hash chain.
Open it in any browser and drop in a JSON file that holds the log. For the
first workspace in the file it shows:

- the number of audit entries, tasks, overrides and participants
- what a replay of the hash chain finds
- the accepted calls of each method and the uses of each override tag, as bars
- every entry in order, with its method, actor and previous hash, and the
  rationale, tags and RFC 6902 JSON Patch of each override

The replay makes the check `audit.verify_chain` makes, and names the entry
where the log was changed. It compares the last entry with the chain head
where the file holds one. A log from `audit.read` holds no head, and the page
says so.

To open the page:

```bash
# Local
open tools/audit-viewer.html

# Or serve over HTTP for sharing
python3 -m http.server 8000 --directory tools
# then visit http://localhost:8000/audit-viewer.html
```

To write a file for it from a TypeScript Coordinator, which has a
`snapshot()`:

```ts
import { writeFileSync } from "node:fs";
writeFileSync("workspace.json", JSON.stringify(coord.snapshot(), null, 2));
```

From a Python Coordinator, save what `audit.read` answers:

```python
import json
log = coord.dispatch({"jsonrpc": "2.0", "id": "log", "method": "audit.read",
                      "params": {"workspace": "wsp_support", "from": "human:lead@example.org"}})
with open("workspace.json", "w") as f:
    json.dump(log["result"], f, indent=2)
```

A desk server gives the same answer at `/api/chain`, so you can save that
page from the browser.

Everything happens in the browser and nothing you drop on the page leaves
it, so you can inspect a sensitive production log without uploading it.
