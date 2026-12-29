- Homes group by the snapshot's opaque `home.id` (`home: {id, name}`).
  Snapshots from several agents that share that id are one home. Latest
  and History match devices by accessory name and room, because each
  agent gives the same accessory its own `device_id`. A snapshot whose
  `home` is still a bare name has no id and groups by agent npub.
  `home.id` is compared exactly and is never parsed. `v` stays 1.
