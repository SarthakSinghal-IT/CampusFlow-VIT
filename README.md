# CampusFlow

Campus event discovery, private drafts and a first-in first-out waitlist. A cancelled seat is reassigned in the same transaction.

## Local setup

Python 3.10+ with SQLite support. No pip dependencies. Run from this directory.

    python3 -m unittest -v
    python3 api.py init
    python3 api.py

The setup command creates schema.sql tables in a fresh database and prints one random bearer token for each demo account once. Keep tokens private. Assign the printed values to shell variables used below. Never commit the database. To start over choose a fresh DB_PATH. The default is local.sqlite. PORT defaults to 8080. Tests create their own temporary databases.

Use JSON request bodies up to 16 KiB. Every endpoint requires Authorization: Bearer TOKEN. All timestamps are Unix seconds. All successes return JSON with HTTP 200. Errors return an error string. 400 means invalid data, 401 bad token, 403 wrong role, 404 unknown resource, 409 state conflict and 503 database unavailable. See DESIGN.md for the contract and trade-offs.

## Try one workshop
Set CLUB and SANA to the club and sana tokens.

    curl -H "Authorization: Bearer $CLUB" -d '{"title":"Repair Lab","venue":"SJT","capacity":1,"starts":2051222400}' http://localhost:8080/events
    curl -H "Authorization: Bearer $CLUB" -X POST http://localhost:8080/events/1/publish
    curl -H "Authorization: Bearer $SANA" -X POST http://localhost:8080/events/1/register
    curl -H "Authorization: Bearer $SANA" http://localhost:8080/mine
