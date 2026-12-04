# Trying the community board

This preview is optional. Enable `forum` in `data/preview-features.json` and rebuild before following these instructions. See [homepage settings](homepage-preview.md).

Open [the board](https://coolcode.ca/v2/community/) from the [V2 preview](homepage-preview.md).
Anyone with the address can open the demo. Keep its links inside V2, retain
`noindex,nofollow,noarchive`, and leave it out of the public catalogue and sitemaps.

Pick a nickname on each discussion or reply. Leave it blank to appear as Guest.
Different people can use the same name. The browser suggests the last nickname
used for a new post or reply. Existing entries keep their original bylines.
Older unnamed messages appear as Guest. Clear preview data removes the remembered
name along with this board's saved activity.

The sample conversations are examples. Changes stay in this browser profile
on this device. People using that profile may see them. Use disposable examples
and avoid personal information. Preview posts must never be uploaded automatically.

To try a build, run `python3 scripts/build.py` and
`python3 -m http.server 8000 --directory dist` from the hub root. Open
`http://localhost:8000/v2/community/`, start a discussion about a tool, add a
reply with a different nickname and reload. A separate browser profile should
see only the examples. No Cloudflare settings are needed for the demo.

## Public guest posting when we launch

Keep reading and participating open without registration or email. Optional
accounts could later reserve a name or sync saved discussions. Mark guest names
clearly, allow duplicates and reserve staff badges for authenticated moderators.
A matching nickname grants no editing or moderation rights.

Keep account infrastructure out of the first release. Give discussions and
replies stable IDs in the future shared database and store the display name
as written on each contribution. If accounts become useful later, a separate
optional association can link verified members to new contributions. Never
assign past guest posts to someone based on a matching name. Keep guest posting
available if accounts arrive.

1. Give a separate community Worker its own D1 database for discussions, replies,
   evidence links, votes and moderation decisions. Keep private reports and the
   existing visitor database separate. Start with an empty public board.
2. Use Cloudflare Turnstile in Managed mode when someone starts contributing.
   Leave ordinary reading free of challenges. Explain the check before loading
   the widget. Preserve the draft on failure and offer another attempt.
3. Validate each shared write on the server. Add rate limits, duplicate checks,
   plain text limits, reporting, a review queue and a switch to pause posting.
   Treat anonymous votes as approximate. Keep edit and delete permissions
   independent of the displayed name. Provide a removal request route for
   people who lose access to their original browser.
4. Restrict moderator controls to authenticated staff. Document what is public,
   retention, moderation and removal before accepting submissions. Test with two
   unrelated guests using the same name and rehearse recovery from a backup.

## Turnstile preparation

The [server helper](../services/community/turnstile.mjs) is tested with simulated
responses. It is outside the published site. No widget, posting endpoint or
database is active. Keep the static preview's network restrictions in place.

For a future shared deployment, configure these values only on the new service.

| Setting | Where it belongs |
| --- | --- |
| `TURNSTILE_SITE_KEY` | Public widget configuration for the approved forum hostname |
| `TURNSTILE_SECRET_KEY` | Encrypted Worker secret, never in browser code or Git |
| `COMMUNITY_HOSTNAME` | Worker setting containing the exact approved hostname without scheme or path |

The write handler must select the action from its route and call
`verifyGuestWrite(env, action, token)` before writing. Continue only on
`ok === true`. Use matching widget actions for discussion, reply, edit, vote
and report. Reject duplicate writes independently. Avoid logging tokens.
Review the [widget options](https://developers.cloudflare.com/turnstile/concepts/widget/)
and [server validation requirements](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/)
when connecting the service. Test the full integration on staging before launch.
