# Manifest HMAC and request HMAC. Same bytes the reader checks.

import hashlib
import hmac
import json


def _sort(value):
    if isinstance(value, dict):
        return {key: _sort(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_sort(item) for item in value]
    return value


def canonical(manifest):
    body = {key: manifest[key] for key in manifest if key != "hmac"}
    text = json.dumps(_sort(body), separators=(",", ":"))
    return text.encode("utf-8")


def sign_manifest(manifest, key):
    signed = dict(manifest)
    signed.pop("hmac", None)
    mac = hmac.new(key, canonical(signed), hashlib.sha256).hexdigest()
    signed["hmac"] = mac
    return signed


def sign_request(key, method, path, body):
    payload = body if isinstance(body, bytes) else (body or b"")
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    msg = method.encode("utf-8") + b"\n" + path.encode("utf-8") + b"\n" + payload
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_request(key, method, path, body, signature):
    if not signature:
        return False
    expect = sign_request(key, method, path, body)
    return hmac.compare_digest(expect, str(signature))
