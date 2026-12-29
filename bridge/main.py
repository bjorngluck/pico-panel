"""Start the bridge. Refuses loose secret files and plaintext HA URLs."""

from __future__ import annotations

import json
import os

from bridge.config import load_local, load_public, refuse_secret_environment
from bridge.files import ConfigError, atomic_write, read_secret, require_mode_600
from bridge.ha import HaClient
from bridge.identity import read_host_identity
from bridge.keys import load_key_file
from bridge.ota import OtaStore
from bridge.protocol import CounterLog, PanelProtocol
from bridge.server import PanelServer
from bridge.tlsutil import ha_ssl_context, server_context


class App:
    def __init__(self, local, policy, keys, token, identity, protocol, ha):
        self.settings = local
        self.policy = policy
        self.keys = keys
        self.token = token
        self.identity = identity
        self.protocol = protocol
        self.ha = ha

    def status(self):
        return {"state": "ok", "identity": self.identity}


def boot(local_path, public_path, machine_id_path="/etc/machine-id"):
    refuse_secret_environment()
    local = load_local(local_path)
    policy = load_public(public_path)
    require_mode_600(local["ha_token_file"], "HA token file")
    require_mode_600(local["tls_key"], "TLS key file")
    token = read_secret(local["ha_token_file"], "HA token file")
    if not token:
        raise ConfigError("HA token file is empty")
    pair_path = local.get("pair_secret_file")
    pair_secret = None
    pairing = bool(pair_path)
    if pairing and os.path.exists(pair_path):
        require_mode_600(pair_path, "pair secret file")
        pair_secret = read_secret(pair_path, "pair secret file") or None
    keys = load_key_file(local["panel_key_file"], allow_missing=pairing)
    if not pairing:
        missing = [panel_id for panel_id in policy if panel_id not in keys]
        if missing:
            raise ConfigError("panel key missing")
    extra = [panel_id for panel_id in keys if panel_id not in policy]
    if extra:
        raise ConfigError("panel key has no policy")
    identity = read_host_identity(machine_id_path)
    ident_path = local["counter_path"].rsplit("/", 1)[0] + "/identity.json"
    if "/" not in local["counter_path"]:
        ident_path = "identity.json"
    atomic_write(ident_path, json.dumps(identity).encode("utf-8"))
    read_allow = []
    actions = {}
    for panel in policy.values():
        for entity_id in panel.read:
            if entity_id not in read_allow:
                read_allow.append(entity_id)
        actions.update(panel.actions)
    ha_ctx = ha_ssl_context(local["ha_ca"])
    ha = HaClient(
        local["ha_url"],
        token,
        read_allow,
        actions,
        ha_ctx,
    )
    counters = CounterLog(local["counter_path"])
    ota = None
    ota_dir = local.get("ota_dir")
    if ota_dir:
        ota = OtaStore(ota_dir)
    protocol = PanelProtocol(
        keys,
        policy,
        counters,
        ha,
        ota=ota,
        pair_secret=pair_secret,
        pair_secret_file=pair_path,
        panel_key_file=local["panel_key_file"],
        pair_panel_id=local.get("pair_panel_id"),
    )
    return App(local, policy, keys, token, identity, protocol, ha)


def serve(app):
    if app.settings["ha_ca"]:
        print("INFO HA TLS using pinned CA")
    else:
        print("INFO HA TLS using system trust store")
    print("INFO bridge identity loaded exclude=%s" % ",".join(app.identity["exclude"]))
    ctx = server_context(app.settings["tls_cert"], app.settings["tls_key"])
    server = PanelServer(
        app.protocol,
        ctx,
        app.settings["listen_host"],
        app.settings["listen_port"],
    )
    app.ha.connect()
    try:
        server.start()
        print("INFO bridge listening")
        server._thread.join()
    finally:
        server.stop()
        app.ha.close()


def main(argv):
    try:
        refuse_secret_environment()
    except ConfigError as exc:
        print("ERROR %s" % exc)
        return 2
    if len(argv) != 2:
        print("usage: python -m bridge LOCAL_CONFIG PUBLIC_CONFIG")
        return 2
    try:
        app = boot(argv[0], argv[1])
    except ConfigError as exc:
        print("ERROR %s" % exc)
        return 2
    except OSError as exc:
        print("ERROR %s" % exc)
        return 2
    serve(app)
    return 0
