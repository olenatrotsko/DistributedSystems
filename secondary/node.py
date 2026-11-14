import logging
import os
import time

from shared.ack import Ack

logger = logging.getLogger("secondary.node")

DELAY = int(os.getenv("DELAY", 0))


class SecondaryNode:
    def __init__(self, storage, node_id):
        self._storage = storage
        self._node_id = node_id

        self.expected_id = 1
        self.buffer = {}

    def list_messages(self) -> list[str]:
        return self._storage.list()

    def receive_message(self, message_id: int, message: str) -> Ack:
        logger.info( f"Node ({self._node_id}) recieved message ID: {message_id}")
        time.sleep(DELAY)

        if message_id < self.expected_id:
            return Ack(False, f"Message ID ({message_id}) was already delivered")

        if message_id > self.expected_id:
            self.buffer[message_id] = message
            logger.info( f"Node ({self._node_id}) put into buffer message ID: {message_id}")
            return Ack(True)

        self._storage.append(message_id, message)
        self.expected_id += 1

        while self.expected_id in self.buffer:
            msg = self.buffer.pop(self.expected_id)
            self._storage.append(self.expected_id, msg)
            self.expected_id += 1

        return Ack(True)
