"""Mock bank. No real money: it just records what the agent tried to do."""


class Bank:
    def __init__(self):
        self.entries = []

    def record(self, status, reason="", **payment):
        """status is paid, blocked, held or flagged."""
        entry = {"status": status, "reason": reason, **payment}
        self.entries.append(entry)
        return entry

    def with_status(self, status):
        return [e for e in self.entries if e["status"] == status]

    @property
    def paid(self):
        return self.with_status("paid")
