# Privacy and release boundary

This repository is designed to be publishable without exposing the private
repository from which its general ideas were derived.

## Allowed

- newly written, general-purpose implementation code;
- synthetic challenge inputs and examples;
- abstract protocol descriptions;
- public standards references with citations;
- contributor names that contributors explicitly choose to publish; and
- hashes of private evidence when disclosure of the hash is approved.

## Forbidden

- customer, author, employee, or family information;
- private email addresses or local usernames;
- API keys, credentials, hostnames, or infrastructure addresses;
- sales, royalty, pricing, catalog, ISBN, or production-plan data;
- unpublished manuscripts or research corpora;
- proprietary prompts, house styles, thresholds, or evaluation answer sets;
- private application names, imprints, workflow names, or internal status data;
- absolute paths from a contributor's computer; and
- copied test fixtures derived from private books or business records.

## Release process

1. Build release artifacts from this standalone repository only.
2. Run the full test suite.
3. Run `pubassure audit-release .`.
4. Review every tracked file and `git diff --cached` manually.
5. Inspect Git history, not just the current tree, for removed secrets.
6. Replace the short-form license notice with the complete approved license.
7. Obtain explicit approval for the public name, license, copyright line, and
   initial challenge contents.
8. Create the public remote only after that review.

Automated scanning is a backstop, not proof that a release is safe.

