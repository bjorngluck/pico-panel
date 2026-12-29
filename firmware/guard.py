# Boot guard. This module does not import main. A normal boot does not draw.

holds = []


def boot(root="/"):
    """Boot-time hook. A failure is contained so the panel still starts."""
    try:
        note(root)
        holds[:] = held()
    except Exception:
        return


def note(root="/"):
    """Count this boot on flash. A write error is ignored."""
    import os
    try:
        os.listdir(root)
    except OSError:
        return 0
    slash = "" if root.endswith("/") else "/"
    path = root + slash + "boots.txt"
    count = 0
    try:
        handle = open(path)
        try:
            raw = handle.read().strip()
        finally:
            handle.close()
        if raw:
            count = int(raw)
    except (OSError, ValueError):
        count = 0
    if count < 0:
        count = 0
    count += 1
    handle = open(path, "w")
    try:
        handle.write("%d\n" % count)
    finally:
        handle.close()
    return count


def held():
    """The panel has no e-reader buttons. Nothing is held at boot."""
    return []


def revert(root="/"):
    """Placeholder. A later change restores the previous firmware."""
    del root
    return False


def line(text):
    """One line of text on the ILI9488. A draw error is raised."""
    try:
        import setup_ap
    except ImportError:
        from firmware import setup_ap
    setup_ap._show([text if isinstance(text, str) else ""])
    return True
