# GitHub repository browser in Cloud
Cloud sign-in via Google or GitHub remains independent of repository access. The repository browser requires an existing validated Cloud owner session on every read. It fetches only when the owner submits a repository or selects a path. The browser renders file text literally; no write, Agent hand-off, project import, or synchronization occurs.

Public repositories do not require credentials. This interface browses the default branch, 160 entries per directory response and UTF-8 text files up to 160 KB; files outside these limits can be opened on GitHub. It does not recursively index a repository or follow submodules. GitHub rate limits apply.

## Optional private repository
Use a GitHub App installed on **only the selected repository**, with **Contents: Read-only** (and GitHub's automatic Metadata read access). Do not grant write or organization/account permissions for this reader. The App can be private and maintained with webhooks disabled. Install and approve it on GitHub as the repository owner, choosing the intended repository.
In the existing Vercel **Production** environment only, configure the existing project with:
- `OFFICE_GITHUB_APP_SLUG`: GitHub App slug.
- `OFFICE_GITHUB_APP_ID`: numeric GitHub App ID.
- `OFFICE_GITHUB_APP_PRIVATE_KEY`: generated App PEM private key, entered into the deployment's secret store, never pasted into chat or browser code.
- `OFFICE_GITHUB_PRIVATE_REPOSITORY`: exact `owner/repository`, from the selected installation.
- `OFFICE_GITHUB_REPO_CLOUD_OWNER_ID`: immutable UUID of the intended existing Office owner (not GitHub ID or email).

The reader verifies exact canonical production host, environment, Cloud owner UUID, App ID and slug, repository owner, selected installation and read-only permission before obtaining a short-lived token constrained to the single allowed repository. Credentials stay server-side and tokens are not persisted. The private installation controls stay hidden when configuration is absent. Remove variables or suspend/uninstall the GitHub App to revoke access. GitHub account login is independent of this repository grant and must be explicitly bound to the existing Cloud owner.
