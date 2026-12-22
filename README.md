# n624-dev APT repositories

Each project has its own repository path, enrollment file and signing key.

| Project | Installation guide | APT origin |
| --- | --- | --- |
| LaTeX Renderer | [CLI installation](https://latex-render.n624.jp/docs/client/) | https://apt.n624.jp/latex-renderer/ |

## Publication

Merge this workflow first, then protect main and verify both environment restrictions below. Merge the latex-renderer tooling before creating the first managed release. Configure `APT_RECOVERY_TOOLS_COMMIT` before historical recovery. Keep Stable guide pin changes on the reviewed release branch until promotion succeeds. Both commands require a clean latex-renderer root. Publish at the fetched Stable tag commit (including its release branch at that commit) and promote at freshly fetched origin/main.

1. Follow the [release procedure](https://github.com/n624-dev/latex-renderer/blob/main/DEPLOYMENT.md). For an immutable RC, run **publish-apt** on main with the RC tag and **Verify only**. This tests native installation without signing or deploying. For Stable, use the maintainer's trusted Debian host and existing `gh` login to run `node deploy/apt/publish-stable.mjs vX.Y.Z` in latex-renderer. Record the previous Latest and confirm it remains unchanged.
2. Run **publish-apt** on main with that immutable Stable tag and both switches off. Check native amd64 and arm64 installation, the signing approval, Pages deployment and both live APT downloads. Save the successful run ID, attempt and attested `apt-evidence.json` from `apt-evidence-RUN-ATTEMPT`.
3. From reviewed latex-renderer main on the same host run `node deploy/apt/promote-stable.mjs vX.Y.Z RUN_ID ATTEMPT`. Use only these commands for normal Latest changes. Reserve the host and release operations throughout. They share a local lock. Set `N624_APT_FINGERPRINT` independently and use a login with repository write access and both `repo` and `workflow` scopes. If restoration is unresolved, stop and follow the release procedure before any manual recovery.

If publication fails, keep Latest unchanged. Check the signed indexes, key and deployment. Start a fresh publication or rerun all jobs including signing after a failed Pages deployment. If only evidence failed, retry that job after propagation and use the successful attempt. A verified retry of promotion for the current Latest leaves it unchanged.

## Retention and recovery

The last successful main Pages job records the deployed version and InRelease SHA-256 in its name, even if evidence subsequently fails. Keep the deployment and Actions history available. Only when the newest successful Pages deployment ID, or a newer failed one confirmed active, matches `predecessor.json` do we use its reviewed version and digest without Actions history. Initially this is deployment 8113223176 (1.7.2). The previous GitHub Latest at this transition is v1.7.8. Preparation and deployment check the consumer view against this record, with a three-minute history lookup during preparation and separate twelve-minute limits for retention, predeployment verification and evidence checks, including retries. If history or the matching signed repository is unavailable, stop and reconcile the deployment before retrying.

Normal publication retains the preceding signed pair. A retry reuses the distributed bytes of both versions. `sudo apt install n624-latex=X.Y.Z` selects one installation version. Configure persistent pinning separately. Use **recovery** only to restore an older Stable tag and remove higher versions from the index. Handle Latest and application recovery separately. Historical packages through v1.7.8 are for recovery only.

### Reconcile missing history

Stop publication. List deployments newest first and inspect statuses, including newer failures. Confirm main and the latest success ID. If the deploy step never submitted the artifact, confirm the previous digest before retrying. If Pages accepted it or confirmation was lost, check the Pages deployment and job logs, wait through cache expiry and compare independent live views. The workflow checks both ordinary and cache-busted reads after failures. If acceptance or the active bytes remain unclear, stop and resolve the Pages status with the repository administrator. Never substitute an older success. If these checks establish that a deployment recorded as failed is the active one, pin its ID with the steps below. Otherwise pin only the newest success.

```sh
gh api --paginate 'repos/n624-dev/apt/deployments?environment=github-pages&per_page=100' --jq '.[] | [.id,.ref,.sha]'
gh api "repos/n624-dev/apt/deployments/$ID/statuses" --jq '.[] | [.state,.log_url]'
```

If the successful job or attempt is permanently unavailable, independently check the expected version from release records and primary fingerprint through a trusted channel. From reviewed latex-renderer main, export `VERSION` (without v) and `N624_APT_FINGERPRINT`, then run in Bash with `set -eo pipefail`:

```sh
DIGEST=$(curl -fsS https://apt.n624.jp/latex-renderer/dists/stable/InRelease | sha256sum | cut -d' ' -f1)
PAIRS=$(mktemp -d)
export DIGEST PAIRS
node --input-type=module <<'JS'
import {consume} from "./deploy/apt/consumer.mjs";
const {VERSION, DIGEST, PAIRS, N624_APT_FINGERPRINT} = process.env;
console.log(consume({version: VERSION, previousVersion: VERSION, expectedHash: DIGEST,
  fingerprint: N624_APT_FINGERPRINT, retain: PAIRS}));
JS
echo "$DIGEST"
for deb in "$PAIRS"/*.deb; do dpkg-deb -f "$deb" Package Version Architecture; sha256sum "$deb"; done
```

The consumer verifies the InRelease signature and primary fingerprint, both signed indexes and APT downloads. Compare both architectures of every published version, hashes and deployment ID with independent records. Expect the current and preceding versions, or only the current version at bootstrap and after a confirmed recovery that left no older pair. If all agree, update only the ID, current version and InRelease SHA-256 in `predecessor.json` by reviewed pull request with those checks recorded. Recheck the latest success before merging and start a fresh run.

## Maintenance

After merging the workflow, protect main with required pull requests, no required approving review, no force pushes and no deletion. Review workflow and signing changes. Restrict the protected `latex-renderer-signing` and `github-pages` environments to main and review signing approvals independently. Keep RC checks and unsigned repository preparation outside the signing environment. The fresh signing job validates the prepared tree using only this repository's tools.

Set the signing environment secret `APT_SIGNING_KEY` to the signing subkey export and repository variable `APT_SIGNING_FINGERPRINT` to its primary fingerprint. Store the primary key and revocation material offline. For a primary change, first distribute a transition .sources trusting both independently verified keys through a trusted channel and confirm client enrollment. Set `APT_PREDECESSOR_FINGERPRINT` to the old primary for retention, then switch the signing subkey, signing fingerprint and maintainer promotion fingerprint to the new key. Once Pages serves the new signature, clear the predecessor variable before any fresh publication or full retry (it defaults to the signing fingerprint). Confirm client updates before removing the old key. For historical tags without the consumer, set `APT_RECOVERY_TOOLS_COMMIT` to the full SHA of a reviewed latex-renderer main commit with the managed naming policy, consumer and unsigned builder. Managed releases use their own attested source.

Run `bash test-release.sh` and `bash test-sign.sh` locally with Python 3, jq, apt-utils, dpkg and GnuPG. Pages deploys the whole site together. Include all existing repository paths when adding projects and keep signing keys and environments separate.
