from collections import defaultdict

from sentinel_ai.models.evidence import (
    EventEvidence,
    IncidentEvidence,
    PodEvidence,
)
from sentinel_ai.models.metrics import (
    MetricEvidence,
    MetricsEvidence,
)
from sentinel_ai.models.resources import (
    ResourceEvidence,
)


class DiagnosticContext:
    def __init__(
        self,
        incident: IncidentEvidence,
        metrics: MetricsEvidence | None = None,
    ):
        if metrics is not None and metrics.namespace != incident.namespace:
            raise ValueError("Kubernetes and metrics namespaces differ")

        self.incident = incident
        self.metrics = metrics

        self.resources_by_uid: dict[str, ResourceEvidence] = {}

        self.resources_by_kind: dict[str, list[ResourceEvidence]] = defaultdict(list)

        self.events_by_uid: dict[str, list[EventEvidence]] = defaultdict(list)

        self.pods_by_uid: dict[str, PodEvidence] = {}

        self.metrics_by_name: dict[str, MetricEvidence] = {}

        self.evidence_ids: set[str] = set()

        self._build_indexes()

    def _build_indexes(self) -> None:

        for resource in self.incident.resources:
            self.resources_by_kind[resource.kind].append(resource)

            self.evidence_ids.add(resource.evidence_id)

            if resource.uid:
                self.resources_by_uid[resource.uid] = resource

        for pod in self.incident.pods:
            self.evidence_ids.add(pod.evidence_id)

            if pod.uid:
                self.pods_by_uid[pod.uid] = pod

        for event in self.incident.events:
            self.evidence_ids.add(event.evidence_id)

            if event.resource_uid:
                self.events_by_uid[event.resource_uid].append(event)

        for log in self.incident.logs:
            self.evidence_ids.add(log.evidence_id)

        if self.metrics:
            for metric in self.metrics.metrics:
                self.metrics_by_name[metric.name] = metric

                self.evidence_ids.add(metric.evidence_id)

    def resources(
        self,
        kind: str,
    ) -> list[ResourceEvidence]:

        return self.resources_by_kind.get(
            kind,
            [],
        )

    def events_for(
        self,
        uid: str,
    ) -> list[EventEvidence]:

        return self.events_by_uid.get(
            uid,
            [],
        )

    def owner_chain(
        self,
        pod: PodEvidence,
    ) -> list[ResourceEvidence]:

        result = []
        owners = list(pod.owners)
        visited = set()

        while owners:
            owner = owners.pop()

            if not owner.controller:
                continue

            if owner.uid in visited:
                continue

            visited.add(owner.uid)

            resource = self.resources_by_uid.get(owner.uid)

            if resource is None:
                continue

            result.append(resource)

            owners.extend(resource.owners)

        return result

    def metric_value(
        self,
        name: str,
    ) -> float | None:

        metric = self.metrics_by_name.get(name)

        if metric is None:
            return None

        if len(metric.series) != 1:
            return None

        samples = metric.series[0].samples

        if not samples:
            return None

        latest = max(
            samples,
            key=lambda sample: sample.timestamp,
        )

        return latest.value

    def valid_evidence(
        self,
        evidence_ids: list[str],
    ) -> bool:

        return all(evidence_id in self.evidence_ids for evidence_id in evidence_ids)
