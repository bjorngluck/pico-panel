"""Throwaway CAs for reader and gateway tests. Nothing here is a real key."""

import os
import subprocess


def _run(args):
    subprocess.check_call(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _req(key_out, csr_out, cn):
    _run([
        "openssl", "req", "-new", "-newkey", "ec",
        "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-keyout", key_out, "-out", csr_out,
        "-nodes", "-subj", "/CN=%s" % cn,
    ])


def make_ca(folder, name="ca"):
    key = os.path.join(folder, name + ".key")
    pem = os.path.join(folder, name + ".pem")
    _run([
        "openssl", "req", "-x509", "-newkey", "ec",
        "-pkeyopt", "ec_paramgen_curve:prime256v1",
        "-keyout", key, "-out", pem,
        "-days", "2", "-nodes", "-subj", "/CN=Test %s" % name,
    ])
    return pem, key


def make_cert(folder, ca_pem, ca_key, san, name="server", serial=1, key_in=None):
    key = key_in or os.path.join(folder, name + ".key")
    csr = os.path.join(folder, name + ".csr")
    pem = os.path.join(folder, name + ".pem")
    ext = os.path.join(folder, name + ".ext")
    if key_in:
        _run(["openssl", "req", "-new", "-key", key_in, "-out", csr, "-subj", "/CN=%s" % san.split(",")[0].replace("DNS:", "")])
    else:
        _req(key, csr, san.split(",")[0].replace("DNS:", ""))
    with open(ext, "w", encoding="utf-8") as handle:
        handle.write("subjectAltName=%s\nbasicConstraints=CA:FALSE\nextendedKeyUsage=serverAuth\n" % san)
    _run([
        "openssl", "x509", "-req", "-in", csr,
        "-CA", ca_pem, "-CAkey", ca_key,
        "-out", pem, "-days", "2",
        "-set_serial", str(serial),
        "-extfile", ext,
    ])
    return pem, key
