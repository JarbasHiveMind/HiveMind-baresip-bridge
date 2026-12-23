"""SIP <-> HiveMind bridge.

Answers SIP calls with `baresipy`, runs caller speech through local ovos
listener plugins (mic/VAD/STT, no wakeword - the call itself is the
activation), relays recognized utterances to hivemind-core over the
HiveMind bus, and plays hivemind-core's synthesized replies back into the
call.

The TTS retrieval mechanism mirrors HiveMind-voice-relay exactly: this
bridge does NOT synthesize speech locally. It asks hivemind-core to
synthesize each `speak` reply with a `speak:b64_audio` message, then receives
the rendered audio back as a `speak:b64_audio.response` message carrying a
base64-encoded wav payload, decodes it to a temp file and plays it into the
call with `BareSIP.send_audio()`.
"""
import base64
import os
import queue
import tempfile
import threading
from os.path import join
from typing import List, Optional, Tuple
from uuid import uuid4

from baresipy import BareSIP
from baresipy.ovos import BareSIPMicrophone
from baresipy.utils.log import LOG
from ovos_bus_client.message import Message
from ovos_plugin_manager.stt import OVOSSTTFactory
from ovos_plugin_manager.vad import OVOSVADFactory
from ovos_simple_listener import ListenerCallbacks, SimpleListener

from hivemind_bus_client.client import HiveMessageBusClient

from hivemind_baresip_bridge.config import SIPConfig, is_peer


class CallCallbacks(ListenerCallbacks):
    """Forwards recognized utterances from a single call's `SimpleListener`
    to hivemind-core, tagging every message with the caller's number and a
    session id so replies can be routed back to the right call.
    """

    def __init__(self, bus: HiveMessageBusClient, caller: str, session_id: str,
                 lang: str = "en-us"):
        self.bus = bus
        self.caller = caller
        self.session_id = session_id
        self.lang = lang

    def _context(self) -> dict:
        return {
            "session": {"session_id": self.session_id},
            "source": "hivemind-baresip-bridge",
            "destination": "audio",
            "caller": self.caller,
            "platform": "hivemind-baresip-bridge",
        }

    def text_callback(self, utterance: str, lang: str) -> None:
        LOG.info(f"STT [{self.caller}]: {utterance}")
        self.bus.emit(Message("recognizer_loop:utterance",
                              {"utterances": [utterance],
                               "lang": lang or self.lang},
                              self._context()))

    def error_callback(self, audio) -> None:
        LOG.warning(f"STT failure for call with {self.caller}")
        self.bus.emit(Message("recognizer_loop:speech.recognition.unknown",
                              {}, self._context()))


class BaresipBridge(BareSIP):
    """A `BareSIP` client that answers calls, streams caller audio through
    a local `SimpleListener` and relays recognized speech to hivemind-core,
    speaking hivemind-core's replies back into the call.
    """

    def __init__(self, sip_config: SIPConfig,
                 bus: HiveMessageBusClient,
                 lang: str = "en-us",
                 config_path: Optional[str] = None,
                 recording_path: Optional[str] = None,
                 autostart: bool = True,
                 block: bool = True):
        self.sip_config = sip_config
        self.bus = bus
        self.lang = lang
        self._listener: Optional[SimpleListener] = None
        self._session_id: Optional[str] = None
        self._caller: Optional[str] = None
        # callers rejected during the active call
        self._rejected: List[str] = []
        self._lock = threading.Lock()
        # (session id, wav file), played one at a time
        self._replies: queue.Queue = queue.Queue()
        threading.Thread(target=self._play_replies, daemon=True).start()

        self.bus.on("speak", self.handle_speak)
        self.bus.on("speak:b64_audio.response", self.handle_tts_b64_response)

        super().__init__(user=sip_config.user,
                         pwd=sip_config.password,
                         gateway=sip_config.gateway,
                         transport=sip_config.transport,
                         headless=True,
                         record_rx=True,
                         recording_path=recording_path,
                         config_path=config_path,
                         autostart=autostart,
                         block=block)

    # -- call lifecycle -----------------------------------------------
    def _handle_output_line(self, out: str) -> None:
        """Keep a second call away from the state of the active call.

        baresipy stores the state of one call only. A line about a second
        call replaces that state, or ends the active call for the bridge.
        """
        in_call = self.call_status in ("ESTABLISHED", "ON HOLD")
        if "Incoming call from: " in out:
            if in_call:
                LOG.info(f"already in a call, rejecting: {out}")
                caller = out.split("Incoming call from: ")[1]
                self._rejected.append(
                    caller.split(" - (press 'a' to accept)")[0])
                # until the active call is established, baresip counts it as
                # an incoming call too, and the command would end both
                if self._session_id is not None:
                    self._reject_ringing_calls()
                return
            if self._session_id is not None:
                # the last call ended with no `session closed:` line
                self._rejected.clear()
                self.handle_call_ended("replaced by a new call")
            if out.count("Incoming call from: ") > 1 or \
                    out.count(" - (press 'a' to accept)") > 1:
                LOG.warning(f"the caller name imitates baresip, rejecting: {out}")
                self.do_command("b")
                return
        elif in_call and ": session closed:" in out:
            peer = out.split(": session closed:")[0].strip()
            ended = [c for c in self._rejected if is_peer(c, peer)]
            if ended and not is_peer(self.current_call or "", peer):
                LOG.debug(f"not the active call: {out}")
                self._rejected.remove(ended[0])
                return
        elif "Call established: " in out:
            if self._rejected:
                self._reject_ringing_calls()
            if not self._check_peer(out.split("Call established: ")[1].strip()):
                return
        elif in_call and "command not found (hangupall)" in out:
            # baresip 1.0.0, where `b` ends the most recent call
            self.do_command("b")
            return
        super()._handle_output_line(out)

    def _reject_ringing_calls(self) -> None:
        # `b` ends the active call in baresip 3
        self.do_command("/hangupall dir=in")

    def _check_peer(self, peer: str) -> bool:
        """End the established call if its peer is not an allowed caller.

        When two calls ring together, `/accept` can answer the other one.
        """
        call = self.current_call_info
        if call and call.direction == "out":
            return True
        if not is_peer(self.current_call or "", peer):
            self.current_call = peer
        if self.sip_config.is_allowed(self.current_call):
            return True
        LOG.warning(f"{peer} is not in the allowlist, hanging up")
        self._rejected.clear()
        self.hang()
        return False

    def handle_incoming_call(self, number: str) -> None:
        LOG.info(f"Incoming call: {number}")
        if not self.sip_config.is_allowed(number):
            LOG.info(f"caller {number} is not in the allowlist, rejecting")
            self.do_command("b")
            return
        if self.sip_config.auto_answer:
            LOG.info(f"auto-answering call from {number}")
            self.accept_call()
        else:
            LOG.info(f"call from {number} awaiting manual accept_call()")

    def handle_call_established(self) -> None:
        LOG.info("Call established")
        with self._lock:
            self._caller = self.current_call or "unknown"
            self._session_id = str(uuid4())
            callbacks = CallCallbacks(self.bus, self._caller,
                                      self._session_id, self.lang)
            self._listener = SimpleListener(
                mic=BareSIPMicrophone(sip=self),
                vad=OVOSVADFactory.create(),
                wakeword=None,
                stt=OVOSSTTFactory.create(),
                callbacks=callbacks,
            )
            self._listener.start()

    def handle_call_ended(self, reason: str, number: Optional[str] = None) -> None:
        LOG.info(f"Call ended: {reason}")
        if self._rejected and self._session_id is None:
            # the call ended before it was established
            self._reject_ringing_calls()
        self._rejected.clear()
        self._stop_listener()
        # baresip keeps the audio source for the next call
        self.stop_audio()

    def _stop_listener(self) -> None:
        with self._lock:
            if self._listener is not None:
                self._listener.stop()
                self._listener = None
            self._session_id = None
            self._caller = None

    def handle_dtmf_received(self, char: str, duration: int) -> None:
        LOG.info(f"DTMF received: {char}")
        context = {
            "caller": self._caller or self.current_call or "unknown",
            "session": {"session_id": self._session_id} if self._session_id else {},
            "source": "hivemind-baresip-bridge",
        }
        self.bus.emit(Message("baresip.dtmf",
                              {"char": char, "duration": duration},
                              context))

    # -- hivemind-core replies ------------------------------------------
    def _is_for_active_call(self, message: Message) -> bool:
        # one read: the lock is held while the speech plugins load, and that
        # would stop the thread of the bus client
        active = self._session_id
        session = message.context.get("session") or {}
        if active and session.get("session_id") == active:
            return True
        LOG.debug(f"{message.msg_type} is not for the active call, dropping")
        return False

    def handle_speak(self, message: Message) -> None:
        """Ask hivemind-core for the audio of a reply to the caller."""
        if self._is_for_active_call(message):
            self.request_speak(message.data["utterance"],
                               message.data.get("lang"))

    def handle_tts_b64_response(self, message: Message) -> None:
        """Queue the audio hivemind-core synthesized for a `speak` reply."""
        if not self._is_for_active_call(message):
            return
        b64data = message.data.get("audio")
        if not b64data:
            LOG.warning("speak:b64_audio.response had no audio payload")
            return
        try:
            audio = base64.b64decode(b64data)
        except ValueError:
            LOG.warning("speak:b64_audio.response had invalid base64")
            return
        wav_file = join(tempfile.gettempdir(), f"hmbaresip_{uuid4().hex}.wav")
        with open(wav_file, "wb") as f:
            f.write(audio)
        self._replies.put((message.context["session"]["session_id"], wav_file))

    def convert_audio(self, *args, **kwargs) -> Tuple[str, float]:
        """Convert audio for `send_audio`, which plays the result at once.

        Raises RuntimeError if the call changed during the conversion.
        """
        session_id = self._session_id
        converted = super().convert_audio(*args, **kwargs)
        if session_id != self._session_id:
            raise RuntimeError("the call ended before its audio was ready")
        return converted

    def _play_replies(self) -> None:
        """Play each reply to its end, outside the thread of the bus client."""
        while True:
            session_id, wav_file = self._replies.get()
            try:
                if session_id == self._session_id:
                    self.send_audio(wav_file)
                    if session_id != self._session_id:
                        # the call can end just before baresip gets the reply
                        self.stop_audio()
            except Exception:
                LOG.exception("could not play a reply")
            finally:
                os.remove(wav_file)
                self._replies.task_done()

    def request_speak(self, utterance: str, lang: Optional[str] = None) -> None:
        """Ask hivemind-core to synthesize `utterance` and send the audio
        back over `speak:b64_audio.response`, mirroring how a `speak`
        message flows through PlaybackService on voice-relay.
        """
        context = {
            "caller": self._caller or self.current_call or "unknown",
            "session": {"session_id": self._session_id} if self._session_id else {},
            "source": "hivemind-baresip-bridge",
        }
        self.bus.emit(Message("speak:b64_audio",
                              {"utterance": utterance, "lang": lang or self.lang},
                              context))
