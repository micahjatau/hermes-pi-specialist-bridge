# Publication procedure — public release not performed

This file is a future public-release checklist. The candidate and its GitHub repository are private alpha material and must remain private. A private repository synchronization is not a public release. No public visibility change, GitHub Release, Marketplace submission, or public tag publication is authorized by this document.

## Public-release gates

Before a separate public-release authorization:

1. Confirm the exact tree, Apache-2.0 rights, contributor attribution, provenance, dependency notices, and final SHA-256 manifest.
2. Complete the one authorized sanitized read-only Reviewer assessment and resolve any material findings.
3. Pass hosted CI on the committed tree, validate all supported compatibility claims, and complete the isolated pinned repository-install/uninstall check without activation.
4. Configure and verify a private vulnerability-reporting channel and reviewed repository security settings. The current repository does not yet expose a private reporting route.
5. Review the final source archive and tag target by immutable commit SHA; ensure no private evidence or host-specific data is included.
6. Obtain separate owner authorization for public visibility, a signed release tag, release assets, and any Marketplace submission.

Only after those gates should an owner create a public release. Do not use this document to change repository visibility or bypass the native approval process. `MARKETPLACE-DRAFT.md` remains unsubmitted until separately authorized.
