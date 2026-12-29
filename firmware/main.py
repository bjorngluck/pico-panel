# After setup, join the saved network and check the gateway.

import json


ROOT = "/"


def _join(root, name):
    if root.endswith("/"):
        return root + name
    return root + "/" + name


def _read_json(path):
    try:
        handle = open(path, "rb")
    except OSError:
        return None
    try:
        try:
            return json.loads(handle.read().decode("utf-8"))
        except (ValueError, UnicodeError):
            return None
    finally:
        handle.close()


def _setup_ap():
    try:
        import setup_ap
        return setup_ap
    except ImportError:
        from firmware import setup_ap
        return setup_ap


def _log():
    try:
        import log
        return log
    except ImportError:
        from firmware import log
        return log


def run(root=ROOT):
    setup_ap = _setup_ap()
    wifi = _read_json(_join(root, "wifi.json"))
    creds = setup_ap.wifi_credentials(wifi)
    if creds is None:
        setup_ap.run(root)
        wifi = _read_json(_join(root, "wifi.json"))
        creds = setup_ap.wifi_credentials(wifi)
        if creds is None:
            return
    setup_ap._show(["Joining", creds[0]])
    reason = setup_ap.connect_saved(creds[0], creds[1], 30)
    if reason:
        setup_ap._show(["Could not join Wi-Fi", reason, "Reset to retry"])
        return
    gateway = ""
    code = ""
    if isinstance(wifi, dict):
        gateway = str(wifi.get("gateway") or "").strip()
        code = str(wifi.get("code") or "").strip()
    ok, message = setup_ap.check_gateway(gateway, code)
    if ok:
        setup_ap._show(["Connected", "gateway ok", gateway])
        try:
            _log().started()
        except Exception:
            pass
        return
    setup_ap._show(["Gateway error", message, "Reset to retry"])


def main():
    run()


if __name__ == "__main__":
    main()
