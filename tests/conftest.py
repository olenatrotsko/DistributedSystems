from concurrent.futures import ThreadPoolExecutor

import pytest

from master.node import MasterNode
from secondary.node import SecondaryNode
from secondary_node import NodeStatus, SecondaryNode as SecondaryPeer
from shared.storage import MessageStorage
from tests.fakes import MockedTransport


@pytest.fixture
def cluster(monkeypatch):
    monkeypatch.setattr("secondary.node.DELAY", 0)
    # Health changes are driven explicitly so tests never race the monitor.
    monkeypatch.setattr("master.node.HeartbeatMonitor.start", lambda self: None)
    executors = []

    def executor_factory(*args, **kwargs):
        executor = ThreadPoolExecutor(*args, **kwargs)
        executors.append(executor)
        return executor

    monkeypatch.setattr("master.node.ThreadPoolExecutor", executor_factory)
    transport = MockedTransport()
    secondaries = [
        SecondaryNode(MessageStorage(), "secondary-1"),
        SecondaryNode(MessageStorage(), "secondary-2"),
    ]
    peers = []
    for index, secondary in enumerate(secondaries, start=1):
        name = f"secondary-{index}"
        transport.register(name, secondary)
        peers.append(SecondaryPeer(name, name, NodeStatus.HEALTHY))
    master = MasterNode(transport, peers, MessageStorage())
    try:
        yield master, *secondaries, transport
    finally:
        transport.close()
        master._heartbeat.stop()
        for executor in executors:
            executor.shutdown(wait=True)


@pytest.fixture
def retry_waits(cluster, monkeypatch):
    """Pause each real retry until the test allows its interval to elapse."""
    from queue import Queue
    from threading import Event
    from types import SimpleNamespace

    waits = Queue()
    gates = []

    def sleep(seconds):
        gate = Event()
        gates.append(gate)
        waits.put(gate)
        if not gate.wait(timeout=3):
            raise TimeoutError("Retry interval was not released by the test")

    # Replace only the master's time reference, leaving secondary sleeps alone.
    monkeypatch.setattr("master.node.time", SimpleNamespace(sleep=sleep))
    try:
        yield waits
    finally:
        cluster[3].close()
        for gate in gates:
            gate.set()
