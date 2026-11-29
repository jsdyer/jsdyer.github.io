# Care Compass territorial expansion · November 29, 2026

Follow-up: [PEI and Saskatchewan added with source-specific coverage and review dates](geographic-coverage-pei-saskatchewan-2026-11-29.md). The two-province gap described below is the earlier rollout state.

This continues the [Canada-first coverage audit](geographic-coverage-followup-2026-11-28.md).
Tools whose purpose is deliberately local, including Camp Calendar, retain their
existing subject. General directories expand when comparable, reusable data exists.

## New imported coverage

| Territory | Listed providers | Communities with guides | Published details |
| --- | ---: | ---: | --- |
| Yukon | 76 | 13 | Centres and family day homes, exact age wording, licensed capacity, public addresses and phones |
| Northwest Territories | 127 | 23 | Open provider profiles, published contacts, program types and CCFR participation |
| Nunavut | 55 | 22 | Four dated regional contact lists; mailing addresses labelled |

The release adds 258 provider listings and 58 community guides to Care Compass's
eight provincial directories. Its capture now covers eight provinces and all three
territories; Saskatchewan and PEI still have official finder links. This is not
complete imported coverage for all thirteen jurisdictions. The prior audit explains
the remaining PEI source-date/reuse concern. No US expansion is part of this release.

Each new guide contains real provider contacts, coverage limits, dates and attribution,
and opens the app with its community selected. The same build adds these pages to
the existing Care Compass child sitemap. The hub's moving topic links Whitehorse,
Yellowknife and Iqaluit, and the new territorial child-care field note works through
those sources and links to Move Bench and the existing Halifax example.

## Source review and safeguards

- [Yukon](https://yukon.ca/en/find-child-care): all three sections are collected and
  checked again. Source update date October 1, 2026 is distinct from the collection
  date. Whitehorse neighbourhoods remain searchable under the city. Age filters
  require explicit age wording; capacity is never treated as vacancies.
- [Northwest Territories](https://www.ece.gov.nt.ca/en/childcare): every offered page
  and public provider profile is checked. Its 128 directory rows include one repeated
  provider with conflicting subsidy fields; that provider is counted once and the
  conflict is explained instead of choosing a fee claim. Contact-name fields and
  inspection-report contents are not imported. Unpublished home addresses remain absent.
- [Nunavut](https://www.gov.nu.ca/en/education-and-schools/licensed-child-care-centres):
  the four English tables were visually reviewed against the PDFs because the
  Iqaluit text layer corrupts several names/emails. The collector checks linked
  editions and exact SHA-256 hashes. Changed PDFs require a new visual review;
  failure preserves the old capture. Source dates remain as printed because the
  PDFs use inconsistent date formats. Translated tables are not counted again.

The territorial governments permit non-commercial reproduction with attribution;
these are not general open commercial-use licences. The free, ad-free tool preserves
their acknowledgements and states its independence. Full implementation details and
the changed-PDF review procedure are in the [source review](https://github.com/jsdyer/carecompass/blob/main/docs/territorial-source-notes.md).

## Refresh reliability

Yukon and Nunavut copyright pages returned HTTP 403 from GitHub Actions, while
direct collection and source review on the review machine succeeded. A complete, dated initial capture supports the first
release. Network failures retain only a complete previously verified source, show
a warning in search and static guides, and preserve that source's check date.
The normal daily job still attempts every directory; a one-source recovery command
can update an accessible source without advancing the others. Schema, licence,
changed-PDF and incomplete-source failures still stop publication. No proxy or new
Cloudflare deployment was introduced. The watchdog's oldest-source timestamp keeps
these access issues visible if they persist beyond the normal freshness window.

## Integration review

- Care Compass's identity, public URL, source repository, storage namespace and
  Cloudflare measurement ID are unchanged. No new key, secret or service is required.
- The existing daily `pages.yml` collector at 09:17 UTC, manual dispatch and separate
  schedule guard remain unchanged. No workflow inputs were added. The existing
  watchdog probe reads `checked_at` from `data/status.json` with a 36-hour tolerance.
  That field now represents the oldest successful source check, so a retained
  directory cannot appear fresh merely because another source updated. Per-source
  check times, `retained_sources`, attempt times and failure status are published.
- The public repository audit still accounts for 315 repositories: 309 catalogue
  tools, 15 documented exclusions and no unreviewed repositories. The live Worker
  registry accepts all 310 measured IDs; no source or accepted-ID change requires
  a Worker redeployment or a new watchdog App permission.
- Catalogue descriptions, tags, task label, dataset title, imported README guide,
  source-count probe, moving topic, field-note index/feed and homepage feature are
  reconciled with the expanded tool. Build-time counts and sitemap links come from
  the validated capture, not from an aspirational province list.

Next Canadian expansion candidates remain Federal Property Atlas, Toxic Ground and
Spill Ledger, whose broader federal inputs were identified in the preceding review.
Their actual collectors and source fields must be validated before new regions are
advertised. Camp Calendar remains Nova Scotia-specific.

### Existing Cloudflare drift

The read-only deployment check on November 29 found that the live Worker accepts
the same 310 IDs, but its module differs from the repository copy: it retains
manual Library of Congress diagnostics and a redundant ID-appending block. The
November 26 deployment receipt therefore does not match either current version.
This predates the territorial change. No Worker source, binding or live deployment
was changed in this release. Ordinary catalogue/schedule/sitemap integration checks
remain separate from this unresolved strict deployment-receipt check. The deployed
module was downloaded and compared, not merely inferred from its registry response.

## Verified release

Care Compass commit `1723d58` passed import validation, 83 Python checks, 13 Node
checks, Chromium task/mobile checks and Pages deployment (Actions run
`46260894685`). The bot saved capture `2a2b224`, containing 22,446 listings across
11 jurisdictions. Live status matches that capture: nine sources freshly verified;
Yukon and Nunavut explicitly retained with their November 29 check dates. Live
search returned Whitehorse 63, Yellowknife 81 and Iqaluit 19, and the Whitehorse
static page displayed the same 63 contacts and retained-source notice.
The child sitemap contains 214 URLs: its directory plus 213 community guides,
including all 58 territorial guides. Hub Python/Node tests and offline integration
checks passed.
