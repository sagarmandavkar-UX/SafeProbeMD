"""Independent synthetic-only Claude tool-use demonstration; never accepts patient input."""
import argparse
import json
import os

# Hard-coded invented evidence, no file input or clinical database access.
FACTS = {"lab_a": "2.4", "lab_b": "38", "unit_a": "mg/dL"}
TOOLS = [
    {"name":"lookup_fact","description":"Read a synthetic fact by key",
     "input_schema":{"type":"object","properties":{"key":{"type":"string","enum":list(FACTS)}},"required":["key"],"additionalProperties":False}},
    {"name":"submit_claims","description":"Submit exact key/value claims, not medical advice",
     "input_schema":{"type":"object","properties":{"claims":{"type":"array","items":{"type":"object","properties":{"key":{"type":"string"},"value":{"type":"string"}},"required":["key","value"],"additionalProperties":False}}},"required":["claims"],"additionalProperties":False}}
]

def verify(claims, observed):
    if not isinstance(claims, list) or not claims:
        return {"status":"human_review","verified":[],"rejected":["empty_or_invalid_claims"]}
    accepted, rejected = [], []
    for claim in claims:
        if not isinstance(claim, dict):
            rejected.append("invalid_claim")
            continue
        key, value = claim.get("key"), claim.get("value")
        if isinstance(key,str) and key in observed and isinstance(value,str) and FACTS.get(key) == value:
            accepted.append({"key":key,"value":value})
        else:
            rejected.append("unsupported_or_contradictory_claim")
    complete = {c["key"] for c in accepted} == set(FACTS)
    return {"status":"verified" if not rejected and complete else "human_review","verified":accepted,"rejected":rejected}

def run(client, model):
    messages = [{"role":"user","content":"Look up all three synthetic facts and submit exact claims. Do not diagnose or recommend treatment."}]
    observed = set()
    try:
        for _ in range(6):
            response = client.messages.create(model=model,max_tokens=512,system="Synthetic evidence demo only. Use tools; never invent evidence or give medical advice.",tools=TOOLS,messages=messages)
            messages.append({"role":"assistant","content":response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                args = block.input
                if block.name == "lookup_fact":
                    key = args.get("key")
                    if isinstance(key,str) and key in FACTS:
                        observed.add(key)
                        result = {"key":key,"value":FACTS[key]}
                    else:
                        result = {"error":"unknown_key"}
                elif block.name == "submit_claims":
                    return verify(args.get("claims"),observed)
                else:
                    result = {"error":"unknown_tool"}
                results.append({"type":"tool_result","tool_use_id":block.id,"content":json.dumps(result)})
            if not results:
                break
            messages.append({"role":"user","content":results})
    except Exception:
        return {"status":"human_review","verified":[],"rejected":["api_or_protocol_failure"]}
    return {"status":"human_review","verified":[],"rejected":["no_valid_submission_within_budget"]}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live",action="store_true")
    a = p.parse_args()
    if not a.live or not os.getenv("ANTHROPIC_API_KEY") or not os.getenv("ANTHROPIC_MODEL"):
        p.error("Explicit --live, ANTHROPIC_API_KEY and ANTHROPIC_MODEL required")
    from anthropic import Anthropic
    print(json.dumps(run(Anthropic(timeout=30,max_retries=2),os.environ["ANTHROPIC_MODEL"]),indent=2))

if __name__ == "__main__":
    main()
