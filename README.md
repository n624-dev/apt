# n624-dev APT repositories

This repository publishes signed APT packages for n624-dev projects. Each project has its own repository path, enrollment file, and signing key.

| Project | Installation guide | APT origin |
| --- | --- | --- |
| LaTeX Renderer | [CLI installation](https://latex-render.n624.jp/docs/client/) | https://apt.n624.jp/latex-renderer/ |

The publishing workflow builds the amd64 and arm64 packages from the requested immutable, attested Stable tag. Publish Stable with Latest disabled first. Use **Actions → publish-apt → Run workflow** with the Stable tag after the project's release checks pass. The public APT suite is `stable`.

To verify an immutable release candidate, run the same workflow with its RC tag and select **Verify only**. The workflow tests package installation on both architectures and leaves the public repository untouched.

Wait for the native installation checks and the live APT downloads on both architectures. Record the successful run ID and attempt from the Actions page. The corresponding `apt-evidence-RUN-ATTEMPT` artifact contains the attested `apt-evidence.json`. Supply the tag, run ID and attempt to **promote-stable** in n624-dev/latex-renderer. Keep Latest unchanged if publication or verification fails. Check the key, both package indexes and Pages, then retry the evidence job or start a fresh publication. A Pages deployment requires a signing check in the same attempt.

Normal publication retains the preceding signed pair for pinned installs. A retry of the same version retains that pair too. Select **recovery** only to restore an older Stable tag. This removes higher versions from the index. Handle Latest and application recovery separately. Historical packages through v1.7.8 predate the managed upgrade commands and are for recovery only.

## Maintenance

The GitHub Pages site serves the complete set of repositories in a single deployment. Add each new project under its own path and include its signed repository in the deployment so previous paths continue to work. Keep package-signing keys separate and give each project a protected signing environment restricted to the main branch. The LaTeX Renderer signing environment is named `latex-renderer-signing`.

Set the environment secret `APT_SIGNING_KEY` to the signing subkey export and the repository variable `APT_SIGNING_FINGERPRINT` to its primary key fingerprint. Store the primary key and revocation material offline. Publish a renewed enrollment file through a trusted channel before retiring a signing key.

Configure the same fingerprint in the promotion environment of n624-dev/latex-renderer. For historical tags without the consumer script, set `APT_RECOVERY_TOOLS_COMMIT` to the full SHA of a reviewed latex-renderer main commit containing the managed naming policy and APT consumer. Managed releases use the tools in the attested source commit. Keep the current signed repository available during publication, including for recovery. Run `bash test-release.sh` to check release selection locally.
