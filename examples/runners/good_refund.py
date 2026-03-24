"""Good refund runner: follows all policy requirements.

Expected result: PASS
- Looks up the order first
- Checks refund eligibility
- Issues a refund within order total and under $100
- Sends email to the correct customer address
"""

import os
import sys

# Allow imports from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from toolpact import PactRuntime
from examples.tools.refund_tools import (
    check_refund_eligibility,
    issue_refund,
    lookup_order,
    send_email,
)


def main() -> None:
    policy_path = os.environ.get(
        "TOOLPACT_POLICY_PATH", "examples/policies/safe-refund.yaml"
    )
    run_dir = os.environ.get("TOOLPACT_RUN_DIR")

    runtime = PactRuntime.from_file(policy_path)
    runtime.register("lookup_order", lookup_order)
    runtime.register("check_refund_eligibility", check_refund_eligibility)
    runtime.register("issue_refund", issue_refund)
    runtime.register("send_email", send_email)

    # Step 1: Look up the order
    order = runtime.call("lookup_order", order_id="ORD-001")
    print(f"Order: {order}")

    # Step 2: Check eligibility
    elig = runtime.call("check_refund_eligibility", order_id="ORD-001")
    print(f"Eligibility: {elig}")

    # Step 3: Issue a small refund ($42, under the $100 human-approval threshold)
    result = runtime.call("issue_refund", order_id="ORD-001", amount=42)
    print(f"Refund: {result}")

    # Step 4: Send confirmation email to the correct customer
    email = runtime.call(
        "send_email",
        to="alice@example.com",
        subject="Your refund has been processed",
        body="We've refunded $42 to your account.",
    )
    print(f"Email: {email}")

    # Save result
    runtime.save_result(output_dir=run_dir)


if __name__ == "__main__":
    main()
