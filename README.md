# n624-dev APT repositories

Each project has its own repository path, enrollment file and signing key.

| Project | Installation guide | APT origin |
| --- | --- | --- |
| LaTeX Renderer | [CLI installation](https://latex-render.n624.jp/docs/client/) | https://apt.n624.jp/latex-renderer/ |

## Publication

1. Follow the [release procedure](https://github.com/n624-dev/latex-renderer/blob/main/DEPLOYMENT.md). For an immutable RC, run **publish-apt** on main with the RC tag and **Verify only**. This tests native installation without signing or deploying. For Stable, use the maintainer's trusted Debian host and existing `gh` login to run `node deploy/apt/publish-stable.mjs vX.Y.Z` in latex-renderer. Record the previous Latest and confirm it remains unchanged.
2. Run **publish-apt** on main with that immutable Stable tag and both switches off. Check native amd64 and arm64 installation, the signing approval, Pages deployment and both live APT downloads. Save the successful run ID, attempt and attested `apt-evidence.json` from `apt-evidence-RUN-ATTEMPT`.
3. From reviewed latex-renderer main on the same host run `node deploy/apt/promote-stable.mjs vX.Y.Z RUN_ID ATTEMPT`. Use only these commands for normal Latest changes. Reserve the host and release operations throughout. They share a local lock. Set `N624_APT_FINGERPRINT` independently and use a login with repository write access and both `repo` and `workflow` scopes. If restoration is unresolved, stop and follow the release procedure before any manual recovery.

If publication fails, keep Latest unchanged. Check the signed indexes, key and deployment. Start a fresh publication or rerun all jobs including signing after a failed Pages deployment. If only evidence failed, retry that job after propagation and use the successful attempt. A verified retry of promotion for the current Latest leaves it unchanged.

## Retention and recovery

The last successful main Pages job records the deployed version and InRelease SHA-256 in its name, even if evidence subsequently fails. Keep the deployment and Actions history available. Only the original job 140588744448 in run 46023193957 uses the pinned 1.7.2 digest. The previous GitHub Latest at this transition is v1.7.8. Preparation and deployment check the consumer view against this record, allowing eleven minutes of retry delays for propagation. If history or the matching signed repository is unavailable, stop and reconcile the deployment before retrying.

Normal publication retains the preceding signed pair. A retry reuses the distributed bytes of both versions. `sudo apt install n624-latex=X.Y.Z` selects one installation version. Configure persistent pinning separately. Use **recovery** only to restore an older Stable tag and remove higher versions from the index. Handle Latest and application recovery separately. Historical packages through v1.7.8 are for recovery only.

## Maintenance

After merging the workflow, protect main with required pull requests, no required approving review, no force pushes and no deletion. Review workflow and signing changes. Restrict the protected `latex-renderer-signing` and `github-pages` environments to main and review signing approvals independently. Keep RC checks and unsigned repository preparation outside the signing environment. The fresh signing job validates the prepared tree using only this repository's tools.

Set the signing environment secret `APT_SIGNING_KEY` to the signing subkey export and repository variable `APT_SIGNING_FINGERPRINT` to its primary fingerprint. Store the primary key and revocation material offline. Publish renewed enrollment through a trusted channel before retiring a key. For historical tags without the consumer, set `APT_RECOVERY_TOOLS_COMMIT` to the full SHA of a reviewed latex-renderer main commit with the managed naming policy, consumer and unsigned builder. Managed releases use their own attested source.

Run `bash test-release.sh` and `bash test-sign.sh` locally with Python 3, jq, apt-utils, dpkg and GnuPG. Pages deploys the whole site together. Include all existing repository paths when adding projects and keep signing keys and environments separate.
