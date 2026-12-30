# Changelog

All notable changes to gitduet are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the version
numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
While the version is 0.x, any release may change commands, options or output.

## [Unreleased]

- Add `--replace REF` to `plan` and `apply` for a branch that diverged or a tag
  that moved on A. One force-pushed branch stopped every other ref, and no
  command resolved it. The old value is kept as `refs/gitduet/kept/...` in the
  same ref transaction. Without the option, such a ref still blocks the plan,
  and approvals and saved `standby_sha256` values are unchanged.
- `plan` prints a `BLOCKED` line with the reason for each blocked ref. For a
  name collision it names the ref in the way. In JSON plans, an entry in
  `changes` can have the action `replace` and add `kept` or `in_the_way`.
- Ignore source refs that only end like a branch or tag, such as the
  `refs/original/refs/heads/main` backup left by `git filter-branch`. `plan`,
  `apply`, `verify` and `bundle` used to refuse such a source, and `check`
  reported `source_unavailable`.
  Approvals and saved `standby_sha256` values are unchanged.
- `tests/demo.py` runs a short local example with synthetic data, in English
  or Korean. The offline tests check its command and output against both READMEs.

## 0.2.0 (2026-12-15)

- Add `audit`, which checks a bare standby alone against a saved checkpoint.
  `--expect-head` also requires a default branch.
- `plan` reports that checkpoint as `standby_sha256`. JSON plans now include
  `schema` and `tool`.
- Refuse a standby with partial clone or promisor settings, promisor packs or
  symlinked object directories.
- Options can no longer be abbreviated.

## 0.1.0 (2026-12-15)

- `plan`, `apply`, `verify` and `check` for forward-only branch and tag updates
  to a local bare standby.
- `bundle` and `verify-bundle` for full, tested offline bundles.

Versions 0.1.0 and 0.2.0 were set in the source on these dates. Neither
has a Git tag. `gitduet --version` reports the version of a checkout.
