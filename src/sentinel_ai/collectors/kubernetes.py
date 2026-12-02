from kubernetes import client, config

from sentinel_ai.collectors.workloads import extract_owners
from sentinel_ai.models.evidence import (
    ContainerEvidence,
    EventEvidence,
    IncidentEvidence,
    PodEvidence,
)
from sentinel_ai.utils.pagination import list_paginated


class KubernetesCollector:
    def __init__(
        self,
        context: str,
        api: client.CoreV1Api | None = None,
    ):
        self.context = context

        if api is not None:
            self.api = api
        else:
            self.api = client.CoreV1Api(
                api_client=config.new_client_from_config(context=context)
            )

    def collect_pods(
        self,
        namespace: str,
    ) -> list[PodEvidence]:

        pod_items = list_paginated(
            self.api.list_namespaced_pod,
            namespace,
        )

        pods = []

        for pod in pod_items:
            containers = []

            for status in pod.status.container_statuses or []:
                state = "Unknown"
                reason = None
                message = None

                if status.state:
                    if status.state.waiting:
                        state = "Waiting"
                        reason = status.state.waiting.reason
                        message = status.state.waiting.message

                    elif status.state.terminated:
                        state = "Terminated"
                        reason = status.state.terminated.reason
                        message = status.state.terminated.message

                    elif status.state.running:
                        state = "Running"

                last_termination = (
                    status.last_state.terminated if status.last_state else None
                )

                containers.append(
                    ContainerEvidence(
                        name=status.name,
                        image=status.image,
                        ready=status.ready,
                        restart_count=status.restart_count,
                        state=state,
                        reason=reason,
                        message=message,
                        last_termination_reason=(
                            last_termination.reason if last_termination else None
                        ),
                        last_exit_code=(
                            last_termination.exit_code if last_termination else None
                        ),
                    )
                )

            pods.append(
                PodEvidence(
                    name=pod.metadata.name,
                    namespace=namespace,
                    phase=pod.status.phase or "Unknown",
                    node_name=pod.spec.node_name,
                    containers=containers,
                    uid=pod.metadata.uid,
                    owners=extract_owners(pod.metadata),
                    labels=pod.metadata.labels or {},
                )
            )

        return pods

    def collect_events(
        self,
        namespace: str,
    ) -> list[EventEvidence]:

        event_items = list_paginated(
            self.api.list_namespaced_event,
            namespace,
        )

        return [
            EventEvidence(
                resource=(f"{event.involved_object.kind}/{event.involved_object.name}"),
                reason=event.reason or "Unknown",
                message=event.message or "",
                count=event.count or 1,
                event_type=event.type,
                resource_uid=event.involved_object.uid,
            )
            for event in event_items
        ]

    def collect(
        self,
        namespace: str,
    ) -> IncidentEvidence:

        return IncidentEvidence(
            cluster_context=self.context,
            namespace=namespace,
            pods=self.collect_pods(namespace),
            events=self.collect_events(namespace),
        )
