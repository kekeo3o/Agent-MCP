import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from phase3_native_protocol import parse_native_calls
def test_native_object_and_string_arguments():
    text='<tool_call>{"name":"s__read","arguments":{"path":"/fixture"}}</tool_call>'
    calls,_=parse_native_calls(text)
    assert calls[0]['arguments']=={'path':'/fixture'}
    text='<tool_call>{"name":"s__read","arguments":"{\\"path\\":\\"/fixture\\"}"}</tool_call>'
    assert parse_native_calls(text)[0][0]['arguments']=={'path':'/fixture'}
def test_incomplete_batch_never_partially_executes():
    import pytest
    for text in ['<tool_call>{"name":"s","arguments":{}}','<tool_call>{"name":"s","arguments":{}}</tool_call><tool_call>bad']:
        with pytest.raises(ValueError):parse_native_calls(text)
def test_plain_final_text_is_not_a_tool_call():
    assert parse_native_calls('done')==([], 'done')
