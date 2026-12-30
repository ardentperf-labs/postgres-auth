# What belongs in the credential rotation matrix?

> **Does the test reveal something about the driver that we couldn't establish from the application configuration alone?** we're not looking for things that would be obvious to any developer or user (eg. i call "connect with password X" and it connects with password X). the goal is to better understand driver behavior and do it empirically rather than through code inspection.

The [original question](MATRIX-DECISIONS.md#md-018) applies to drivers and connection pools. Will the next physical connection use the replacement credential while the app keeps running?

> **Could the driver or pool reasonably have used the replacement credential given what the experiment actually supplied?**

Ask [this question](MATRIX-DECISIONS.md#md-021) for the username, password, client certificate and server CA separately. What changed at the interface the driver or pool used? Did the app call it again with a new value, update the existing pool, supply a callback or change the contents of a referenced file? A driver that receives a path might resolve it only once. That’s worth testing. If the app only ever passed the original value, the result alone tells us nothing about how the driver handles a replacement.

Use [RESEARCH.md](RESEARCH.md) for the test procedure, [MATRIX-DECISIONS.md](MATRIX-DECISIONS.md) for the maintainer’s decisions and reasons, and [API-INVESTIGATION-TODO.md](API-INVESTIGATION-TODO.md) for outstanding API research.

## Require a measured result

> I don't want to publish anything that's not tested.

The [original testing instructions](MATRIX-DECISIONS.md#md-001) also spell out why we show [both outcomes](MATRIX-DECISIONS.md#md-007).

> And the compatibility matrix needs to also show what does not work as well as what does work.

A verdict needs a working first login through the same source, a verified replacement and a new physical login or a demonstrated failure after replacement. Check the authenticated role, password controls, certificate serial or server trust as appropriate. Cite the exact versions, call, settings, test ID and replay instructions.

- **✅ Automatic rotation** means the new connection used the replacement in the running process. Read the controls column to see whether that required application code.
- **❌ Restart/reload required** means the tested setup retained old state or failed to reconnect after a verified change. A restart still needs correct effective inputs.
- **No verdict** for untested, inconclusive or first-login-only evidence, or when the experiment never gave the driver a way to use the replacement. Keep the observation where it helps explain the setup. A missing row says nothing about support.

## How to decide what to include

> I don't think it should just be a strict one configuration per pool type of a decision.

The [single best working config](MATRIX-DECISIONS.md#md-013) was a request about what to document on the driver page. The [later clarification](MATRIX-DECISIONS.md#md-020) concerns what to include in the matrix. Go through the entries one by one. For each case, identify the **field being rotated** and what the driver actually receives.

> if there's a working correct config then we just demonstrate that - we dont need to prove that incorrect configs dont work (one would expect that)

[Document the required settings on the driver page and test that configuration](MATRIX-DECISIONS.md#md-023). Skip a second row whose only difference is leaving out a required option. A correctly configured interface that still retains old credentials can reveal a real limitation. Keep that evidence even when another interface works.

> Both the app and the driver are able to do both pass by value and pass by reference. These are two separate concepts.

Use the [distinction between values and references](MATRIX-DECISIONS.md#md-014) and the [direct and pooled examples](MATRIX-DECISIONS.md#md-015) when comparing cases.

| Setup | Current guidance | Examples from the site |
| --- | --- | --- |
| Direct, fixed value | Keep useful precedence, role and size checks outside the matrix. Repeating `connect(password=X)` already determines the input. | [Explicit psycopg username](docs/drivers/python-psycopg/index.html#psy-native-service-kwargs-direct) |
| Direct, reference | Include distinct resolution behavior, even if the file is opened only once. | [pgx DSN](docs/drivers/go-pgx/index.html#go-direct-service-password) · [Parsed settings](docs/drivers/go-pgx/index.html#go-parsed-service-password) |
| Pooled, value | Ask what happens when the app supplies a new value. A startup role alone is a control. | [Startup role](docs/drivers/python-asyncpg/index.html#pooled-async-passfile-user) · [SQLx update](docs/drivers/rust-sqlx/index.html#provider-sqlx-username) |
| Pooled, reference | Ask whether the pool preserves the driver’s ability to use a replacement. Compare with the direct interface. | [Password file](docs/drivers/rust-sqlx/index.html#pooled-sqlx-pass) · [TLS](docs/drivers/go-pgx/index.html#pooled-pgx-cert) |
| Inherited value of the rotating field | Keep as supporting evidence in both modes. A separate helper cannot rewrite an inherited credential. | [`PGUSER`](docs/drivers/php-amp-postgres/index.html#pooled-amp-pass-user) · [`PGPASSWORD`](docs/drivers/go-pgx/index.html#go-pool-environment) |
| Direct, application code | Assume the app can supply fresh credentials or construct a fresh TLS context each time it connects. Show the no qualifying test symbol on driver pages. Keep these assumptions out of the matrix. | [Direct inputs](docs/drivers/swift-postgresnio/index.html#direct-inputs) |
| Pooled, application code | Distinguish pre-login callbacks, updates and checkout arguments. Identify the fields each can change. | [Password-only hook](docs/drivers/csharp-npgsql/index.html#provider-net-username) · [Postmodern checkout](docs/drivers/common-lisp-cl-postgres/index.html#provider-lisp-password) |

> startup env vars shouldnt be used for something that needs to rotate, but it can have a reference telling the app where to find it

Under this [startup rule](MATRIX-DECISIONS.md#md-017), a fixed `PGUSER` can accompany a rotating password. A stable `PGPASSFILE` or `PGSERVICEFILE` points to contents a helper can replace. [Writing process variables inside a callback](docs/drivers/cpp-taopq/index.html#provider-tao-password) requires application code. A fixture reading a URL file at startup can still pass the username by value and the password by reference.

For example, the [Amp pool](docs/drivers/php-amp-postgres/index.html#pooled-amp-pass-user) inherited `PGUSER=app`. Adding a password-file entry for `next_app` left the selected role unchanged. Even a pool that reread the file would have used `app`. The test illustrates role selection. The same pool [picked up a replacement password](docs/drivers/php-amp-postgres/index.html#pooled-amp-pass) and [changed roles through a named service](docs/drivers/php-amp-postgres/index.html#pooled-amp-service-user) with the explicit role omitted.

Compare the calls, where the credential comes from, when it is read and what the application does to the pool. Two configurations of the same pool can teach us different things even when their outcomes match. A repeat run can stay in the regression suite. An untested case stays open.

### Frameworks and wrappers

[Include frameworks and wrappers](MATRIX-DECISIONS.md#md-035) in the compatibility matrix when they introduce a distinct credential input, change credential precedence, or materially affect rotation behavior.

Keep **Pool config** as the heading. Put the framework in parentheses after the pool name or Direct, as in `HikariCP (Slick)` and `Direct (Exposed)`. If the pool already has a qualifier, [use one pair of parentheses](MATRIX-DECISIONS.md#md-038), as in `Npgsql (implicit pooling · Entity Framework Core)`. Keep the direct or pooled classification based on who manages the physical connection. First-login failures and unchanged startup credentials still belong outside the matrix.

### Who manages the pool?

> ideally we're leveraging features of existing poolers. we can note on a driver page if a more complex approach might work, but i dont think we should have test matrix entries for almost writing our own pooling implementation

[Bias toward tests that don’t require a lot of bespoke code](MATRIX-DECISIONS.md#md-022). Look first for settings, a built-in update, checkout arguments or a small callback that supplies the current credentials. Who manages checkout, reuse, limits and retirement? A function that returns a new login can leave all of that to the pool. An application that tracks leases, routes borrowers between pools and drains old pools itself has taken on connection management. Keep that approach out of the matrix. A brief driver-page note can explain the extra work and the limits of the evidence.

[Check ordinary connection constructors too](MATRIX-DECISIONS.md#md-038). When the driver selects and reuses a pool from the supplied connection string, changing the login can qualify as checkout arguments. Keep that configuration separate from opening a connection on an already built data source.

## Give other evidence a home

> One final thing. I want to make sure for every single driver/poolconfig that if the driver doesn't provide any possible API for giving it an updated username password certificate or server CA at runtime then I want to make sure we document that fact for that particular driver/poolconfig.

[Check every direct interface and pool configuration](MATRIX-DECISIONS.md#md-021) for all four fields. [Search for every way to supply a replacement](RESEARCH.md#ways-to-supply-a-replacement), including settings, file references and application code. Document a verified limitation on the driver page under the exact version, call, configuration and field. Link the evidence. A password-only callback leaves other ways of changing the username open. Explain what the existing pool lacks. Keep explicit pool replacement off driver pages. Keep unresolved searches in the research notes. A missing API by itself earns no rotation verdict.

- **Driver pages** collect direct and pooled observations, settings, versions, examples, replay commands and links to evidence. Explain [precedence and escaping](MATRIX-DECISIONS.md#md-009), [first-login failures](MATRIX-DECISIONS.md#md-016), role selection and [password limits](MATRIX-DECISIONS.md#md-010) there. For [Postmodern](MATRIX-DECISIONS.md#md-019), keep both green checks and call out the risk of accumulated idle connections in a warning box near the top of the driver page.
- **Live reload** covers direct calls and updates to an existing pool. Do not consider [pool replacement](docs/guide/index.html#pool-replacement) as a rotation strategy. Where settings leave a gap, show the smallest tested change and preserve the native result. See [when to include live reload examples](MATRIX-DECISIONS.md#md-011).
- **Research and regression suites** retain controls, repeated measurements and broader scenarios. Preserve failures and uncertainty. A combined credential trial cannot substitute for an isolated field test.

## Record a decision

> What seems more valuable is actually to accumulate a list of decisions that we make over time about including or not including particular cases and the reasoning behind each of those decisions. Having a history of actual decisions and reasons gives us a much stronger sense and foundation to figure out our inclusion criteria.

Read the original chat. Quote the decision and the reasons given in the [decision log](MATRIX-DECISIONS.md), with the timestamp and affected cases. When a reply approves a proposal, read both messages and identify the scope the maintainer approved. If the chat doesn’t record a reason, leave it open. [Index the decision](AGENTS.md#find-decisions-for-your-change) by area and relevant source paths. Keep build output and case inventories out of the log. Group cases only when the same decision covers them. If the decision changes, link the old and new entries and keep both.

Keep API research proposals in `API-INVESTIGATION-TODO.md` until decided. When a pattern recurs, update this guide and cite the decisions behind it. The [review request](MATRIX-DECISIONS.md#md-024) separates experiment validation from publication. Use the [selection code](tests/publication.py) to compare the exact call, field and intervention. A new experiment needs review before it earns a matrix row. Run `docker buildx bake coverage` to see measured cases, their placement and open questions by configuration. Several working methods can coexist. For each driver and connection mode, show a tested rotation method or evidence of an API limitation for each of the four fields. A tested method can appear on the driver page without a matrix row. Replacing a pool does not establish that the existing pool can take an update. Record unresolved questions in the investigation plan so the generated report can be discarded.
