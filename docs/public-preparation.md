# Source and container preparation

This repository's preparation is tracked in TURN #17. It does not change visibility,
registry settings, release versions, or legal terms. Infra #993 owns later publication.

## License and notices

TURN currently has no root LICENSE or NOTICE file. The planned Apache-2.0 license
and copyright/notice text need the owner's decision before redistribution. This
change does not infer a license from sibling repositories. Publication remains
blocked by that missing decision even when engineering preparation CI passes.

The image inventory lists each installed Python distribution's version, declared
license/classifiers, bundled license/notice paths, and direct source reference.
Missing or ambiguous third-party declarations require review before publication;
a metadata declaration alone does not establish redistribution rights. Dependency
license and notice files remain in the installed environment. Base-image package
copyright files remain in the final image's `/usr/share/doc` tree.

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
