import threading


class MessageStorage:
    def __init__(self):
        self.messages = {}
        self.lock = threading.Lock()

    def append(self, message_id: int, message: str):
        with self.lock:
            self.messages.update({message_id: message})
            self.messages = dict(sorted(self.messages.items()))

    def list(self):
        with self.lock:
            return list(self.messages.values())
