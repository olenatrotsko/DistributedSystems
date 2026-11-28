import logging
import threading

from secondary_node import NodeStatus, SecondaryNode

logger = logging.getLogger(__name__)


class HeartbeatMonitor:
    def __init__(
        self,
        transport,
        nodes: list[SecondaryNode],
        on_recovered,
        interval: float = 3.0,
        failure_threshold: int = 3,
    ):
        self._transport = transport
        self._nodes = nodes
        self._on_recovered = on_recovered
        self._interval = interval
        self._failure_threshold = failure_threshold

        self._failures = {
            node.node_id: 0 for node in nodes
        }

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None

    def _check_node(self, node: SecondaryNode) -> None:
        try:
            healthy = self._transport.heartbeat(node.node_id)
        except Exception:
            logger.exception(f"Heartbeat check failed for node ({node.node_id})")
            healthy = False

        recovered = False

        with self._lock:
            previous_status = node.status

            if healthy:
                self._failures[node.node_id] = 0
                node.status = NodeStatus.HEALTHY

                recovered = previous_status in (
                    NodeStatus.UNHEALTHY,
                    NodeStatus.UNKNOWN,
                )

            else:
                self._failures[node.node_id] += 1

                if self._failures[node.node_id] >= self._failure_threshold:
                    node.status = NodeStatus.UNHEALTHY
                else:
                    node.status = NodeStatus.SUSPECTED

            if previous_status != node.status:
                logger.info(
                    f"Node ({node.node_id}) status changed: {previous_status.value} -> {node.status.value}",
                )

        if recovered:
            self._on_recovered(node.node_id)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            for node in self._nodes:
                if self._stop_event.is_set():
                    break

                self._check_node(node)

            self._stop_event.wait(self._interval)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()

        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name="heartbeat-monitor",
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

        if self._thread:
            self._thread.join()

    def status(self, node_id: str) -> NodeStatus:
        with self._lock:
            for node in self._nodes:
                if node.node_id == node_id:
                    return node.status
            return NodeStatus.UNKNOWN
