FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/bridge

RUN groupadd --gid 10001 bridge \
    && useradd --uid 10001 --gid 10001 --home-dir /var/lib/bridge --shell /usr/sbin/nologin --no-create-home bridge \
    && mkdir -p /opt/bridge/bridge /etc/bridge /var/lib/bridge \
    && chown 10001:10001 /var/lib/bridge

WORKDIR /opt/bridge

COPY __init__.py __main__.py config.py datasource.py files.py ha.py identity.py keys.py main.py protocol.py server.py tlsutil.py ws.py /opt/bridge/bridge/
COPY config.example.json /opt/bridge/bridge/config.example.json

USER 10001:10001
EXPOSE 8443
ENTRYPOINT ["python", "-m", "bridge"]
