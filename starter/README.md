# Starter Workspace — `browser-grid-spanning-tracks-22719`

Deterministic Python 3.12 CSS Grid track-sizing engine (`engine.py`) passing 8 baseline smoke tests (`test_base.py`), with 5 track-sizing defects involving spanning items, column gap deduplication, and capped-track remainder redistribution.

```bash
python3 -m unittest test_base.py -v
python3 engine.py sample.json
```

See `../task.md` for full specification. Use Python 3.12 standard library only.
