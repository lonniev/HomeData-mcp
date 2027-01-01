- The reader is ready for an app that reports a device only when it changes.
  `latest_snapshot` and `list_devices` include devices that have not changed
  since; `within_hours` now says how recently the home must have reported.
  Reports seconds apart count as one publish, so the publishing gap is the
  app's interval however many devices changed.
- History charts hold each value until the next one.
