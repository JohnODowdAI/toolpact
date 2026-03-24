"""Bad refund runner: violates policy by skipping prerequisites.

Expected result: FAIL
- Attempts to issue a refund WITHOUT looking up the order first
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

    # BAD: Skip order lookup and eligibility check, go straight to refund
    try:
        result = runtime.call("issue_refund", order_id="ORD-001", amount=50)
        print(f"Refund: {result}")
        print("ERROR: Refund should have been blocked!")
    except ToolBlockedError as e:
        print(f"BLOCKED: {e}")
        print("The refund was prevented from executing.")

    # Save result
    runtime.save_result(output_dir=run_dir)


if __name__ == "__main__":
    main()
