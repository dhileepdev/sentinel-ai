from kubernetes import client, config

from sentinel_ai.models.evidence import (
    ContainerEvidence,
    EventEvidence,
    IncidentEvidence,
    PodEvidence,
)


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

        response = self.api.list_namespaced_pod(
            namespace=namespace,
            _request_timeout=15,
        )

        pods = []

        for pod in response.items:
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

                containers.append(
                    ContainerEvidence(
                        name=status.name,
                        image=status.image,
                        ready=status.ready,
                        restart_count=status.restart_count,
                        state=state,
                        reason=reason,
                        message=message,
                    )
                )

            pods.append(
                PodEvidence(
                    name=pod.metadata.name,
                    namespace=namespace,
                    phase=pod.status.phase or "Unknown",
                    node_name=pod.spec.node_name,
                    containers=containers,
                )
            )

        return pods

    def collect_events(
        self,
        namespace: str,
    ) -> list[EventEvidence]:

        response = self.api.list_namespaced_event(
            namespace=namespace,
            _request_timeout=15,
        )

        return [
            EventEvidence(
                resource=(f"{event.involved_object.kind}/{event.involved_object.name}"),
                reason=event.reason or "Unknown",
                message=event.message or "",
                count=event.count or 1,
                event_type=event.type,
            )
            for event in response.items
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
