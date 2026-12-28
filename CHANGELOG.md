# Changelog

## 2026-12-28

- When one publisher revises the headline at the same URL, the latest
  dated version now takes one slot. Apply this before category limits in
  the collector and in the reader for older saved feeds. Separate URLs
  and different publishers stay distinct.

- Kept two Wire slots per hour, now at minutes 11 and 41 UTC. A new
  newspaper or Wire maintenance push can also recover an overdue feed.
  Queued events read current main and skip recent attempts before setup.
  A manual dispatch remains available. No change to editorial schedules.
- The collector retains recent IDs in order, removes repeated IDs from
  saved feeds and keeps the previous feed and cache if all providers fail.
  A failed check still records health. Cyprus time labels work on Windows.
  All 25 local tests and both portal smoke configurations passed.

- The Wire now identifies the last successful collection in Cyprus time,
  including partial coverage, failed attempts, late and saved data. A visible
  page checks at most twice an hour. Background tabs do not poll.
- Added a native keyboard dialog with focus return, a pause control and
  reduced motion support. The saved headlines remain readable if the
  network or stylesheet service fails. JavaScript-only controls are hidden
  when it is off.
- Maintenance exercises the Wire with simulated failures in Chromium.
  The existing portal browser audit passed all nine cases. The collection
  schedule and the two daily smoke configurations are unchanged.

## 2026-12-27

- The portal could pass while every daily change timestamp was missing.
  tests/daily_smoke.py now checks both edition counts, explicit change times,
  exact visible story IDs, a tag intersection and clearing filters against the
  saved day. The existing offline mobile and no-JavaScript desktop sessions
  cover the behavior without a network request or another browser launch.
- Reproduced the missing change times with the December 27 saved copy.
  Both cases passed on the same day rebuilt with the corrected renderer in a
  temporary portal. All 19 portal unit tests passed on Windows. The publisher
  owns saved assets and data. No changes to the Wire or scheduled procedures.

- Five tests in tests/test_daily_release.py copied every saved website file.
  Copy the exact day manifest into an independent temporary tree and verify
  equality before corrupting any file. Keep the missing identity test and
  separately reject an incorrect day ID.
- Windows could not import scripts/monitor-breaking.py because fcntl is
  Unix-specific. Match the publisher's first-byte lock on Windows and retain
  exclusive flock on Unix. tests/test_wire.py verifies collection actually
  runs when providers fail, releases the lock after exceptions and refuses
  to collect during a Windows publication. No scheduler or data changes.
- On the current Windows checkout all 19 unit tests passed in 19.607 seconds.
  The original run took 241.843 seconds and failed at Wire import. A separate
  process was blocked while a publisher held the lock, then entered once
  after release. Both saved-day browser cases passed. Linux CI and live
  collection were not run locally.
