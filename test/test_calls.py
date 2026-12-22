"""Calls driven through the parser that reads the output of baresip.

The lines are the ones that baresip prints (modules/menu/menu.c, src/call.c).
A stand-in replaces the baresip process, and a FakeBus replaces hivemind-core.
"""
import base64
import tempfile
import threading
from unittest.mock import MagicMock, patch

import baresipy
import pytest
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

from hivemind_baresip_bridge.bridge import BaresipBridge
from hivemind_baresip_bridge.config import SIPConfig

ACCOUNT = "sip:bridge@pbx.example.com"
ALICE = "sip:+15551234567@pbx.example.com"
BOB = "sip:+15559876543@pbx.example.com"

# baresip 1.0.0 and baresip 1.1.0 or later
LINE_FORMATS = [
    ACCOUNT + ": Incoming call from: {} {} - (press 'a' to accept)",
    ACCOUNT + ": Incoming call from: {} {} - audio-video: sendrecv-inactive"
              " - (press 'a' to accept)",
]


@pytest.fixture
def make_bridge():
    patches = [patch.object(baresipy.pexpect, "spawn"),
               patch.object(baresipy, "sleep")]
    patches += [patch(f"hivemind_baresip_bridge.bridge.{name}")
                for name in ("SimpleListener", "OVOSSTTFactory",
                             "OVOSVADFactory", "BareSIPMicrophone")]
    for p in patches:
        p.start()

    def make(**sip_kwargs):
        bridge = BaresipBridge(sip_config=SIPConfig(**sip_kwargs), bus=FakeBus(),
                               config_path=tempfile.mkdtemp(),
                               autostart=False, block=False)
        bridge.ready = True
        bridge.baresip = MagicMock()
        return bridge

    yield make
    for p in patches:
        p.stop()


def commands(bridge):
    """The commands that baresip received, without the audio source."""
    sent = [c.args[0] for c in bridge.baresip.sendline.call_args_list]
    return [c for c in sent if not c.startswith("/ausrc")]


def ring(bridge, uri, name="", line=LINE_FORMATS[1]):
    bridge._handle_output_line(line.format(name, uri))


def establish(bridge, uri=ALICE, **kwargs):
    ring(bridge, uri, **kwargs)
    bridge._handle_output_line(f"{ACCOUNT}: Call established: {uri}")


# -- a second call ----------------------------------------------------------
@pytest.mark.parametrize("line", LINE_FORMATS)
def test_second_call_is_rejected_and_the_first_continues(make_bridge, line):
    bridge = make_bridge()
    establish(bridge, ALICE, line=line)
    session, listener, caller = bridge._session_id, bridge._listener, bridge.current_call

    ring(bridge, BOB, line=line)

    assert commands(bridge) == ["/accept", "/hangupall dir=in"]
    assert bridge.call_status == "ESTABLISHED"
    assert bridge.current_call == caller
    assert bridge.current_call_info.uri == caller
    assert (bridge._session_id, bridge._listener) == (session, listener)


def test_second_call_before_the_first_is_established(make_bridge):
    bridge = make_bridge()
    ring(bridge, ALICE)
    ring(bridge, BOB)
    assert commands(bridge) == ["/accept", "/hangupall dir=in"]


def test_baresip_1_0_0_rejects_the_second_call_with_b(make_bridge):
    bridge = make_bridge()
    establish(bridge)
    ring(bridge, BOB, line=LINE_FORMATS[0])
    bridge._handle_output_line("command not found (hangupall)")
    assert commands(bridge) == ["/accept", "/hangupall dir=in", "b"]


def test_end_of_the_second_call_does_not_end_the_first(make_bridge):
    bridge = make_bridge()
    establish(bridge)
    session, listener = bridge._session_id, bridge._listener
    ring(bridge, BOB)
    bridge._handle_output_line(f"{BOB}: session closed: 487 Request Terminated")
    assert bridge.call_status == "ESTABLISHED"
    assert bridge._session_id == session
    listener.stop.assert_not_called()


def test_next_call_is_answered_after_the_first_ends(make_bridge):
    bridge = make_bridge()
    establish(bridge, ALICE, name="Alice")
    listener = bridge._listener
    bridge._handle_output_line(f"{ALICE}: session closed: Connection reset by peer")
    listener.stop.assert_called_once_with()
    assert bridge.call_status == "DISCONNECTED"
    assert bridge._session_id is None

    ring(bridge, BOB)
    assert commands(bridge) == ["/accept", "/accept"]


# -- the allowlist ----------------------------------------------------------
@pytest.mark.parametrize("line", LINE_FORMATS)
@pytest.mark.parametrize("name", ["", "Alice", "Alice Smith"])
@pytest.mark.parametrize("entry", [
    "+15551234567", "+15551234567@pbx.example.com", ALICE])
def test_allowed_caller_is_answered(make_bridge, line, name, entry):
    bridge = make_bridge(allowlist=[entry])
    ring(bridge, ALICE, name=name, line=line)
    assert commands(bridge) == ["/accept"]


@pytest.mark.parametrize("line", LINE_FORMATS)
@pytest.mark.parametrize("name, uri", [
    ("", BOB),
    ("", "sip:+155512345678@pbx.example.com"),
    ("", "sip:5551234567@pbx.example.com"),
    ("", "sip:x+15551234567@pbx.example.com"),
    ("", "sip:+1555123456@pbx.example.com"),
    ("", "sip:bob@+15551234567"),
    ("", "sip:+15551234567"),
    ("", "sip:bob:+15551234567@pbx.example.com"),
    ("", "sip:bob@pbx.example.com;user=+15551234567"),
    # the caller chooses the display name
    ("+15551234567", BOB),
    (ALICE, BOB),
    (ALICE + " - audio-video: sendrecv-inactive", BOB),
    (ALICE + " - (press 'a' to accept)", BOB),
    (ALICE + " Incoming call from: ", BOB),
])
def test_other_caller_is_rejected(make_bridge, line, name, uri):
    bridge = make_bridge(allowlist=["+15551234567"])
    ring(bridge, uri, name=name, line=line)
    assert commands(bridge) == ["b"]


@pytest.mark.parametrize("entry", [
    "+15551234567@other.example.com", "sip:+15551234567@other.example.com",
    "sips:+15551234567@pbx.example.com", "sip:+15551234567", "pbx.example.com",
    "sip:pbx.example.com", "+1555*", ".*", "", " "])
def test_entry_does_not_match_more_than_it_says(make_bridge, entry):
    bridge = make_bridge(allowlist=[entry])
    ring(bridge, ALICE)
    assert commands(bridge) == ["b"]


# -- replies ----------------------------------------------------------------
def answer_requests(bus):
    """Stand in for the TTS of hivemind-core."""
    requests = []

    def synthesize(message):
        requests.append(message)
        audio = base64.b64encode(message.data["utterance"].encode()).decode()
        bus.emit(message.reply("speak:b64_audio.response",
                               {**message.data, "audio": audio}))
    bus.on("speak:b64_audio", synthesize)
    return requests


@pytest.mark.parametrize("topic", ["speak", "ovos.utterance.speak"])
def test_caller_hears_the_replies_in_order(make_bridge, topic):
    bridge = make_bridge()
    requests = answer_requests(bridge.bus)
    establish(bridge)
    context = {"session": {"session_id": bridge._session_id}}
    played, done, bus_thread = [], threading.Event(), threading.get_ident()

    def send_audio(wav_file):
        with open(wav_file, "rb") as f:
            played.append(f.read())
        assert threading.get_ident() != bus_thread
        if len(played) == 2:
            done.set()

    with patch.object(bridge, "send_audio", side_effect=send_audio):
        bridge.bus.emit(Message(topic, {"utterance": "olá", "lang": "pt-PT"}, context))
        bridge.bus.emit(Message(topic, {"utterance": "adeus", "lang": "pt-PT"}, context))
        assert done.wait(10)

    assert played == ["olá".encode(), b"adeus"]
    assert [(r.data["utterance"], r.data["lang"], r.context["session"]["session_id"])
            for r in requests] == [("olá", "pt-PT", bridge._session_id),
                                   ("adeus", "pt-PT", bridge._session_id)]


def test_reply_to_an_ended_call_is_not_played_into_the_next(make_bridge):
    bridge = make_bridge()
    requests = answer_requests(bridge.bus)
    establish(bridge, ALICE)
    old = {"session": {"session_id": bridge._session_id}}
    bridge._handle_output_line(f"{ALICE}: session closed: Connection reset by peer")
    establish(bridge, BOB)

    with patch.object(bridge, "send_audio") as send_audio:
        bridge.bus.emit(Message("speak", {"utterance": "your pin is 1234"}, old))
        bridge.bus.emit(Message("speak:b64_audio.response",
                                {"utterance": "x", "audio": "eA=="}, old))
        bridge._replies.put((old["session"]["session_id"],
                             tempfile.mkstemp(suffix=".wav")[1]))
        bridge._replies.join()
    assert requests == []
    send_audio.assert_not_called()
