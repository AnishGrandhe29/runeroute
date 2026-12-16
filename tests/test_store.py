import threading

import pytest

from runeroute.domain import Quest, Theme
from runeroute.store import QuestStore


def make_quest(title: str) -> Quest:
    return Quest(
        theme=Theme.FOREST,
        difficulty=1,
        difficulty_label="Novice",
        title=title,
        description="d",
        objectives=["o"],
        reward="r",
        recommended_party_level="1-3",
        estimated_duration="short",
        source="template",
    )


def test_empty_store_returns_no_quests():
    assert QuestStore().recent() == []


def test_recent_returns_last_five_newest_first():
    store = QuestStore()
    for i in range(8):
        store.add(make_quest(f"q{i}"))
    assert [q.title for q in store.recent()] == ["q7", "q6", "q5", "q4", "q3"]


def test_recent_with_fewer_than_limit_returns_all():
    store = QuestStore()
    store.add(make_quest("a"))
    store.add(make_quest("b"))
    assert [q.title for q in store.recent()] == ["b", "a"]


@pytest.mark.parametrize("limit, expected", [(0, 0), (-3, 0), (2, 2)])
def test_recent_respects_limit(limit, expected):
    store = QuestStore()
    for i in range(5):
        store.add(make_quest(str(i)))
    assert len(store.recent(limit)) == expected


def test_capacity_evicts_oldest_quests():
    store = QuestStore(capacity=5)
    for i in range(12):
        store.add(make_quest(str(i)))
    assert len(store) == 5
    assert store.recent()[-1].title == "7"


def test_rejects_capacity_smaller_than_recent_window():
    with pytest.raises(ValueError):
        QuestStore(capacity=2)


def test_concurrent_adds_are_not_lost():
    store = QuestStore(capacity=10_000)

    def worker():
        for _ in range(200):
            store.add(make_quest("x"))

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(store) == 2000
