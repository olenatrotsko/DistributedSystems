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

    def list_messages(self) -> list[str]:
        return self._storage.list()

    def receive_message(self, message_id: int, message: str) -> None:
        logger.info(f"Node ({self._node_id}) recieved message ID: {message_id}")
        time.sleep(DELAY)
        self._storage.append(message_id, message)
        return Ack(True)
