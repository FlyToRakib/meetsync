import asyncio

from meetsync.api.events import CLIENT_QUEUE_SIZE, EventBus
from meetsync.api.messages import ResyncRequired


def test_reconnecting_client_gets_only_missed_events() -> None:
    bus = EventBus()
    for _ in range(5):
        bus.publish(ResyncRequired())
    assert [event.seq for event in bus.since(3)] == [4, 5]
    assert bus.since(5) == []


def test_asks_for_resync_when_events_are_gone() -> None:
    bus = EventBus(history_size=2)
    for _ in range(5):
        bus.publish(ResyncRequired())
    assert [event.body.type for event in bus.since(1)] == ["resync_required"]
    # A restarted engine counts from zero, so the client can be ahead of it.
    assert [event.body.type for event in bus.since(99)] == ["resync_required"]


def test_stuck_client_does_not_block_others() -> None:
    async def scenario() -> None:
        bus = EventBus()
        stuck = bus.subscribe()
        for _ in range(CLIENT_QUEUE_SIZE + 1):
            bus.publish(ResyncRequired())
        assert stuck.overflowed.is_set()

    asyncio.run(scenario())
