# Reachable source history review

The inventory at main `ed144d959d0ffc4f86c9c270b532ae62e8e058e4` inspected
330 reachable commit/tag/blob objects across HEAD and fetched origin branches
and tags. Historical wheel members were expanded without executing them.
It found 111 hosted-code matches across eight historical wheel blobs, including
old controlplane API, core, DB and event fixtures. Current neutral runtime checks
do not remove those reachable historical bytes or clear repository publication.

CI repeats the inventory from a non-shallow checkout and secret-scans historical
object bytes and expanded wheel members. Logs show exact refs, object/member
coordinates and counts, never matched secret contents. Known hosted history is
reported without blocking ordinary preparation merges; unexpected secret findings
fail CI. No historical objects, refs, tags or releases are rewritten or deleted.

Scope excludes unreachable/deleted refs, hidden server refs, remote Git LFS bytes
and external archives. Matching is not an exhaustive confidentiality review.
Publication stays uncleared until separately authorized historical-content
treatment and publication work are complete. This is a reporting status, not a
new human approval requirement or GitHub protection setting.

The initial CI secret scan had 11 matches: one known public Python signing
fingerprint, two TURN runtime-file SHA-256 values and eight migration-file
SHA-256 values. Each hash was checked against reachable source or wheel bytes.
Exceptions are limited to those exact historical object/member IDs and values
or manifest fields. No historical source or credential category is excluded.
