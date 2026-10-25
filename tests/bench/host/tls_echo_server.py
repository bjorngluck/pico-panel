"""TLS echo server for the phase 0 bench.

Uses the throwaway cert from scripts/make_bench_ca.sh (local/bench-server.pem).
That file is not the production CA. Host and port come from arguments.
The default bind is 0.0.0.0.
"""

import argparse
import socket
import ssl


def serve(host, port, cert, key):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    raw.bind((host, port))
    raw.listen(1)
    print("bench tls echo on port %d" % port)
    while True:
        client, _addr = raw.accept()
        try:
            conn = ctx.wrap_socket(client, server_side=True)
        except ssl.SSLError:
            client.close()
            continue
        try:
            while True:
                data = conn.recv(4096)
                if not data:
                    break
                conn.sendall(data)
        finally:
            try:
                conn.close()
            except Exception:
                pass


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bench TLS echo server")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=443)
    parser.add_argument("--cert", default="local/bench-server.pem")
    parser.add_argument("--key", default="local/bench-server.key")
    args = parser.parse_args(argv)
    serve(args.host, args.port, args.cert, args.key)
    return 0


if __name__ == "__main__":
    main()
