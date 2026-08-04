from shared.celery_app.tasks import interval_for_priority


def test_adaptive_intervals():
    assert interval_for_priority(1) == 30
    assert interval_for_priority(2) == 120
    assert interval_for_priority(3) == 600
    assert interval_for_priority(4) == 1800
    assert interval_for_priority(99) == 600


def test_priority_tiers_monotonic():
    values = [interval_for_priority(p) for p in (1, 2, 3, 4)]
    assert values == sorted(values)
    assert len(set(values)) == 4
