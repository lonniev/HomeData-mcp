# HomeData — operator

A Tollbooth-DPYC Operator MCP for HomeData. It is an allowlisted reader of the
encrypted Apple Home snapshots that
[HomeData-agent](https://github.com/lonniev/HomeData-agent) publishes to
Nostr, keeps five days of readings in Neon, and serves them to patrons and to
peer MCPs, metered over Bitcoin Lightning. It never reaches into the house and
never controls a device. `frontend/` will hold its site.

The event format belongs to the publisher: see
[HomeData-agent's SPEC.md](https://github.com/lonniev/HomeData-agent/blob/main/SPEC.md).
