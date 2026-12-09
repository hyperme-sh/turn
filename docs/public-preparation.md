# Source and container preparation

## License and notices

TURN is licensed under Apache-2.0. Builds include LICENSE and NOTICE. Third-party components retain their upstream terms.

The image carries a generated inventory under
`/usr/share/doc/turn-service/third-party`, copying each installed distribution's
license/LICENCE/NOTICE/COPYING texts and bundled subcomponent texts. Build checks
reject missing texts, stale supplemental versions and changed text hashes.
Final-image checks compare the entire inventory with installed names/versions
and verify every copied text. The compatibility bridge supplement comes from the
resolved identity tag. The tagged operator-ban-store wheel includes its own
LICENSE and NOTICE.

The [source/replacement preparation](../licenses/SOURCES.md) now carries exact
archives for the five recorded LGPL/MPL distributions, all 15 bundled native
libraries and their build scripts. It uses TURN's own psycopg-binary 3.3.8 wheel
hashes and upstream build metadata. Container checks bind installed bytes to
these records and exercise recipient modifications without network access.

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

## GHCR publication tooling

[Publication preparation](ghcr-publication.md) activates merged-main TEST publication
with a qualified-image publisher. The package has its own visibility setting. Only the main TEST publisher
requests package write permission; PR preparation remains read-only.
