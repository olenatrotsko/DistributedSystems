from concurrent.futures import ThreadPoolExecutor

from tests.helpers import wait_until


def test_inconsistency_then_eventual_consistency(cluster):
    master, s1, s2, transport = cluster
    transport.block("secondary-2")

    with ThreadPoolExecutor(max_workers=2) as clients:
        try:
            # W=1 and W=2 can finish while S2 remains blocked.
            assert clients.submit(master.append_message, "Msg1", 1).result(timeout=3)
            assert clients.submit(master.append_message, "Msg2", 2).result(timeout=3)

            msg3 = clients.submit(master.append_message, "Msg3", 3)
            assert transport.wait_for_send("secondary-2", 3)
            assert not msg3.done()

            # Another write can finish while the W=3 write is pending.
            assert clients.submit(master.append_message, "Msg4", 1).result(timeout=3)
            expected = ["Msg1", "Msg2", "Msg3", "Msg4"]
            assert master.list_messages() == expected
            assert wait_until(lambda: s1.list_messages() == expected)
            assert s2.list_messages() == []
        finally:
            transport.release("secondary-2")

        assert msg3.result(timeout=3)
        assert wait_until(lambda: s2.list_messages() == expected)
        assert s1.list_messages() == master.list_messages() == s2.list_messages()
