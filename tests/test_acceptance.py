import time
from threading import Thread
from tests.helpers import timed, wait_until

DELAY = 5


def test_inconsistency_then_eventual_consistency(cluster):
    master, s1, s2, transport = cluster
    transport.set_delay("secondary-2", DELAY)

    # Msg1 (W=1) and Msg2 (W=2) don't need the slow S2
    elapsed, ok = timed(master.append_message, "Msg1", 1)
    assert ok and elapsed < 0.5
    elapsed, ok = timed(master.append_message, "Msg2", 2)
    assert ok and elapsed < 0.5            # needs only S1

    # Msg3 (W=3) must wait for S2, so run it in its own thread
    msg3 = {}
    def send_msg3():
        msg3["elapsed"], msg3["ok"] = timed(master.append_message, "Msg3", 3)

    t = Thread(target=send_msg3)
    t.start()
    time.sleep(0.1)
    assert t.is_alive()                    # blocked by S2's delay

    # Msg4 (W=1) must not be blocked by the pending Msg3
    elapsed, ok = timed(master.append_message, "Msg4", 1)
    assert ok and elapsed < 0.5

    assert master.list_messages() == ["Msg1", "Msg2", "Msg3", "Msg4"]
    assert wait_until(lambda: s1.list_messages() == ["Msg1", "Msg2", "Msg3", "Msg4"])
    assert "Msg4" not in s2.list_messages()
    assert s2.list_messages() != master.list_messages()

