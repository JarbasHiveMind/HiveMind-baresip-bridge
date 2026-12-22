# Reference

<!-- agent-hint
covers: options, SIP settings, messages, limits, security, use from Python
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/config.py, hivemind_baresip_bridge/bridge.py
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" docs/reference.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: setup.md, index.md
-->

This page lists the options and settings of the bridge and the messages that it sends and reads.

## Options

The output of `hivemind-baresip-bridge --help`, without the log lines:

```text
usage: hivemind-baresip-bridge [-h] [--host HOST] [--port PORT] [--key KEY]
                               [--password PASSWORD] [--selfsigned]
                               [--siteid SITEID] [--lang LANG]
                               [--sip-user SIP_USER]
                               [--sip-password SIP_PASSWORD]
                               [--sip-gateway SIP_GATEWAY]
                               [--sip-transport SIP_TRANSPORT]
                               [--sip-config SIP_CONFIG] [--no-auto-answer]

Answer SIP calls and relay them to hivemind-core

options:
  -h, --help            show this help message and exit
  --host HOST           hivemind-core host
  --port PORT           hivemind-core port number
  --key KEY             hivemind-core access key
  --password PASSWORD   password for key derivation
  --selfsigned          accept self signed certificates
  --siteid SITEID       location identifier for message.context
  --lang LANG           STT/TTS language
  --sip-user SIP_USER   SIP account username
  --sip-password SIP_PASSWORD
                        SIP account password
  --sip-gateway SIP_GATEWAY
                        SIP registrar/gateway (omit for registrar-less mode)
  --sip-transport SIP_TRANSPORT
                        SIP transport (udp/tcp/tls)
  --sip-config SIP_CONFIG
                        path to the SIP JSON config file
  --no-auto-answer      disable auto-answering incoming calls
```

`--key`, `--password`, `--host`, `--port` and `--siteid` replace the values of the identity. The port is 5678 when neither gives one. A host without `ws://` or `wss://` gets `ws://`. `--lang` defaults to `en-us`.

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

`--sip-config` or `HIVEMIND_BARESIP_CONFIG` names another file. Without a gateway, the bridge does not register and uses SIP URIs as they are.

## Messages

| The bridge sends | When |
| :--- | :--- |
| `recognizer_loop:utterance` | a phrase of the caller is recognized |
| `recognizer_loop:speech.recognition.unknown` | the recognition fails |
| `baresip.dtmf`, with `char` and `duration` | the caller presses a key |
| `speak:b64_audio` | `request_speak()` is called; the command does not call it ([issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43)) |

An utterance has this context: `session.session_id` (a new identifier for each call), `caller`, `source` and `platform` (`hivemind-baresip-bridge`), and `destination` (`audio`).

The bridge reads one message, `speak:b64_audio.response`. It decodes the base64 WAV in `data.audio` and plays it into the active call.

## Limits

- It handles one call at a time and rejects a second call.
- It uses no wake word. The answered call starts the listener, and voice detection splits the speech.
- Audio that arrives when no call is active is dropped.

## Security

- The SIP password is plain text in the file and in the environment. An option is visible in the process list.
- The allowlist trusts the caller address that the SIP peer reports. It is a filter, not authentication.
- The bridge records the audio that it receives to a temporary directory, and writes each reply to a WAV file there. Limit the access to that directory.
- Use `--selfsigned` only for a server whose certificate you trust.

## Use from Python

`BaresipBridge(sip_config, bus, lang="en-us")` in `hivemind_baresip_bridge.bridge` takes a connected `HiveMessageBusClient`. It has `request_speak(utterance)`, and `accept_call()` from baresipy.

## Tests

```bash
uv pip install --prerelease=allow -e ".[test]"
pytest test/
```

The tests replace the bus client and the baresip process. They do not place a call. [The demo test](../demo/README.md) does, with Docker.

---

[← Prev](setup.md) · [Home](index.md)
