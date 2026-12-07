# Forward-only foreign-key rollout for a route catalog

`Catalog` stores route rules and their target names in a SQLite file. Legacy
mode tolerates missing targets. `enable_guard()` installs the durable guard
in one write transaction without deleting existing rows. New references and
retargeting require an existing target. Referenced targets cannot be deleted.
Unrelated edits to existing orphan routes remain allowed so operators can
continue updating rules while fixing the catalog.

`orphans()` returns the names and missing targets from one read. Adding the
missing target or retargeting to a registered target clears the finding. Use a
file-backed database owned by the catalog API. The stored rule text is opaque to
the catalog.

## Run locally

Python 3.9 or newer with SQLite support in the standard library. The demo
creates a synthetic route catalog in a temporary directory and reopens it.

```sh
python3 -m venv .venv
.venv/bin/python -m pip check
.venv/bin/python -B -m unittest -v
.venv/bin/python -B demo.py
```

The legacy route is visible as an orphan after reopen. The guard rejects a new
route with the missing target. Registering that target clears the orphan and
allows the new route to be stored.
