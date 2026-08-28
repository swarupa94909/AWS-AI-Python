"""
Create AWS clients using credentials already stored by the AWS CLI.

Run `aws configure` once on your machine. Boto3 then reads:
  - Access key and secret from ~/.aws/credentials (Windows: %USERPROFILE%\\.aws\\credentials)
  - Region from ~/.aws/config

This project never stores or prints secret keys.
"""

# Use the Windows certificate store so antivirus HTTPS scanning (Avast, etc.)
# does not break Boto3 with CERTIFICATE_VERIFY_FAILED.
import truststore

truststore.inject_into_ssl()

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, ProfileNotFound


def get_session():
    """Use the default AWS CLI profile (or AWS_PROFILE if set)."""
    return boto3.Session()


def get_ec2_client():
    return get_session().client("ec2")


def get_cost_explorer_client():
    # Cost Explorer API is served from us-east-1 for all accounts.
    return get_session().client("ce", region_name="us-east-1")


def verify_credentials():
    """
    Confirm AWS CLI credentials work by calling STS (identity only).
    Returns a short identity dict, or raises a clear error.
    """
    try:
        sts = get_session().client("sts")
        identity = sts.get_caller_identity()
        return {
            "account": identity.get("Account"),
            "arn": identity.get("Arn"),
        }
    except NoCredentialsError as exc:
        raise SystemExit(
            "No AWS credentials found.\n"
            "Install AWS CLI, then run:  aws configure\n"
            "Enter Access Key ID, Secret Access Key, and a default region (for example ap-south-1)."
        ) from exc
    except ProfileNotFound as exc:
        raise SystemExit(
            "The AWS profile named in AWS_PROFILE was not found.\n"
            "Check `aws configure list-profiles` or unset AWS_PROFILE."
        ) from exc
    except (ClientError, BotoCoreError) as exc:
        message = str(exc)
        extra = ""
        if "SSL" in message or "CERTIFICATE" in message:
            extra = (
                "\nThis is an SSL trust problem, not a wrong password.\n"
                "If it continues, turn off HTTPS/SSL scanning in antivirus (Avast/AVG),\n"
                "or set AWS_CA_BUNDLE to a PEM file that includes your antivirus CA."
            )
        raise SystemExit(
            f"Could not verify AWS credentials: {exc}\n"
            "Run `aws sts get-caller-identity` in the terminal to debug."
            f"{extra}"
        ) from exc
