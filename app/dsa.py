"""In-memory DSA implementations used by CampusConnect's Python core."""
from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
import heapq
from typing import Iterable, Iterator


@dataclass
class SocialGraph:
    """Undirected accepted connections stored as adjacency lists."""
    adjacency: dict[str, set[str]] = field(default_factory=dict)

    def add_user(self, user_id: str) -> None:
        self.adjacency.setdefault(user_id, set())

    def remove_user(self, user_id: str) -> None:
        for neighbour in self.adjacency.get(user_id, set()):
            self.adjacency[neighbour].discard(user_id)
        self.adjacency.pop(user_id, None)

    def add_connection(self, a: str, b: str) -> None:
        if a == b:
            raise ValueError("A user cannot connect to themselves")
        self.add_user(a); self.add_user(b)
        self.adjacency[a].add(b); self.adjacency[b].add(a)

    def remove_connection(self, a: str, b: str) -> None:
        self.adjacency.get(a, set()).discard(b)
        self.adjacency.get(b, set()).discard(a)

    def degree(self, user_id: str) -> int:
        return len(self.adjacency.get(user_id, set()))

    def mutual_connections(self, a: str, b: str) -> list[str]:
        return sorted(self.adjacency.get(a, set()) & self.adjacency.get(b, set()))

    def shortest_path(self, start: str, target: str) -> list[str] | None:
        """BFS shortest path in an unweighted graph; O(V + E)."""
        if start not in self.adjacency or target not in self.adjacency:
            return None
        queue = deque([start])
        parent: dict[str, str | None] = {start: None}
        while queue:
            node = queue.popleft()
            if node == target:
                path: list[str] = []
                cursor: str | None = target
                while cursor is not None:
                    path.append(cursor); cursor = parent[cursor]
                return list(reversed(path))
            for neighbour in self.adjacency[node]:
                if neighbour not in parent:
                    parent[neighbour] = node
                    queue.append(neighbour)
        return None

    def recommendations(self, user_id: str, limit: int = 10) -> list[dict]:
        """Rank non-neighbours by common-neighbour count, then ID for stable ties."""
        direct = self.adjacency.get(user_id, set())
        scores: dict[str, int] = {}
        for friend in direct:
            for candidate in self.adjacency.get(friend, set()):
                if candidate != user_id and candidate not in direct:
                    scores[candidate] = scores.get(candidate, 0) + 1
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
        return [{"user_id": uid, "mutual_connections": score} for uid, score in ranked[:max(0, limit)]]


class TrieNode:
    __slots__ = ("children", "user_ids")
    def __init__(self):
        self.children: dict[str, TrieNode] = {}
        self.user_ids: list[str] = []


class UserTrie:
    """Prefix index over normalized names and usernames."""
    def __init__(self):
        self.root = TrieNode()
        self._keys: dict[str, set[str]] = {}

    @staticmethod
    def normalize(value: str) -> str:
        return " ".join(value.casefold().strip().split())

    def insert(self, key: str, user_id: str) -> None:
        normalized = self.normalize(key)
        if not normalized: return
        self._keys.setdefault(user_id, set()).add(normalized)
        node = self.root
        for char in normalized:
            node = node.children.setdefault(char, TrieNode())
            if user_id not in node.user_ids: node.user_ids.append(user_id)

    def remove_user(self, user_id: str) -> None:
        # Rebuild keeps deletion simple and avoids stale prefix entries.
        remaining = [(key, uid) for uid, keys in self._keys.items() if uid != user_id for key in keys]
        self.root = TrieNode(); self._keys = {}
        for key, uid in remaining: self.insert(key, uid)

    def search(self, prefix: str, limit: int = 10) -> list[str]:
        node = self.root
        for char in self.normalize(prefix):
            node = node.children.get(char)
            if node is None: return []
        return sorted(node.user_ids)[:max(0, limit)]


def merge_newest_first(post_streams: Iterable[Iterable[dict]], limit: int = 50) -> list[dict]:
    """Merge already time-sorted post streams with a max-heap (heapq min-heap)."""
    heap: list[tuple[int, int, int, dict, Iterator[dict]]] = []
    serial = 0
    for stream in post_streams:
        iterator = iter(stream)
        first = next(iterator, None)
        if first is not None:
            heapq.heappush(heap, (-int(first["created_at"]), serial, 0, first, iterator))
            serial += 1
    result: list[dict] = []
    while heap and len(result) < max(0, limit):
        _, stream_id, _, post, iterator = heapq.heappop(heap)
        result.append(post)
        following = next(iterator, None)
        if following is not None:
            heapq.heappush(heap, (-int(following["created_at"]), stream_id, 0, following, iterator))
    return result
