# SIP voice demo and session-isolation e2e test

This demo starts a local HiveMind voice stack in Docker and places real
SIP calls into it. A caller dials the bridge, asks "what time is it?", and
hears a spoken answer. The demo agent sends the audio of the answer itself, as a
`speak:b64_audio.response` message.

An ordinary `speak` reply of a skill is not
played ([issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43)).

The same stack is an end-to-end test of **per-call session isolation**: every call the bridge answers
gets its own session, with no state shared between calls.

## What it shows

```
caller ──SIP/RTP──> asterisk ──SIP/RTP──> bridge ──HiveMind bus──> hub
                                                                     │
                                                       OVOS bus (messagebus)
                                                                     │
                                                                   agent
```

- **caller**: a headless `baresipy` client. It registers to the PBX, plays a
  pre-recorded question into the call, and records the answer audio.
- **asterisk**: a small PBX that bridges the audio between the caller and the
  bridge. Two accounts (`caller` and `hmbridge`) and one dialplan rule.
- **bridge**: the HiveMind-baresip-bridge, built from this repository. It
  answers the call, runs the caller's speech through speech-to-text, forwards
  the recognized text to hivemind-core, and plays the answer audio.
- **hub**: the compose service that runs `hivemind-core`. It relays the traffic
  of each client onto the internal OVOS bus and routes replies back.
- **agent**: a minimal skill on the OVOS bus. It answers "what time is it?"
  and records the session id of every request it receives.
- **stt**: an offline speech-to-text server (faster-whisper, tiny model).
- **messagebus**: the internal OVOS bus.

The speech-to-text model is in its image, so recognition runs on your machine.

## Run it

```
cd demo
docker compose up --build
```

The caller places two calls, then the stack settles. Watch for these lines:

```
[caller] registered to asterisk
[caller] call #1: dialling sip:hmbridge@asterisk
[caller] call established
[caller] call #2: dialling sip:hmbridge@asterisk
[caller] call established
```

The agent logs one line of this form for each call:

```
recorded session_id='<id of call 1>' utterance='<text of call 1>'
recorded session_id='<id of call 2>' utterance='<text of call 2>'
```

Two calls give two different session ids. This is per-call session isolation.

## Run the end-to-end test

```
pytest demo/test/test_e2e_session_isolation.py -m e2e
```

The test runs the compose stack, places two calls one after the other, and
asserts:

1. Both calls established and the bridge forwarded an utterance for each.
2. hivemind-core relayed **two distinct** session ids to the agent.
3. When call audio flows, the caller captured answer audio. The test does not
   fail when the container has no audio path.

The test is skipped automatically where docker is not available.

## How it maps to the session model

The bridge makes a new session id when a call is established
(`handle_call_established` in `hivemind_baresip_bridge/bridge.py`). Each message
of the call carries that id, so the agent sees one session for each call. The
session model needs `hivemind-core >= 4.13.18a1` and
`hivemind-bus-client >= 1.0.16a1`.

## Timezone fidelity

The agent answers "what time is it?" for the timezone that the session of the
call declares: a call that declares `Europe/Berlin` hears Berlin time.

The bridge declares a session id and no location timezone, so in the demo the
agent answers with its own clock and labels it UTC. To get an answer for the
timezone of the caller, set `session.location.timezone.code` in the message
context of the bridge (`_context()` in `bridge.py`).
