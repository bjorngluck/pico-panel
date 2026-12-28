"""Panel client TLS, and a chain that is not the bench CA."""

from __future__ import annotations

import socket
import ssl
import subprocess
import threading
from pathlib import Path

import pytest

from bridge.datasource import DataSource
from bridge.keys import parse_key_line
from bridge.protocol import CounterLog, PanelProtocol
from bridge.server import PanelServer
from bridge.tlsutil import server_context
from firmware.sources.bridge import BridgeClient, TcpTransport, load_bridge_tls
from firmware.sources.counter import CounterStore
from tests.bridge_lab import ROOT, key_line, mint_bench, public_example
from bridge.config import load_public_data


class Ok(DataSource):
    def subscribe(self, ids, cb):
        return None

    def call(self, action_id):
        return {"ok": True, "action_id": action_id}

    def status(self):
        return {"state": "ok"}


def _serve(tmp, cert, key):
    panel_id, raw = parse_key_line(key_line())
    policy = load_public_data(public_example())
    protocol = PanelProtocol({panel_id: raw}, policy, CounterLog(str(tmp / "counters.json")), Ok())
    server = PanelServer(protocol, server_context(str(cert), str(key)), "127.0.0.1", 0)
    server.start()
    return server, panel_id, raw


def test_panel_verifies_site_local_ca(tmp_path):
    ca, cert, key = mint_bench(tmp_path, "bridge.example.invalid")
    server, panel_id, raw = _serve(tmp_path, cert, key)
    site = tmp_path / "site.local"
    site.write_text(
        "\n".join(
            [
                "bridge_host=bridge.example.invalid",
                "bridge_port=8443",
                "bridge_ca_file=%s" % ca,
            ]
        )
        + "\n"
    )
    host, _port, ca_file = load_bridge_tls(str(site))
    assert host == "bridge.example.invalid"
    try:
        transport = TcpTransport(
            "127.0.0.1",
            server.port,
            ca_file=ca_file,
            server_hostname=host,
        )
        client = BridgeClient(panel_id, raw, CounterStore(str(tmp_path / "mark")), transport)
        reply = client.call("toggle_example_1")
        assert reply["ok"] is True
    finally:
        server.stop()


def test_panel_refuses_plaintext_socket():
    transport = TcpTransport("127.0.0.1", 9)
    with pytest.raises(ValueError, match="CA file"):
        transport.request({"op": "subscribe"})


def test_panel_rejects_wrong_hostname(tmp_path):
    ca, cert, key = mint_bench(tmp_path, "bridge.example.invalid")
    server, _panel, _raw = _serve(tmp_path, cert, key)
    try:
        transport = TcpTransport(
            "127.0.0.1",
            server.port,
            ca_file=str(ca),
            server_hostname="other.example.invalid",
        )
        with pytest.raises(ssl.SSLCertVerificationError):
            transport.request({"panel_id": "panel-example"})
    finally:
        server.stop()


def _openssl(tmp, *args):
    subprocess.check_call(["openssl", *args], cwd=str(tmp))


def _write(tmp, name, text):
    path = Path(tmp) / name
    path.write_text(text)
    return path


def test_public_style_chain_serves(tmp_path):
    """A leaf plus an intermediate loads the same way a public chain would."""
    _openssl(tmp_path, "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "root.key")
    _openssl(
        tmp_path,
        "req",
        "-new",
        "-x509",
        "-key",
        "root.key",
        "-sha256",
        "-days",
        "30",
        "-subj",
        "/CN=example-root",
        "-out",
        "root.pem",
    )
    _openssl(tmp_path, "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "mid.key")
    _write(
        tmp_path,
        "mid.cnf",
        "\n".join(
            [
                "basicConstraints=critical,CA:TRUE,pathlen:0",
                "keyUsage=critical,keyCertSign,cRLSign",
            ]
        )
        + "\n",
    )
    _openssl(tmp_path, "req", "-new", "-key", "mid.key", "-subj", "/CN=example-mid", "-out", "mid.csr")
    _openssl(
        tmp_path,
        "x509",
        "-req",
        "-in",
        "mid.csr",
        "-CA",
        "root.pem",
        "-CAkey",
        "root.key",
        "-CAcreateserial",
        "-out",
        "mid.pem",
        "-days",
        "30",
        "-sha256",
        "-extfile",
        "mid.cnf",
    )
    _openssl(tmp_path, "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", "leaf.key")
    _write(
        tmp_path,
        "leaf.cnf",
        "\n".join(
            [
                "subjectAltName=DNS:bridge.example.invalid",
                "basicConstraints=CA:FALSE",
                "extendedKeyUsage=serverAuth",
            ]
        )
        + "\n",
    )
    _openssl(
        tmp_path,
        "req",
        "-new",
        "-key",
        "leaf.key",
        "-subj",
        "/CN=bridge.example.invalid",
        "-out",
        "leaf.csr",
    )
    _openssl(
        tmp_path,
        "x509",
        "-req",
        "-in",
        "leaf.csr",
        "-CA",
        "mid.pem",
        "-CAkey",
        "mid.key",
        "-CAcreateserial",
        "-out",
        "leaf.pem",
        "-days",
        "30",
        "-sha256",
        "-extfile",
        "leaf.cnf",
    )
    chain = tmp_path / "chain.pem"
    chain.write_text((tmp_path / "leaf.pem").read_text() + (tmp_path / "mid.pem").read_text())
    ctx = server_context(str(chain), str(tmp_path / "leaf.key"))
    raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    raw.bind(("127.0.0.1", 0))
    raw.listen(1)
    raw.settimeout(2)
    port = raw.getsockname()[1]

    def serve():
        try:
            conn, _addr = raw.accept()
        except OSError:
            return
        try:
            tls = ctx.wrap_socket(conn, server_side=True)
            tls.recv(16)
            tls.close()
        except Exception:
            pass
        finally:
            conn.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    client.minimum_version = ssl.TLSVersion.TLSv1_2
    client.load_verify_locations(cafile=str(tmp_path / "root.pem"))
    client.check_hostname = True
    client.verify_mode = ssl.CERT_REQUIRED
    sock = socket.create_connection(("127.0.0.1", port), 2)
    try:
        tls = client.wrap_socket(sock, server_hostname="bridge.example.invalid")
        tls.send(b"ok")
        tls.close()
    finally:
        raw.close()
        thread.join(timeout=2)
    # The bench script is a different issuer. This chain did not use it.
    assert "bench-ca" not in (tmp_path / "root.pem").read_text()
    assert ROOT.name
