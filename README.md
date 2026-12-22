# HiveMind-baresip-bridge

<!-- agent-hint
covers: what the bridge does, install, quickstart
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/bridge.py, pyproject.toml
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" README.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: docs/index.md, docs/setup.md, docs/reference.md
-->

Answers phone calls over SIP with [baresipy](https://github.com/TigreGotico/baresipy), turns the speech of the caller into text with local OVOS plugins, and sends the text to [hivemind-core](https://github.com/JarbasHiveMind/HiveMind-core).

> **Warning:** the caller hears no reply to speech ([issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43)). The bridge sends the words of the caller to hivemind-core, but it does not request audio for a `speak` reply. It plays only the audio of a `speak:b64_audio.response` message.

## Install

You need Python 3.10 or later, the [baresip](https://github.com/baresip/baresip) program on `PATH` and `ffmpeg`. On Debian, `apt install baresip ffmpeg`.

```bash
git clone https://github.com/JarbasHiveMind/HiveMind-baresip-bridge
cd HiveMind-baresip-bridge
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow . ovos-stt-plugin-server ovos-vad-plugin-silero
```

The package is also on PyPI: `uv pip install --prerelease=allow HiveMind-baresip-bridge`. It does not bring the speech-to-text and voice-detection plugins.

## Quickstart

On the machine of hivemind-core:

```bash
hivemind-core add-client --name baresip-bridge
hivemind-core allow-msg recognizer_loop:utterance <node-id>
```

On the machine of the bridge:

```bash
hivemind-client --app baresip-bridge set-identity --key <access-key> --password <password> --host ws://core.example.com
hivemind-baresip-bridge \
  --sip-user 1000 \
  --sip-password <sip-password> \
  --sip-gateway sip.example.com
```

Read [Setup](docs/setup.md) before the first call. With the default OVOS configuration, the speech-to-text plugin sends the audio to public servers.

## Documentation

| Page | Contents |
| :--- | :--- |
| [Setup](docs/setup.md) | SIP account, speech plugins, identity, Docker, troubleshooting |
| [Reference](docs/reference.md) | Options, settings, messages, limits, security |
| [Demo](demo/README.md) | A local Docker stack that places SIP calls into the bridge |

Apache-2.0, see [LICENSE](LICENSE).
