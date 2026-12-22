# Setup

<!-- agent-hint
covers: SIP account, plugins, identity, run, Docker, troubleshooting
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/config.py, Dockerfile
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" docs/setup.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: reference.md, index.md
-->

This page takes you from nothing to a call that reaches hivemind-core. **Warning:** the caller hears no reply to speech ([issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43)). The bridge sends the words of the caller to hivemind-core, but it does not request audio for a `speak` reply. It plays only the audio of a `speak:b64_audio.response` message.

## Start

```bash
git clone https://github.com/JarbasHiveMind/HiveMind-baresip-bridge
cd HiveMind-baresip-bridge
uv venv
source .venv/bin/activate
uv pip install --prerelease=allow . ovos-stt-plugin-server ovos-vad-plugin-silero
hivemind-baresip-bridge \
  --sip-user 1000 \
  --sip-password <sip-password> \
  --sip-gateway sip.example.com
```

The command needs the identity of step 3.

## 1. Get a SIP account

Use one of these.

**Your own Asterisk server.** Run [Asterisk](https://www.asterisk.org/) with two extensions, one for the bridge and one for the phone that calls. `pjsip.conf` defines the accounts and `extensions.conf` routes the calls. [demo/asterisk](../demo/asterisk) has a working pair of files. The server only has to be reachable by the bridge and by the calling phone, so a LAN is sufficient. Call with a SIP softphone such as Linphone or Zoiper.

**A SIP provider.** A provider gives you a user name, a password, a gateway host and usually a public phone number.

## 2. Register the bridge on hivemind-core

On the machine of hivemind-core:

```bash
hivemind-core add-client --name baresip-bridge
hivemind-core allow-msg recognizer_loop:utterance <node-id>
```

The bridge also sends `baresip.dtmf` for key presses and `recognizer_loop:speech.recognition.unknown` when it cannot recognize speech. Allow them when a skill uses them:

```bash
hivemind-core allow-msg baresip.dtmf <node-id>
hivemind-core allow-msg recognizer_loop:speech.recognition.unknown <node-id>
```

## 3. Store the identity

On the machine of the bridge:

```bash
hivemind-client --app baresip-bridge set-identity --key <access-key> --password <password> --host ws://core.example.com
```

The bridge keeps its own identity in `~/.config/hivemind/baresip-bridge/_identity.json`. When that file does not exist and `~/.config/hivemind/_identity.json` does, it reads the shared file and logs a warning.

## 4. Set the SIP account

Give the values as options, as environment variables, or in `~/.hivemind_baresip_bridge.json`:

```json
{
  "sip_user": "1000",
  "sip_password": "secret",
  "sip_gateway": "sip.example.com",
  "sip_transport": "udp",
  "auto_answer": true,
  "allowlist": []
}
```

Then run `chmod 600 ~/.hivemind_baresip_bridge.json`. [Reference](reference.md) gives the order of precedence.

## 5. Set the speech plugins

The bridge uses the STT and VAD plugins that the OVOS configuration (`~/.config/mycroft/mycroft.conf`) names. The default STT module is `ovos-stt-plugin-server`, which has a list of public Whisper servers. The audio of the caller then leaves your machine. To prevent that, set the plugin to your own server or use an offline STT plugin. [demo/bridge/mycroft.conf](../demo/bridge/mycroft.conf) is an example.

## 6. Run and call

```bash
hivemind-baresip-bridge \
  --sip-user 1000 \
  --sip-password <sip-password> \
  --sip-gateway sip.example.com
```

The bridge logs `Incoming call:` with the caller, answers, and listens. Speech becomes one `recognizer_loop:utterance` for each phrase.

## Run with Docker

The image is Debian with `baresip`, `ffmpeg`, the bridge and the two speech plugins. Build it, write the identity to a volume, then start the bridge:

```bash
docker build -t hivemind-baresip-bridge .
docker run --rm -v hivemind-baresip:/app/config/hivemind --entrypoint hivemind-client hivemind-baresip-bridge --app baresip-bridge set-identity --key <access-key> --password <password> --host ws://<core-host>
docker run --rm --network host -v hivemind-baresip:/app/config/hivemind \
  -e HIVEMIND_HOST=ws://<core-host> \
  -e SIP_USER=1000 \
  -e SIP_PASSWORD=<sip-password> \
  -e SIP_GATEWAY=sip.example.com \
  hivemind-baresip-bridge
```

The image writes the SIP file from `SIP_USER`, `SIP_PASSWORD` and `SIP_GATEWAY`, with UDP, auto answer and no allowlist. It passes `HIVEMIND_HOST` (default `ws://127.0.0.1`), `HIVEMIND_PORT` (5678), `HIVEMIND_ACCESS_KEY` and `HIVEMIND_PASSWORD` to the command. To change the speech plugins, mount your configuration at `/app/config/mycroft/mycroft.conf`.

## Troubleshooting

**The caller hears nothing back.** See [issue 43](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/43).

**Each call is rejected.** An `allowlist` entry must be the whole caller string of the `Incoming call:` line, for example a SIP URI. A plain phone number does not match ([issue 44](https://github.com/JarbasHiveMind/HiveMind-baresip-bridge/issues/44)).

**The call rings and is not answered.** `--no-auto-answer` or `"auto_answer": false` is set. The command has no way to accept a call.

**The words do not reach a skill.** Make sure that `allow-msg recognizer_loop:utterance` was run for this node ID. Without it, hivemind-core answers `hive.policy.denied`.

**`RuntimeError: timed out waiting for handshake`.** The server does not answer, or the password is wrong. The bridge tries the handshake 10 more times and stops.

**The server key changed.** The bridge stores the key of hivemind-core at the first connection and refuses a different one. If you installed the server again, remove the stored key and start the bridge:

```bash
hivemind-client --app baresip-bridge forget-server
```

If you did not change the server, find out which machine answers at that address.

**The identity file of the bridge was deleted.** Run `hivemind-core reset-noise-pin <node-id>` on the server.

---

[Home](index.md) · [Next →](reference.md)
