"""
Beginner CLI for EC2 start/stop/status and Cost Explorer spend.

Credentials come from the AWS CLI (`aws configure`). Nothing secret is stored here.
"""

import argparse
import sys

from aws_session import verify_credentials
from cost_tracker import get_ec2_costs
from ec2_manager import get_status, list_instances, start_instance, stop_instance


def print_identity(identity):
    print(f"Using AWS account {identity['account']}")
    print(f"Identity: {identity['arn']}")
    print()


def print_instance(info):
    name = f" ({info['name']})" if info.get("name") else ""
    print(f"Instance ID : {info['instance_id']}{name}")
    print(f"State       : {info['state']}")
    print(f"Type        : {info['instance_type']}")
    print(f"AZ          : {info['availability_zone']}")
    print(f"Public IP   : {info['public_ip']}")
    print(f"Private IP  : {info['private_ip']}")


def print_costs(report):
    print(f"EC2-related cost from {report['start']} to {report['end']}")
    print(f"Total           : {report['total']:.4f} {report['currency']}")
    print(f"Month to date   : {report['month_to_date']:.4f} {report['currency']}")
    print()
    if report["by_service"]:
        print("By service:")
        for service, amount in sorted(report["by_service"].items(), key=lambda item: -item[1]):
            print(f"  {service}: {amount:.4f} {report['currency']}")
    else:
        print("No EC2 charges in this period (or Cost Explorer has not ingested them yet).")
    print()
    print("Note: Cost Explorer data is usually delayed by about 24 hours.")


def prompt(text):
    try:
        return input(text).strip()
    except EOFError:
        return ""


def interactive_menu():
    identity = verify_credentials()
    print_identity(identity)

    while True:
        print("EC2 Automation")
        print("  1) List instances")
        print("  2) Check instance status")
        print("  3) Start instance")
        print("  4) Stop instance")
        print("  5) Show EC2 costs")
        print("  6) Exit")
        choice = prompt("Choose 1-6: ")

        if choice == "1":
            instances = list_instances()
            if not instances:
                print("No instances in this region.")
            else:
                for item in instances:
                    print_instance(item)
                    print("-" * 40)
        elif choice == "2":
            instance_id = prompt("Instance ID (i-...): ")
            print_instance(get_status(instance_id))
        elif choice == "3":
            instance_id = prompt("Instance ID to start (i-...): ")
            result = start_instance(instance_id)
            print(result["message"])
            print_instance(result)
        elif choice == "4":
            instance_id = prompt("Instance ID to stop (i-...): ")
            result = stop_instance(instance_id)
            print(result["message"])
            print_instance(result)
        elif choice == "5":
            days_text = prompt("How many days of history? [30]: ") or "30"
            try:
                days = int(days_text)
            except ValueError:
                print("Please enter a number.")
                continue
            print_costs(get_ec2_costs(days=days))
        elif choice == "6":
            print("Done.")
            break
        else:
            print("Please choose a number from 1 to 6.")
        print()


def build_parser():
    parser = argparse.ArgumentParser(
        description="Start, stop, and inspect EC2 instances; report EC2 cost via Cost Explorer."
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("menu", help="Interactive menu (default)")
    sub.add_parser("list", help="List instances in the default region")

    status = sub.add_parser("status", help="Show one instance")
    status.add_argument("--instance-id", required=True)

    start = sub.add_parser("start", help="Start one instance and wait until running")
    start.add_argument("--instance-id", required=True)

    stop = sub.add_parser("stop", help="Stop one instance and wait until stopped")
    stop.add_argument("--instance-id", required=True)

    cost = sub.add_parser("cost", help="Show EC2-related spend from Cost Explorer")
    cost.add_argument("--days", type=int, default=30, help="Lookback window (default 30)")

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command or args.command == "menu":
        interactive_menu()
        return 0

    identity = verify_credentials()
    print_identity(identity)

    if args.command == "list":
        instances = list_instances()
        if not instances:
            print("No instances in this region.")
        else:
            for item in instances:
                print_instance(item)
                print("-" * 40)
    elif args.command == "status":
        print_instance(get_status(args.instance_id))
    elif args.command == "start":
        result = start_instance(args.instance_id)
        print(result["message"])
        print_instance(result)
    elif args.command == "stop":
        result = stop_instance(args.instance_id)
        print(result["message"])
        print_instance(result)
    elif args.command == "cost":
        print_costs(get_ec2_costs(days=args.days))

    return 0


if __name__ == "__main__":
    sys.exit(main())
