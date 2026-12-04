import re
import unittest
from pathlib import Path


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


class RuntimePublisherTests(unittest.TestCase):
    def test_workflows_are_owner_local_and_main_only(self):
        caller = (WORKFLOWS / "publish-azure-runtime.yml").read_text()
        publisher = (WORKFLOWS / "publish-azure-runtime-image.yml").read_text()

        self.assertIn("  workflow_dispatch:", caller)
        self.assertIn("    uses: ./.github/workflows/publish-azure-runtime-image.yml", caller)
        self.assertIn("  workflow_call:", publisher)
        self.assertIn("    environment: acr-runtime-release", publisher)
        self.assertIn("github.event_name == 'workflow_dispatch'", publisher)
        self.assertIn(".github/workflows/publish-azure-runtime.yml@refs/heads/main", publisher)
        for workflow in (caller, publisher):
            self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertEqual(re.findall(r"uses: ([^\n]*\.github/workflows/[^\n]+)", caller + publisher),
                         ["./.github/workflows/publish-azure-runtime-image.yml"])

    def test_signed_release_uses_retained_main_qualification(self):
        caller = (WORKFLOWS / "publish-azure-runtime.yml").read_text()
        qualification = (WORKFLOWS / "ghcr-test.yml").read_text()

        self.assertIn('.head_sha == $sha and .head_branch == "main" and .event == "push"', caller)
        self.assertIn('.path == ".github/workflows/ghcr-test.yml" and .conclusion == "success"', caller)
        self.assertIn('actions/runs/$TEST_RUN/jobs?filter=all', caller)
        self.assertIn('unique | select(length == 1)', caller)
        self.assertIn('attest-build-provenance@', caller)
        self.assertIn('    needs: [runtime, test-release]', qualification)
        self.assertIn('    name: Qualified OCI ${{ needs.runtime.outputs.digest }}', qualification)

    def test_release_selects_tags_and_verifies_digests(self):
        publisher = (WORKFLOWS / "publish-azure-runtime-image.yml").read_text()

        self.assertIn('repository="ghcr.io/hyperme-sh/turn/runtime"', publisher)
        self.assertIn('source="$repository:$VERSION_TAG"', publisher)
        self.assertIn('target="$server/turn:$VERSION_TAG"', publisher)
        self.assertIn('input="$repository:sha-$revision"', publisher)
        self.assertIn('"${DIGEST#sha256:}" "$snapshot/manifest.json" | sha256sum --check', publisher)
        self.assertIn('[[ "$(manifest_digest "$source")" == "$DIGEST" ]]', publisher)
        self.assertIn('[[ "$(manifest_digest "$target")" == "$DIGEST" ]]', publisher)
        self.assertNotIn('@$DIGEST', publisher)
