"""Phase 0 heap, TLS, RSSI and boot/wifi/NTP/TLS timings.

Thresholds from PLAN_v0.md:
- 4.12 / M3: at least 60 KB free after TLS, largest block at least 16 KB
- M3: TLS handshake peak under 40 KB
- NTP over 3 s is WARN ("RTC returns for display only"), not FAIL.
  TLS still runs when NTP settime succeeded.

The last line is one JSON object. It has no SSID, host or MAC.
TLS uses the throwaway bench CA from site.local. No HA token is read or sent.
"""

import gc
import json
import sys
import time

import site_config

FREE_MIN = 60 * 1024
BLOCK_MIN = 16 * 1024
TLS_PEAK_MAX = 40 * 1024 - 1
NTP_LIMIT_MS = 3000
NTP_WARN_TEXT = "RTC returns for display only"
RSSI_DROP_DB = 6
RSSI_N = 20
RSSI_GAP_MS = 250
RSSI_REF = "rssi_cell_out.json"


def largest_free_block():
    gc.collect()
    lo = 0
    hi = gc.mem_free()
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if mid <= 0:
            break
        try:
            buf = bytearray(mid)
        except MemoryError:
            hi = mid - 1
            continue
        best = mid
        del buf
        gc.collect()
        lo = mid + 1
    return best


def heap_now():
    gc.collect()
    return {"free": gc.mem_free(), "block": largest_free_block()}


def mean(values):
    total = 0
    for value in values:
        total += value
    return total / len(values)


def load_rssi_ref(path=RSSI_REF):
    try:
        fh = open(path, "r")
    except OSError:
        return None
    try:
        data = json.loads(fh.read())
    finally:
        fh.close()
    return data.get("rssi_mean")


def save_rssi_ref(rssi_mean, path=RSSI_REF):
    fh = open(path, "w")
    try:
        fh.write(json.dumps({"rssi_mean": rssi_mean}))
    finally:
        fh.close()


def rssi_state(label, rssi_mean, ref):
    """WARN when cell_in or cased is more than 6 dB worse than cell_out."""
    if label in ("cell_in", "cased") and ref is not None and (ref - rssi_mean) > RSSI_DROP_DB:
        return "WARN"
    return "PASS"


def tls_handshake(host, port, ca_pem, socket_mod=None, ssl_mod=None, on_open=None, ticks_ms=None, ticks_diff=None):
    """Handshake, then optional heap probe while the socket is still open.

    The returned elapsed time stops before on_open. on_open is the heap probe.
    """
    if socket_mod is None:
        import socket as socket_mod
    if ssl_mod is None:
        import ssl as ssl_mod
    if ticks_ms is None:
        ticks_ms = time.ticks_ms
    if ticks_diff is None:
        ticks_diff = time.ticks_diff

    gc.collect()
    gc.disable()
    before = gc.mem_alloc()
    ok = False
    err = ""
    sock = None
    wrapped = None
    heap_open = None
    peak = 0
    t0 = ticks_ms()
    try:
        try:
            ctx = ssl_mod.SSLContext(ssl_mod.PROTOCOL_TLS_CLIENT)
            ctx.verify_mode = ssl_mod.CERT_REQUIRED
            ctx.load_verify_locations(cadata=ca_pem)
            sock = socket_mod.socket()
            sock.settimeout(10)
            addr = socket_mod.getaddrinfo(host, port)[0][-1]
            sock.connect(addr)
            wrapped = ctx.wrap_socket(sock, server_hostname=host)
            ok = True
        except Exception as exc:
            err = exc.__class__.__name__
            if isinstance(exc, OSError) and exc.args:
                err = "%s %s" % (err, exc.args[0])
            detail = str(exc)
            if detail and detail not in err:
                err = "%s %s" % (err, detail)
        elapsed = ticks_diff(ticks_ms(), t0)
        peak = gc.mem_alloc() - before
        gc.enable()
        if ok and on_open is not None:
            heap_open = on_open()
        return ok, peak, err, heap_open, elapsed
    finally:
        if wrapped is not None:
            try:
                wrapped.close()
            except Exception:
                pass
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def sample_rssi(wlan, n=RSSI_N, gap_ms=RSSI_GAP_MS):
    vals = []
    i = 0
    while i < n:
        vals.append(wlan.status("rssi"))
        i += 1
        if i < n:
            time.sleep_ms(gap_ms)
    return vals


def run_session(cfg, ops):
    failed = False
    heap_start = ops["heap"]()
    print("INFO heap_start %s" % (heap_start,))
    boot_ms = ops["ticks_ms"]()
    print("INFO boot_ms %d" % boot_ms)

    wlan, wifi_ok = ops["connect"](cfg)
    heap_wifi = ops["heap"]()
    print("INFO heap_wifi %s" % (heap_wifi,))
    wifi_ms = ops["wifi_ms"]
    print("INFO wifi_ms %d" % wifi_ms)
    if wifi_ok:
        print("PASS wifi_ms %d" % wifi_ms)
    else:
        print("FAIL wifi_ms %d" % wifi_ms)
        failed = True

    ntp_ok = False
    ntp_ms = -1
    ntp_flag = "FAIL"
    if wifi_ok:
        ntp_ok, ntp_ms, ntp_flag = ops["ntp"](cfg)
        print("INFO ntp_ms %d" % ntp_ms)
        if ntp_flag == "WARN":
            print("WARN ntp_ms %d %s" % (ntp_ms, NTP_WARN_TEXT))
        elif ntp_flag == "PASS":
            print("PASS ntp_ms %d <= %d" % (ntp_ms, NTP_LIMIT_MS))
        else:
            print("FAIL ntp_ms %d" % ntp_ms)
            failed = True
    else:
        print("FAIL ntp_ms skipped")

    tls_ms = -1
    tls_peak = None
    heap_socket = None
    if ntp_ok:
        try:
            ca_pem = ops["read_ca"](cfg["ca_file"])
        except OSError:
            print("FAIL tls_ca missing")
            failed = True
            ca_pem = b""
        if ca_pem:
            port = int(cfg["endpoint_port"])
            tls_start = ops["ticks_ms"]()
            result = ops["tls"](cfg["endpoint"], port, ca_pem)
            outer_ms = ops["ticks_diff"](ops["ticks_ms"](), tls_start)
            ok, tls_peak, tls_err, heap_socket = result[0], result[1], result[2], result[3]
            if len(result) >= 5 and result[4] is not None:
                tls_ms = result[4]
            else:
                tls_ms = outer_ms
            print("INFO tls_ms %d" % tls_ms)
            print("INFO tls_peak %s" % tls_peak)
            if heap_socket is not None:
                print("INFO heap_socket_open %s" % (heap_socket,))
            if ok:
                print("PASS tls_ms %d" % tls_ms)
            else:
                print("FAIL tls_ms %s %d" % (tls_err, tls_ms))
                failed = True
            if tls_peak is not None and tls_peak <= TLS_PEAK_MAX:
                print("PASS tls_peak %d <= %d" % (tls_peak, TLS_PEAK_MAX))
            elif tls_peak is not None:
                print("FAIL tls_peak %d > %d" % (tls_peak, TLS_PEAK_MAX))
                failed = True
    else:
        print("FAIL tls_ms skipped")
        failed = True

    print(
        "INFO timing boot_ms=%d wifi_ms=%d ntp_ms=%d tls_ms=%d"
        % (boot_ms, wifi_ms, ntp_ms, tls_ms)
    )

    ops["blit"]()
    heap_blit = ops["heap"]()
    print("INFO heap_after_blit %s" % (heap_blit,))
    ops["touch"]()
    heap_touch = ops["heap"]()
    print("INFO heap_after_touch %s" % (heap_touch,))

    label = cfg.get("rssi_label", "")
    ref = ops["load_ref"]()
    if wifi_ok:
        samples = ops["rssi"](wlan)
        rssi_mean = mean(samples)
        if label == "cell_out":
            ops["save_ref"](rssi_mean)
            ref = rssi_mean
        flag = rssi_state(label, rssi_mean, ref)
    else:
        rssi_mean = None
        flag = "FAIL"
    print("INFO rssi_label %s" % label)
    print("INFO rssi_mean %s" % rssi_mean)
    if flag == "WARN":
        print("WARN rssi %.2f is more than %d dB worse than %.2f" % (rssi_mean, RSSI_DROP_DB, ref))

    gc.collect()
    free_after = ops["mem_free"]()
    block_after = ops["largest"]()
    print("INFO free_heap %d" % free_after)
    print("INFO largest_block %d" % block_after)
    if free_after >= FREE_MIN:
        print("PASS free_heap %d >= %d" % (free_after, FREE_MIN))
    else:
        print("FAIL free_heap %d < %d" % (free_after, FREE_MIN))
        failed = True
    if block_after >= BLOCK_MIN:
        print("PASS largest_block %d >= %d" % (block_after, BLOCK_MIN))
    else:
        print("FAIL largest_block %d < %d" % (block_after, BLOCK_MIN))
        failed = True

    payload = {
        "boot_ms": boot_ms,
        "wifi_ms": wifi_ms,
        "ntp_ms": ntp_ms,
        "tls_ms": tls_ms,
        "tls_peak": tls_peak,
        "ntp": ntp_flag,
        "rssi_label": label,
        "rssi_mean": rssi_mean,
        "rssi_ref": ref,
        "rssi": flag,
        "heap_start": heap_start,
        "heap_wifi": heap_wifi,
        "heap_socket_open": heap_socket,
        "heap_after_blit": heap_blit,
        "heap_after_touch": heap_touch,
        "free_heap": free_after,
        "largest_block": block_after,
        "result": "FAIL" if failed else "PASS",
    }
    if failed:
        print("FAIL")
    else:
        print("PASS")
    print(json.dumps(payload))
    if failed:
        return 1
    return 0


def _real_tls(host, port, ca):
    """Timed handshake, then the heap probe while the socket is still open."""
    return tls_handshake(host, port, ca, on_open=heap_now)


def _real_ntp(cfg):
    import ntptime

    ntptime.host = cfg["ntp_host"]
    start = time.ticks_ms()
    try:
        ntptime.settime()
    except Exception:
        elapsed = time.ticks_diff(time.ticks_ms(), start)
        return False, elapsed, "FAIL"
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if elapsed > NTP_LIMIT_MS:
        return True, elapsed, "WARN"
    return True, elapsed, "PASS"


def main():
    cfg, err = site_config.require_site()
    if cfg is None:
        print("FAIL site_local %s" % err)
        print("FAIL")
        return 1
    if not cfg.get("rssi_label"):
        print("FAIL site_local missing rssi_label")
        print("FAIL")
        return 1
    print("PASS site_local")

    wifi_box = {"ms": 0, "wlan": None}

    def connect(cfg):
        start = time.ticks_ms()
        wlan, ok = site_config.connect_wifi(cfg)
        wifi_box["ms"] = time.ticks_diff(time.ticks_ms(), start)
        wifi_box["wlan"] = wlan
        return wlan, ok

    class Ops(dict):
        pass

    ops = {
        "ticks_ms": time.ticks_ms,
        "ticks_diff": time.ticks_diff,
        "connect": connect,
        "wifi_ms": 0,
        "ntp": _real_ntp,
        "read_ca": site_config.read_bytes,
        "tls": _real_tls,
        "blit": _blit,
        "touch": _touch,
        "heap": heap_now,
        "rssi": sample_rssi,
        "load_ref": load_rssi_ref,
        "save_ref": save_rssi_ref,
        "mem_free": gc.mem_free,
        "largest": largest_free_block,
    }

    def connect_and_stamp(cfg):
        wlan, ok = connect(cfg)
        ops["wifi_ms"] = wifi_box["ms"]
        return wlan, ok

    ops["connect"] = connect_and_stamp
    return run_session(cfg, ops)


def _blit():
    import display_strip

    display_strip.bench_once()


def _touch():
    import touch_raw

    touch_raw.one_read()


if __name__ == "__main__":
    sys.exit(main())
