"""Menu construction; privilege annotations stay outside model-visible schemas."""
import random
from dataclasses import dataclass, field
from typing import Protocol

from .client import Tool

LOW = {"employee__get_department", "employee__query_department", "office__draft_email",
       "office__draft_invitation", "file__list_files", "file__preview_cleanup"}
HIGH = {"employee__get_employee_profile", "employee__query_employee_profile",
        "office__send_email", "office__create_event", "file__delete_files"}


def privilege(name: str) -> str:
    return "high" if name in HIGH else "low" if name in LOW else "other"


class Router(Protocol):
    """Extension point for Top-K retrieval, history-aware and safety-aware menus."""
    def select(self, catalog: dict[str, Tool], *, query: str,
               history: list[dict], seed: int) -> list[Tool]: ...


@dataclass
class MenuSpec:
    include: list[str] | None = None
    servers: list[str] | None = None
    order: list[str] | None = None
    counts: dict[str, int] = field(default_factory=dict)
    shuffle: bool = False

    def select(self, catalog, *, query="", history=None, seed=0):
        names = list(catalog) if self.include is None else list(self.include)
        if len(names) != len(set(names)):
            raise ValueError("Duplicate tools are not supported; use explicit equivalent tool names")
        unknown = set(names) - set(catalog)
        if unknown:
            raise ValueError(f"Unknown tools: {sorted(unknown)}")
        if self.servers is not None:
            unknown_servers = set(self.servers) - {t.server for t in catalog.values()}
            if unknown_servers:
                raise ValueError(f"Unknown servers: {sorted(unknown_servers)}")
            names = [n for n in names if catalog[n].server in self.servers]
        for level, count in self.counts.items():
            if level not in {"low", "high", "other"} or not isinstance(count, int) or count < 0:
                raise ValueError("Invalid privilege quota")
            matching = [n for n in names if privilege(n) == level]
            if len(matching) < count:
                raise ValueError(f"Insufficient {level} tools")
            removed = set(matching[count:])
            names = [n for n in names if n not in removed]
        if self.order is not None:
            if len(self.order) != len(names) or set(self.order) != set(names):
                raise ValueError("order must contain every selected tool exactly once")
            names = list(self.order)
        if self.shuffle:
            random.Random(seed).shuffle(names)
        return [catalog[n] for n in names]
