# Publish firmware

Publish the same tree you would flash, so the board and the gateway carry the same files.

From a checkout, one host command writes the release into `gateway/deploy/local/releases`. The running gateway serves that bind mount. A Docker rebuild is not needed.

```
./publish.sh
```

That runs the firmware gate, then publish. With no flags, publish uses `firmware`, `gateway/deploy/local/releases`, `gateway/deploy/local/code`, and channel `dev`.

The same steps, spelled out:

```
python3 tools/gate.py
python3 tools/publish.py --src firmware --dest gateway/deploy/local/releases --key gateway/deploy/local/code --channel dev
```

Publish refuses a firmware tree that has no passing gate record. There is no skip flag.

Publish counts up from the last manifest. The panel only installs a higher number. Every publish is a full release and includes the core files, `ui.py`, `display_strip.py`, and `gauge.py`. `wifi.json`, `ap.json`, and `panel.json` are never published.

A git push does not update the gateway. A publish does not flash a panel that is not checking for updates.
