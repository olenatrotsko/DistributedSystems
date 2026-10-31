import pytest
from master.node import MasterNode
from secondary.node import SecondaryNode
from shared.storage import MessageStorage
from tests.fakes import MockedTransport

@pytest.fixture
def cluster():
    transport = MockedTransport()
    s1 = SecondaryNode(MessageStorage(), "secondary-1")
    s2 = SecondaryNode(MessageStorage(), "secondary-2")
    transport.register("secondary-1", s1)
    transport.register("secondary-2", s2)
    master = MasterNode(transport, ["secondary-1", "secondary-2"], MessageStorage())
    return master, s1, s2, transport