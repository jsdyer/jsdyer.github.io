# Protocol Cabinet

[Open Protocol Cabinet](https://coolcode.ca/protocol-cabinet/) to inspect real protocol evidence. Choose HTTP, DNS or Email. Both live buttons perform read-only requests when clicked. File and paste workflows run locally and accept up to 8 MiB.

<!-- coolcode:guide -->
Try changing the DNS clock, a cached logo, an email retry or a secure connection in four interactive experiments. Then inspect six fictional captures. Sort the HTTP example to find the 900 ms request, compare three empty DNS replies, or follow a message from Halifax to Vancouver using UTC. Step through the explanations, edit the sample text or download the original to try the file reader. Your own captures stay in the tab.
<!-- /coolcode:guide -->

* **HTTP** accepts browser HAR exports and can fetch this page’s live HEAD response. Search by hostname or status, compare request timings, and step through selected response headers. A missing timing remains unreported. Query strings, cookies, authorization and bodies are omitted from the viewer.
* **DNS** accepts a single JSON DNS-over-HTTPS reply or the primary view of a downloaded [DNS Lens report](https://coolcode.ca/dnslens/). It shows the recorded return code, answer types, TTLs and DNSSEC AD flag. A live Google Public DNS lookup for CoolCode is available.
* **Email** accepts an EML file or pasted original headers. It unfolds Received fields, reverses their order to start at the earliest recorded hop and shows the text behind each handoff. A server’s claim and timestamp can be incomplete or inaccurate.

## Interactive experiments

Open [the experiments](https://coolcode.ca/protocol-cabinet/experiments/) to change one assumption and step through the messages. The DNS example compares a populated resolver cache with an empty one. The HTTP example distinguishes local reuse, a conditional 304 and a replacement 200. The SMTP example uses a fixed retry interval. The connection example counts ideal round trips with TCP and a full TLS 1.3 handshake. These are local models with fictional inputs. The related standards and limits appear beside each experiment.

To add one, pair a section and navigation link in `experiments/index.html` with a pure function keyed by the section ID in `experiments/model.mjs`. Match form names to inputs and return a headline and ordered time, actor and message triples. Supply a preset, explain assumptions, and test boundary cases in `tests/protocol_experiments.test.mjs`. The normal hub build publishes the directory.

## Worked examples

The [illustrated guide](https://coolcode.ca/protocol-cabinet/examples/) works without scripts. Keep its values and links aligned with the teaching captures when changing them.

| Example | What to try |
| --- | --- |
| [Slow page](https://coolcode.ca/protocol-cabinet/#http/slow) | Sort by duration, then filter for 404. The quickest response is a missing image. |
| [Cache check](https://coolcode.ca/protocol-cabinet/#http/cached) | Compare the ETag with the second request’s If-None-Match in the raw HAR. |
| [DNS alias](https://coolcode.ca/protocol-cabinet/#dns/alias) | Follow a CNAME to an A record and compare their TTLs. |
| [Empty DNS replies](https://coolcode.ca/protocol-cabinet/#dns/nxdomain) | Step through NOERROR, NXDOMAIN and SERVFAIL in a DNS Lens style report. |
| [Delivery delay](https://coolcode.ca/protocol-cabinet/#smtp/delay) | Compare the interval between each pair of Received fields. |
| [Time zones](https://coolcode.ca/protocol-cabinet/#smtp/zones) | Compare the printed offsets with the normalized UTC timestamps. |

The samples use reserved example names and documentation addresses. They load from the site and pass through the same parsers as local imports. The HAR examples illustrate metadata and omit payloads. The DNS Lens example includes just the fields the reader consumes. Editing a sample hides its original interpretation until restored. Download and share links always refer to the original fixture. No edits, file contents or searches enter those links. The separate live controls contact this site for HTTP or Google Public DNS for DNS only when selected.

Email intervals compare consecutive recorded handoffs when both timestamps include recognized offsets. Missing, ambiguous or unreadable dates can leave a gap blank. Clock differences and incomplete headers can affect the result. The HTTP meter compares duration with the longest visible request, so filtering changes its scale.

## Expand or customize

Add a unique `protocol/slug` entry in `examples.mjs` with a title, task, download filename, raw capture and one note per parsed entry. Use fictional data. The first entry for each protocol opens by default. Keep old slugs working when updating an example. Check the note count, fields and timing arithmetic with `node --test tests/protocol_examples.test.mjs` from the repository root. Serve the repository over HTTP for local preview. The site browser suite exercises the links, editable examples, downloads, private inputs and mobile layout. Publish reviewed files through the hub’s normal main branch build. No scheduled refresh or credential is required.
