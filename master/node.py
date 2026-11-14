import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

logger = logging.getLogger("master.node")


class MasterNode:
    def __init__(self, transport, nodes, storage):
        self._transport = transport
        self._nodes = list(nodes)
        self._storage = storage
        self._id_counter = 0
        self._lock = threading.Lock()

    @property
    def max_write_concern(self) -> int:
        return len(self._nodes) + 1          # master + secondaries

    def _new_id(self) -> int:
        with self._lock:
            self._id_counter += 1
            return self._id_counter

    def list_messages(self) -> list[str]:
        return self._storage.list()

    def append_message(self, message: str, write_concern: int) -> bool:
        if not 1 <= write_concern <= self.max_write_concern:
            raise ValueError(f"write_concern must be in [1, {self.max_write_concern}]")

        message_id = self._new_id()
        self._storage.append(message_id, message)
        logger.info(f"Message ID ({message_id}) stored locally (W={write_concern}): {message}")

        executor = ThreadPoolExecutor(max_workers=max(len(self._nodes), 1))
        try:
            futures = [
                executor.submit(self._transport.send, node, message_id, message)
                for node in self._nodes
            ]

            required_acks = write_concern - 1          # master counts as one
            if required_acks == 0:
                return True

            successful_acks = 0
            for future in as_completed(futures):
                try:
                    ack = future.result()
                except Exception:
                    logger.exception(f"Message ID ({message_id}): send raised")
                    continue

                if ack.status:
                    successful_acks += 1
                    if successful_acks >= required_acks:
                        logger.info(f"Message ID ({message_id}): W={write_concern} satisfied")
                        return True

            logger.error(f"Message ID ({message_id}): only {successful_acks + 1}/{write_concern} acks")
            return False
        finally:
            executor.shutdown(wait=False)
