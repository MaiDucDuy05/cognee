# Synthetic Telecom Investigation Dataset

This directory contains a purely synthetic telecom investigation dataset for benchmarking Cognee, GraphRAG, and other retrieval/reasoning systems. It is designed to test entity linking, multi-hop reasoning, temporal reasoning, evidence grounding, and resistance to hallucinating relationships in negative cases.

No row represents a real person, phone number, device, BTS station, address, or telecom event.

## Row Counts

- `users.csv`: 500
- `phone_numbers.csv`: 1000
- `devices.csv`: 800
- `sim_device_usage.csv`: 2000
- `bts_stations.csv`: 200
- `call_logs.csv`: 40000
- `location_events.csv`: 30000
- `wifi_events.csv`: 5000
- `relationships.csv`: 1000
- `ground_truth_relationships.csv`: 200
- `test_queries.csv`: 50

## Schema Overview

- `users.csv`: synthetic subscribers with stable `user_id` values and risk labels.
- `phone_numbers.csv`: phone numbers assigned to users, including activation/deactivation state.
- `devices.csv`: synthetic device identifiers, IMEIs, MAC addresses, models, and seen windows.
- `sim_device_usage.csv`: temporal links between phone numbers and devices.
- `bts_stations.csv`: synthetic cell tower/BTS metadata and coordinates.
- `call_logs.csv`: voice/SMS/missed/data-session records with caller/callee BTS IDs.
- `location_events.csv`: BTS observations for phones/devices with timestamps and signal strength.
- `wifi_events.csv`: device observations on synthetic WiFi access points.
- `relationships.csv`: noisy inferred relationships with confidence scores and evidence IDs.
- `ground_truth_relationships.csv`: injected benchmark relationships and supporting evidence IDs.
- `test_queries.csv`: benchmark questions with expected answers and relevant evidence IDs.

## Injected Investigation Patterns

- Shared device: different users' phone numbers are linked to the same device/IMEI.
- Frequent contact: reciprocal calls/SMS in a bounded time window.
- Co-location: devices appear at the same BTS within a 15-30 minute window.
- Call chain: A calls B, then B calls C shortly afterward.
- SIM swap: a phone number changes from one device to another over time.
- Burner phone: brief, high-fanout contact from a suspicious phone/device.
- Negative cases: unrelated users with noisy background activity but no strong evidence.

## Regenerate

```bash
python generate_dataset.py --scale medium --seed 42 --out synthetic_telecom_dataset
```

Supported scales are `small`, `medium`, and `large`. The default scale is `medium`.

## Validate

```bash
python validate_dataset.py --data synthetic_telecom_dataset
```

## Cognee / GraphRAG Usage

Load each CSV as a separate source or node/edge table. Use stable IDs (`U000001`, `D000001`, `BTS000001`, `C000001`, etc.) as canonical entity keys. For benchmarking, ask questions from `test_queries.csv`, retrieve evidence from the source CSVs, and compare grounded answers against `expected_answer` and `relevant_evidence_ids`.
