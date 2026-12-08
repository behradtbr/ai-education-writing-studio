# Security and reliability review

No backend, accounts, secrets, external analytics, model endpoints or uploads. Preview reads generated static files and needs no network beyond deliberately opening source links. Links use HTTPS; external links stay in the same tab. No raw script or iframe content exists in the authored files; generated article content is trusted repository content, not a public upload surface. The Markdown renderer is not a general-purpose untrusted-input sanitizer.

Generated metadata is escaped. Slugs are validated to lowercase alphanumeric words separated by hyphens before becoming paths. Local link targets and anchors are checked. Draft pages carry noindex/nofollow; this is a search hint, not an access restriction. The recommended preview server binds only to loopback. Do not serve the repository publicly: source documents and internal evidence are present.

Recovery: articles/*.md and *.json plus scripts regenerate all reading/export artifacts. Preserve source and final Copyscape reports with matching hashes; recheck plagiarism after substantive changes. Source pages can change; source-register.json records dates and scope, not a permanent copy of third-party text.

No paid service was invoked, no content was published or sent to another person, and no model weights were downloaded. An actual Copyscape submission remains pending by user instruction. This review is proportional to a static content bundle; it does not claim penetration testing or production security certification.

## Studio extension security and reliability

New code adds a local API and database. Generation endpoint, key and model are server-controlled environment variables, never request-specified destinations. Manual URL attribution is validated but never fetched (no server URL ingestion/SSRF). Body limits check actual streamed size as well as Content-Length; typed fields further bound reference/topic/output sizes. Same-origin writes reject cross-site Origin/Sec-Fetch-Site values; Host is restricted to localhost/127.0.0.1. Security headers include CSP, nosniff and no-referrer. CSP disallows inline scripts and external scripts; all dynamic content uses textContent or textarea values. A malicious script embedded in a reference was entered through the real UI and remained inert.

One active generation is admitted, with explicit busy rejection, timeout and cancellation. Drafts snapshot retrieved evidence and fail invalid citation/URL output checks; interrupted jobs are marked failed only on explicit app startup recovery. Reading the store itself no longer changes job state (regression test). Cancellation removes queued as well as running task registrations. No automatic side-effect retries or publication actions occur.

All local browser tabs share the same workspace. There is no per-user authorization, public registration, tenant isolation, full prompt-injection defense or durable process queue. Keep the app and model on loopback and use one application worker. Adding public hosting requires an identity/authorization/tenant design and separate deployment verification. No production-readiness or penetration-test claim.
