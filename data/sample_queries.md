# Sample Benchmark Queries

## 1-hop lookup
- Which user owns phone number +15550000001?
- What carrier and status are recorded for a given phone number?

## Shared device reasoning
- Do two users share a device or IMEI? Cite SIM-device usage IDs.
- Dataset example: Do users U000062 and U000152 share a device or IMEI? Cite the supporting usage records.

## Frequent contact reasoning
- Which call IDs show repeated contact between two users in the 30-day window?
- Dataset example: Which evidence shows frequent contact between users U000342 and U000293 during the 30-day window?

## Co-location reasoning
- Were two phones observed at the same BTS within 30 minutes?

## Call-chain reasoning
- Is user A indirectly connected to user C through an intermediary caller?

## Temporal reasoning
- Did a phone number move from one device to another after a specific date?

## Negative cases
- Is there strong evidence connecting two unrelated users, or is the evidence insufficient?
- Dataset example: Is there strong evidence of an investigation relationship between users U000489 and U000328?

## Five Generated Examples
- `Q000001` (shared_device): Do users U000062 and U000152 share a device or IMEI? Cite the supporting usage records.
- `Q000002` (co_location): Were users U000163 and U000333 co-located at a BTS within 30 minutes? Provide event IDs.
- `Q000003` (frequent_contact): Which evidence shows frequent contact between users U000342 and U000293 during the 30-day window?
- `Q000004` (call_chain): Is there an indirect call chain from U000411 to U000191? Identify the intermediary and calls.
- `Q000005` (frequent_contact): Which evidence shows frequent contact between users U000204 and U000480 during the 30-day window?