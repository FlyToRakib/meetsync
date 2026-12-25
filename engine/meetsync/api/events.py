"""Ordered live events, with a short history for reconnecting clients."""

import asyncio
from collections import deque

from meetsync.api.messages import Event, EventBody, ResyncRequired

HISTORY_SIZE = 1000
CLIENT_QUEUE_SIZE = 200


class Subscription:
    def __init__(self) -> None:
        self.queue: asyncio.Queue[Event] = asyncio.Queue(CLIENT_QUEUE_SIZE)
        self.overflowed = asyncio.Event()


class EventBus:
    """Use from the engine's event loop only."""

    def __init__(self, history_size: int = HISTORY_SIZE) -> None:
        self._seq = 0
        self._history: deque[Event] = deque(maxlen=history_size)
        self._subscriptions: set[Subscription] = set()

    def publish(self, body: EventBody) -> Event:
        self._seq += 1
        event = Event(seq=self._seq, body=body)
        self._history.append(event)
        for subscription in self._subscriptions:
            try:
                subscription.queue.put_nowait(event)
            except asyncio.QueueFull:
                # A stuck client reconnects and catches up; it must not slow the others.
                subscription.overflowed.set()
        return event

    def subscribe(self) -> Subscription:
        subscription = Subscription()
        self._subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: Subscription) -> None:
        self._subscriptions.discard(subscription)

    def since(self, last_seq: int) -> list[Event]:
        """Events after `last_seq`, or a resync request if some are gone."""
        oldest = self._history[0].seq if self._history else self._seq + 1
        if last_seq > self._seq or last_seq < oldest - 1:
            return [Event(seq=self._seq, body=ResyncRequired())]
        return [event for event in self._history if event.seq > last_seq]
