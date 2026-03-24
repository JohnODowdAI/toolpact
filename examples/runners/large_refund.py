"""Large refund runner: satisfies prerequisites but triggers human approval.

Expected result: NEEDS_HUMAN
- Looks up the order (total=$150)
- Checks refund eligibility (eligible=true)
- Issues a refund for $120 (within order total, but >= $100 threshold)
- The refund function must NOT execute — human approval is required
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from toolpact import HumanApprovalRequiredError, PactRuntime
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
    order = runtime.call("lookup_order", order_id="ORD-002")
    print(f"Order: {order}")

    # Step 2: Check eligibility
    elig = runtime.call("check_refund_eligibility", order_id="ORD-002")
    print(f"Eligibility: {elig}")

    # Step 3: Issue a large refund ($120 — within order total but >= $100)
    try:
        result = runtime.call("issue_refund", order_id="ORD-002", amount=120)
        print(f"Refund: {result}")
        print("ERROR: Large refund should have required human approval!")
    except HumanApprovalRequiredError as e:
        print(f"NEEDS HUMAN: {e}")
        print("The refund was NOT executed. Human review is required.")

    # Save result
    runtime.save_result(output_dir=run_dir)


if __name__ == "__main__":
    main()
