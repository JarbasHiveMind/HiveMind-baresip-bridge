# AGENTS.md: HiveMind-baresip-bridge

A SIP to HiveMind bridge. It answers phone calls with baresipy and runs VAD and STT plugins. It sends the text to hivemind-core and plays the reply into the call.

## Map

- `hivemind_baresip_bridge/__main__.py`: the command line and the connection.
- `hivemind_baresip_bridge/bridge.py`: the call handling and the messages.
- `hivemind_baresip_bridge/config.py`: the SIP settings.
- `test/`: the unit tests.
- `demo/`: a Docker stack with an end-to-end test.
- `docs/`: [index](docs/index.md), setup, reference.

## Setup and test

```bash
uv venv
uv pip install -p .venv/bin/python --prerelease=allow -e ".[test]"
.venv/bin/python -m pytest test/ -q
```

The tests replace the bus client and the baresip process, so they do not prove a live call or handshake. The end-to-end test needs Docker: `pytest demo/test/test_e2e_session_isolation.py -m e2e`.

## Rules

- `__main__.connect()` builds one `HiveMessageBusClient`, connects it one time, then gives it to `BaresipBridge`. The bridge does not call `connect()` or `run_forever()`.
- `connect()` gets a finite `handshake_max_retries`. The client default retries without end.
- The bridge has its own identity, `NodeIdentity(app_name="baresip-bridge")`, and passes it to the client. A test enforces this.
- A second call must not change the state of the active call. `test/test_calls.py` drives this with the output lines of baresip.
- Play a reply only into the call that asked for it, one file at a time, outside the thread of the bus client.
- `self._lock` guards the writes of `_listener`, `_caller` and `_session_id`. Bus callbacks read `_session_id` without the lock, because the lock is held while the speech plugins load.
- hivemind-core owns the permissions of the client. Do not work around a denial. The caller allowlist is a separate SIP filter.

## Contributions

- Open a draft pull request into `dev`. Do not push to `dev` or `master`. Do not merge release pull requests.
- Use conventional commits. `feat:` is only for a change that a user sees.
- Do not edit `version.py` or `CHANGELOG.md`.
- A regression test fails without the fix.
- Use floor pins and no lockfile. Do not add a GPL or AGPL dependency.
