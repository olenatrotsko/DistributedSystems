import time
from threading import Event, Lock


class MockedTransport:
    def __init__(self):
        self._nodes = {}
        self._delays = {}
        self._reorder = {}                 
        self._lock = Lock()
        self.delivered = []

    def register(self, name, node):
        self._nodes[name] = node

    def set_delay(self, name, seconds):
        self._delays[name] = seconds

    def remove_delay(self, name):
        self._delays.pop(name, None)

    def reorder_messages(self, name, messages_count=2):
        """Hold the next N messages to `name`, then deliver them reversed (one-shot)."""
        self._reorder[name] = {"count": messages_count, "buffer": []}

    def send(self, name, msg_id, message):
        time.sleep(self._delays.get(name, 0))

        with self._lock:
            rule = self._reorder.get(name)
            if rule is None:
                return self._deliver(name, msg_id, message)
            entry = {"id": msg_id, "msg": message, "done": Event(), "ack": None}
            rule["buffer"].append(entry)
            batch = None
            if len(rule["buffer"]) >= rule["count"]:
                batch = sorted(rule["buffer"], key=lambda e: e["id"], reverse=True)
                del self._reorder[name]

        if batch:                                    # last arrival releases the batch
            for e in batch:
                e["ack"] = self._deliver(name, e["id"], e["msg"])
                e["done"].set()
        entry["done"].wait()
        return entry["ack"]

    def _deliver(self, name, msg_id, message):
        self.delivered.append((name, msg_id))
        return self._nodes[name].receive_message(msg_id, message)
