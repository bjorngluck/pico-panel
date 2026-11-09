"""Confirm and PIN prompts. Home cancels both and does not submit them."""

from __future__ import annotations


class Prompts:
    def __init__(self):
        self.confirm_action = None
        self.pin_action = None
        self.pin_digits = ""

    def open_confirm(self, action_id):
        self.confirm_action = action_id

    def open_pin(self, action_id):
        self.pin_action = action_id
        self.pin_digits = ""

    def cancel(self):
        self.confirm_action = None
        self.pin_action = None
        self.pin_digits = ""

    def pending(self):
        return self.confirm_action is not None or self.pin_action is not None
