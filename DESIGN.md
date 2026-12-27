## Request lifecycle

The standard-library WSGI adapter authenticates a randomly generated 256-bit demo token by digest lookup. Roles and identities come from the user table, never the request body. One connection per request, foreign keys enabled. Reads use a snapshot. BEGIN IMMEDIATE serializes writers before the availability check. A rejected mutation closes its connection without committing. Tests exercise the WSGI boundary, including concurrent connections.

SQLite keeps this single-campus prototype easy to inspect and reproduce. The trade-off is one writer at a time. A larger installation should use row locks in PostgreSQL, institutional SSO, rate limiting, pagination and TLS. The bundled single-threaded development server binds only to localhost. No hosted API or real user data.

## Event lifecycle

An organizer owns each event. Drafts become published, then may be cancelled. Cancellation preserves the roster as a historical snapshot. A cancelled state overrides seat status. Saved events and registrations are separate many-to-many relations. The entry ID orders the waitlist. Retrying registration preserves position, but leaving and rejoining forfeits it. No email service is assumed. Students refresh their dashboard for promotions.

| Method and path | Access and semantics |
|---|---|
| GET /events?q=term | All. Future published events with seats left count, filter title or venue |
| GET /mine | Organizer sees own events. Student sees saved or registered events with status |
| POST /events | Organizer. Supply title, venue, starts (future Unix seconds), capacity (1–100000). Returns draft id |
| POST /events/{id}/publish or /events/{id}/cancel | Owner only, before start. Returns new state |
| GET /events/{id}/roster | Owner only. Students and statuses in signup order |
| POST or DELETE /events/{id}/save | Student. Toggle bookmark, returns saved boolean |
| POST /events/{id}/register | Student. Returns confirmed or waiting |
| DELETE /events/{id}/register | Student. Withdraw before start and promote oldest waiting student if necessary |
