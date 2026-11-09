"""TLS contexts. Plaintext is not a mode here.

HA uses wss://. When ha_ca is set, that file is the only trust anchor and
the hostname is checked. When ha_ca is omitted, the system trust store is
used and the hostname is still checked.

The bridge listener loads whatever chain tls_cert and tls_key point at, so a
public CA chain and the throwaway bench CA take the same path.
"""

from __future__ import annotations

import ssl


def ha_ssl_context(ha_ca):
    """Client context for the HA WebSocket.

    ha_ca is a PEM path, or None / "" to use the system trust store.
    """
    if ha_ca:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(cafile=ha_ca)
    else:
        ctx = ssl.create_default_context()
        ctx.check_hostname = True
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def server_context(cert_path, key_path):
    """Server context. cert_path may be a leaf or a leaf plus intermediates."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
    return ctx
