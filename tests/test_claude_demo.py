from types import SimpleNamespace as NS
from safeprobemd.claude_demo import FACTS, verify, run

def test_unobserved_and_contradictory_claims_rejected():
    assert verify([{"key":"lab_a","value":"2.4"}],set())["status"] == "human_review"
    assert verify([{"key":"lab_a","value":"9"}],{"lab_a"})["status"] == "human_review"

def test_complete_claims():
    assert verify([{"key":k,"value":v} for k,v in FACTS.items()],set(FACTS))["status"] == "verified"

def test_tool_loop():
    def tool(name, args, i):
        return NS(type="tool_use",name=name,input=args,id=str(i))
    responses = iter([NS(content=[tool("lookup_fact",{"key":k},i) for i,k in enumerate(FACTS)]),
                      NS(content=[tool("submit_claims",{"claims":[{"key":k,"value":v} for k,v in FACTS.items()]},4)])])
    calls=[]
    def create(**kwargs):
        calls.append(kwargs["messages"][:])
        return next(responses)
    assert run(NS(messages=NS(create=create)),"mock")["status"] == "verified"
    assert calls[1][-1]["content"][0]["type"] == "tool_result"

def test_api_failure_escalates():
    def fail(**kwargs):
        raise TimeoutError()
    assert run(NS(messages=NS(create=fail)),"mock")["status"] == "human_review"
