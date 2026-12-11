<!-- Generated from private documentation source. Do not edit directly. Source SHA256: ff999ed3647c47d49ad85ea69c071ec6bbff81ce41d1fab6f8aec295f9b94896 -->

# ghenv

Run a local command with an explicitly approved set of GitHub-hosted Preview
credentials. Standalone CLI, GitHub authentication, no local `.env` file or vault service.

```sh
ghenv run --repo OWNER/REPO --secrets API_KEY --vars API_BASE_URL -- npm run dev
```

## Install

Linux and macOS (x86_64 or arm64), using prebuilt binaries:

With curl:

```sh
curl -fsSL https://ghenv.dev/install | sh
```

Or with mise:

```sh
mise use --global github:nicodes/ghenv@latest
```

The shell installer verifies the release checksum and installs to `~/.local/bin`; add that directory to your PATH if necessary. Mise manages its own installation directory and PATH through its shell activation.

## Setup

Requires [GitHub CLI](https://cli.github.com/), Linux or macOS (x86_64 or arm64), and a
GitHub.com repository with Actions enabled. Authenticate with `gh auth login`.
A fine-grained token needs Actions read/write for dispatch and artifact cleanup.
Environment approval and branch restrictions still apply.

For a project repository, use the [Preview handoff action](#preview-handoff-action)
in this repository, pinned to a reviewed full commit. It builds the reviewed
exporter, handles encrypted artifact upload, and cleans temporary files without
checking out application code. Install the handoff as
`.github/workflows/pr-preview.yml` on `main`. If the project already uses
Cookbook PR previews, add its manual handoff to that workflow. The handoff runs
on `main` in the protected Preview environment.

Create a GitHub environment named **`Preview`**. Its owner must curate a single
secret named **`GHENV_PREVIEW_BUNDLE`** containing JSON like this:

```json
{
  "version": 1,
  "environment": "Preview",
  "repository": "OWNER/REPO",
  "secrets": {
    "API_KEY": "replace-with-a-development-only-credential"
  },
  "variables": {
    "API_BASE_URL": "http://127.0.0.1:3000"
  }
}
```

Use the actual repository name reported by GitHub, including its casing. Paste
this JSON into the GitHub secret form or the interactive prompt below; no
plaintext local file is needed. The entire bundle must fit GitHub's 48 KiB
per-secret limit.

```sh
gh secret set GHENV_PREVIEW_BUNDLE --repo OWNER/REPO --env Preview
ghenv run --repo OWNER/REPO --secrets API_KEY --vars API_BASE_URL -- npm run dev
```

The bundle is the owner-maintained export allowlist. Every permitted dispatcher
who obtains any required environment approval can request any entry in it. Only
put development credentials there. Existing standalone Actions secrets and
variables are not automatically imported; migrate approved development values
into this bundle before using the hardened workflow.

## Preview handoff action

The reusable action for the encrypted handoff lives in this repository at
`.github/actions/handoff`. It moved here from `nicodes/ghenv-actions`, which is
archived. Your application runs locally; the action runs in the project's
GitHub Actions job and uploads only ciphertext.

```yaml
- uses: nicodes/ghenv/.github/actions/handoff@<full-commit-sha>
  with:
    preview-bundle: ${{ secrets.GHENV_PREVIEW_BUNDLE }}
    request-id: ${{ inputs.request_id }}
    public-key: ${{ inputs.public_key }}
    secret-names: ${{ inputs.secret_names }}
    variable-names: ${{ inputs.variable_names }}
```

### Project setup

1. Select the existing `Preview` environment, or use the explicit repository development-bundle mode below.
2. Select only the development values to export, using one of the examples below.
3. Copy [`examples/pr-preview.yml`](https://github.com/nicodes/ghenv/blob/main/.github/actions/handoff/examples/pr-preview.yml) to `.github/workflows/pr-preview.yml`
   in that project. Every alternative example below uses this same installed filename. Replace `FULL_ACTION_COMMIT_SHA` with a reviewed commit of this repository. For environment-backed values, keep the job fixed to `environment: Preview`.
4. Install the workflow on `main`, then run:

```sh
ghenv run --repo OWNER/PROJECT --workflow pr-preview.yml --secrets API_KEY --vars API_BASE_URL -- npm run dev
```

No checkout of application code is needed in the handoff job. The action builds
the exporter from the fixed Rust source commit in [`ghenv-source`](https://github.com/nicodes/ghenv/blob/main/.github/actions/handoff/ghenv-source)
using an isolated Git fetch, commit verification, and a locked Cargo build with
private Cargo state. The build uses the selected toolchain binaries and drops
inherited compiler hooks. It does not build the calling project's code or accept
a caller-selected exporter version. Updating the action's full commit pin is an
explicit trust decision; review changes to its Rust source pin too.

The action requires a Linux runner with Bash and network access to GitHub and
crates.io. It installs the pinned Rust 1.94.0 toolchain with Rustup. The provided
workflow uses a fresh GitHub-hosted runner and `contents: read`. The local CLI
needs Actions read/write for dispatch and artifact deletion.

### Existing Preview entries

[`examples/existing-preview/pr-preview.yml`](https://github.com/nicodes/ghenv/blob/main/.github/actions/handoff/examples/existing-preview/pr-preview.yml) reuses
individual secrets and variables from an existing `Preview` environment. The
workflow constructs the versioned bundle in memory with `format` and `toJSON`
for each explicitly named value. JSON escaping preserves quotes, newlines and
Unicode. It never serializes the complete `secrets` or `vars` context. Change
the literal map keys and matching context references together when choosing the
allowlist. The action exposes the constructed bundle only to its encryption step.
No extra copy of the credentials needs to be provisioned.

GitHub's merged secret context can fall back to repository/organization entries;
maintainers must ensure the selected names resolve to development values.
The Preview label cannot prove a credential's scope. Do not include deployment,
backup, production database or production provider credentials in the allowlist.

### Repository development-bundle mode

GitHub Free does not support environment secrets in private repositories.
[`examples/repository-bundle/pr-preview.yml`](https://github.com/nicodes/ghenv/blob/main/.github/actions/handoff/examples/repository-bundle/pr-preview.yml)
therefore omits the job's GitHub environment and consumes a repository-level
`GHENV_PREVIEW_BUNDLE` reserved for development. Its logical environment remains
`Preview`; this mode does not provide GitHub environment approval protection.
Use it explicitly instead of assuming an unavailable environment boundary.
See [GitHub's environment availability](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).

### Inputs and outputs

| Input | Purpose |
| --- | --- |
| `environment` | Defaults to `Preview`; other values are rejected. The caller fixes either the Preview environment or the explicit repository development-bundle source. |
| `preview-bundle` | The fixed `GHENV_PREVIEW_BUNDLE` secret. Required. |
| `public-key` | CLI-generated ephemeral RSA public key, base64 DER. Required. |
| `request-id` | CLI-generated 32-character lowercase hexadecimal identifier. Required. |
| `secret-names` | Comma-separated entries from the bundle's `secrets` map. |
| `variable-names` | Comma-separated entries from the bundle's `variables` map. |

The caller must request at least one name. Input values are passed through
environment variables, not interpolated into shell code. The bundle is supplied
only to the encryption step; do not also put it in job-wide environment variables.

Outputs `artifact-id` and `artifact-url` identify the ciphertext artifact named
`ghenv-<request-id>`. No plaintext values or payloads are returned as outputs.
The artifact has one-day retention. The CLI attempts to delete it after download;
interrupted clients may leave ciphertext until expiry.

Temporary exporter files and ciphertext are removed on action success or
failure. This cleanup cannot run if the runner is abruptly destroyed. The action
creates no plaintext credential files and does not receive the CLI's private key.

Local users, administrators, and the launched application can inspect injected
values. Credentials developers must never read must stay behind a remote API.
Browser-facing configuration remains public. Use reviewed workflow/action code
and fresh runners; the action is not a sandbox for other steps in its job.

## Export boundary

The workflow passes **only `GHENV_PREVIEW_BUNDLE`** to the exporter. It never
serializes the surrounding GitHub secrets or variables contexts. The exporter
validates the bundle's version, `Preview` scope, and repository against trusted
`GITHUB_REPOSITORY` metadata before selecting requested entries. Direct API
callers receive the same checks as the CLI. Missing names, malformed or ambiguous
JSON, unsupported scope/version, foreign repositories, duplicate names, NUL
bytes, and `GITHUB_TOKEN` exports fail before an artifact is produced.

`--env` defaults to `Preview`; all other environment names are refused. The
workflow job is also fixed to `Preview`. Production-marked bundles are rejected,
including one returned through GitHub's same-name secret fallback.

GitHub's merged secret context does not attest where an individual value came
from. **Reserve `GHENV_PREVIEW_BUNDLE` exclusively for development credentials at
all GitHub scopes, and never reuse that name for production.** A valid
Preview-marked bundle at repository or organization scope can still be selected
by GitHub's fallback. Its contents must remain development-only. The scope
marker prevents mixing correctly labelled bundles; it cannot detect a
production credential that an owner incorrectly labels as Preview. Restrict who
can change the bundle, workflow, and code it builds.

## Check installation and setup

```sh
ghenv --version
ghenv doctor --repo OWNER/REPO
```

`doctor` checks GitHub authentication and the installed workflow without exporting credentials. Dispatch permissions, environment approval and selected bundle names are checked during the actual handoff. Errors identify missing authentication, unavailable workflows and denied API requests without echoing credential-bearing diagnostics.

## Running commands

```sh
ghenv run --repo OWNER/REPO --env Preview \
  --secrets DATABASE_URL,API_KEY --vars API_BASE_URL \
  --timeout 10m -- npm run dev
```

Flags go before `--`; the command and its arguments go after it. From v0.4.0, `run` starts the child with an isolated environment of terminal and tool paths plus the requested values. Other inherited credentials and loader hooks are removed, and Expo dotenv loading is disabled. Use `--clean-env=false` only when you deliberately need the parent environment; this also permits inherited credentials and application dotenv overrides. The command inherits terminal
streams and its ordinary exit code is returned by `ghenv`. Interactive children
receive the foreground terminal.

The child runs in its own process group. Interrupt, termination, and hangup
signals received by `ghenv` are forwarded to that group and start a five-second
shutdown deadline. When the command exits, remaining group members are
terminated too, with the same bounded grace period. Remaining members then
receive SIGKILL; a second signal received by `ghenv` accelerates cleanup.
Terminal Ctrl-C goes directly to the foreground command. If that command
handles or ignores it without exiting, `ghenv` keeps waiting; send SIGTERM to
`ghenv` to initiate bounded group cleanup. This is process
supervision, not a sandbox: a program deliberately creating another session or
process group can escape that cleanup. SIGKILL of `ghenv` itself cannot run cleanup.

## Encrypted handoff

1. The CLI generates a temporary RSA-3072 key pair in memory and dispatches
   `pr-preview.yml` with its public key and requested names.
2. The workflow validates the fixed Preview bundle and selects permitted entries.
   AES-256-GCM encrypts the JSON, and RSA-OAEP-SHA256 wraps the random AES key.
   The unique request ID authenticates the payload.
3. GitHub stores only ciphertext in an artifact with one-day retention.
4. The CLI downloads and decrypts in memory, attempts to delete the artifact,
   then launches the command with the selected values in its environment.

No private key or decrypted payload is written to disk by the CLI. The workflow
does not write plaintext credential files. Each invocation waits for a runner
and any environment approval. A failed or interrupted request can leave
ciphertext until retention expires, and its remote job may continue.

**Local users and administrators can inspect injected secrets.** An application
can print or persist its environment. Keys developers must never read need to
stay behind a remote API. Browser-facing settings such as `EXPO_PUBLIC_*` remain
public. Rust does not guarantee complete erasure of all values from memory.

## Replacing dotenv files

Injection can replace scalar dotenv settings when the app reads its process
environment. Map bundle entry names to those the app expects. Public client
settings may require a framework prefix such as `EXPO_PUBLIC_`; never add that
prefix to a private key.

Check the launcher before removing files: dotenv overrides, shell scripts that
source `.env`, Docker Compose `env_file`, and tools requiring credential files
need an adapter. For Expo, set `EXPO_NO_DOTENV=1` to prevent loading old files.
Locally generated database credentials and ports also need a local configuration
source. `ghenv` does not remove inherited production settings or rewrite files.

## Project development runner

A project can commit a public `ghenv.toml` containing credential **names** and
launch policy. Keep credential values in GitHub Preview. For example:

```toml
version = 1
repository = "OWNER/PROJECT"
default_mode = "preview"
secrets = "API_KEY"
variables = "API_BASE_URL"

[prefixes]
API_KEY = "test_"

[aliases]
APP_PUBLIC_API_URL = "API_BASE_URL"

[environment]
BUN_OPTIONS = "--no-env-file"
```

```sh
ghenv dev -- npm run dev
ghenv dev --mode local -- npm run dev
```

`auto`, the default mode, follows the profile's `default_mode` (`preview` or
`local`). Use `preview` where the application consumes Preview credentials;
use `local` for a fixture stack that does not. `--mode local` always skips the
GitHub handoff. A profile with no selected secrets or variables starts the same
clean child in either mode without contacting GitHub.

The runner reads `ghenv.toml` from the current directory; `--config PATH`
selects another TOML profile. Current-source builds refuse legacy JSON profiles; convert them explicitly before starting a session. Published binaries retain their released interface. The encrypted Preview bundle remains JSON. `--timeout` bounds the handoff and defaults to five
minutes. Invalid profiles or failed Preview requests stop startup; they do not
fall back to another mode.

`prefixes` checks selected values before starting the child and reports only
entry names on failure. `aliases` maps a new environment name to a selected
entry. An alias must be appropriate for its destination: browser-facing values
must come from public entries. `environment` holds fixed **nonsecret** settings.
Aliases and fixed entries cannot overwrite selected names. Unknown fields,
duplicate TOML keys, invalid identifiers and unsupported modes are refused.
The existing clean environment, dotenv boundary, interactive terminal handling,
exit status and process-group cleanup also apply to `dev`.

Projects own their development commands. Use `ghenv dev --config ghenv.toml --mode local -- COMMAND` for an explicitly selected offline session, or wrap the native supervisor with `ghenv local -- COMMAND`. Deployment configuration is independent of development credentials.

Current-source migration is manual: create the named TOML source with the same effective settings and archive the legacy JSON v1 source outside the active configuration directory. No automatic import command is provided. Preserve explicit `false`, zero and empty arrays; omit null overrides only where they meant inheritance or defaults. Do not copy credentials into tracked source files. Existing installed settings are not migrated by a source update.

## Local development launchers

Pin a released CLI in your tool manifest, for example:

```toml
[tools]
"github:nicodes/ghenv" = "latest"
```

Wrap the existing development supervisor once per session:

```sh
ghenv run --clean-env --repo OWNER/PROJECT --secrets API_KEY --vars PUBLIC_KEY -- mise run product-dev
```

`run` isolates the child by default; `--clean-env` explicitly selects the same behavior. It keeps terminal settings, executable/tool/cache paths and the SSH
agent socket. It drops other inherited variables, including GitHub tokens,
remote database URLs, provider keys, shell startup hooks and Make overrides.
GitHub authentication still uses the original parent environment during the
handoff. Only the selected Preview values reach the application. Expo dotenv
loading is disabled with `EXPO_NO_DOTENV=1`. Other dotenv readers must be removed
from the application's local launch commands so they cannot override the handoff.
Pass local ports and other nonsecret options as command arguments. Do not request
production database URLs or deploy keys. Credential-free workflows can use `ghenv local -- mise run product-dev` to apply
the same environment isolation without GitHub authentication or an Actions round trip.

To reuse existing individual Preview secrets and variables, see the explicit
allowlist in [Existing Preview entries](#existing-preview-entries).
The caller constructs the bundle in memory; no duplicate secret needs provisioning.

## Rust provider

The root Rust crate exposes `ghenv::provider` for project runners that need the credential handoff without launching a process.

```rust
use ghenv::provider::{Context, Values, prepare};
use std::time::Duration;

let context = Context::new(Duration::from_secs(300))?;
let parent: Values = std::env::vars().collect();
let environment = prepare(&context, "profile.toml", "auto", &parent)?;
```

The profile uses the version 1 project fields above. `prepare` returns an isolated child environment. `fetch` accepts an explicit `Request`; `seal_bundle` implements the workflow export boundary. `Context` supports a deadline and explicit cancellation. No plaintext credential file is created. The encrypted `ghenv-v1` protocol remains compatible with existing workflow exporters. Earlier immutable Go module tags remain available for older consumers.

## Build from source

With Rust 1.94.0 installed:

```sh
cargo build --release --locked
./target/release/ghenv --version
```

## Contributor verification

`mise.toml` declares contributor tasks, and `mise.lock` records the pinned tools. The repository uses a pinned Akros release for policy checks and packaging.

```sh
mise run help
mise run setup
mise run build
mise run test
```

`mise run help` works offline before setup. `mise run setup` explicitly prepares pinned SDKs, locked dependencies and declared fixtures. `mise run build` compiles and packages the native outputs, then validates their source and artifact identity. `mise run test` runs the implemented checks against those current-source outputs. Run build again after changing source; tests do not install tools or build missing shipping artifacts.

Use `mise run fmt` to apply formatting, `mise run test:lint`, `mise run test:unit`, `mise run test:action`, `mise run test:security` or `mise run test:integration` to select a group. `test:action` checks the handoff action's scripts, the three workflow examples and the independent synthetic Rust probe; hosted CI also runs the action itself, uploads and downloads synthetic ciphertext, verifies the selected values with the probe, checks that the Production fallback is refused and removes the fixture artifacts. `mise run clean` removes declared generated outputs. The integration checks verify the source and executable receipts under `.artifacts/build/` before running.

The verified executable is `.artifacts/build/ghenv`. CI retains Linux and macOS archives for both x86_64 and arm64. Native provider/archive tests, protocol fixtures, CLI cancellation and terminal behavior, environment isolation and installer refusal checks remain product-owned. End users install the published distribution; contributor checks do not request a secret bundle.

## Machine diagnostics

Use `ghenv --json version`, `ghenv --json doctor --repo OWNER/REPO`, or `ghenv --json help` for one structured result on stdout. Diagnostics use stderr and failures exit nonzero. `doctor` verifies the existing GitHub authentication and workflow without requesting a secret bundle.

`dev --config FILE` selects an explicit project configuration; the default is `ghenv.toml`. Launch commands preserve their child process streams and exit status. `seal` retains its encrypted binary protocol. These commands reject `--json` before launching a child or acquiring secrets.
