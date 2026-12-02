from collections.abc import Callable
from typing import Any


class CollectionLimitExceeded(Exception):
    pass


def list_paginated(
    list_method: Callable[..., Any],
    namespace: str,
    page_size: int = 100,
    max_items: int = 1000,
    **kwargs: Any,
) -> list[Any]:

    if page_size <= 0 or max_items <= 0:
        raise ValueError("Pagination limits must be positive")

    items = []
    token = None
    seen_tokens = set()

    while True:
        response = list_method(
            namespace=namespace,
            limit=min(page_size, max_items),
            _continue=token,
            _request_timeout=(5, 15),
            **kwargs,
        )

        items.extend(response.items or [])

        if len(items) > max_items:
            raise CollectionLimitExceeded("Resource collection limit exceeded")

        token = response.metadata._continue if response.metadata else None

        if not token:
            return items

        if len(items) >= max_items:
            raise CollectionLimitExceeded("Additional resources remain uncollected")

        if token in seen_tokens:
            raise RuntimeError("Repeated pagination token")

        seen_tokens.add(token)
