from tests.helpers import wait_until


def test_reordered_delivery_is_listed_in_correct_order(cluster):
    master, s1, s2, transport = cluster
    transport.reorder_messages("secondary-1", messages_count=2)

    assert master.append_message("m1", 1)
    assert master.append_message("m2", 1)

    expected = ["m1", "m2"]
    assert wait_until(lambda: s1.list_messages() == s2.list_messages() == expected)
    assert [i for n, i in transport.delivered if n == "secondary-1"] == [2, 1]
    assert master.list_messages() == expected
