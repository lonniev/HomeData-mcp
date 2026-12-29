- Homes group by the snapshot's opaque `home.id` (`home: {id, name}`).
  Snapshots from several agents that share that id are one home: Latest
  takes the newest, History merges them, and Read now asks those agents
  and serves the newest answer. Snapshots with no `home.id` still group
  by agent npub. `home.id` is compared exactly and is never parsed.
