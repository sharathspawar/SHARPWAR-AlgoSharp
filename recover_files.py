import json
import sys

log_file = "/home/probots/.gemini/antigravity/brain/1358e75b-27d1-44de-9f25-c8eb73fe5172/.system_generated/logs/overview.txt"

def extract_step(step_index):
    with open(log_file, "r") as f:
        for line in f:
            try:
                data = json.loads(line)
                if data.get("step_index") == step_index:
                    return data
            except:
                continue
    return None

# Step 131: index.html
step_131 = extract_step(131)
if step_131:
    content = step_131["tool_calls"][0]["args"]["CodeContent"]
    # Handle double escaping if necessary, but write_to_file usually expects raw
    # Actually CodeContent in the log is a string, let's see
    with open("recovered_index.html", "w") as f:
        f.write(content.strip('"').replace('\\n', '\n').replace('\\"', '"'))

# Step 141: world map addition
step_141 = extract_step(141)
if step_141:
    content = step_141["tool_calls"][0]["args"]["ReplacementContent"]
    with open("recovered_world_map.html", "w") as f:
        f.write(content.strip('"').replace('\\n', '\n').replace('\\"', '"'))

# Step 144: app.js (World Map logic)
# Let's find app.js creation
step_134 = extract_step(134) # I suspect 134 was app.js
if step_134:
    content = step_134["tool_calls"][0]["args"]["CodeContent"]
    with open("recovered_app.js", "w") as f:
        f.write(content.strip('"').replace('\\n', '\n').replace('\\"', '"'))
