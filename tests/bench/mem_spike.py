"""Phase 0 heap, TLS peak, and boot/wifi/NTP/TLS timings.

Thresholds from PLAN_v0.md:
- 4.12 / M3: at least 60 KB free after TLS, largest block at least 16 KB
- M3: TLS handshake peak under 40 KB
- S4 plus R1 rev 8: ntp_ms over 3 s fails (RTC stays out of v1 unless phase 0 shows that)

TLS uses the throwaway bench CA named in site.local. No HA token is read or sent.
"""

import gc
import sys
import time

import site_config

FREE_MIN = 60 * 1024
BLOCK_MIN = 16 * 1024
TLS_PEAK_MAX = 40 * 1024 - 1
NTP_LIMIT_MS = 3000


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


def tls_handshake(host, port, ca_pem):
    import socket
    import ssl

    gc.collect()
    gc.disable()
    before = gc.mem_alloc()
    ok = False
    err = ""
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_REQUIRED
        ctx.load_verify_locations(cadata=ca_pem)
        sock = socket.socket()
        sock.settimeout(10)
        sock.connect((host, port))
        wrapped = ctx.wrap_socket(sock, server_hostname=host)
        wrapped.close()
        ok = True
    except Exception as exc:
        err = exc.__class__.__name__
    peak = gc.mem_alloc() - before
    gc.enable()
    gc.collect()
    return ok, peak, err


def main():
    failed = False
    boot_ms = time.ticks_ms()
    print("INFO boot_ms %d" % boot_ms)
    print("PASS boot_ms %d recorded" % boot_ms)

    cfg, err = site_config.require_site()
    if cfg is None:
        print("FAIL site_local %s" % err)
        print("FAIL")
        return 1
    print("PASS site_local")

    gc.collect()
    free_boot = gc.mem_free()
    block_boot = largest_free_block()
    print("INFO free_heap_boot %d" % free_boot)
    print("INFO largest_block_boot %d" % block_boot)

    wifi_start = time.ticks_ms()
    _wlan, wifi_ok = site_config.connect_wifi(cfg)
    wifi_ms = time.ticks_diff(time.ticks_ms(), wifi_start)
    print("INFO wifi_ms %d" % wifi_ms)
    if wifi_ok:
        print("PASS wifi_ms %d" % wifi_ms)
    else:
        print("FAIL wifi_ms %d" % wifi_ms)
        failed = True

    ntp_ok = False
    if wifi_ok:
        import ntptime

        ntptime.host = cfg["ntp_host"]
        ntp_start = time.ticks_ms()
        try:
            ntptime.settime()
            ntp_ms = time.ticks_diff(time.ticks_ms(), ntp_start)
        except Exception as exc:
            ntp_ms = time.ticks_diff(time.ticks_ms(), ntp_start)
            print("FAIL ntp_ms %s %d" % (exc.__class__.__name__, ntp_ms))
            failed = True
        else:
            print("INFO ntp_ms %d" % ntp_ms)
            if ntp_ms > NTP_LIMIT_MS:
                print("FAIL ntp_ms %d > %d" % (ntp_ms, NTP_LIMIT_MS))
                failed = True
            else:
                print("PASS ntp_ms %d <= %d" % (ntp_ms, NTP_LIMIT_MS))
                ntp_ok = True
    else:
        print("FAIL ntp_ms skipped")
        failed = True

    tls_ms = -1
    if ntp_ok:
        try:
            ca_pem = site_config.read_text(cfg["ca_file"])
        except OSError:
            print("FAIL tls_ca missing")
            failed = True
            ca_pem = ""
        if ca_pem:
            port = int(cfg["endpoint_port"])
            tls_start = time.ticks_ms()
            ok, peak, tls_err = tls_handshake(cfg["endpoint"], port, ca_pem)
            tls_ms = time.ticks_diff(time.ticks_ms(), tls_start)
            print("INFO tls_ms %d" % tls_ms)
            print("INFO tls_peak %d" % peak)
            if ok:
                print("PASS tls_ms %d" % tls_ms)
            else:
                print("FAIL tls_ms %s %d" % (tls_err, tls_ms))
                failed = True
            if peak <= TLS_PEAK_MAX:
                print("PASS tls_peak %d <= %d" % (peak, TLS_PEAK_MAX))
            else:
                print("FAIL tls_peak %d > %d" % (peak, TLS_PEAK_MAX))
                failed = True
    else:
        print("FAIL tls_ms skipped")
        failed = True

    gc.collect()
    free_after = gc.mem_free()
    block_after = largest_free_block()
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

    if failed:
        print("FAIL")
        return 1
    print("PASS")
    return 0


sys.exit(main())
