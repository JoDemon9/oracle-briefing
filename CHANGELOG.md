# Changelog

## 2026-12-27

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
