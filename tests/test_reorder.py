from tests.helpers import wait_until


def test_reordered_delivery_is_listed_in_correct_order(cluster):
    master, s1, s2, transport = cluster
    transport.reorder_messages("secondary-1", messages_count=2)

    master.append_message("m1", 1)         # W=1 so the second append isn't blocked
    master.append_message("m2", 1)

    assert wait_until(lambda: len(s1.list_messages()) == 2)

    assert [i for n, i in transport.delivered if n == "secondary-1"] == [2, 1]
    assert s1.list_messages() == ["m1", "m2"]
