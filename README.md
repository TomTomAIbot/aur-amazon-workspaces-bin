# amazon-workspaces-bin

Community AUR package maintained by [Snoopey](https://aur.archlinux.org/account/Snoopey), taken over from janek. It repacks Amazon's official Ubuntu 24.04 WorkSpaces client for Arch Linux and CachyOS.

Install with an AUR helper, for example `paru -S amazon-workspaces-bin`, then start **Amazon WorkSpaces** from the application menu (or `workspacesclient-wrapper`).

## What the recipe changes

The Ubuntu deb bundles its own copies of GLib, GTK4, Pango, GStreamer, libsoup and others, built against Ubuntu sonames (`libselinux.so.1`, `libxml2.so.2`, `libicuuc.so.74`, `libjbig.so.0`, `libLerc.so.4`) that Arch does not ship. The bundled GStreamer also clashes with the system plugins at the symbol-version level. `prepare()` deletes those copies so the system libraries are used, then repeats the Debian postinst steps: the dconf module link, the WebRTC manifest path, the bundled schemas and the gdk-pixbuf loader cache. The wrapper sets `WEBKIT_DISABLE_DMABUF_RENDERER=1` to avoid a blank sign-in window.

Upstream installs `cef/chrome-sandbox` setuid root. This package does not, because CEF uses unprivileged user namespaces on Arch.

The removal list builds on recipes posted in the AUR comments by ocelotsloth and FalseMyrmidon.

## Automatic updates

GitHub Actions checks every six hours, at minute 47 UTC, on dedicated runners on `validator.host`. The updater:

1. verifies `dists/noble/InRelease` with Amazon's WorkSpaces master key, pinned in `.github/amazon-workspaces-key.asc` and by fingerprint `A6BF651A1797E7C4A825CA2FBEB35010ADB332E7`;
2. checks the `Packages` index against the signed hash, and picks the newest `workspacesclient`;
3. downloads the deb, checks it against the signed checksum, and confirms its package name, version and architecture;
4. compares the upstream copyright file with the pinned hash.

A new version opens a PR. The PR is built in the local Arch runner and smoke-tested by `.github/scripts/smoke-test.sh`, which installs the package, fails if any bundled ELF has an unresolved library, and requires the Amazon WorkSpaces window to appear under Xvfb. If everything passes, the PR merges automatically, main is rebuilt, and PKGBUILD, .SRCINFO and the wrapper are published to AUR. The publication key is only available to the separate publish job, never during the build.

Automation stops for manual review on: downgrades, a replaced deb without a version bump, an unexpected deb location, a changed copyright file, a failed signature check, or a failed build or smoke test. Failures show up in Actions notifications and the Actions tab. The smoke test does not sign in to a WorkSpace.

To check immediately, run the **Propose release update** workflow manually. To pause checks, disable that workflow. GitHub may disable scheduled workflows in public repositories after 60 days without activity; re-enable it if that happens.

## Validator runners

Deployment files are in `runner/`, installed at `/home/tom/.local/share/amazon-workspaces-aur-runner` on Validator. The setup is the same as [aur-anarlog-bin](https://github.com/TomTomAIbot/aur-anarlog-bin): an Arch builder that reuses the official runner distribution from `local/github-actions-runner:2.338.2`, and a read-only, unprivileged publisher. Neither container has a Docker socket or host credentials. These runners accept only this repository's trusted main and update-branch workflows; do not enable arbitrary pull-request jobs.

Initial setup: run `docker compose build build`. Register each service once with `docker compose run --rm -T SERVICE --register`, supplying a fresh repository runner registration token on stdin, then run `docker compose up -d`. Registration tokens are not saved. The repository secret `AUR_SSH_PRIVATE_KEY` holds the existing AUR publisher key, and `.github/aur-known-hosts` pins AUR's SSH host key.

Self-checks: `python .github/scripts/update-release.py --self-test`, `bash -n .github/scripts/smoke-test.sh runner/start.sh`, and `docker compose -f runner/compose.yaml config --quiet`.
