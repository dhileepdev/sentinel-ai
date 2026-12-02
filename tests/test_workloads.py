from unittest.mock import Mock

import pytest
from kubernetes import client

from sentinel_ai.collectors.workloads import extract_owners
from sentinel_ai.utils.pagination import (
    CollectionLimitExceeded,
    list_paginated,
)


def test_extract_owner_references():

    metadata = client.V1ObjectMeta(
        owner_references=[
            client.V1OwnerReference(
                api_version="apps/v1",
                kind="Deployment",
                name="checkout",
                uid="deployment-uid",
                controller=True,
            )
        ]
    )

    owners = extract_owners(metadata)

    assert len(owners) == 1
    assert owners[0].kind == "Deployment"
    assert owners[0].uid == "deployment-uid"
    assert owners[0].controller is True


def test_paginated_collection():

    api = Mock()

    first = Mock()
    first.items = ["pod-1"]
    first.metadata._continue = "next-page"

    second = Mock()
    second.items = ["pod-2"]
    second.metadata._continue = None

    api.side_effect = [first, second]

    result = list_paginated(
        api,
        namespace="test",
        page_size=1,
    )

    assert result == ["pod-1", "pod-2"]
    assert api.call_count == 2

    assert api.call_args_list[1].kwargs["_continue"] == "next-page"


def test_collection_limit():

    api = Mock()

    response = Mock()
    response.items = ["pod-1"]
    response.metadata._continue = "next-page"

    api.return_value = response

    with pytest.raises(CollectionLimitExceeded):
        list_paginated(
            api,
            namespace="test",
            max_items=1,
        )
