"""Narrow AWS DynamoDB single-table adapter with fencing and transactions (Doc 19 §§12-13)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def _from_ddb(value: Any) -> Any:
    """Convert DynamoDB Decimal numbers back to exact Python int/float."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, list):
        return [_from_ddb(x) for x in value]
    if isinstance(value, dict):
        return {str(k): _from_ddb(v) for k, v in value.items()}
    return value


class DynamoDBMetadataStore:
    """Single-table DynamoDB adapter (`PK`, `SK`, sparse `GSI1`, TTL `expires_at`)."""

    def __init__(self, table: Any, client: Any | None = None, table_name: str = "") -> None:
        self._table = table
        self._client = client or table.meta.client
        self._table_name = table_name or table.name

    def get_item(self, pk: str, sk: str) -> dict[str, Any] | None:
        resp = self._table.get_item(Key={"PK": pk, "SK": sk}, ConsistentRead=True)
        item = resp.get("Item")
        if item is None:
            return None
        converted: dict[str, Any] = _from_ddb(item)
        return converted

    def put_incident_pending(self, item: dict[str, Any]) -> bool:
        try:
            self._table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
            )
            return True
        except Exception as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def steal_expired_pending_lease(
        self,
        *,
        incident_id: str,
        expected_state_version: int,
        expected_lease_token: str,
        expected_submission_sha256: str,
        new_lease_token: str,
        new_lease_until_epoch: int,
        now_epoch: int,
    ) -> bool:
        try:
            self._table.update_item(
                Key={"PK": f"INCIDENT#{incident_id}", "SK": "META"},
                ConditionExpression=(
                    "#st = :pending AND state_version = :ver AND lease_token = :old_tok "
                    "AND submission_sha256 = :sub AND lease_until_epoch < :now "
                    "AND expires_at > :now"
                ),
                UpdateExpression=(
                    "SET lease_token = :new_tok, lease_until_epoch = :new_exp, "
                    "state_version = :next_ver"
                ),
                ExpressionAttributeNames={"#st": "status"},
                ExpressionAttributeValues={
                    ":pending": "PENDING",
                    ":ver": expected_state_version,
                    ":old_tok": expected_lease_token,
                    ":sub": expected_submission_sha256,
                    ":now": now_epoch,
                    ":new_tok": new_lease_token,
                    ":new_exp": new_lease_until_epoch,
                    ":next_ver": expected_state_version + 1,
                },
            )
            return True
        except Exception as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def finalize_incident_available(
        self,
        *,
        incident_id: str,
        expected_submission_sha256: str,
        expected_lease_token: str,
        expected_state_version: int,
        now_epoch: int,
        updates: dict[str, Any],
    ) -> bool:
        names = {"#st": "status"}
        values: dict[str, Any] = {
            ":pending": "PENDING",
            ":sub": expected_submission_sha256,
            ":lease": expected_lease_token,
            ":ver": expected_state_version,
            ":now": now_epoch,
        }
        set_parts: list[str] = []
        for idx, (k, v) in enumerate(updates.items()):
            placeholder = f":u{idx}"
            if k == "status":
                set_parts.append(f"#st = {placeholder}")
            else:
                name_key = f"#n{idx}"
                names[name_key] = k
                set_parts.append(f"{name_key} = {placeholder}")
            values[placeholder] = v
        try:
            self._table.update_item(
                Key={"PK": f"INCIDENT#{incident_id}", "SK": "META"},
                ConditionExpression=(
                    "#st = :pending AND submission_sha256 = :sub AND lease_token = :lease "
                    "AND state_version = :ver AND lease_until_epoch > :now AND expires_at > :now"
                ),
                UpdateExpression="SET " + ", ".join(set_parts),
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
            )
            return True
        except Exception as exc:
            if _is_conditional_failure(exc):
                return False
            raise

    def query_incidents_gsi1(
        self,
        *,
        app_id: str,
        limit: int,
        start_key: dict[str, str] | None,
    ) -> tuple[list[dict[str, Any]], dict[str, str] | None]:
        kwargs: dict[str, Any] = {
            "IndexName": "GSI1",
            "KeyConditionExpression": "GSI1PK = :pk",
            "ExpressionAttributeValues": {":pk": f"APP#{app_id}"},
            "ScanIndexForward": False,
            "Limit": limit,
        }
        if start_key is not None:
            kwargs["ExclusiveStartKey"] = start_key
        resp = self._table.query(**kwargs)
        items = [_from_ddb(x) for x in resp.get("Items", [])]
        last = resp.get("LastEvaluatedKey")
        return items, ({str(k): str(v) for k, v in last.items()} if last else None)

    def query_replays(
        self,
        *,
        incident_id: str,
        limit: int,
        start_sk: str | None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        kwargs: dict[str, Any] = {
            "KeyConditionExpression": "PK = :pk AND begins_with(SK, :prefix)",
            "ExpressionAttributeValues": {
                ":pk": f"INCIDENT#{incident_id}",
                ":prefix": "REPLAY#",
            },
            "ConsistentRead": True,
            "Limit": limit,
        }
        if start_sk is not None:
            kwargs["ExclusiveStartKey"] = {"PK": f"INCIDENT#{incident_id}", "SK": start_sk}
        resp = self._table.query(**kwargs)
        items = [_from_ddb(x) for x in resp.get("Items", [])]
        last = resp.get("LastEvaluatedKey")
        return items, (str(last["SK"]) if last else None)

    def transact_put_replay_report(
        self,
        *,
        incident_id: str,
        replay_id: str,
        now_epoch: int,
        max_reports: int,
        report_item: dict[str, Any],
    ) -> bool:
        try:
            from boto3.dynamodb.types import TypeSerializer

            ser = TypeSerializer()
            ddb_item = {k: ser.serialize(v) for k, v in report_item.items()}
            self._client.transact_write_items(
                TransactItems=[
                    {
                        "Update": {
                            "TableName": self._table_name,
                            "Key": {
                                "PK": {"S": f"INCIDENT#{incident_id}"},
                                "SK": {"S": "META"},
                            },
                            "ConditionExpression": (
                                "#st = :avail AND expires_at > :now AND "
                                "(attribute_not_exists(replay_count) OR replay_count < :cap)"
                            ),
                            "UpdateExpression": (
                                "SET replay_count = if_not_exists(replay_count, :zero) + :one"
                            ),
                            "ExpressionAttributeNames": {"#st": "status"},
                            "ExpressionAttributeValues": {
                                ":avail": {"S": "AVAILABLE"},
                                ":now": {"N": str(now_epoch)},
                                ":cap": {"N": str(max_reports)},
                                ":zero": {"N": "0"},
                                ":one": {"N": "1"},
                            },
                        }
                    },
                    {
                        "Put": {
                            "TableName": self._table_name,
                            "Item": ddb_item,
                            "ConditionExpression": (
                                "attribute_not_exists(PK) AND attribute_not_exists(SK)"
                            ),
                        }
                    },
                ]
            )
            return True
        except Exception as exc:
            if _is_conditional_failure(exc):
                return False
            raise


def _is_conditional_failure(exc: Exception) -> bool:
    code = str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))
    return code in ("ConditionalCheckFailedException", "TransactionCanceledException")
