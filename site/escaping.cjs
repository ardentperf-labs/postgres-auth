// Keep password file examples tied to the punctuation tests, independent of
// whether the driver reread the file on the second connection.
module.exports = function renderEscaping(rows, initial, client, repo, ruleTests) {
  const group = rows[0].group;
  const notes = [];
  const file = rows.find((r) => r.passfile);
  const failures = initial.filter((r) => r.passfile === "escaped-only");
  const pgpass = "https://www.postgresql.org/docs/current/libpq-pgpass.html";
  const connect = "https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING";
  const example = String.raw`<code>a:b\c</code>`;
  const escaped = String.raw`<code>a\:b\\c</code>`;
  if (["literal", "backslash"].includes(file?.passfile) && failures.length) {
    const backslashOnly = file.passfile === "backslash";
    const links = failures.map((failure) => {
      const control = rows.find(
        (r) => r.group === failure.group && r.connection === failure.connection && r.passfile === file.passfile,
      );
      if (!control) throw Error("Missing literal password control for " + failure.id);
      const mode = failure.connection === "direct" ? "Direct" : "Pooled";
      return `<a href="#${control.id}">${mode} · ${backslashOnly ? "Literal backslash" : "Literal"}</a> · <a href="#${failure.id}">${mode} · Escaped</a>`;
    });
    const guidance = backslashOnly
      ? String.raw`Write backslashes literally in the password file, as in <code>a\b</code>.
      Crystal splits the line at every colon, including <code>\:</code>, and keeps doubled
      backslashes. Both ${example} and the libpq form ${escaped} failed at first login.
      For a password containing a colon, pass the original value in
      <a href="#provider-crystal-password"><code>PQ::ConnInfo</code></a>.`
      : `Write ${example} unchanged in the last field of the password file.
      The libpq form ${escaped} failed at first login (<code>28P01</code>) because this
      driver kept the extra backslashes. The same escaped file worked with libpq.`;
    return `<p>${guidance}</p>
      <div class="rule-links">${links.join("<br>")}</div>${ruleTests(failures)}`;
  } else if (file?.passfile === "escaped") {
    notes.push(`In the <a href="#${file.id}">password file</a>, have the helper escape each
      colon and backslash with a backslash. For ${example}, write ${escaped} in the last field
      without quotes. This is the <a href="${pgpass}">libpq format</a>.`);
  } else if (file || failures.length) {
    throw Error("Review password file escaping for " + group);
  }

  if (client.driver === "pgJDBC") {
    notes.push(`In a <a href="https://jdbc.postgresql.org/documentation/use/">JDBC URL</a>,
      percent-encode reserved characters once. For <code>a&amp;b+</code>, write
      <code>password=a%26b%2B</code>. A separate password property takes the original value.`);
    if (rows.some((r) => r.group === "jdbc")) {
      notes.push(String.raw`In the <a href="#jdbc-native-service-password">service file</a>,
        the helper wrote colons and backslashes literally, as in <code>password=a:b\Z</code>.`);
      notes.push(`In the <a href="${repo}spring/check.py">Spring properties file</a>,
        the helper doubles backslashes and puts a backslash before each space.`);
    }
  } else if (client.driver === "Npgsql") {
    notes.push(`In an <a href="https://www.npgsql.org/doc/connection-string-parameters.html">Npgsql connection string</a>,
      put values containing semicolons in double quotes. Write each inner quote twice.
      For <code>a;b"c</code>, write <code>Password="a;b""c"</code>.`);
  } else if (group === "dart") {
    notes.push(`In the <a href="#direct-dart-startup">connection URL</a>, percent-encode
      the password once. For <code>a&amp;b+</code>, write <code>password=a%26b%2B</code>.`);
  } else if (rows.some((r) => r.source === "PGPASSWORD")) {
    notes.push(`If you use <code>PGPASSWORD</code>, the environment variable takes the
      original value, such as ${example}.`);
  } else if (!file) {
    notes.push(`Pass the original password, such as ${example}, unchanged in the
      <a href="#lengths">password field</a>. Any quoting belongs to the app’s own configuration file.`);
  }
  if (client.kind === "libpq" && rows.some((r) => r.source === "Service user")) {
    notes.push(`In a <a href="https://www.postgresql.org/docs/current/libpq-pgservice.html">service file</a>,
      write <code>user=orders@shop</code> without quotes.${
        group === "psy" ? String.raw` For the same example, write <code>password=a:b\c</code>.` : ""
      }`);
  }
  if (client.kind === "libpq" && rows.some((r) => r.interface === "URI")) {
    notes.push(`In a <a href="${connect}-URIS">libpq connection URI</a>,
      percent-encode reserved characters in each value once. For example,
      <code>orders@shop</code> becomes <code>orders%40shop</code> in the username.`);
  }
  const keywordDocs = {
    psy: connect + "-KEYWORD-VALUE",
    c: connect + "-KEYWORD-VALUE",
    pq: "https://pkg.go.dev/github.com/lib/pq#hdr-key_value_connection_strings-NewConfig",
    pgx: "https://github.com/jackc/pgx/blob/v5.13.0/pgconn/config.go#L792-L822",
  };
  if (keywordDocs[group]) {
    notes.push(String.raw`In a <a href="${keywordDocs[group]}">keyword connection string</a>,
      single-quote values with spaces. Write an apostrophe as <code>\'</code> and a
      backslash as <code>\\</code>.`);
  }
  return notes.map((note) => "<p>" + note + "</p>").join("\n");
};
