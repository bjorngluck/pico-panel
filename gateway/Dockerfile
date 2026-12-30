FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/gateway

RUN groupadd --gid 10001 gateway \
    && useradd --uid 10001 --gid 10001 --home-dir /data --shell /usr/sbin/nologin --no-create-home gateway \
    && mkdir -p /opt/gateway/gateway /opt/gateway/payload /data /releases /certs \
    && chown 10001:10001 /data /releases

WORKDIR /opt/gateway

COPY gateway/__init__.py gateway/__main__.py gateway/cli.py gateway/config.py gateway/ha.py gateway/ha_ws.py gateway/alarm.py gateway/server.py gateway/sign.py gateway/store.py /opt/gateway/gateway/
# firmware/ ships every panel module, including ui.py.
COPY firmware/ /opt/gateway/payload/
COPY tests/bench/display_strip.py tests/bench/gauge.py /opt/gateway/payload/

USER 10001:10001
EXPOSE 10444
ENTRYPOINT ["python", "-m", "gateway"]
CMD ["serve"]
