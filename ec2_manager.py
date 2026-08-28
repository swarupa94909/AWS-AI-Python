"""Start, stop, and describe Amazon EC2 instances."""

from botocore.exceptions import ClientError

from aws_session import get_ec2_client


def _format_instance(instance):
    """Turn one DescribeInstances item into a simple dict."""
    state = instance.get("State", {})
    tags = instance.get("Tags") or []
    name = next((t["Value"] for t in tags if t.get("Key") == "Name"), "")
    return {
        "instance_id": instance.get("InstanceId"),
        "name": name,
        "state": state.get("Name"),
        "instance_type": instance.get("InstanceType"),
        "availability_zone": instance.get("Placement", {}).get("AvailabilityZone"),
        "public_ip": instance.get("PublicIpAddress") or "n/a",
        "private_ip": instance.get("PrivateIpAddress") or "n/a",
    }


def list_instances():
    """Return every instance in the configured region."""
    client = get_ec2_client()
    paginator = client.get_paginator("describe_instances")
    results = []
    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                results.append(_format_instance(instance))
    return results


def get_status(instance_id):
    """Return current state and network details for one instance."""
    client = get_ec2_client()
    try:
        response = client.describe_instances(InstanceIds=[instance_id])
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "")
        if error_code == "InvalidInstanceID.NotFound":
            raise SystemExit(f"Instance not found: {instance_id}") from exc
        if error_code == "InvalidInstanceID.Malformed":
            raise SystemExit(
                f"'{instance_id}' is not a valid instance ID. Example: i-0abc123def4567890"
            ) from exc
        raise SystemExit(f"Failed to describe instance: {exc}") from exc

    reservations = response.get("Reservations") or []
    if not reservations or not reservations[0].get("Instances"):
        raise SystemExit(f"Instance not found: {instance_id}")

    return _format_instance(reservations[0]["Instances"][0])


def start_instance(instance_id):
    """Start a stopped instance. Safe to call if it is already running."""
    status = get_status(instance_id)
    state = status["state"]
    if state == "running":
        return {"action": "none", "message": "Instance is already running.", **status}
    if state == "pending":
        return {"action": "none", "message": "Instance is already starting.", **status}
    if state not in ("stopped", "stopping"):
        raise SystemExit(
            f"Cannot start instance while state is '{state}'. Wait until it is stopped."
        )

    client = get_ec2_client()
    try:
        client.start_instances(InstanceIds=[instance_id])
    except ClientError as exc:
        raise SystemExit(f"Failed to start instance: {exc}") from exc

    waiter = client.get_waiter("instance_running")
    waiter.wait(InstanceIds=[instance_id])
    return {"action": "started", "message": "Instance is now running.", **get_status(instance_id)}


def stop_instance(instance_id):
    """Stop a running instance. Safe to call if it is already stopped."""
    status = get_status(instance_id)
    state = status["state"]
    if state == "stopped":
        return {"action": "none", "message": "Instance is already stopped.", **status}
    if state == "stopping":
        return {"action": "none", "message": "Instance is already stopping.", **status}
    if state not in ("running", "pending"):
        raise SystemExit(
            f"Cannot stop instance while state is '{state}'. Wait until it is running."
        )

    client = get_ec2_client()
    try:
        client.stop_instances(InstanceIds=[instance_id])
    except ClientError as exc:
        raise SystemExit(f"Failed to stop instance: {exc}") from exc

    waiter = client.get_waiter("instance_stopped")
    waiter.wait(InstanceIds=[instance_id])
    return {"action": "stopped", "message": "Instance is now stopped.", **get_status(instance_id)}
