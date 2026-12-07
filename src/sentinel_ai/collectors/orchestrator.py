import logging
from collections.abc import Callable
from functools import partial
from typing import Any

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from urllib3.exceptions import HTTPError

from sentinel_ai.collectors.kubernetes import KubernetesCollector
from sentinel_ai.collectors.logs import LogCollector
from sentinel_ai.collectors.networking import NetworkingCollector
from sentinel_ai.collectors.resources import ResourceCollector
from sentinel_ai.collectors.workloads import WorkloadCollector
from sentinel_ai.models.evidence import IncidentEvidence
from sentinel_ai.models.resources import CollectionError
from sentinel_ai.utils.pagination import CollectionLimitExceeded
from sentinel_ai.utils.redaction import redact_payload

logger = logging.getLogger(__name__)


class EvidenceOrchestrator:
    def __init__(
        self,
        context: str,
        api_client: client.ApiClient | None = None,
    ):
        self.context = context

        self.api_client = (
            api_client
            if api_client is not None
            else config.new_client_from_config(context=context)
        )

        core_api = client.CoreV1Api(self.api_client)
        apps_api = client.AppsV1Api(self.api_client)

        discovery_api = client.DiscoveryV1Api(self.api_client)

        self.kubernetes = KubernetesCollector(
            context=context,
            api=core_api,
        )

        self.workloads = WorkloadCollector(apps_api)

        self.resources = ResourceCollector(core_api)

        self.networking = NetworkingCollector(
            core_api,
            discovery_api,
        )

        self.logs = LogCollector(core_api)

    def close(self):
        self.api_client.close()

    def _safe_collect(
        self,
        evidence: IncidentEvidence,
        source: str,
        operation: Callable[[], Any],
        default: Any,
    ) -> Any:

        try:
            return operation()

        except ApiException as exc:
            error = CollectionError(
                source=source,
                status_code=exc.status,
                message="Kubernetes API request failed",
            )

        except HTTPError:
            error = CollectionError(
                source=source,
                message="Kubernetes connection failed",
            )

        except CollectionLimitExceeded:
            error = CollectionError(
                source=source,
                message="Collection limit exceeded",
            )

        evidence.errors.append(error)
        evidence.partial = True

        logger.warning(
            "Collection failed: source=%s status=%s",
            source,
            error.status_code,
        )

        return default

    def collect(
        self,
        namespace: str,
        include_logs: bool = False,
        max_log_requests: int = 10,
    ) -> IncidentEvidence:

        if max_log_requests < 0:
            raise ValueError("max_log_requests must be non-negative")

        evidence = IncidentEvidence(
            cluster_context=self.context,
            namespace=namespace,
        )

        evidence.pods = self._safe_collect(
            evidence,
            "pods",
            lambda: self.kubernetes.collect_pods(namespace),
            [],
        )

        evidence.events = self._safe_collect(
            evidence,
            "events",
            lambda: self.kubernetes.collect_events(namespace),
            [],
        )

        operations = {
            "deployments": (self.workloads.collect_deployments),
            "replicasets": (self.workloads.collect_replicasets),
            "resourcequotas": (self.resources.collect_quotas),
            "limitranges": (self.resources.collect_limit_ranges),
            "services": (self.networking.collect_services),
            "endpointslices": (self.networking.collect_endpoint_slices),
        }

        for source, operation in operations.items():
            result = self._safe_collect(
                evidence,
                source,
                lambda op=operation: op(namespace),
                [],
            )

            evidence.resources.extend(result)

        if include_logs:
            self._collect_logs(
                evidence,
                max_log_requests,
            )

        sanitized = redact_payload(evidence.model_dump(mode="json"))

        return IncidentEvidence.model_validate(sanitized)

    def _collect_logs(
        self,
        evidence: IncidentEvidence,
        max_requests: int,
    ):

        requests = 0

        for pod in evidence.pods:
            for container in pod.containers:
                if container.ready and container.restart_count == 0:
                    continue

                modes = [False]

                if container.restart_count > 0:
                    modes.append(True)

                for previous in modes:
                    if requests >= max_requests:
                        evidence.partial = True

                        evidence.errors.append(
                            CollectionError(
                                source="logs",
                                message=("Log request budget exhausted"),
                            )
                        )

                        return

                    requests += 1

                    result = self._safe_collect(
                        evidence,
                        f"logs:{pod.name}:{container.name}",
                        partial(
                            self.logs.collect,
                            pod,
                            container.name,
                            previous=previous,
                        ),
                        None,
                    )

                    if result is not None:
                        evidence.logs.append(result)
