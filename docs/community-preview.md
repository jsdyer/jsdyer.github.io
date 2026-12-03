# Trying the community board

Open [the board](https://coolcode.ca/v2/community/) from the [V2 preview](homepage-preview.md).
Anyone with the address can open the demo. Keep its links inside V2, retain
`noindex,nofollow,noarchive`, and leave it out of the public catalogue and sitemaps.

The sample conversations are examples. Your changes stay in this browser
profile on this device. Other people using that profile may see them. Use
disposable examples and avoid personal information. Clearing site data can
erase the preview along with other local CoolCode preferences.

To try a build, run `python3 scripts/build.py` and
`python3 -m http.server 8000 --directory dist` from the hub root. Open
`http://localhost:8000/v2/community/`, start a discussion about a tool, add a
reply and reload. Open the same address in a separate browser profile to check
that the conversation stays local. No Cloudflare setup is needed.

## If we invite a test group later

1. Put the shared pilot on a separate, invitation-only hostname. Protect both
   the page and API with [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/).
   Check the signed identity in the Worker and close alternate public routes.
2. Give a dedicated community Worker its own [D1 database](https://developers.cloudflare.com/d1/).
   The Worker handles reads, writes and permissions. D1 stores threads, replies,
   tool IDs, fact permalinks, votes and moderation decisions. Keep the existing
   visitor Worker, private reports and their database separate.
3. Keep display names separate from sign-in details. Tell participants who can
   read their posts, how long data is retained and how to request deletion.
   Start with an empty board. Never upload browser examples automatically.
4. Accept plain text and selected public record links. Check permissions and
   input lengths on every write, limit posting rates and allow one vote per
   member per item. Provide reporting, review, removal and a way to pause writes.
5. Before inviting anyone, test with two members, a moderator and a signed-out
   browser. Check visibility, deletion and moderation, then rehearse restoring
   a backup. Keep public posting and promotion as separate launch decisions.
