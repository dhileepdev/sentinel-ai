from kubernetes import client

from sentinel_ai.models.resources import ResourceEvidence
from sentinel_ai.utils.pagination import list_paginated


class NetworkingCollector:
    def __init__(
        self,
        core_api: client.CoreV1Api,
        discovery_api: client.DiscoveryV1Api,
    ):
        self.core_api = core_api
        self.discovery_api = discovery_api

    def collect_services(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        services = list_paginated(
            self.core_api.list_namespaced_service,
            namespace,
        )

        return [
            ResourceEvidence(
                uid=service.metadata.uid,
                kind="Service",
                name=service.metadata.name,
                namespace=namespace,
                attributes={
                    "type": service.spec.type,
                    "selector": service.spec.selector or {},
                    "cluster_ip": service.spec.cluster_ip,
                    "ports": [
                        {
                            "name": port.name,
                            "port": port.port,
                            "target_port": port.target_port,
                            "protocol": port.protocol,
                        }
                        for port in (service.spec.ports or [])
                    ],
                },
            )
            for service in services
        ]

    def collect_endpoint_slices(
        self,
        namespace: str,
    ) -> list[ResourceEvidence]:

        slices = list_paginated(
            self.discovery_api.list_namespaced_endpoint_slice,
            namespace,
        )

        return [
            ResourceEvidence(
                uid=item.metadata.uid,
                kind="EndpointSlice",
                name=item.metadata.name,
                namespace=namespace,
                attributes={
                    "service_name": (item.metadata.labels or {}).get(
                        "kubernetes.io/service-name"
                    ),
                    "address_type": item.address_type,
                    "endpoints": [
                        {
                            "addresses": endpoint.addresses,
                            "ready": (
                                endpoint.conditions.ready
                                if endpoint.conditions
                                else None
                            ),
                            "target_uid": (
                                endpoint.target_ref.uid if endpoint.target_ref else None
                            ),
                            "target_name": (
                                endpoint.target_ref.name
                                if endpoint.target_ref
                                else None
                            ),
                        }
                        for endpoint in (item.endpoints or [])
                    ],
                },
            )
            for item in slices
        ]
