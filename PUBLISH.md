# Publishing and rollback

The public package lives in **LANBON2026/homeassistant-lanbon**. Keep the lanbon domain and device/component IDs stable. Do not replace the five-platform package with the switch-only Core submission.

1. Work on a branch. Selectively port reviewed behavior from Core #177171 head **1cddebb5548c69c3ac28932b9764b96d9e69c66b**.
2. Pass real Home Assistant regression tests, HACS validation without ignored checks, and hassfest. Check install, upgrade, reload, offline recovery and rollback. Automated fixtures do not certify physical loads or all models.
3. Update the manifest version/changelog, merge the tested commit, and publish a full GitHub release with the matching v-prefixed tag. Never move a published tag.
4. Share the same repository installation link. Retain previous releases and legacy v0.2.12. Users do not have to wait for catalog review to install from a link.
5. Submit the repository to the sorted integration list in **hacs/default** from the owner's personal GitHub account. Fill the current template with real release, HACS and hassfest links. Do not request individual reviewers or equate passing CI with acceptance.

The 2026-12-01 Core intake policy redirects new integrations to Marketplace. Core #177171 and docs #47013 are historical work, not the current approval queue. Marketplace availability does not mean inclusion in Core or Works with Home Assistant certification.

## Rollback

Users can redownload v0.3.5 and restart, retaining their LOIP config entry. Take a Home Assistant backup before updating; restore it if configuration has changed independently. Keep old releases available, document a withdrawn release and publish a corrected new version instead of rewriting tags.
