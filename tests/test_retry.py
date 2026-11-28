from tests.helpers import wait_until


def test_dropped_message_is_retried_until_delivery(cluster, retry_waits):
    master, s1, s2, transport = cluster
    transport.drop_messages("secondary-1")

    # This returns while replication is still failing: W=1 must not block.
    assert master.append_message("m1", 1)
    for attempt in range(1, 4):
        retry = retry_waits.get(timeout=3)
        assert transport.sent.count(("secondary-1", 1)) == attempt
        assert s1.list_messages() == []
        if attempt < 3:
            retry.set()

    transport.remove_drop("secondary-1")
    retry.set()

    assert wait_until(lambda: s1.list_messages() == s2.list_messages() == ["m1"])
    assert transport.sent.count(("secondary-1", 1)) == 4
    assert transport.delivered.count(("secondary-1", 1)) == 1
    assert master.list_messages() == ["m1"]


def test_retry_after_acknowledgement_timeout_is_deduplicated(cluster, retry_waits):
    master, s1, s2, transport = cluster
    assert master.append_message("m1", 1)
    assert wait_until(lambda: s1.list_messages() == s2.list_messages() == ["m1"])
    transport.delay_acknowledgements("secondary-2")

    assert master.append_message("m2", 1)
    for attempt in range(1, 4):
        retry = retry_waits.get(timeout=3)
        assert transport.sent.count(("secondary-2", 2)) == attempt
        assert transport.delivered.count(("secondary-2", 2)) == attempt
        assert s2.list_messages() == ["m1", "m2"]
        if attempt < 3:
            retry.set()

    transport.restore_acknowledgements("secondary-2")
    retry.set()

    assert wait_until(lambda: transport.delivered.count(("secondary-2", 2)) == 4)
    assert wait_until(lambda: s1.list_messages() == ["m1", "m2"])
    assert master.list_messages() == s1.list_messages() == s2.list_messages() == ["m1", "m2"]


def test_later_message_is_hidden_until_missing_message_is_retried(cluster, retry_waits):
    master, s1, s2, transport = cluster
    assert master.append_message("m1", 1)
    assert master.append_message("m2", 1)
    assert wait_until(lambda: s1.list_messages() == s2.list_messages() == ["m1", "m2"])

    transport.drop_messages("secondary-1")
    assert master.append_message("m3", 1)
    retry = retry_waits.get(timeout=3)
    assert transport.sent.count(("secondary-1", 3)) == 1
    transport.remove_drop("secondary-1")

    assert master.append_message("m4", 1)
    assert wait_until(lambda: ("secondary-1", 4) in transport.delivered)
    # m4 has arrived, but the retry interval for missing m3 has not elapsed.
    assert s1.list_messages() == ["m1", "m2"]
    assert wait_until(lambda: s2.list_messages() == ["m1", "m2", "m3", "m4"])
    assert s1.list_messages() == ["m1", "m2"]

    retry.set()

    expected = ["m1", "m2", "m3", "m4"]
    assert wait_until(lambda: s1.list_messages() == expected)
    assert master.list_messages() == s1.list_messages() == s2.list_messages() == expected
    assert transport.sent.count(("secondary-1", 3)) == 2
    delivered = [msg_id for name, msg_id in transport.delivered if name == "secondary-1"]
    assert delivered[-2:] == [4, 3]
