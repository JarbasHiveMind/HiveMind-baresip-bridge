# HiveMind-baresip-bridge

<!-- agent-hint
covers: reading order
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/bridge.py
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" docs/index.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: setup.md, reference.md, ../README.md
-->

A phone call to your HiveMind assistant.

```mermaid
flowchart LR
    caller[SIP caller] <-->|SIP and RTP| bridge["hivemind-baresip-bridge<br/>baresip, VAD, STT"]
    bridge -->|utterance, DTMF| core[hivemind-core]
    core -->|speak:b64_audio.response| bridge
```

> **Warning:** the caller hears no reply to speech ([issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43)). The bridge sends the words of the caller to hivemind-core, but it does not request audio for a `speak` reply. It plays only the audio of a `speak:b64_audio.response` message.

## Quickstart

```bash
git clone https://github.com/JarbasHiveMind/HiveMind-baresip-bridge
cd HiveMind-baresip-bridge
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow . ovos-stt-plugin-server ovos-vad-plugin-silero
hivemind-client --app baresip-bridge set-identity --key <access-key> --password <password> --host ws://core.example.com
hivemind-baresip-bridge \
  --sip-user 1000 \
  --sip-password <sip-password> \
  --sip-gateway sip.example.com
```

[Setup](setup.md) gives each step.

## Pages

| Page | What you get |
| :--- | :--- |
| [Setup](setup.md) | A bridge that answers a call and sends the words to hivemind-core |
| [Reference](reference.md) | Each option and setting, each message, and the limits |

The [demo](../demo/README.md) runs the whole chain in Docker.
