"""Host identity read once at start.

Self-exclusion is the machine id from /etc/machine-id. A future fleet.patch_all
skips this host because the exposed record lists that action under exclude.
"""

from __future__ import annotations

from bridge.files import ConfigError

# Actions a fleet job must not run against the bridge host.
EXCLUDE_ACTIONS = ("fleet.patch_all",)


def read_host_identity(machine_id_path="/etc/machine-id"):
    """Read /etc/machine-id. Missing or empty refuses startup."""
    try:
        with open(machine_id_path, "r", encoding="utf-8") as handle:
            machine_id = handle.read().strip()
    except OSError as exc:
        raise ConfigError("machine id is missing") from exc
    if not machine_id:
        raise ConfigError("machine id is empty")
    return {
        "machine_id": machine_id,
        "exclude": list(EXCLUDE_ACTIONS),
    }


def excludes(identity, action):
    return action in identity.get("exclude", ())
