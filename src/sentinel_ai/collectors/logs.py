from kubernetes import client

from sentinel_ai.models.evidence import PodEvidence
from sentinel_ai.models.resources import LogEvidence
from sentinel_ai.utils.redaction import redact


class LogCollector:
    def __init__(
        self,
        api: client.CoreV1Api,
        tail_lines: int = 100,
        limit_bytes: int = 16384,
    ):
        self.api = api
        self.tail_lines = tail_lines
        self.limit_bytes = limit_bytes

    def collect(
        self,
        pod: PodEvidence,
        container: str,
        previous: bool = False,
    ) -> LogEvidence:

        content = self.api.read_namespaced_pod_log(
            name=pod.name,
            namespace=pod.namespace,
            container=container,
            previous=previous,
            tail_lines=self.tail_lines,
            limit_bytes=self.limit_bytes,
            timestamps=True,
            _request_timeout=(5, 15),
        )

        return LogEvidence(
            namespace=pod.namespace,
            pod=pod.name,
            container=container,
            previous=previous,
            content=redact(content),
        )
