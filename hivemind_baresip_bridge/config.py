"""Configuration loading for the SIP side of the bridge.

HiveMind-core credentials (access key, password, host, port, self-signed
flag, site id) are resolved the same way HiveMind-voice-relay does it: from
a `hivemind_bus_client.identity.NodeIdentity`, overridable by CLI flags.

SIP credentials, the caller allowlist and the auto-answer flag are not part
of `NodeIdentity` (it knows nothing about telephony), so they live in a
small JSON config file, itself overridable by environment variables and CLI
flags. This mirrors voice-relay's "identity file + CLI overrides" style,
just with a second file for the SIP-specific bits.
"""
import json
import os
import re
from dataclasses import dataclass, field
from os.path import expanduser, isfile, join
from typing import List, Optional

DEFAULT_CONFIG_PATH = join(expanduser("~"), ".hivemind_baresip_bridge.json")


_MEDIA_DIRECTIONS = re.compile(r" - audio-video: \w+-\w+$")
_SIP_URI = re.compile(r"(?P<scheme>sips?):(?P<user>[^@:;?\s]+)(?::[^@\s]*)?"
                      r"@(?P<host>[^@;?\s]+)(?:[;?]\S*)?")


def caller_uri(caller: str) -> str:
    """Return the URI from the way baresip names a caller:
    `[display name ]URI[ - audio-video: directions]`.

    The caller chooses the display name, and it can look like a URI. The real
    URI is the last word. A URI parameter can hold a space, and then the last
    word is only its tail, so a caller with a `:` in another word has no URI.
    """
    words = _MEDIA_DIRECTIONS.sub("", caller).split()
    if not words or any(":" in word for word in words[:-1]):
        return ""
    return words[-1]


def is_peer(caller: str, uri: str) -> bool:
    """Tell if `caller`, from an incoming call line, has exactly this URI.

    The other lines of baresip name the peer by its URI only.
    """
    return f" {_MEDIA_DIRECTIONS.sub('', caller)}".endswith(f" {uri}")


@dataclass
class SIPConfig:
    """SIP registration / dialing settings for baresipy."""
    user: Optional[str] = None
    password: Optional[str] = None
    gateway: Optional[str] = None
    transport: str = "udp"
    auto_answer: bool = True
    # empty allowlist == accept all callers
    allowlist: List[str] = field(default_factory=list)

    def is_allowed(self, number: str) -> bool:
        """Compare the caller with each allowlist entry, as a whole.

        An entry is a phone number or SIP user (on any host), a `user@host`,
        a full SIP URI, or the full caller string from baresip.
        """
        if not self.allowlist:
            return True
        uri = caller_uri(number)
        names = {number, uri}
        if match := _SIP_URI.fullmatch(uri):
            address = f"{match['user']}@{match['host']}"
            names |= {match["user"], address, f"{match['scheme']}:{address}"}
        names.discard("")
        return any(str(entry).strip() in names for entry in self.allowlist)


def _load_json(path: str) -> dict:
    if not path or not isfile(path):
        return {}
    with open(path) as f:
        return json.load(f)


def load_sip_config(config_path: Optional[str] = None,
                     user: Optional[str] = None,
                     password: Optional[str] = None,
                     gateway: Optional[str] = None,
                     transport: Optional[str] = None,
                     auto_answer: Optional[bool] = None,
                     allowlist: Optional[List[str]] = None) -> SIPConfig:
    """Resolve SIP settings from (in ascending priority): the JSON config
    file, environment variables, then explicit keyword arguments.
    """
    path = config_path or os.environ.get("HIVEMIND_BARESIP_CONFIG") or \
        DEFAULT_CONFIG_PATH
    data = _load_json(path)
    entries = data.get("allowlist", [])
    if isinstance(entries, str):
        # list() would make an entry of each character
        entries = [entries]

    cfg = SIPConfig(
        user=data.get("sip_user"),
        password=data.get("sip_password"),
        gateway=data.get("sip_gateway"),
        transport=data.get("sip_transport", "udp"),
        auto_answer=data.get("auto_answer", True),
        allowlist=list(entries),
    )

    cfg.user = os.environ.get("HIVEMIND_BARESIP_SIP_USER", cfg.user)
    cfg.password = os.environ.get("HIVEMIND_BARESIP_SIP_PASSWORD", cfg.password)
    cfg.gateway = os.environ.get("HIVEMIND_BARESIP_SIP_GATEWAY", cfg.gateway)
    cfg.transport = os.environ.get("HIVEMIND_BARESIP_SIP_TRANSPORT", cfg.transport)

    cfg.user = user or cfg.user
    cfg.password = password or cfg.password
    cfg.gateway = gateway or cfg.gateway
    cfg.transport = transport or cfg.transport
    if auto_answer is not None:
        cfg.auto_answer = auto_answer
    if allowlist:
        cfg.allowlist = allowlist

    return cfg


# kept for parity with the rest of the codebase's "Config" naming; a thin
# alias so callers can `from hivemind_baresip_bridge.config import
# BridgeConfig` without caring this is really `SIPConfig`.
BridgeConfig = SIPConfig
