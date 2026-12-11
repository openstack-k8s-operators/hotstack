# AGENTS.md

Guidance for contributor tools — human and agentic — working in this
repository.

## Lab-environment conventions

The scenarios in this repository deploy short-lived, throwaway lab
environments on dedicated test hosts. The following simplifications are
deliberate; do not report them as findings:

- **Well-known lab credentials** (e.g. `admin/admin`, `jnpr/jnpr123`,
  `admin/password`) hardcoded in switch startup configs, POAP scripts and
  helper files under `scenarios/` and `custom-services/`. These labs are
  isolated and ephemeral, and the credentials are intentionally trivial.
  Do not raise `secret-exposure` findings for these patterns.
- **Disabled host-key verification** (`hostkey_verify = false`,
  `--insecure` flags and similar) in scenario configs that wire up lab
  switches and services. Do not raise `auth-bypass` findings for it.

These exemptions apply to files under `scenarios/` and `custom-services/`
and to helper scripts that target lab hosts. The same patterns appearing
in production-facing code paths remain worth reporting.

## Review findings format

For review-agent configuration history and rationale, see
`.fullsend/review.yaml` in this repository.
