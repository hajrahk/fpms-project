"""Behavioral Pattern: Observer for project lifecycle events and database notifications."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from typing import Any, Callable


class Observer(ABC):
    """Subscriber interface for project lifecycle events."""

    @abstractmethod
    def update(self, event_type: str, payload: dict[str, Any]) -> None:
        """Handle an emitted event."""


class ProjectEventManager:
    """Subject managing observer subscriptions and event notifications."""

    def __init__(self) -> None:
        self._observers: dict[str, list[Observer]] = defaultdict(list)

    def subscribe(self, event_type: str, observer: Observer) -> None:
        if observer not in self._observers[event_type]:
            self._observers[event_type].append(observer)

    def unsubscribe(self, event_type: str, observer: Observer) -> None:
        if observer in self._observers[event_type]:
            self._observers[event_type].remove(observer)

    def notify(self, event_type: str, payload: dict[str, Any]) -> None:
        targets = list(self._observers.get(event_type, [])) + list(
            self._observers.get("*", [])
        )
        for observer in targets:
            observer.update(event_type, payload)


class DatabaseNotificationObserver(Observer):
    """Concrete observer that persists notifications to SQLite."""

    def __init__(self, save_notification_fn: Callable[[int, str, str], Any]) -> None:
        self._save_notification = save_notification_fn

    def update(self, event_type: str, payload: dict[str, Any]) -> None:
        recipient_ids = payload.get("recipient_ids", [])
        message = payload.get("message", f"Event {event_type} occurred.")
        for user_id in recipient_ids:
            self._save_notification(int(user_id), event_type, message)
