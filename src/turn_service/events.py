"""Allocate event_type on the shared control-plane topic.

Publish on controlplane.events.v1 only. Do not add a per-product topic.
Payloads must never include TURN_AUTH_SECRET, HMAC credentials, or
time-unlimited secrets.
"""

ALLOCATE_V1 = "turn.allocate.v1"
