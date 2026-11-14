# Source and container preparation

This repository's preparation is tracked in TURN #17. It does not change visibility,
registry settings or release versions. Infra #993 specifies Apache-2.0 owner licensing and owns later publication.

## License and notices

TURN now includes the Apache-2.0 LICENSE and owner NOTICE specified by Infra #993.
They are copied unchanged into internal builds and the runtime image; third-party
components retain their own terms. No existing license was replaced.

The image carries a generated inventory under
`/usr/share/doc/turn-service/third-party`, copying each installed distribution's
license/LICENCE/NOTICE/COPYING texts and bundled subcomponent texts. Build checks
reject missing texts, stale supplemental versions and changed text hashes.
Final-image checks compare the entire inventory with installed names/versions
and verify every copied text. Streamlit 1.66.1 needs its unchanged upstream
LICENSE/NOTICES supplement; the exact commit and hashes are recorded beside it.
The compatibility bridge supplement comes from its exact locked identity-owner
revision. operator-ban-store's locked revision predates its owner's LICENSE;
the source record identifies the later licensed owner revision and the identical
runtime Git tree in both revisions. Every installed runtime file is hash-checked
against that licensed source; no dependency or behavior is changed.
Verbatim supplements live under `.github/workflows/third-party-notices`.
Base-image notices remain in their original system locations.

Notice preservation does not complete all distribution obligations. The locked
graph includes certifi 2026.10.23, jwcrypto 1.6.1, orjson 3.13.0 and psycopg /
psycopg-binary 3.3.8 with LGPL/MPL terms. Corresponding-source/native provenance
and replacement preparation remain separate follow-ups; product-template's
psycopg 3.3.7 source mapping must not be reused for this different wheel.

## Dependency visibility

The following owners and every exact Git revision in the current lock were checked
for anonymous access on 2026-11-13. The container build repeats the practical check
without dependency credentials. Git dependencies are allowlisted by owner and full
revision; changing owners requires an explicit inventory update.

| Distribution | Source owner |
| --- | --- |
| controlplane-api | hyperme-sh/controlplane-api |
| controlplane-core | hyperme-sh/controlplane-core |
| controlplane-db | hyperme-sh/controlplane-db |
| controlplane-events | hyperme-sh/controlplane-events |
| controlplane-identity | hyperme-sh/controlplane-identity |
| controlplane-tenancy | hyperme-sh/controlplane-tenancy |
| controlplane-legacy-auth-bridge | hyperme-sh/controlplane-identity, compatibility |
| operator-ban-store | hyperme-sh/user-service, core/user-service/contracts |

Current owners are public under Apache-2.0. The inventory reports the actual
installed revisions and bundled licensing metadata separately. No private
credentials are removed from other services or workflows by this preparation.

## Scope of the checks

Source scanning uses a temporary archive of the checked-out commit, preserving
AGENTS.md and contributor instructions. It neither rewrites nor publishes Git
history. Every final-image layer is extracted safely and scanned, including bytes
removed by a later layer. Source and installed service files are checked for
private directories, payment-provider modules and embedded deployment addresses.
The build context is allowlisted and has no Git metadata or local environment files.

Historical Git and any previously published images need their own publication
review under Infra #993. No claim is made about deployed services, live relay
reachability, or the state of those historical distributions.
