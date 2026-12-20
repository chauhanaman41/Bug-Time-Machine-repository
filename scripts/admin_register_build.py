"""Admin-only DynamoDB registry seeding for authorized M3 deployment (Doc 17 §5, Doc 19 §12).

Never imported by Lambda handlers or source SDK. Run strictly from an operator workstation.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from btm.parameter_dictionary import build_demo_srpd, dictionary_sha256  # noqa: E402
from btm.privacy import load_policy_file  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Register fictional demo app, build, policy, and principal.")
    parser.add_argument("--profile", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--table-name", required=True)
    parser.add_argument("--image-digest", required=True, help="sha256:<64-hex> linux/amd64 manifest digest")
    parser.add_argument("--principal-arn", required=True)
    args = parser.parse_args()

    if not args.image_digest.startswith("sha256:") or len(args.image_digest) != 71:
        raise SystemExit("image-digest must be sha256:<64 lowercase hex>")

    import boto3

    policy = load_policy_file(ROOT / "policies" / "demo-policy.json")
    srpd = build_demo_srpd()
    srpd_sha = dictionary_sha256(srpd)

    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    table = session.resource("dynamodb").Table(args.table_name)

    items = [
        {
            "PK": f"APP#{policy.app_id}",
            "SK": "META",
            "status": "active",
            "uploader_roles": ["uploader"],
            "reader_roles": ["reader"],
            "reporter_roles": ["reporter"],
        },
        {
            "PK": f"APP#{policy.app_id}",
            "SK": f"BUILD#{args.image_digest}",
            "status": "active",
            "platform": "linux/amd64",
            "build_id": "demo_orders_v1",
        },
        {
            "PK": f"APP#{policy.app_id}",
            "SK": f"POLICY#{policy.policy_version}",
            "status": "active",
            "dictionary_id": srpd.dictionary_id,
            "dictionary_sha256": srpd_sha,
            "policy_sha256": policy.digest_sha256,
        },
        {
            "PK": f"PRINCIPAL#{args.principal_arn}",
            "SK": "META",
            "status": "active",
            "allowed_apps": [policy.app_id],
            "roles": ["uploader", "reader", "reporter"],
        },
    ]
    for item in items:
        table.put_item(Item=item)
    print(f"Registered {len(items)} admin items in {args.table_name} (dictionary_sha256={srpd_sha[:12]}...)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
