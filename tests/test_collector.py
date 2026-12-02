from unittest.mock import Mock

from kubernetes import client

from sentinel_ai.collectors.kubernetes import (
    KubernetesCollector,
)


def test_empty_namespace():

    api = Mock(spec=client.CoreV1Api)

    api.list_namespaced_pod.return_value.items = []
    api.list_namespaced_event.return_value.items = []

    api.list_namespaced_pod.return_value.metadata = None

    api.list_namespaced_event.return_value.metadata = None

    collector = KubernetesCollector(
        context="test-cluster",
        api=api,
    )

    evidence = collector.collect("test-namespace")

    assert evidence.namespace == "test-namespace"
    assert evidence.cluster_context == "test-cluster"
    assert evidence.pods == []
    assert evidence.events == []

    api.list_namespaced_pod.assert_called_once_with(
        namespace="test-namespace",
        limit=100,
        _continue=None,
        _request_timeout=(5, 15),
    )


def test_image_pull_failure():

    api = Mock(spec=client.CoreV1Api)

    pod = client.V1Pod(
        metadata=client.V1ObjectMeta(name="payment-service"),
        spec=client.V1PodSpec(containers=[client.V1Container(name="payment")]),
        status=client.V1PodStatus(
            phase="Pending",
            container_statuses=[
                client.V1ContainerStatus(
                    name="payment",
                    image="nginx:invalid",
                    image_id="",
                    ready=False,
                    restart_count=0,
                    state=client.V1ContainerState(
                        waiting=client.V1ContainerStateWaiting(
                            reason="ImagePullBackOff",
                            message="Image pull failed",
                        )
                    ),
                )
            ],
        ),
    )

    api.list_namespaced_pod.return_value.items = [pod]

    api.list_namespaced_pod.return_value.metadata = None

    collector = KubernetesCollector(
        context="test-cluster",
        api=api,
    )

    evidence = collector.collect_pods("sentinel-lab")

    assert len(evidence) == 1

    container = evidence[0].containers[0]

    assert container.reason == "ImagePullBackOff"
    assert container.state == "Waiting"
    assert container.ready is False
