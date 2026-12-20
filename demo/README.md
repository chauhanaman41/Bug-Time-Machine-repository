# Enrolled demo application (`demo_orders`)

This is the original enrolled FastAPI application for the controlled E001
feasibility profiles (all fictional data):

1. `POST /v1/orders/quote` (`op_id=12`, `boundary_v1`) — empty-order integer boundary defect (`DemoBoundaryError`), plus distinct negative-control failure (`DemoDiscountBoundaryError`).
2. `POST /v1/orders/reserve` (`op_id=13`, `dependency_failure_v1`) — unhandled synthetic dependency timeout (`DemoDependencyTimeoutError`).
3. `POST /v1/orders/profile` (`op_id=14`, `state_dependent_v1`) — SQLite `NULL` column defect (`DemoStateNullError`), plus absent-row negative control (`DemoStateMissingError`).

`demo/worker.py` runs the **original** FastAPI app over Doc 15 NDJSON stdin/stdout.
No real personal data or live external dependencies are used.
