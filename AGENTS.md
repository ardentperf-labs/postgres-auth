# Working on the Postgres Auth Field Guide

Start with the [README](README.md) for this checkout’s commands. The guide helps operators and developers choose a tested way to refresh credentials on the next physical Postgres connection.

## Before launch

> Until we make an official launch announcement, there is no regard for backwards compatibility. The goal is a clean codebase for the launch. Refactor aggressively as we refine the website and the tests.

## Where to look

- [RESEARCH.md](RESEARCH.md) describes how to design and reproduce a measurement. [PROVIDERS.md](PROVIDERS.md) describes provider constraints.
- [MATRIX.md](MATRIX.md) gives current inclusion guidance. [MATRIX-DECISIONS.md](MATRIX-DECISIONS.md) records the maintainer’s decisions and reasons in their own words.
- [API-INVESTIGATION-TODO.md](API-INVESTIGATION-TODO.md) holds the exhaustive API investigation plan and open questions. Check the implementation before treating a proposal as current behavior.

## Find decisions for your change

From the repository root, search the [decision index](MATRIX-DECISIONS.md#decisions) by area or path. This finds rows tagged `pooling` or `site/build.cjs`.

```sh
grep -E '^\| \[MD-.*`(pooling|site/build\.cjs)`' MATRIX-DECISIONS.md
```

Separate alternatives with `|`. Include parent directories explicitly. For example, `tests/|tests/extensions/.*` matches the general `tests/` tag and everything under `tests/extensions/`.

Read the matching entries before applying them. Keep one Markdown table row per decision with a link to its ID, reusable area labels and relevant paths in backticks. Use a trailing slash for a directory. Leave the path cell empty when no specific source applies. Update paths when files move. These labels help find decisions and never determine what gets published.

## Reviewing the compatibility matrix

> Everything should be tested. We only put content on the website that is effectively the result of local testing we've already done. We're not just writing what we expect to be the behavior. We're actually verifying it.

Go one by one through the entries under review and evaluate each against [MATRIX.md](MATRIX.md). Check what was tested, what the result shows and whether there’s a recorded reason for including or leaving out that particular case. Ask the [original question](MATRIX-DECISIONS.md#md-018) about what the test reveals. Read the [driver-page request](MATRIX-DECISIONS.md#md-013) and the [later clarification about build validation](MATRIX-DECISIONS.md#md-020) together.

> **Could the driver or pool reasonably have used the replacement credential given what the experiment actually supplied?**

[Search for and catalog](RESEARCH.md#ways-to-supply-a-replacement) all possible ways to supply a replacement username, password, client certificate or server CA at runtime. Check every direct interface and every pool configuration separately. If there’s no way to supply a particular field, [document that fact for that configuration on the driver page](MATRIX-DECISIONS.md#md-021). A missing test or an unchanged startup value alone cannot establish that.

[Bias toward tests that leverage features of existing poolers](MATRIX-DECISIONS.md#md-022). Keep approaches that amount to writing our own pooling implementation out of the matrix. Do not consider [pool replacement strategies](RESEARCH.md#6-check-what-happens-in-a-running-application). Keep the c3p0 and Postmodern tests that demonstrate how they internally proliferate pools.

[Document and test the working configuration](MATRIX-DECISIONS.md#md-023). Include required settings on the driver page. There’s no need to prove that an incorrectly configured version fails.

> I don't want you to infer past decisions. I want you to go directly read the transcripts from the chats.

Record only the maintainer’s own decisions. Read the original messages first. Keep repository snapshots, case inventories and implementation reports out of the log. In this file, [MATRIX.md](MATRIX.md) and the [decision log](MATRIX-DECISIONS.md), try to use or stay close to the maintainer’s own exact wording from prompts as much as possible. Quote the reason if given. Include the date, time and message position. For a reply such as “Make these changes”, read the preceding proposal and briefly identify the approved scope and its source. If the transcript is unavailable or a point is unresolved, say so. Keep API research recommendations in [API-INVESTIGATION-TODO.md](API-INVESTIGATION-TODO.md).

> We don't need machine-readable publication decisions as long as the publication decision log is easily parsable.

## Making changes

- Trace a claim from [catalog definitions](tests/cases.json), [native checks](tests/native_checks.py) or [pool extensions](tests/extensions/README.md) through the recorded result, [input inventory](tests/inventory.py), [build validation](tests/build.py) and [renderer](site/build.cjs). Edit templates in [site/](site/). Regenerate affected pages in [docs/](docs/), which GitHub Pages serves directly.
- Use test credentials and isolated local clusters. Keep secrets out of commands, reports and examples. Preserve the case ID and replay path when a case moves. Regenerate reports with the affected suites. Never hand-edit a result or fingerprint to make a check pass.
- Keep the first login, replacement controls and physical reconnect distinct. A measured failure can be a passing regression test. A missing test cannot support a verdict. Check the rotating field, process boundary and exact call before generalizing.

## Verification

Run commands from the repository root. On checkouts with `docker-bake.hcl`, `docker buildx bake smoke` checks the setup. For a focused replay without rewriting reports, use a selector such as `CASES=pooled-hikari-service-user docker buildx bake test`. See [Reproduce the tests](README.md#reproduce-the-tests) for the different suite selectors, full report runs and older checkouts.

After a report or template change, run `docker buildx bake site` followed by `docker buildx bake ui` where available. See [Rebuild and test the site](README.md#rebuild-and-test-the-site) for local instructions. Inspect generated pages, links, anchors and the sitemap alongside source changes.

For documentation-only changes, check relative links, anchors, indexed paths and case IDs. Verify any quoted counts against the source cited. Run `git diff --check` and review new files as well. State which checks ran and distinguish recorded evidence from experiments you reran.
