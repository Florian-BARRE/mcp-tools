# Security policy

## Supported versions

Security fixes are made on `main` and released as a new patch version of each affected server
(`<server>/vX.Y.Z`). Only the latest release of each server is supported.

## Reporting a vulnerability

Please do **not** open a public issue, pull request or discussion for a security problem.

Report it privately through GitHub's private vulnerability reporting
([GitHub's guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately)):
open the repository's **Security** tab, then **Report a vulnerability**. The button is shown only while
private vulnerability reporting is enabled on the repository; if it is missing, open an issue that asks
the maintainers for a private channel, without any detail of the problem. Include in the report:

- the affected server (or `common/`) and version or commit;
- what an attacker can do, and under which settings or deployment;
- the steps or a minimal proof of concept to reproduce it.

You will get an acknowledgement of the report, then updates while it is assessed and fixed. Once a fix
is released, the advisory is published with credit to the reporter unless they ask otherwise.

## Scope

In scope: the servers and `common/` of this repository, their Docker images and the repository scripts.
Of particular interest: authentication bypass of the bearer key, reading or writing outside a task
folder, deletion outside a marked task root, and any secret, path or remote text reaching a client
answer or a log.

Out of scope: vulnerabilities of third-party services (Dropbox, mail providers) and of dependencies,
which should be reported to their own projects, and deployments that ignore the documented host setup
([`docs/guides/docker.md`](docs/guides/docker.md), [`docs/guides/install.md`](docs/guides/install.md)).
