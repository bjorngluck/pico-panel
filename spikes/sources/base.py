"""DataSource contract for the panel."""

from __future__ import annotations


class DataSource:
    """subscribe(ids, cb), call(action_id), status(). No other call arguments."""

    def subscribe(self, ids, cb):
        raise NotImplementedError

    def call(self, action_id):
        raise NotImplementedError

    def status(self):
        raise NotImplementedError
