"""Host identity read once at start.

A future fleet.patch_all skips this host because the exposed record lists
that action under exclude.
"""

from __future__ import annotations

import socket

# Actions a fleet job must not run against the bridge host.
EXCLUDE_ACTIONS = ("fleet.patch_all",)


def read_host_identity(hostname_fn=None, machine_id_path="/etc/machine-id"):
    """Read hostname and machine id once. Missing machine id is an empty string."""
    if hostname_fn is None:
        hostname_fn = socket.gethostname
    hostname = hostname_fn()
    machine_id = ""
    try:
        with open(machine_id_path, "r", encoding="utf-8") as handle:
            machine_id = handle.read().strip()
    except OSError:
        machine_id = ""
    return {
        "hostname": hostname,
        "machine_id": machine_id,
        "exclude": list(EXCLUDE_ACTIONS),
    }


def excludes(identity, action):
    return action in identity.get("exclude", ())
