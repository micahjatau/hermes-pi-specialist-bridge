# Publication procedure and scope

This project uses immutable GitHub tags and GitHub prereleases. The owner has authorized the `0.1.0-alpha.1` public GitHub prerelease under Apache-2.0. The release tag must resolve to the exact commit whose source tree, manifest, hosted CI, Hermes scan, and isolated installation evidence are recorded in the release notes.

## Required release record

1. Confirm the final commit SHA and verify `MANIFEST.sha256` and the external distribution manifest.
2. Confirm hosted CI and isolated pinned-repository installation/uninstall checks for the exact release commit.
3. Record the native Hermes scan result, including any remaining finding and its reason; do not bypass the scan with `--force`.
4. Review the Git history, workflow logs, and retained artifacts for public-disclosure safety.
5. Publish the exact tag as a GitHub prerelease with accurate installation instructions and limitations.
6. Configure and verify branch protection and GitHub private vulnerability reporting where supported. Record any plan or capability restriction separately from code verification.

## Scope limits

This alpha is not a Hermes Marketplace submission. Marketplace submission requires separate authorization. No M3 work, M2 lifecycle rerun, active plugin enablement, or production-readiness claim is part of this release.
