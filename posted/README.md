# Square slot claims

Each automatic publishing attempt creates one JSON claim named
`YYYY-MM-DD-morning.json` or `YYYY-MM-DD-evening.json` using the Africa/Cairo date.

- `claimed`: publishing was attempted or interrupted before a result was recorded.
- `posted`: a Binance Square post ID is recorded.
- `failed` / `failed_before_publish`: the claim records the reported error.
- `unconfirmed`: the outcome is ambiguous; check Square manually.

A claim is committed **before** the publish request. Any existing claim prevents another
automatic publish attempt for that Cairo date and slot. Do not delete or edit a claim to
force a retry: first reconcile the actual Square account and the referenced Actions run.
This fail-closed behavior is intentional because a timeout can occur after Binance has
accepted a post.
