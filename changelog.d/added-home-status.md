- `homedata_home_status` (metered, read): a home at a glance for a status
  badge such as FolioSteward's Residence card. Freshness is keyed to the
  home (`home.id`) across every agent that publishes it, timed by each
  snapshot's own `taken_at`, so a publisher moving from the iPad to the
  Mac stays live. It returns the agents newest first, device counts,
  temperature and humidity ranges and active contact, motion, occupancy,
  leak and smoke sensors. Device names come only to owners.
- `my_homes` also lists homes whose snapshots name the caller as a reader
  (`role`), and its `agent_npub` and `publishing` now follow the home's
  newest publisher.
