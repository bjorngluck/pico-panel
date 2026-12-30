# Conventions

- MicroPython on Pico 2 W.
- Constants live in `firmware/config.py`.
- No full framebuffer. Draw in bands and redraw only dirty regions.
- No per-pixel Python loops in hot paths. Use slice fills.
- Keep the 10 ms touch loop free of network and slow calls.
- New firmware modules must be listed in `flash.sh` and publish if those lists are explicit.
- Gateway is stdlib only.
- Secrets and site config live only in gitignored `gateway/deploy/local/`.
- Tests use pytest under `tests/` and assert behavior.
- Commit messages are one plain sentence.
- Docs live in `wiki/`.
