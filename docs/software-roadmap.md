# SentinelAI software roadmap

SentinelAI is a local-first home security hub. Its software should make recorded
activity easy to understand, investigate and maintain, with a useful demo that
does not require connected hardware.

## Event review

The dashboard's Review page lists warning and critical events. They start as
open; an operator can add a note (up to 1,000 characters), resolve an event,
or reopen it. Notes and status are stored in the hub's SQLite database and
included in database backups. The demo uses a temporary database and resets
after shutdown. Informational events remain available in the Events timeline.
The queue can be filtered by exact device or sensor name, severity, and a
date range. Counts reflect the applied filters across both review states; the
start is inclusive and the end is exclusive. Filters are local to the current
page session and reset when leaving the page.

Review changes are shared between dashboard sessions. Each save checks a
revision number; if another session has already changed the event, the save
is rejected and the operator can copy their draft and refresh. The queue uses
manual refresh, so it does not overwrite notes being typed. Review status is
an operational note: it does not suppress notifications or change detection.
The dashboard currently has shared credentials, so it does not record which
individual made a change or provide an audit trail of earlier notes.

Existing live databases get the new table on normal startup via `init_db`;
existing events are preserved. As with other database changes, keep a backup
before upgrading. There is no database restore action in the dashboard.

## Candidate next software features

These are ideas, not implemented features:

1. **Review assignments:** assign ownership after individual user accounts exist.
2. **Notification controls:** dashboard configuration and a test notification,
   with clear delivery status and secret-safe handling.
3. **Incident grouping:** group related events into a case, while preserving
   the original event records and avoiding claims of automatic threat detection.
4. **Data lifecycle:** export and retention policies with a preview, backup,
   and explicit confirmation before deleting records.
5. **Security and operations:** individual accounts, role-based permissions,
   audit history, and secure remote-access configuration.

Hardware integration, real sensor accuracy and Pi performance are outside
the software-only scope and need separate validation.
