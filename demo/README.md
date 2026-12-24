# SIP voice demo and session-isolation e2e test

<!-- agent-hint
covers: the demo stack, how to run it, the end-to-end test
source: demo/docker-compose.yml, demo/agent/stub_agent.py, demo/caller/caller.py, demo/test/test_e2e_session_isolation.py
generated: none
verify: ! grep -oE -e '^- \*\*[a-z]+\*\*:' -e 'compose service `[a-z]+`' demo/README.md | grep -oE -e '[a-z]+\*\*' -e '`[a-z]+`' | tr -d '*`' | grep -vxF -f <(sed -nE 's/^  ([a-z]+):$/\1/p' demo/docker-compose.yml) | grep .
see: ../README.md, ../docs/setup.md
-->

This demo starts a local HiveMind voice stack in Docker and places real
SIP calls into it. A caller dials the bridge and asks "what time is it?". The
bridge turns the speech into text, and the text reaches the demo agent through
hivemind-core.

The caller hears no answer. The demo agent sends the audio as a
`speak:b64_audio.response` message, but it keeps the routing context of the
request, so hivemind-core delivers the message to no client.

With the demo server, the bridge also plays no ordinary `speak` reply of a
skill. The demo server does not grant `speak:b64_audio` to the bridge, and it
has no text-to-speech plugin. [Setup](../docs/setup.md) shows how to configure
both.

The same stack is an end-to-end test of **per-call session isolation**: each call that the bridge answers
gets its own session id.

## What it shows

```
caller ──SIP/RTP──> asterisk ──SIP/RTP──> bridge ──HiveMind bus──> hivemind-core
                                                                     │
                                                       OVOS bus (messagebus)
                                                                     │
                                                                   agent
```

- **caller**: a headless `baresipy` client. It registers to the PBX, plays a
  pre-recorded question into the call, and records the audio that it receives.
- **asterisk**: a small PBX that bridges the audio between the caller and the
  bridge. It has two accounts, `caller` and `hmbridge`. The dialplan routes the
  extension `hmbridge` and its alias `100` to the bridge.
- **bridge**: the HiveMind-baresip-bridge, built from this repository. It
  answers the call, runs the caller's speech through speech-to-text, forwards
  the recognized text to hivemind-core, and plays the reply audio that
  hivemind-core delivers.
- **hivemind-core** (the compose service `hub`): the server. It puts the messages
  of each client on the internal OVOS bus. It delivers a reply only to a client
  that the `destination` of the reply names.
- **agent**: a small script on the OVOS bus that does the work of the agent. It
  answers "what time is it?" and records the session id of each request that it
  receives.
- **stt**: an offline speech-to-text server (faster-whisper, tiny model).
- **messagebus**: the internal OVOS bus.

The speech-to-text model is in its image, so recognition runs on your machine.

## Run it

```
cd demo
docker compose up --build
```

The caller places two calls, then the stack settles. Watch for these lines, each
after a timestamp. The caller dials again when a call is not established, and the
attempt number increases:

```
[caller] registered to asterisk
[caller] call #1: dialling sip:hmbridge@asterisk (attempt 1)
[caller] call established
[caller] call #2: dialling sip:hmbridge@asterisk (attempt 1)
[caller] call established
```

The agent logs one line for each utterance that it receives. After the log
prefix, the line has this form:

```
recorded session_id='<id of call 1>' utterance='<text of call 1>'
recorded session_id='<id of call 2>' utterance='<text of call 2>'
```

Two calls give two different session ids. This is per-call session isolation.

Each run needs new containers and an empty shared directory. To run the demo
again:

```
docker compose down
DEMO_SHARED_DIR=$(mktemp -d) docker compose up --build
```

A restarted server container registers a second client, and then stops at the
permission step. The bridge can also read the identity file of the previous run.

## Run the end-to-end test

```
pytest demo/test/test_e2e_session_isolation.py -m e2e
```

The test runs the compose stack, places two calls one after the other, and
asserts:

1. Both calls established and the bridge forwarded an utterance for each.
2. hivemind-core relayed **two distinct** session ids to the agent.

The test also prints whether the caller recorded audio. It does not assert this.

The test is skipped automatically where docker is not available.

## How it maps to the session model

The bridge makes a new session id when a call is established
(`handle_call_established` in `hivemind_baresip_bridge/bridge.py`). Each message
of the call carries that id, so the agent sees one session for each call. The
session model needs hivemind-core 4.13.18a1 or later. The bridge package asks
for `hivemind-bus-client` 1.2.1a1 or later.

## Timezone fidelity

The agent makes its answer to "what time is it?" for the timezone that the
session of the call declares. For `Europe/Berlin`, the answer gives Berlin time.

The session of the bridge carries the location of the OVOS configuration of the
bridge. `demo/bridge/mycroft.conf` sets no location, so the agent uses the OVOS
default, `America/Chicago`. To get another timezone, set
`location.timezone.code` in `demo/bridge/mycroft.conf`. All calls then use that
timezone.
