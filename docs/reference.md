# Reference

<!-- agent-hint
covers: options, SIP settings, allowlist, messages, limits, security, use from Python
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/config.py, hivemind_baresip_bridge/bridge.py
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" docs/reference.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: setup.md, index.md
-->

This page lists the options and settings of the bridge and the messages that it sends and reads.

## Options

`hivemind-baresip-bridge` takes these options.

| Option | Meaning | Value when absent |
| :--- | :--- | :--- |
| `--host` | host of hivemind-core | the identity |
| `--port` | port of hivemind-core | the identity, then 5678 |
| `--key` | access key | the identity |
| `--password` | password | the identity |
| `--selfsigned` | accept a self-signed certificate | off |
| `--siteid` | site identifier of the connection | the identity, then `unknown` |
| `--lang` | language of a reply request | `en-us` |
| `--sip-user` | SIP user name | environment, then file |
| `--sip-password` | SIP password | environment, then file |
| `--sip-gateway` | SIP registrar or gateway | environment, then file |
| `--sip-transport` | SIP transport: `udp`, `tcp` or `tls` | environment, then file, then `udp` |
| `--sip-config` | path of the SIP JSON file | `HIVEMIND_BARESIP_CONFIG`, then `~/.hivemind_baresip_bridge.json` |
| `--no-auto-answer` | do not answer incoming calls | the file, then answer |

A host without `ws://` or `wss://` gets `ws://`. The bridge uses `--lang` only when a `speak` message names no language. The OVOS configuration sets the recognition language.

## SIP settings

From low to high precedence: the JSON file, the environment, the options.

| File key | Environment variable | Option | Default |
| :--- | :--- | :--- | :--- |
| `sip_user` | `HIVEMIND_BARESIP_SIP_USER` | `--sip-user` | none |
| `sip_password` | `HIVEMIND_BARESIP_SIP_PASSWORD` | `--sip-password` | none |
| `sip_gateway` | `HIVEMIND_BARESIP_SIP_GATEWAY` | `--sip-gateway` | none |
| `sip_transport` | `HIVEMIND_BARESIP_SIP_TRANSPORT` | `--sip-transport` | `udp` |
| `auto_answer` | none | `--no-auto-answer` | `true` |
| `allowlist` | none | none | empty, all callers |

Without a gateway, the bridge does not register and uses SIP URIs as they are.

## Allowlist

`allowlist` is a list of strings. One string alone counts as a list of one. An empty list accepts each caller. An entry must be equal to one of these:

- the SIP user or phone number, on any host, for example `+15551234567`
- `user@host`, where the host has the port when the caller URI has one
- `sip:user@host` or `sips:user@host`
- the full SIP URI of the caller
- the full caller string of the `Incoming call:` log line

A partial number does not match. When the display name of the caller contains `:`, only the full caller string matches. The bridge also checks the peer of the established call, and ends the call when the peer is not allowed.

## Messages

| The bridge sends | Data | When |
| :--- | :--- | :--- |
| `recognizer_loop:utterance` | `utterances`, `lang` | a phrase of the caller is recognized |
| `recognizer_loop:speech.recognition.unknown` | none | the recognition fails |
| `baresip.dtmf` | `char`, `duration` | the caller presses a key |
| `speak:b64_audio` | `utterance`, `lang` | a `speak` message for the active call arrives |

| The bridge reads | Action |
| :--- | :--- |
| `speak` | asks for the audio of `data.utterance` |
| `speak:b64_audio.response` | decodes the base64 WAV in `data.audio` and plays it into the call |

The bridge gives each call its own session identifier. It reads a `speak` or a response only when `context.session.session_id` is the identifier of the active call. It drops each other one.

The context of an utterance has `session.session_id`, `caller`, `source` and `platform` (`hivemind-baresip-bridge`), and `destination` (`audio`). The context of `baresip.dtmf` and of `speak:b64_audio` has `session`, `caller` and `source`.

## Limits

- The bridge handles one call at a time. It rejects a second call, and the first call continues.
- It uses no wake word. The answered call starts the listener, and voice detection splits the speech.
- The listener ends a phrase after a pause. A phrase holds at most 8 seconds of speech, the default of `ovos-simple-listener`.
- Replies play one at a time.
- A reply that arrives after its call ended is not played.

## Security

- The SIP password is plain text in the file and in the environment. An option is visible in the process list, `--password` and `--key` included.
- The allowlist trusts the caller address that the SIP peer reports. It is a filter, not authentication.
- The default speech-to-text configuration sends the audio of the caller to public servers. [Setup](setup.md) shows how to change it.
- The bridge records each call to WAV files in a directory that it creates under the system temporary directory. It does not delete them.
- The bridge deletes each reply file after it plays or drops it. A converted copy of the last reply, `pybaresip.wav`, stays in the temporary directory.
- Use `--selfsigned` only for a server whose certificate you trust.

## Use from Python

`BaresipBridge(sip_config, bus, lang="en-us")` takes a connected `HiveMessageBusClient`. With the default `block=True`, the constructor waits until baresip is ready or stops. `load_sip_config()` in `hivemind_baresip_bridge.config` reads the SIP settings. `hivemind_baresip_bridge` exports `BaresipBridge` and `BridgeConfig`, which is the same class as `SIPConfig`.

The bridge has `request_speak(utterance, lang=None)`. From baresipy it has `accept_call()`, `hang()` and `quit()`.

## Tests

```bash
uv pip install --prerelease=allow -e ".[test]"
pytest test/
```

The tests replace the bus client and the baresip process. They do not place a call. [The demo test](../demo/README.md) does, with Docker.

---

[← Prev](setup.md) · [Home](index.md)
