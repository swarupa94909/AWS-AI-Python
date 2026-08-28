"""
Report recent EC2-related spend using AWS Cost Explorer.

Requires the IAM permission ce:GetCostAndUsage on the same account
as your AWS CLI credentials. Cost data can lag by about 24 hours.
"""

from datetime import date, timedelta

from botocore.exceptions import ClientError

from aws_session import get_cost_explorer_client

# Cost Explorer service names that cover typical EC2 bills
# (compute hours, EBS volumes, data transfer billed as EC2-Other).
EC2_SERVICES = [
    "Amazon Elastic Compute Cloud - Compute",
    "EC2 - Other",
    "Amazon Elastic Compute Cloud",
]


def _month_start(day):
    return day.replace(day=1)


def get_ec2_costs(days=30):
    """
    Fetch UnblendedCost for EC2-related services over the last `days`.

    End date is exclusive in Cost Explorer, so we use tomorrow as End.
    """
    if days < 1 or days > 365:
        raise SystemExit("Days must be between 1 and 365.")

    end = date.today() + timedelta(days=1)
    start = date.today() - timedelta(days=days)

    client = get_cost_explorer_client()
    try:
        response = client.get_cost_and_usage(
            TimePeriod={
                "Start": start.isoformat(),
                "End": end.isoformat(),
            },
            Granularity="DAILY",
            Metrics=["UnblendedCost"],
            Filter={
                "Dimensions": {
                    "Key": "SERVICE",
                    "Values": EC2_SERVICES,
                    "MatchOptions": ["EQUALS"],
                }
            },
            GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
        )
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "")
        if error_code in ("AccessDeniedException", "UnauthorizedOperation"):
            raise SystemExit(
                "Cost Explorer access was denied.\n"
                "Attach IAM permission ce:GetCostAndUsage to your IAM user or role.\n"
                "Also enable Cost Explorer in the AWS Billing console if it is not on yet."
            ) from exc
        raise SystemExit(f"Failed to read Cost Explorer: {exc}") from exc

    by_service = {}
    daily_rows = []
    total = 0.0
    currency = "USD"

    for result in response.get("ResultsByTime", []):
        day = result.get("TimePeriod", {}).get("Start")
        day_total = 0.0
        for group in result.get("Groups", []):
            keys = group.get("Keys") or ["Unknown"]
            service = keys[0]
            amount_info = group.get("Metrics", {}).get("UnblendedCost", {})
            amount = float(amount_info.get("Amount") or 0)
            currency = amount_info.get("Unit") or currency
            by_service[service] = by_service.get(service, 0.0) + amount
            day_total += amount
        total += day_total
        daily_rows.append({"date": day, "amount": day_total})

    this_month_start = _month_start(date.today()).isoformat()
    month_to_date = sum(
        row["amount"] for row in daily_rows if row["date"] and row["date"] >= this_month_start
    )

    return {
        "start": start.isoformat(),
        "end": date.today().isoformat(),
        "currency": currency,
        "total": total,
        "month_to_date": month_to_date,
        "by_service": by_service,
        "daily": daily_rows,
    }
