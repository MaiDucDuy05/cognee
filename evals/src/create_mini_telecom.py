
import json
import pandas as pd
from pathlib import Path
from cognee.eval_framework.benchmark_adapters.telecom_adapter import TelecomAdapter

def parse_record(record_str):
    """Parse pipe separated string into a dict"""
    parts = record_str.split(" | ")
    data = {}
    for part in parts:
        if "=" in part:
            k, v = part.split("=", 1)
            data[k.strip()] = v.strip()
    return data

def create_mini_dataset_text(limit_questions):
    print(f"Creating comprehensive mini telecom dataset for {limit_questions} questions...")
    
    project_root = Path(__file__).parent.parent.parent
    data_dir = project_root / "data"
    adapter = TelecomAdapter(data_dir = str(data_dir))
    
    # 1. Load QA pairs
    _, all_qa_pairs = adapter.load_corpus(load_golden_context = True)
    mini_qa_pairs = all_qa_pairs[:limit_questions]
    
    sentences = []
    
    # 2. Add ALL metadata from small tables for full context
    print("Adding metadata from Users, Devices, BTS, and Phone Numbers...")
    for table_name in ["users.csv", "devices.csv", "bts_stations.csv", "phone_numbers.csv"]:
        file_path = data_dir / table_name
        if not file_path.exists(): continue
        df = pd.read_csv(file_path)
        for _, row in df.iterrows():
            data = row.to_dict()
            # Clean up nan/None/Unknown values in data
            for k, v in data.items():
                if pd.isna(v) or str(v).lower() in ["unknown", "nan", "none", ""]:
                    data[k] = None

            if table_name == "users.csv":
                name = data.get("full_name") or "a user"
                risk = data.get("risk_label") or "normal"
                sentences.append(f"User {data['user_id']} is identified as {name} with a risk level of {risk}.")
            elif table_name == "devices.csv":
                model = data.get("device_model") or "a device"
                os_info = f" running {data['os']}" if data.get("os") else ""
                sentences.append(f"Hardware device {data['device_id']} is {model}{os_info}.")
            elif table_name == "bts_stations.csv":
                name = data.get("address") or f"Station {data['bts_id']}"
                lat, lon = data.get("latitude", "0"), data.get("longitude", "0")
                sentences.append(f"BTS Station {data['bts_id']} is named {name} and is located at coordinates ({lat}, {lon}).")
            elif table_name == "phone_numbers.csv":
                active_since = f" since {data['activated_at']}" if data.get("activated_at") else ""
                sentences.append(f"Phone number {data['phone_number']} is registered to User {data['user_id']}{active_since}.")

    # 3. Add selectively from event tables (via golden context)
    print("Adding event data from golden contexts...")
    for qa in mini_qa_pairs:
        context = qa.get("golden_context", "")
        if not context: continue
        lines = context.split("\n")
        for line in lines:
            if "]" not in line: continue
            filename = line.split("]")[0].replace("[", "").strip()
            content = line.split("]")[1].strip()
            data = parse_record(content)
            
            if filename == "sim_device_usage.csv":
                sentences.append(f"The User with phone number {data['phone_number']} was identified using the specific hardware device {data['device_id']}. This usage session {data['usage_id']} occurred between {data['start_time']} and {data['end_time']}.")
            elif filename == "location_events.csv":
                sentences.append(f"At time {data['timestamp']}, the phone {data['phone_number']} (which was using device {data['device_id']}) was connected to BTS station {data['bts_id']}. This location event is logged as {data['event_id']} with a signal strength of {data['signal_strength']} dBm.")
            elif filename == "call_logs.csv":
                call_type = data.get('call_type', 'call')
                sentences.append(f"A {call_type} communication (ID: {data['call_id']}) was established from caller {data['caller_number']} to callee {data['callee_number']} starting at {data['start_time']}. The interaction lasted for {data['duration_sec']} seconds.")
            elif filename == "wifi_events.csv":
                sentences.append(f"The phone {data['phone_number']} connected to WiFi Access Point {data['access_point_id']} (SSID: {data.get('ssid', 'Unknown')}) at {data['timestamp']}. Event ID: {data['event_id']}.")

    # Remove duplicates
    unique_sentences = list(set(sentences))
    
    # Save to files
    out_dir = Path(__file__).parent
    with open(out_dir / "telecom_corpus.json", "w", encoding="utf-8") as f:
        json.dump(unique_sentences, f, indent=2, ensure_ascii=False)
        
    with open(out_dir / "telecom_qa_pairs.json", "w", encoding="utf-8") as f:
        json.dump(mini_qa_pairs, f, indent=2, ensure_ascii=False)
        
    print(f"[SUCCESS] Comprehensive Mini Dataset created!")
    print(f"- {len(unique_sentences)} total records/sentences generated.")

if __name__ == "__main__":
    create_mini_dataset_text(limit_questions = 50)
