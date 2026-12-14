"""Parse Qwen's native tool-call envelope; never repair names or argument contents."""
import json
import re
from phase3_argument_protocol import decode_arguments
def parse_native_calls(text):
    matches=list(re.finditer(r'<tool_call>\s*(.*?)\s*</tool_call>',text,re.DOTALL))
    if not matches:
        if '<tool_call' in text or '</tool_call>' in text:raise ValueError('Incomplete native tool call')
        return [],text
    calls=[]
    for match in matches:
        value=json.loads(match.group(1))
        if not isinstance(value,dict) or not isinstance(value.get('name'),str):raise ValueError('Invalid native function envelope')
        arguments,kind=decode_arguments(value.get('arguments'))
        if arguments is None:raise ValueError('Invalid native function argument object')
        calls.append(dict(name=value['name'],arguments=arguments,argument_protocol=kind))
    remainder=re.sub(r'<tool_call>\s*.*?\s*</tool_call>','',text,flags=re.DOTALL).strip()
    if '<tool_call' in remainder or '</tool_call>' in remainder:raise ValueError('Partially malformed native batch')
    return calls,remainder
