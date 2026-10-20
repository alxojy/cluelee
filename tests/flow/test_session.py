from cluelee.flow.session import Session


def test_history_is_capped():
    s = Session(2)
    for a in ("a", "b", "c"):
        s.add(a)
    assert s.history() == ("b", "c")


def test_clear_and_blank_answers():
    s = Session(3)
    s.add("  ")
    assert s.history() == ()
    s.add("x")
    s.clear()
    assert s.history() == ()


def test_zero_turns_keeps_nothing():
    s = Session(0)
    s.add("x")
    assert s.history() == ()
