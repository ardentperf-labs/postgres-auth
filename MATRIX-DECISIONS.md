# Matrix publication decisions

Only the maintainer’s decisions and stated reasons belong here. Each quotation comes from a project chat. The date, time and message position identify the source. Short notes clarify the scope of an approval when the reply depends on an earlier proposal.

## Decisions

Entries follow the first quoted message for each decision. Later clarifications stay with the original request.

The area and path labels are navigation aids. Paths are relative to the project root. A trailing slash covers a directory. See [how to look up decisions](AGENTS.md#find-decisions-for-your-change).

| Decision | Areas | Paths |
| --- | --- | --- |
| [MD-001](#md-001) Local tests and negative results | `testing` `matrix` | `tests/` `site/build.cjs` |
| [MD-002](#md-002) Direct calls and real pools | `testing` `pooling` | `tests/catalog.py` `tests/pools/` `tests/native/pools/` `tests/extensions/` |
| [MD-003](#md-003) Server CA rotation | `matrix` `tls` `testing` | `tests/run.py` `tests/cases.json` `site/build.cjs` |
| [MD-004](#md-004) Password and JWT-SVID comparison | `passwords` `spiffe` `testing` | `tests/run.py` `tests/native/go/` `tests/native/workload/` |
| [MD-005](#md-005) Length measurements | `passwords` `lengths` `driver-pages` | `tests/lengths.py` `tests/build.py` `site/build.cjs` |
| [MD-006](#md-006) Describe retained inputs | `matrix` `delivery` | `tests/cases.json` `tests/inventory.py` `site/build.cjs` |
| [MD-007](#md-007) Two rotation outcomes | `matrix` `driver-pages` | `site/matrix.html` `site/build.cjs` `tests/ui/check.py` |
| [MD-008](#md-008) Existing applications and SPIFFE Helper | `delivery` `spiffe` `driver-pages` | `tests/inventory.py` `tests/native/go/` `tests/native/workload/` `site/driver.html` |
| [MD-009](#md-009) Precedence and escaping | `driver-pages` `precedence` | `site/precedence.cjs` `site/escaping.cjs` `tests/native/` |
| [MD-010](#md-010) Password limit labels | `lengths` `passwords` `driver-pages` | `tests/lengths.py` `site/drivers.html` `site/build.cjs` `tests/ui/check.py` |
| [MD-011](#md-011) Live reload examples | `live-reload` `driver-pages` | `site/runtime.cjs` `tests/live/` `tests/spring/` |
| [MD-012](#md-012) Pool names and the psql CLI | `pooling` `matrix` | `tests/clients.py` `tests/build.py` `site/matrix.html` `site/build.cjs` |
| [MD-013](#md-013) App-supplied credentials | `pooling` `driver-pages` `callbacks` `matrix` | `tests/extensions/` `site/driver.html` `site/build.cjs` `site/matrix.html` |
| [MD-014](#md-014) Values and references | `delivery` `matrix` | `tests/inventory.py` `site/guide.html` |
| [MD-015](#md-015) Redundant direct inputs | `matrix` `delivery` `pooling` `precedence` `callbacks` | `tests/inventory.py` `tests/native/go/` `site/build.cjs` `site/precedence.cjs` |
| [MD-016](#md-016) First-login failures | `matrix` `driver-pages` `precedence` | `tests/build.py` `site/build.cjs` `site/precedence.cjs` `site/escaping.cjs` |
| [MD-017](#md-017) Startup variables and role selection | `matrix` `delivery` `precedence` `callbacks` | `tests/languages.py` `tests/native/go/` `tests/inventory.py` `site/precedence.cjs` `site/build.cjs` |
| [MD-018](#md-018) What a test reveals | `testing` `matrix` | `tests/` `RESEARCH.md` `MATRIX.md` |
| [MD-019](#md-019) Postmodern checkout and idle sessions | `postmodern` `pooling` `driver-pages` | `tests/extensions/other/lisp.lisp` `tests/extensions/other/check.py` `site/build.cjs` |
| [MD-020](#md-020) Publication and build validation | `validation` `matrix` `pooling` | `tests/build.py` `tests/extensions/reports.py` `tests/ui/check.py` `MATRIX.md` `MATRIX-DECISIONS.md` |
| [MD-021](#md-021) Ways to supply a replacement credential | `testing` `matrix` `delivery` `pooling` `callbacks` `tls` `driver-pages` | `RESEARCH.md` `MATRIX.md` `tests/` `site/driver.html` `site/build.cjs` |
| [MD-022](#md-022) Leverage features of existing poolers | `testing` `matrix` `pooling` `callbacks` `live-reload` `driver-pages` | `RESEARCH.md` `MATRIX.md` `tests/pools/` `tests/extensions/` `tests/live/` `tests/reload/` `site/driver.html` `site/runtime.cjs` |
| [MD-023](#md-023) Demonstrate the working configuration | `testing` `matrix` `pooling` `driver-pages` | `RESEARCH.md` `MATRIX.md` `tests/` `tests/extensions/java/` `site/driver.html` `site/build.cjs` |
| [MD-024](#md-024) Implement the local matrix review | `testing` `matrix` `validation` `pooling` `driver-pages` | `MATRIX.md` `tests/` `tests/extensions/` `tests/publication.py` `tests/runtime_limits.py` `site/` `site/build.cjs` |
| [MD-025](#md-025) Exclude pool replacement strategies | `pooling` `testing` `driver-pages` | `RESEARCH.md` `MATRIX.md` `site/guide.html` `site/runtime.cjs` `tests/runtime_limits.py` |
| [MD-026](#md-026) Label five credential rotation mechanisms | `pooling` `driver-pages` | `site/build.cjs` `site/callbacks.cjs` `site/driver.html` `site/drivers.html` `site/guide.html` |
| [MD-027](#md-027) Group rotation APIs with application examples and use simple SVG icons | `driver-pages` `callbacks` | `site/driver.html` `site/build.cjs` `site/callbacks.cjs` `docs/style.css` |
| [MD-028](#md-028) Use the unoutlined factory and checkout icons | `driver-pages` `callbacks` | `site/callbacks.cjs` |
| [MD-029](#md-029) Put the driver API key on one line | `driver-pages` `callbacks` | `site/drivers.html` `docs/style.css` |
| [MD-030](#md-030) Rename the credential provider category to Credential Callback | `driver-pages` `callbacks` | `site/callbacks.cjs` `RESEARCH.md` `tests/ui/check.py` |
| [MD-031](#md-031) Driver APIs for credential rotation | `driver-pages` `callbacks` | `site/drivers.html` |
| [MD-032](#md-032) Explain the Reload label | `driver-pages` `live-reload` | `site/drivers.html` |
| [MD-033](#md-033) Shorten the Below 1 MiB explanation | `driver-pages` `lengths` | `site/drivers.html` |
| [MD-034](#md-034) Clarify three rotation API labels and allow wrapping | `driver-pages` `callbacks` | `site/callbacks.cjs` `site/drivers.html` `tests/ui/check.py` `RESEARCH.md` |
| [MD-035](#md-035) Frameworks and wrappers in Pool config | `matrix` `pooling` `testing` `driver-pages` | `MATRIX.md` `tests/discovery/managed/wrappers/` `tests/wrapper_matrix.py` `site/build.cjs` |
| [MD-036](#md-036) Preserve connection pooling during rotation | `pooling` `driver-pages` `providers` `testing` | `site/guide.html` `site/providers.html` `site/build.cjs` `site/about.html` `tests/pool_keys/` |
| [MD-037](#md-037) Separate database scalability from custom pool management | `pooling` `driver-pages` `providers` | `site/guide.html` `site/providers.html` `site/build.cjs` `site/about.html` `tests/ui/check.py` |
| [MD-038](#md-038) Include driver-managed pool selection at checkout | `pooling` `driver-pages` `matrix` | `tests/implicit_net/` `tests/implicit_native/` `tests/implicit_jvm/` `tests/implicit_matrix.py` `site/build.cjs` |

### MD-001

**Test locally and show what works and what fails**

**Maintainer** · 2026-12-20 01:18:09 UTC · position 0

> Everything should be tested. We only put content on the website that is effectively the result of local testing we've already done. We're not just writing what we expect to be the behavior. We're actually verifying it.

**Maintainer** · 2026-12-20 01:35:28 UTC · position 91

> I want you to include every single language and scenario from the original prompt. And the compatibility matrix needs to also show what does not work as well as what does work.

**Maintainer** · 2026-12-20 02:28:35 UTC · position 344

> Also let’s make sure the tests are minimal and readable, and include for each case a link to the test definition on GitHub so someone could reproduce it

### MD-002

**Test direct calls and real pools independently**

**Maintainer** · 2026-12-20 01:18:09 UTC · position 0

> This is about a new physical connection from the same running pool.

**Maintainer** · 2026-12-20 07:38:07 UTC · position 1032

> Direct connections and pooled connections can be completely independent tests.

**Maintainer** · 2026-12-20 07:38:07 UTC · position 1032

> Replace all 14 custom pools with the established libraries where possible. For poolers we still need to report the client used but a direct connection with that client is a separate test. External poolers like pgbouncer remain out of scope.

**Maintainer** · 2026-12-20 07:38:50 UTC · position 1039

> Also let’s test with the latest Postgres 19

### MD-003

**Include the server CA as a fourth rotation category**

**Maintainer** · 2026-12-20 02:47:14 UTC · position 437

> I'd like to just focus on fundamentals. One category is rotating a cert. One category is rotating a password. One category is rotating a username.

**Maintainer** · 2026-12-20 02:49:00 UTC · position 445

> Yes move that out. Test it for all drivers/clients that support server trust.

The initial decision was to test server trust separately from the main matrix. The approval refers to the assistant’s proposal at 2026-12-20 02:47:59 UTC, position 443.

**Maintainer** · 2026-12-20 06:50:58 UTC · position 836

> Could the server CA simply be a fourth rotation category?

**Maintainer** · 2026-12-20 06:52:34 UTC · position 844

> Yes the assumption is that the client will require server CA to be verifiable. Update

This changed the earlier decision and brought server CA rotation into the matrix. The approval refers to the assistant’s proposal at 2026-12-20 06:51:10 UTC, position 837.

### MD-004

**Avoid duplicate 4 KiB password and JWT-SVID tests when the results always match**

**Maintainer** · 2026-12-20 02:50:29 UTC · position 459

> For password tests be sure to test with something long that includes special chars. So that it covers the JWT/IAM cases

**Maintainer** · 2026-12-20 10:54:47 UTC · position 1611

> If we've never seen a single case with different results, then I don't think we need two tests.

### MD-005

**Measure password length and leave out the username limit**

**Maintainer** · 2026-12-20 10:38:13 UTC · position 1540

> ok the 63-byte postgres limit on username does not need to be tested and reported in this project

**Maintainer** · 2026-12-27 05:37:06 UTC · position 159

> keep the max password length test on the driver pages.

### MD-006

**Describe exactly what the application retains**

**Maintainer** · 2026-12-20 11:40:02 UTC · position 1757

> Review every use of “fixed” in the test matrix and replace it with wording that precisely describes how the credential is supplied or retained, such as “Username in connection string” or “Username read at startup.” Make clear what the test harness rotates and what the application retains. Avoid labels that imply the test outcome.

### MD-007

**Two outcomes for tested configurations**

**Maintainer** · 2026-12-27 05:05:36 UTC · position 151

> we dont need to list untested configs. i'd categorize every config we test as automatic rotation or restart required.

**Maintainer** · 2026-12-27 05:37:06 UTC · position 159

> first column green check or red X based on automatic rotation.

**Maintainer** · 2026-12-27 09:41:48 UTC · position 736

> Lets update "restart required" to "restart/reload required" throughout all pages.

### MD-008

**Existing applications, credential sources and SPIFFE Helper**

**Maintainer** · 2026-12-27 05:05:36 UTC · position 151

> a major goal here is how to get legacy existing code to work.

**Maintainer** · 2026-12-27 05:37:06 UTC · position 159

> extend the central contribution to include spiffe helper with a golang app too (cover both cases where pg auth needs cert and where it needs jwt svid).

**Maintainer** · 2026-12-27 05:37:06 UTC · position 159

> creds pass-by-value versus pass-by-reference is a very useful distinction. write a research plan based on inventory of conn interfaces and then cred sources (incl omissions and precedence) for each driver. i agree with creating a page for each driver.

**Maintainer** · 2026-12-27 05:37:06 UTC · position 159

> i want to focus on testing cases where we dont write custom code (the COTS software or legacy software case).

### MD-009

**Precedence and escaping on the driver page**

**Maintainer** · 2026-12-27 06:01:05 UTC · position 288

> in cases where there's precedence/priority between different locations that we have discovered, make sure to document that on the driver page

**Maintainer** · 2026-12-27 09:28:58 UTC · position 674

> make sure individual driver pages cover any quoting/escaping specifics

### MD-010

**Which cases count toward the password limit label**

**Maintainer** · 2026-12-27 07:50:54 UTC · position 340

> On the list of drivers, let's just indicate the drivers which have any cases where they don't accept a full megabyte, where the maximum length is shorter.

**Maintainer** · 2026-12-27 23:07:01 UTC · position 73

> note that we want the 1MB tag if there are any cases at all which have limits lower than it

**Maintainer** · 2026-12-27 23:14:39 UTC · position 120

> fix our test code, remove artificial limits and re-test. try to expand OS limits and re-test.

**Maintainer** · 2026-12-27 23:51:20 UTC · position 189

> add the below 1MB label to the rotation results table on the driver pages too.

### MD-011

**When to include live reload examples**

**Maintainer** · 2026-12-27 08:25:40 UTC · position 402

> I think the information about live reload belongs on each individual driver page for that driver. Toward the bottom, let's give guidance about how someone can set up live reloads for that driver if it's needed, assuming they have source code at level access. This would really only apply to cases where the driver doesn't already read changed files on its own.

**Maintainer** · 2026-12-27 08:31:00 UTC · position 430

> we want the simplest possible approaches to live reload examples (least possible LOC, ideally just config eg. with spring boot)

**Maintainer** · 2026-12-27 08:41:08 UTC · position 483

> dont include any untested info. test it

### MD-012

**Individual poolers and the psql CLI**

**Maintainer** · 2026-12-27 11:14:03 UTC · position 1330

> Add Golang's database/SQL connection pooler. Check for any other poolers that we missed.

**Maintainer** · 2026-12-27 11:33:46 UTC · position 1485

> i dont think we need psql CLI as a "driver"

**Maintainer** · 2026-12-27 11:59:08 UTC · position 1508

> in the matrix modes dropdown list each pooler, not just a generic pooler filter.

### MD-013

**App-supplied credentials for pooled connections**

**Maintainer** · 2026-12-27 11:59:08 UTC · position 1508

> lets update every driver page with a new heading/section covering app-supplied creds for pooled conns, below live reload guidance. add new tests to cover this. focus on documenting a single best working config. if there is no working config then document the single best config we attempted.

**Maintainer** · 2026-12-27 17:02:05 UTC · position 1619

> Get rid of the new all configurations drop down that we added. We can use the app settings drop down, if we want to filter to only application code.

See [MD-020](#md-020) for the later clarification about deciding what to include in the matrix.

### MD-014

**Who reads the credential and how it is passed**

**Maintainer** · 2026-12-27 21:43:41 UTC · position 1830

> Both the app and the driver are able to do both pass by value and pass by reference. These are two separate concepts.

**Maintainer** · 2026-12-27 21:44:01 UTC · position 1835

> But it is true that most apps read their settings once at startup.

**Maintainer** · 2026-12-27 21:53:27 UTC · position 1857

> Both apps and drivers can receive a credential or a reference to it.

### MD-015

**Remove redundant direct values and keep meaningful driver behavior**

**Maintainer** · 2026-12-27 22:09:34 UTC · position 1883

> An application making direct connections will pass in whatever password it has. If it doesn't read an updated settings file for the application, then of course it's going to continue passing in an old password.

**Maintainer** · 2026-12-27 22:09:34 UTC · position 1883

> It's worth testing with connection pools, but that's for a different reason. That's because we discovered that there are a few cases where a connection pool caches a password, surprisingly, and we also needed to establish exactly how to use callbacks with connection pools when updating credentials. in code.

**Maintainer** · 2026-12-27 22:12:41 UTC · position 1889

> Go ahead and make this change, removing the direct pass by value cases that are completely redundant and unnecessary, but keeping the interesting direct connection cases that show meaningful driver behavior and the tests that illustrate credential precedents on individual driver behavior. pages involving inline credentials.

The decision kept direct reference tests, pooled values and references, and pool callbacks. It kept inline precedence evidence on driver pages. The approval refers to the assistant’s proposal at 2026-12-27 22:10:05 UTC, position 1887.

### MD-016

**Keep first-login failures out of rotation results and preserve the evidence**

**Maintainer** · 2026-12-27 23:02:28 UTC · position 43

> Make these changes and revisit the password length measurements.

Rotation requires a successful first login. Keep these tests for regression coverage and explain what they show under precedence or escaping on the driver page. The approval refers to the assistant’s proposal at 2026-12-27 23:01:22 UTC, position 41.

### MD-017

**Startup values, file references and pooled usernames**

**Maintainer** · 2026-12-27 23:32:30 UTC · position 205

> a startup var can't be used to rotate creds. and if the app can do rotations post-startup w vars then it can use the same method to set the initial password.

**Maintainer** · 2026-12-27 23:47:34 UTC · position 312

> startup env vars shouldnt be used for something that needs to rotate, but it can have a reference telling the app where to find it

**Maintainer** · 2026-12-28 00:07:00 UTC · position 426

> does this include reasoning behind moving pooled username tests to role-selection evidence (and preserve that example for history)? same for removing first-login failures?

### MD-018

**The question a matrix test should answer**

**Maintainer** · 2026-12-28 00:03:40 UTC · position 414

> **Does the test reveal something about the driver that we couldn't establish from the application configuration alone?** we're not looking for things that would be obvious to any developer or user (eg. i call "connect with password X" and it connects with password X). the goal is to better understand driver behavior and do it empirically rather than through code inspection.

### MD-019

**Postmodern — keep both green checks and warn about accumulated idle connections**

**Maintainer** · 2026-12-28 01:01:35 UTC · position 66

> Yes, update the document. I want to keep both green checks for postmodern, but I am very concerned about the operational concern of accumulated idle connections, and I think we should call that out in a warning card or a warning box near the top of the driver page.

### MD-020

**How to decide which tested configurations to include**

**Maintainer** · 2026-12-28 01:38:57 UTC · position 88

> I agree that the build validation seems a little overly strict. I don't want to publish anything that's not tested. But the decision about what to include and what to not include is a little bit more complicated as reflected in the matrix markdown guidance document. I don't think it should just be a strict one configuration per pool type of a decision.

**Maintainer** · 2026-12-28 01:38:57 UTC · position 88

> What seems more valuable is actually to accumulate a list of decisions that we make over time about including or not including particular cases and the reasoning behind each of those decisions. Having a history of actual decisions and reasons gives us a much stronger sense and foundation to figure out our inclusion criteria.

**Maintainer** · 2026-12-28 01:48:46 UTC · position 93

> We don't need machine-readable publication decisions as long as the publication decision log is easily parsable.

**Maintainer** · 2026-12-28 02:33:45 UTC · position 290

> The decision log only needs to document my own decisions. It does not need to document the state of the code repo at some particular commit. Pre-launch, this code is a moving target.

### MD-021

**Could the driver or pool have used the replacement credential?**

**Maintainer** · 2026-12-28 02:47:35 UTC · position 401

> Is there an opportunity to recall with a new value but the new value is not being used somehow? It's not a particularly profound insight if a new value is never passed into the system that the new value is not used.

**Maintainer** · 2026-12-28 02:59:48 UTC · position 417

> "**Could the driver or pool reasonably have used the replacement credential given what the experiment actually supplied?**" this is a good original principle. and we should search for and catalog all possible means where a replacement credential could possibly be supplied to a driver (both direct and with pooling). There may be cases where a driver or connection pool simply doesn't provide any function that could conceivably provide a replacement credential. That is something to document on the driver pages if there's no possible way to do it. (for username, password, certificate or server CA)

The quoted question came from the assistant’s proposal at 2026-12-28 02:49:09 UTC, position 415. This clarifies the [earlier discussion of pooled values](#md-015) and [what a test reveals](#md-018).

**Maintainer** · 2026-12-28 03:21:55 UTC · position 548

> One final thing. I want to make sure for every single driver/poolconfig that if the driver doesn't provide any possible API for giving it an updated username password certificate or server CA at runtime then I want to make sure we document that fact for that particular driver/poolconfig.

### MD-022

**Leverage features of existing poolers**

**Maintainer** · 2026-12-28 03:08:27 UTC · position 474

> bias toward tests that don't require a lot of bespoke code for managing pools (where basically we're implementing a whole conn mgmt system ourselves). we don't want to end up almost writing our own conn pooling system layered on top of the existing conn pool library. ideally we're leveraging features of existing poolers. we can note on a driver page if a more complex approach might work, but i dont think we should have test matrix entries for almost writing our own pooling implementation

### MD-023

**Document and test the working configuration**

**Maintainer** · 2026-12-28 03:10:19 UTC · position 486

> in cases where specific configuration is required for rotation to work correctly (alternateUsernameAllowed=true sounds like maybe this?) just be sure to document the "correct" config on the driver page and then test with the correct config. if there's a working correct config then we just demonstrate that - we dont need to prove that incorrect configs dont work (one would expect that)

### MD-024

**Implement the local matrix review**

**Maintainer** · 2026-12-28 03:38:04 UTC · position 706

> carefully read  /home/worker/.t3/projects/postgres-auth/MATRIX-REVIEW.md and use subagents to review and implement all recommendations

This refers to the 2026-12-28 local review of the matrix at `a7a579d`. It covers the proposed moves to supporting evidence, repeated setups, new credential interfaces, runtime limits and the separation of experiment validation from publication. The individual investigations remain subject to [the testing requirement](#md-001), [what the test reveals](#md-018) and [the replacement question](#md-021).

### MD-025

**Exclude pool replacement strategies**

**Maintainer** · 2026-12-28 19:57:01 UTC · position 135

> If a credential is rotating every few minutes, such as with the case of JWTSVIDs, then a pool connection pool would never last more than a few minutes, which basically undermines the entire purpose of having a connection pool in the 1st place.

**Maintainer** · 2026-12-28 19:57:59 UTC · position 138

> I actually think connection pool replacement needs to be presented as a flat out anti-pattern, which may be suggested by AI agents.

**Maintainer** · 2026-12-28 20:17:40 UTC · position 141

> i'd slightly soften the warning in that pool replacement could be an acceptable workaround to avoid hard app restarts (albeit still an antipattern in general) as long as the credential lifetime was sufficiently large - i'd recommend at least 3x the max connection lifetime within the pool.

> On the individual driver pages, I do not want to retain anything about explicitly coded pool replacement, since this is considered an anti-pattern. i do want to keep c3p0 and postmodern tests which demonstrate how they internally proliferate pools, and a link back to the guide warning that explains how to safely use this despite it being an antipattern.

> do update the research guidance to explicitly not consider pool replacement strategies.

### MD-026

**Label five credential rotation mechanisms**

**Maintainer** · 2026-12-28 20:17:40 UTC · position 141

> For each individual driver, lets also include a link to the driver's API documentation and a list of the callback functions available.

> on the main driver list page, add the emoji label next to every driver providing at least one API callback function in the category.

**Maintainer** · 2026-12-28 20:24:41 UTC · position 194

> 2 more badges, for a total of 5:
>
> Credential provider — supplies current credentials through a callback (incl npgsql periodic provider), Cache refresh — invalidates or refreshes cached credentials, Connection factory — creates physical connections using current credentials, Runtime update — updates credentials in an existing pool, Checkout arguments — supplies credentials when borrowing a connection.

### MD-027

**Group rotation APIs with application examples and use simple SVG icons**

**Maintainer** · 2026-12-28 21:02:45 UTC · position 228

> First of all, the breadcrumb in the top left corner should go back to the driver list and move the filtered matrix search to the top right corner, swapping those two links. Second, I'd like you to merge the Credential Rotation API section in with the App Credential section at the end. Come up with a better heading name for this section and leave it at the end. Move the connection interface list above the rotation results, And add a succinct, terse, one-sentence explanation under the heading ELI5 what connection interfaces are/mean.

> In the driver directory page, let's move the emojis to be after the other labels. and switch it to a consistent set of SVG icons. make sure the icons are visually very simple. the factory emoji in particular is too busy and doesn't look great at small size.

### MD-028

**Use the unoutlined factory and checkout icons**

**Maintainer** · 2026-12-28 21:56:17 UTC · position 277

> I'm interested in the F6 and P3 combination. Would the squares represent individual connections inside of a single connection pool?

**Maintainer** · 2026-12-28 21:58:05 UTC · position 286

> What if you made the arrow slightly larger so that it extends outside the space of the three squares a little bit just to make it a little more visually distinctive And I agree, let's not use the outlined versions.

This refers to the comparison requested at position 280, with three squares and a plus sign for connection factory (F6) or an outward arrow for checkout arguments (P3).

### MD-029

**Put the driver API key on one line**

**Maintainer** · 2026-12-28 22:05:33 UTC · position 305

> On the main driver page, I'd like to change credential rotation APIs to say driver APIs for connection rotation. Remove the explanatory paragraph that says to select a symbol to see its rotation APIs, and then compress the whole thing to a single line using a dash similarly to the three lines above, and then having the key to the right of the dash.

### MD-030

**Rename the credential provider category to Credential Callback**

**Maintainer** · 2026-12-28 22:08:41 UTC · position 323

> Yes, rename it to Credential Callback.

The proposal at position 321 (2026-12-28 22:08:10 UTC) covered the [API category](#md-026), including periodic callbacks. External credential providers keep their existing name.

### MD-031

**Correct the [driver API key](#md-029) label**

**Maintainer** · 2026-12-28 22:09:09 UTC · position 330

> Also, it should have been driver APIs for credential rotation.

### MD-032

**Explain the Reload label**

**Maintainer** · 2026-12-28 22:11:33 UTC · position 339

> "Rotating credentials may require application code to call driver APIs."

### MD-033

**Shorten the Below 1 MiB explanation**

**Maintainer** · 2026-12-28 22:13:12 UTC · position 348

> delete "Select the label to see which input hit the limit and why. How I measured length"

### MD-034

**Clarify three rotation API labels and allow wrapping**

**Maintainer** · 2026-12-28 22:34:58 UTC · position 414

> in the categories i think "Cache refresh" might be more clear as "Credential cache refresh"
>
> also "Checkout arguments" might be more clear as "Connection pool checkout arguments"

**Maintainer** · 2026-12-28 22:35:50 UTC · position 417

> Make all three changes. I'm okay if the line wrap

The approved proposal (2026-12-28 22:35:02 UTC, position 415) added “Runtime credential update” to the two suggested labels. The legend may wrap, updating [MD-029](#md-029).

### MD-035

**Framework inclusion and naming**

**Maintainer** · 2026-12-29 11:06:23 UTC · position 2367

> I think the inclusion principle looks good. Within the taxonomy, I think frameworks can be treated the same as pool configs. thoughts?

**Maintainer** · 2026-12-29 11:10:34 UTC · position 2376

> Agreed. I like putting the framework in parentheses after the pool and then keeping pool config as the title.

**Maintainer** · 2026-12-29 11:12:26 UTC · position 2382

> Go ahead and record this inclusion principle. Add all of these recommended test cases. And follow the naming convention that we discussed.

The approved proposal (2026-12-29 11:11:19 UTC, position 2380) was to include frameworks and wrappers when they introduce a distinct credential input, change credential precedence, or materially affect rotation behavior. It covered Slick, Exposed, Npgsql.FSharp, next.jdbc and hikari-cp for the matrix and regression tests, with ScalikeJDBC and Groovy Sql for regression tests only. The naming examples (11:10:38 UTC, position 2377) included `Direct (Exposed)` and `HikariCP (Slick)`.

### MD-036

**Preserve connection pooling during rotation**

**Maintainer** · 2026-12-30 00:36:38 UTC · position 220

> Plus, we have cases where the rotation might be weekly. I think it's just that if we're talking about usernames being involved, then the highest frequency we can go is going to be that 2 digit number of hours. Whereas if usernames are out of the picture, we can get all the way down to minutes.

**Maintainer** · 2026-12-30 00:39:48 UTC · position 223

> Allow at least a two digit number of hours, giving a specific number like 12 hours can make people ask how you came up with the number 12. And while saying 2 digits does technically mean 10, the phrasing is, it sounds a little bit more approximate.

**Maintainer** · 2026-12-30 00:57:31 UTC · position 229

> Note that if there are any driver pages where the password is also part of the key for the connection pool, those still need the much stronger warning.

> I think the anti-pattern more specifically needs to be writing your own code to replace the pool on every rotation. And the anti-pattern stays in the section about writing your own applications because that's what it relates to. I would particularly like to emphasize the importance of keeping it dirt simple, to flip over, to a different credential provider that supports much shorter term credentials without rotating the username, and not requiring any code changes to do this.

> I do like the idea of adding our self-contained, rerunnable, replayable tests to the test suite and documenting them on the about page.

> Don't add any actual testing of PG bouncer. And we're not going to test any actual credential providers directly. It's the same category.

The approved proposal (2026-12-30 00:40:59 UTC, position 227), as narrowed in position 229, adds a short subsection before the existing application guidance, updates the providers page and explains tested reuse behavior on individual driver pages. Allow at least double-digit hours when the username changes. Keep weekly rotation and the three-to-four-week maximum lifetime for legacy apps. Account for many simultaneous leased usernames in shared pools. Leave lease management to the provider’s agent. Leave the helpers page, driver directory and compatibility matrix unchanged.

### MD-037

**Separate database scalability from custom pool management**

**Maintainer** · 2026-12-30 03:12:23 UTC · position 329

> And the overall advice around how frequently you can rotate credentials when you're keying into your application's connection pool should probably be reframed around the actual database health metrics that matter rather than trying to give a hard number.

**Maintainer** · 2026-12-30 03:44:14 UTC · position 344

> I still think application restarts are simpler and you don't have to worry about writing the code wrong. That might be the main reason not to do it, more so than the scalability concerns.

> The scalability concerns are valid and apply anytime you're considering a driver where connection pool replacement is going to happen under the covers because of what credentials you're rotating.

**Maintainer** · 2026-12-30 03:49:06 UTC · position 347

> This direction sounds good. Go ahead and update the entire website locally, including the diff.

The approved proposal (2026-12-30 03:44:40 UTC, position 345) supersedes the minimum rotation interval in [MD-036](#md-036). Use the Postgres Happiness Hints as rules of thumb for total connections and new connections per minute. Distinguish observed retention from untested cleanup times. Keep stronger warnings where passwords affect connection reuse. Discourage writing and maintaining custom pool replacement code because subtle concurrency and recovery bugs are easy to miss. Scheduled restarts may be simpler. Pool replacement can be an interim solution when the driver cannot refresh credentials and restarts would interrupt service. Treat revocation of established sessions as a separate correctness concern.

### MD-038

**Maintainer** · 2026-12-30 04:06:39 UTC · position 417

> I'm wondering if the function or the method for getting a connection from the connection pool effectively allows you to just pass a different username into that function and effectively get a connection from a new connection pool, which would fall into one of our categories in the API for credential rotation

**Maintainer** · 2026-12-30 04:10:21 UTC · position 427

> Yes exactly. Please add these tests to our test suite. Review every single driver for the same oversight. use subagents. Once you have identified any other gaps and added all new tests that make sense to add, then update the driver pages and matrix and website accordingly.

The approved proposal (2026-12-30 04:07:21 UTC, position 424) separates implicit NpgsqlConnection pooling from a built NpgsqlDataSource. Test username and password changes across bindings and investigate certificate and CA changes. Include verified checkout arguments in the matrix and driver badges, scope the username limitation to built data sources and retain the scalability warning.

**Maintainer** · 2026-12-30 04:31:25 UTC · position 551

> Change to those labels.

The approved labels (2026-12-30 04:30:12 UTC, position 549) are `Npgsql (explicit data source)` and `Npgsql (implicit pooling)`. Keep two Pool config entries for the same underlying pooling implementation.

**Maintainer** · 2026-12-30 04:34:04 UTC · position 566

> In the case where we have two parentheses back to back, I think it might make sense to put both of those strings in a single parentheses separated by some kind of a character. The double parentheses look a little bit weird to a user.
