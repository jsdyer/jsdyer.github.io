# Personal lighthouse storage

The homepage links to the [lighthouse editor](https://coolcode.ca/beacons/).
It can save fictional designs in a dedicated
Cloudflare D1 database. It has no directory, accounts, user uploads or
navigation data. A display name is optional and need not be unique. Anyone
with the public link can read the design, including that name. Keep personal
information out of the design.

## Deployment

1. Create a separate D1 database named `coolcode-beacons` for the trial. Run every statement in
   [schema.sql](schema.sql) on that database. The initial setup is repeatable.
   Review later migrations separately. Keep the database separate from
   visitor statistics, reports and community discussions.
2. Run `node --test tests/beacons.test.mjs` with Node 24. The tests run the
   Worker against an in-memory SQLite database without contacting Cloudflare.
3. Deploy [worker.mjs](worker.mjs) as the `coolcode-beacons` ES module Worker with compatibility
   date `2026-01-01`. Bind only the new D1 database as `DB`. No secrets or
   account credentials are needed in the code. Enable the production endpoint
   at `https://coolcode-beacons.jeffdyer.workers.dev`. Leave observability, request logging and preview URLs off.
4. Schedule `17 * * * *` in UTC for idle cleanup. Each write also clears old
   windows. Without the timer, expired counters remain until another write.
5. Keep the editor and miniature pointed at the deployed HTTPS origin.
   Run the hub build and browser checks and publish through Pages. A Pages
   release does not deploy Worker changes.
6. Verify with a disposable design. Open it from a separate browser context,
   edit it with its private key, verify the changed public view, delete it and
   confirm the public link reports a missing light. Keep the key out of logs,
   shared links and source control.

For updates, retain the binding and existing database. Deploy compatible API
changes before clients that use them. Keep previously saved designs readable.
There is no scheduled content refresh.

## Ownership and retention

Creation returns an independently random 128-bit public ID and a 256-bit edit
key. The database stores the design, creation and update times in milliseconds,
and a SHA-256 digest of the edit key. The service cannot retrieve a lost key.
Anyone who has it can change or remove that light. The editor combines the
ID and key with a dot for backup and restore. Save this code privately. The
public link stays the same across edits. There is no revision history.

Saved designs remain until removed or the trial is retired. Deletion removes
the active row. It cannot recall downloaded copies, and provider recovery
copies may persist. For an abuse or removal request, use the public ID to
review the light. An operator can remove a confirmed offending design from
the dedicated database by exact ID. Do not ask for the private key.

The Worker never writes a raw network address into D1. Write throttling uses
a salted digest of the connecting address, action group and a fresh random
salt per ten-minute window. Expired windows and their counters are deleted
together. Cloudflare still processes network traffic to serve requests.

## API

The only browser origin allowed is `https://coolcode.ca`. Reads also work
without an Origin header. Every write needs the allowed Origin. Origin checks
limit browser access. The private key establishes edit access. Responses use JSON and
`Cache-Control: no-store`. Errors carry a short `error` message.

| Request | Input | Result |
| --- | --- | --- |
| POST /lights | JSON containing design | 201 with id and key |
| GET /lights/:id | No key | 200 with design, or 404 |
| GET /lights/:id | Optional Bearer key | Verifies ownership before returning the design |
| PUT /lights/:id | Bearer key and JSON containing design | 200 with unchanged id |
| DELETE /lights/:id | Bearer key | 200 with deleted set to true |

A supplied incorrect key gives 403. Send keys only in the Authorization
header. No endpoint accepts a query string. A typical create or update body is

```json
{"design":{"name":"Evening bell","keeper":"","scene":"atlantic","sky":"sunset","shape":"square","house":"attached","tower":"bands","paint":"black","lamp":"warm","extra":"sailboat","times":[5,10,5,30]}}
```

Durations alternate lit and dark, starting lit. Units are tenths of a second.
The example gives two half-second flashes separated by a second of darkness,
then three seconds dark. Each design takes one to six pairs, with each interval
between 0.5 and 10 seconds. Names allow up to 48 Unicode code points and keeper
labels up to 32. The module defines the exact finite choices for scene styling.

The optional `shape` field selects `classic`, `square`, `round` or `octagonal`.
The optional `house` field selects `cottage`, `attached` or `none`. Older designs
omit these fields. The renderer uses the original classic tower and detached
cottage for missing values. The Worker preserves omissions on write, so this
change requires no database migration. Existing links and edit codes still work.

The original `tower` field controls paint pattern independently of shape.
It accepts `stripe`, `solid`, `bands` and `plain` (white body with coloured trim).
The `paint` choices include black for a black-and-white banded light. Deploy the
updated Worker before publishing the new editor choices.

## Trial limits

The module caps JSON bodies at 4,096 bytes and the registry at 5,000 active
lights. A full registry still allows changes and removal. Each network address
can create eight designs and make forty change or removal attempts in each
fixed ten-minute window. Shared connections share these allowances. A 429
response includes Retry-After. Public reads do not write counters.

Review storage use, abuse reports and service costs before widening access.
The trial has no automated moderation or bot challenge. A broader launch
could add a verified challenge on creation, a reporting route and review
before any opt-in public gallery. Never publish an existing unlisted design
in a gallery without permission.
