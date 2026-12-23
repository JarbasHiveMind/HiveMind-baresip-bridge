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
    bridge -->|utterance, DTMF, speak:b64_audio| core["hivemind-core<br/>agent, TTS"]
    core -->|speak, speak:b64_audio.response| bridge
```

The server makes the reply audio. The bridge asks for it and plays it into the call.

## Quickstart

On the machine of hivemind-core:

```bash
hivemind-core add-client --name baresip-bridge
hivemind-core allow-msg recognizer_loop:utterance speak:b64_audio <node-id>
```

On the machine of the bridge:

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

The server needs an agent, and a plugin that makes the reply audio. [Setup](setup.md) gives each step.

## Pages

| Page | What you get |
| :--- | :--- |
| [Setup](setup.md) | A bridge that answers a call, sends the words to hivemind-core and speaks the reply |
| [Reference](reference.md) | Each option and setting, each message, and the limits |

The [demo](../demo/README.md) runs calls from a SIP caller to an agent in Docker.
