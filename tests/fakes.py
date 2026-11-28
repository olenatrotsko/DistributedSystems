from threading import Condition, Event, RLock

from shared.ack import Ack


class MockedTransport:
    def __init__(self):
        self._nodes = {}
        self._healthy = {}
        self._blocked = {}
        self._reorder = {}
        self._dropped = set()
        self._delayed_acks = set()
        self._lock = RLock()
        self._condition = Condition(self._lock)
        self.sent = []
        self.delivered = []

    def register(self, name, node):
        self._nodes[name] = node
        self._healthy[name] = True

    def heartbeat(self, name):
        return self._healthy[name]

    def set_healthy(self, name, healthy):
        self._healthy[name] = healthy

    def drop_messages(self, name):
        with self._lock:
            self._dropped.add(name)

    def remove_drop(self, name):
        with self._lock:
            self._dropped.discard(name)

    def delay_acknowledgements(self, name):
        """Simulate responses arriving after the sender's request timeout."""
        with self._lock:
            self._delayed_acks.add(name)

    def restore_acknowledgements(self, name):
        with self._lock:
            self._delayed_acks.discard(name)

    def block(self, name):
        with self._lock:
            self._blocked[name] = Event()

    def release(self, name):
        with self._lock:
            gate = self._blocked.pop(name, None)
            if gate is not None:
                gate.set()

    def wait_for_send(self, name, message_id, timeout=3):
        with self._condition:
            return self._condition.wait_for(
                lambda: (name, message_id) in self.sent, timeout
            )

    def reorder_messages(self, name, messages_count=2):
        """Hold the next N messages, then deliver them in descending ID order."""
        with self._lock:
            self._reorder[name] = {"count": messages_count, "buffer": []}

    def send(self, name, msg_id, message):
        with self._condition:
            self.sent.append((name, msg_id))
            gate = self._blocked.get(name)
            self._condition.notify_all()
        if gate is not None and not gate.wait(timeout=3):
            raise TimeoutError(f"Delivery to {name} was not released")

        with self._lock:
            if name in self._dropped:
                return Ack(False, "Message dropped")
            rule = self._reorder.get(name)
            if rule is None:
                return self._deliver(name, msg_id, message)
            entry = {"id": msg_id, "msg": message, "done": Event(), "ack": None}
            rule["buffer"].append(entry)
            if len(rule["buffer"]) >= rule["count"]:
                batch = sorted(rule["buffer"], key=lambda e: e["id"], reverse=True)
                del self._reorder[name]
                for item in batch:
                    item["ack"] = self._deliver(name, item["id"], item["msg"])
                    item["done"].set()
        if not entry["done"].wait(timeout=3):
            raise TimeoutError(f"Reordered batch for {name} was not completed")
        return entry["ack"]

    def _deliver(self, name, msg_id, message):
        self.delivered.append((name, msg_id))
        ack = self._nodes[name].receive_message(msg_id, message)
        if name in self._delayed_acks:
            return Ack(False, "Acknowledgement timed out after delivery")
        return ack

    def close(self):
        with self._lock:
            self._dropped.clear()
            self._delayed_acks.clear()
            for gate in self._blocked.values():
                gate.set()
            self._blocked.clear()
            for rule in self._reorder.values():
                for entry in rule["buffer"]:
                    entry["done"].set()
            self._reorder.clear()
