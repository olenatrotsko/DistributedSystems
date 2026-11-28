import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
import random
import threading
import time

from heartbeat import HeartbeatMonitor
from exceptions import QuorumUnavailableError
from secondary_node import NodeStatus, SecondaryNode
from shared.ack import Ack

logger = logging.getLogger("master.node")


class MasterNode:
    def __init__(self, transport, secondary_nodes, storage):
        self._transport = transport
        self._nodes = secondary_nodes
        self._storage = storage
        self._pending_messages = {
            node.node_id: {} for node in self._nodes
        }
        self._id_counter = 0
        self._lock = threading.Lock()
        self._heartbeat = HeartbeatMonitor(
            transport=transport,
            nodes=secondary_nodes,
            on_recovered=self.on_node_recovered,
        )

        self._heartbeat.start()

    @property
    def max_write_concern(self) -> int:
        return len(self._nodes) + 1          # secondaries + master

    def has_quorum(self) -> bool:
        total_nodes = len(self._nodes) + 1  # secondaries + master
        required = total_nodes // 2 + 1

        healthy_nodes = 1  # master

        healthy_nodes += sum(
            self._heartbeat.status(node.node_id) == NodeStatus.HEALTHY
            for node in self._nodes
        )

        return healthy_nodes >= required

    def _new_id(self) -> int:
        with self._lock:
            self._id_counter += 1
            return self._id_counter

    def _add_pending_message(self, node_id, message_id, message):
        with self._lock:
            self._pending_messages[node_id][message_id] = message

    def _remove_pending_message(self, node_id, message_id):
        with self._lock:
            self._pending_messages[node_id].pop(message_id, None)

    def _send_message_with_retry(
            self, 
            node: SecondaryNode, 
            message_id: int,
            message: str,
            base_delay: float = 5,
        ):

        attempt = 0

        while True:
            if self._heartbeat.status(node.node_id) != NodeStatus.HEALTHY:
                self._add_pending_message(node.node_id, message_id, message)
                logger.info(f"Node ({node.node_id}) is not healthy, message was not sent")
                return Ack(False, f"Node ({node.node_id}) status is unhealthy")

            ack = self._transport.send(node.node_id, message_id, message)

            if ack.status:
                return ack

            delay = min(base_delay * (2 ** attempt), 5.0)
            delay *= random.uniform(0.5, 1.5)
            time.sleep(delay)
            attempt += 1

    def _replicate_missing_messages(self, node_id):
        with self._lock:
            pending_messages = sorted(
                self._pending_messages[node_id].items()
            )

        if not pending_messages:
            return

        logger.info(f"Replicating {len(pending_messages)} pending messages to Node ({node_id})")

        for message_id, message in pending_messages:
            if self._heartbeat.status(node_id) != NodeStatus.HEALTHY:
                return

            try:
                ack = self._transport.send(
                    node_id,
                    message_id,
                    message,
                )

                if not ack.status:
                    return

                self._remove_pending_message(node_id, message_id)

                logger.info(
                    f"Message ({message_id}) successfully replicated to Node ({node_id})",
                )

            except Exception:
                logger.exception(
                    f"Replication of message ({message_id}) to Node ({node_id}) failed",
                )
                return

    def on_node_recovered(self, node_id):
        self._replicate_missing_messages(node_id)

    def list_messages(self) -> list[str]:
        return self._storage.list()

    def append_message(self, message: str, write_concern: int) -> bool:
        if not self.has_quorum():
            raise QuorumUnavailableError(
            "Cannot append message: quorum is unavailable"
        ) 

        if not 1 <= write_concern <= self.max_write_concern:
            raise ValueError(f"write_concern must be in [1, {self.max_write_concern}]")

        message_id = self._new_id()
        self._storage.append(message_id, message)
        logger.info(f"Message ID ({message_id}) stored locally (W={write_concern}): {message}")

        executor = ThreadPoolExecutor(max_workers=max(len(self._nodes), 1))
        try:
            futures = [
                executor.submit(self._send_message_with_retry, node, message_id, message)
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
