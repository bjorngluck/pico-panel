"""DataSource used by the bridge to reach Home Assistant.

The panel never calls this with a target or a service name. It sends an
action id. The bridge looks that id up in its own allow-list.
"""

from __future__ import annotations


class DataSource:
    def subscribe(self, ids, cb):
        raise NotImplementedError

    def call(self, action_id):
        raise NotImplementedError

    def status(self):
        raise NotImplementedError
