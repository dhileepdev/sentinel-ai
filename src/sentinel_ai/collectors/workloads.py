from kubernetes import client

from sentinel_ai.models.resources import (
    OwnerReference,
    ResourceEvidence,
)
from sentinel_ai.utils.pagination import list_paginated


def extract_owners(metadata) -> list[OwnerReference]:

    return [
        OwnerReference(
            uid=owner.uid,
            kind=owner.kind,
            name=owner.name,
            controller=bool(owner.controller),
        )
        for owner in (metadata.owner_references or [])
    ]


class WorkloadCollector:
    def __init__(self, api: client.AppsV1Api):
        self.api = api

    def collect_deployments(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        deployments = list_paginated(
            self.api.list_namespaced_deployment,
            namespace,
        )

        results = []

        for deployment in deployments:
            status = deployment.status
            spec = deployment.spec

            results.append(
                ResourceEvidence(
                    uid=deployment.metadata.uid,
                    kind="Deployment",
                    name=deployment.metadata.name,
                    namespace=namespace,
                    owners=extract_owners(deployment.metadata),
                    attributes={
                        "desired_replicas": spec.replicas,
                        "ready_replicas": (status.ready_replicas or 0),
                        "available_replicas": (status.available_replicas or 0),
                        "updated_replicas": (status.updated_replicas or 0),
                        "generation": (deployment.metadata.generation),
                        "observed_generation": (status.observed_generation),
                        "conditions": [
                            {
                                "type": condition.type,
                                "status": condition.status,
                                "reason": condition.reason,
                                "message": condition.message,
                            }
                            for condition in (status.conditions or [])
                        ],
                        "selector": (spec.selector.to_dict()),
                    },
                )
            )

        return results

    def collect_replicasets(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        replicasets = list_paginated(
            self.api.list_namespaced_replica_set,
            namespace,
        )

        return [
            ResourceEvidence(
                uid=rs.metadata.uid,
                kind="ReplicaSet",
                name=rs.metadata.name,
                namespace=namespace,
                owners=extract_owners(rs.metadata),
                attributes={
                    "desired_replicas": rs.spec.replicas,
                    "current_replicas": (rs.status.replicas or 0),
                    "ready_replicas": (rs.status.ready_replicas or 0),
                    "conditions": [
                        {
                            "type": condition.type,
                            "status": condition.status,
                            "reason": condition.reason,
                            "message": condition.message,
                        }
                        for condition in (rs.status.conditions or [])
                    ],
                },
            )
            for rs in replicasets
        ]
