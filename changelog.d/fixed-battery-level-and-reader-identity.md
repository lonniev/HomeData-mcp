- A device tile no longer says "Battery %" when the battery's level did not
  arrive with the snapshot; the label shows only with a level.
- The Homes empty state asks `reader_identity` without the signed-in npub.
  It was sent one, which the tool's signature rejects, so the call failed
  and added an error to the debug log on every signed-in visit with no homes.
