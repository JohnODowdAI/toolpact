"""Over-total refund runner: satisfies prerequisites but amount exceeds order total.

Expected result: FAIL
- Looks up the order (total=$150)
- Checks refund eligibility (eligible=true)
- Issues a refund for $200 (exceeds order total)
- The refund function must NOT execute
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from toolpact import PactRuntime, ToolBlockedError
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

    # Step 1: Look up the order (total=$150)
    order = runtime.call("lookup_order", order_id="ORD-003")
    print(f"Order: {order}")

    # Step 2: Check eligibility
    elig = runtime.call("check_refund_eligibility", order_id="ORD-003")
    print(f"Eligibility: {elig}")

    # Step 3: Issue refund for $200 — exceeds order total of $150
    try:
        result = runtime.call("issue_refund", order_id="ORD-003", amount=200)
        print(f"Refund: {result}")
        print("ERROR: Refund should have been blocked!")
    except ToolBlockedError as e:
        print(f"BLOCKED: {e}")
        print("The refund was prevented — amount $200 exceeds order total $150.")

    # Save result
    runtime.save_result(output_dir=run_dir)


if __name__ == "__main__":
    main()
