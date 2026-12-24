# Setup

<!-- agent-hint
covers: SIP account, server, plugins, identity, run, Docker, troubleshooting
source: hivemind_baresip_bridge/__main__.py, hivemind_baresip_bridge/config.py, hivemind_baresip_bridge/bridge.py, Dockerfile
generated: none
verify: ! grep -oE -e "^ +-{2}[a-z-]+" -e "^[|] \`-{2}[a-z-]+" docs/setup.md | grep -oE -e "-{2}[a-z-]+" | grep -vxE -e "-{2}help" | grep -vxF -f <(grep -oE -e "\"-{2}[a-z-]+" hivemind_baresip_bridge/__main__.py | tr -d "\"") | grep .
see: reference.md, index.md
-->

This page takes you to a phone call that reaches hivemind-core and gets a spoken reply.

## Start

You need a SIP account and a running hivemind-core. For a spoken reply, do step 2 first. On the machine of hivemind-core:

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

The steps below explain each part.

## 1. Get a SIP account

Use one of these.

**Your own Asterisk server.** Run [Asterisk](https://www.asterisk.org/) with two accounts, one for the bridge and one for the phone that calls. `pjsip.conf` defines the accounts and `extensions.conf` routes the calls. [demo/asterisk](../demo/asterisk) has an example of both files. The demo runs the `andrius/asterisk` Docker image. The bridge and the calling phone must reach the server, so a LAN is sufficient. Call with a SIP softphone such as Linphone or Zoiper.

**A SIP provider.** A provider gives you a user name, a password, a gateway host and usually a public phone number.

## 2. Prepare the server

The server needs an agent behind it, for example OVOS. Without an agent, the caller gets no answer. To install hivemind-core, use `uv pip install --prerelease=allow hivemind-core`. The stable release 4.0.0 fails at import with `bitstring` 5 or later.

For a spoken reply, the server also needs the [hivemind-audio-binary-protocol](https://github.com/JarbasHiveMind/hivemind-audio-binary-protocol) plugin and the speech plugins that it names. Install it with `uv pip install --prerelease=allow hivemind-audio-binary-protocol`. Add this block to `~/.config/hivemind-core/server.json` and restart the server:

```json
{
  "binary_protocol": {
    "module": "hivemind-audio-binary-protocol-plugin"
  }
}
```

With this block, the plugin takes the text-to-speech, speech-to-text, voice detection and wake word settings from the `mycroft.conf` of the server. The README of the plugin shows how to set them in `server.json`.

## 3. Register the bridge

On the machine of hivemind-core:

```bash
hivemind-core add-client --name baresip-bridge
hivemind-core allow-msg recognizer_loop:utterance speak:b64_audio <node-id>
```

`add-client` prints the node ID, the access key and the password. A client can send nothing until you allow it. `recognizer_loop:utterance` carries the words of the caller. `speak:b64_audio` asks for the audio of a reply.

The bridge also sends `baresip.dtmf` for key presses and `recognizer_loop:speech.recognition.unknown` when it cannot recognize speech. Allow them when a skill uses them:

```bash
hivemind-core allow-msg baresip.dtmf recognizer_loop:speech.recognition.unknown <node-id>
```

## 4. Store the identity

On the machine of the bridge:

```bash
hivemind-client --app baresip-bridge set-identity --key <access-key> --password <password> --host ws://core.example.com
```

The bridge keeps its own identity in `~/.config/hivemind/baresip-bridge/_identity.json`. When that file does not exist and `~/.config/hivemind/_identity.json` does, it reads the shared file and logs a warning.

## 5. Set the SIP account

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

Then run `chmod 600 ~/.hivemind_baresip_bridge.json`. An empty `allowlist` accepts each caller. [Reference](reference.md) gives the order of precedence and the forms of an allowlist entry.

## 6. Set the speech plugins

The bridge uses the STT and VAD plugins that the OVOS configuration (`~/.config/mycroft/mycroft.conf`) names. The defaults are `ovos-stt-plugin-server` and `ovos-vad-plugin-silero`. With no server URL set, `ovos-stt-plugin-server` uses public Whisper servers, so the audio of the caller leaves your machine. To prevent that, set the plugin to your own server or use an offline STT plugin. [demo/bridge/mycroft.conf](../demo/bridge/mycroft.conf) is an example.

The `lang` of the OVOS configuration sets the recognition language. The `--lang` option does not.

## 7. Run and call

```bash
hivemind-baresip-bridge \
  --sip-user 1000 \
  --sip-password <sip-password> \
  --sip-gateway sip.example.com
```

Call the extension of the bridge. The log shows these lines in order:

1. `Incoming call:` with the caller.
2. `auto-answering call from` with the caller.
3. `Call established`.
4. `STT [<caller>]:` with the text, for each phrase.

Each phrase becomes one `recognizer_loop:utterance`. The bridge plays each reply into the call.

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

The image writes the SIP file from `SIP_USER`, `SIP_PASSWORD` and `SIP_GATEWAY`, with UDP, auto answer and no allowlist. It passes `HIVEMIND_HOST` (default `ws://127.0.0.1`), `HIVEMIND_PORT` (default 5678), `HIVEMIND_ACCESS_KEY` and `HIVEMIND_PASSWORD` to the command. It passes no `--selfsigned`, `--lang` or `--siteid`. To change the speech settings, mount your configuration at `/app/config/mycroft/mycroft.conf`.

## Troubleshooting

**No `Incoming call:` line.** The call does not reach the bridge. With a gateway, the log shows `Logged in!` after the SIP registration. Make sure that the phone calls the SIP user of the bridge.

**`Log in failed!`.** The SIP registration failed. The bridge stops baresip, but the command does not exit, and it answers no call. Stop the command, correct the SIP values and start it again.

**Each call is rejected.** The log shows `is not in the allowlist, rejecting`. [Reference](reference.md) gives the forms of an allowlist entry. A caller whose display name contains `:` matches only the full caller string.

**The call rings and is not answered.** `--no-auto-answer` or `"auto_answer": false` is set. The command has no way to accept a call.

**The words do not reach a skill.** Make sure that `allow-msg recognizer_loop:utterance` was run for this node ID. Without it, the log of hivemind-core shows `policy denied`.

**The caller hears no reply.** Check these in order:

1. The node ID has `speak:b64_audio` in `allow-msg`.
2. The server has the audio plugin of step 2.
3. The server has an agent that answers the question.

`speak:b64_audio.response had no audio payload` in the bridge log means that the text-to-speech of the server failed.

**`RuntimeError: NodeIdentity not set`.** The access key, the password or the host is missing. Run the command of step 4. Keep `--app baresip-bridge`, although the error message does not show it.

**`ConnectionRefusedError: HiveMind refused this identity: invalid api key`.** The access key is wrong, or the server does not have this client.

**`ConnectionRefusedError: the password is wrong`.** The password of the bridge is not the password of this client on the server. The log also shows `protocol v3 Noise handshake FAILED`. Run the command of step 4 with the correct password. With `hivemind-bus-client` before 1.3.16a1, a wrong password does not give this error. It gives the next error from hivemind-core 5.3.15a1 or later, and `RuntimeError: timed out waiting for handshake` from an older hivemind-core.

**`ConnectionRefusedError: HiveMind refused this identity: too many failed handshakes`.** hivemind-core 5.3.15a1 or later refuses an access key after 5 failed handshakes in 60 seconds, with the default settings. You then get this error also with the correct password. Correct the password, wait 60 seconds and start the bridge again.

**`RuntimeError: timed out waiting for handshake`.** The server does not answer. The bridge retries the handshake 10 times and then stops. A wrong password also gives this error with `hivemind-bus-client` before 1.3.16a1 and hivemind-core before 5.3.15a1.

**The server key changed.** The log shows `server Noise static key CHANGED`. The bridge stores the key of hivemind-core at the first connection and refuses a different one. If you installed the server again, remove the stored key and start the bridge:

```bash
hivemind-client --app baresip-bridge forget-server
```

If you run the bridge with `--host` or `--port`, give the same options to this command. If you did not change the server, find out which machine answers at that address.

**The identity directory of the bridge was deleted.** `~/.config/hivemind/baresip-bridge/` holds the credentials and the private key of the bridge. Run the command of step 4 again. The bridge then creates another key, and the server refuses it until you run `hivemind-core reset-noise-pin <node-id>` on the server. When only `_identity.json` is missing, the command of step 4 is sufficient.

---

[Home](index.md) · [Next →](reference.md)
