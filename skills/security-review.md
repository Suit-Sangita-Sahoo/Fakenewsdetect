# Security Review Checklist

Review this checklist for each feature before calling it complete. Record findings and remediation in the relevant change or project notes.

## Secrets and configuration

- [ ] No API keys, database credentials, tokens, or private URLs are committed or embedded in frontend code.
- [ ] `.env` is ignored; `.env.example` contains placeholders only.
- [ ] Production secrets are set through Render/Vercel environment configuration and are not logged or returned to clients.
- [ ] Required settings are validated at startup and missing values fail with a safe, actionable message.
- [ ] Logs and error reports are scrubbed of credentials and unnecessary user-submitted content.

## Input validation and output handling

- [ ] Request schemas enforce type, format, and reasonable length/count limits before expensive work.
- [ ] URLs (if accepted) are validated and protected against SSRF, including private, loopback, link-local, and redirect targets.
- [ ] User text and retrieved content are treated as untrusted; prompt injection instructions are not followed.
- [ ] Model output is parsed and validated against a strict schema and numeric bounds.
- [ ] UI renders submitted/model text as text, not executable HTML; links are safe and appropriately constrained.
- [ ] Database queries and updates use safe driver operations and validated identifiers.

## Authentication and authorization

- [ ] Sensitive and user-specific operations require authentication.
- [ ] Every protected read/write checks ownership or role authorization server-side.
- [ ] No credentials or authorization decisions rely solely on frontend state.
- [ ] Public endpoints and data access have an explicit, reviewed access policy.

## Rate limits and resource controls

- [ ] Public and costly endpoints have rate limits appropriate to deployment and provider quotas.
- [ ] Request size, processing time, concurrency, and outbound calls have bounds/timeouts.
- [ ] Repeated requests cannot cause unbounded provider charges, database growth, or memory use.
- [ ] Abuse responses are safe and do not reveal internal limits or infrastructure details.

## CORS and transport

- [ ] CORS origins come from configuration and contain only intended frontend origins.
- [ ] Wildcard origins are not combined with credentialed requests.
- [ ] Allowed methods and headers are limited to what the API needs.
- [ ] Production traffic uses HTTPS, and cookies (if introduced) use secure, HttpOnly, and appropriate SameSite settings.

## Dependencies and deployment

- [ ] Python and JavaScript dependencies are reviewed and pinned/constrained in lock or dependency files.
- [ ] Dependency vulnerability audits have been run for changed dependencies; findings are resolved or documented.
- [ ] Unneeded packages and permissions are removed; deployment does not include local secrets or build artifacts.
- [ ] MongoDB Atlas access is restricted to required users/network sources and least privilege is used.
- [ ] Error handling avoids stack traces, raw database/provider errors, and internal configuration in public responses.

## Review record

- Change/feature: 
- Reviewer/date: 
- Findings and remediation: 
- Remaining risk and owner: 

### Repository audit — 2026-12-22

- Findings: no hardcoded production credentials were found in the available working tree; MongoDB queries use server-built filters and validated identifiers; report reads/deletes include the authenticated owner ID; React renders user/model text as text and external source links are protocol checked; CORS is restricted to the configured frontend origin; public errors use sanitized envelopes.
- Remediation: upgraded Pillow to 13.0.0, python-multipart to 0.0.22, FastAPI to 0.168.3 with Starlette 1.3.1, PyJWT to 2.15.1, and python-dotenv to 1.2.4. Added an ASGI request-body bound before multipart parsing so oversized or chunked screenshot uploads are rejected before FastAPI parses them.
- Remaining risk: authentication signup/login rate limits are process-local and can be bypassed across multiple backend instances; the analysis allowance is atomic per user in MongoDB. Replace auth limiting with a shared store before scaling to multiple instances.
- Audit limitations: `pip-audit` is unavailable; `npm audit` cannot run because no `package-lock.json` exists and npm is configured offline; the workspace has no `.git` directory, so committed history and deleted secrets could not be reviewed. Dependency audit status is therefore unverified.
