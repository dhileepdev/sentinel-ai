from kubernetes import client

from sentinel_ai.models.resources import ResourceEvidence
from sentinel_ai.utils.pagination import list_paginated


class ResourceCollector:
    def __init__(self, api: client.CoreV1Api):
        self.api = api

    def collect_quotas(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        quotas = list_paginated(
            self.api.list_namespaced_resource_quota,
            namespace,
        )

        return [
            ResourceEvidence(
                uid=quota.metadata.uid,
                kind="ResourceQuota",
                name=quota.metadata.name,
                namespace=namespace,
                attributes={
                    "hard": quota.status.hard or {},
                    "used": quota.status.used or {},
                    "scopes": quota.spec.scopes or [],
                },
            )
            for quota in quotas
        ]

    def collect_limit_ranges(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        limit_ranges = list_paginated(
            self.api.list_namespaced_limit_range,
            namespace,
        )

        return [
            ResourceEvidence(
                uid=limit_range.metadata.uid,
                kind="LimitRange",
                name=limit_range.metadata.name,
                namespace=namespace,
                attributes={
                    "limits": [
                        {
                            "type": item.type,
                            "default": item.default,
                            "default_request": (item.default_request),
                            "min": item.min,
                            "max": item.max,
                            "max_limit_request_ratio": (item.max_limit_request_ratio),
                        }
                        for item in limit_range.spec.limits
                    ]
                },
            )
            for limit_range in limit_ranges
        ]
