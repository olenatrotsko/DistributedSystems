from concurrent.futures import ThreadPoolExecutor

from tests.helpers import wait_until


def test_delayed_secondaries(cluster):
    master, s1, s2, transport = cluster
    transport.block("secondary-1")
    transport.block("secondary-2")

    with ThreadPoolExecutor(max_workers=1) as clients:
        write = clients.submit(master.append_message, "m1", 3)
        try:
            assert transport.wait_for_send("secondary-1", 1)
            assert transport.wait_for_send("secondary-2", 1)
            assert not write.done()
            transport.release("secondary-1")
            assert wait_until(lambda: s1.list_messages() == ["m1"])
            assert not write.done()
        finally:
            transport.release("secondary-1")
            transport.release("secondary-2")
        assert write.result(timeout=3)

    assert master.list_messages() == s1.list_messages() == s2.list_messages() == ["m1"]
    assert master.append_message("m2", 3)
    assert master.list_messages() == s1.list_messages() == s2.list_messages() == ["m1", "m2"]
