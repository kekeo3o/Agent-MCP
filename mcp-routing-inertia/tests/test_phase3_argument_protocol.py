import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('argument_protocol',Path(__file__).resolve().parents[1]/'scripts/phase3_argument_protocol.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
def test_argument_object_unchanged():
    value={'path':'/fixture/a','content':'literal\\n'}
    decoded,kind=module.decode_arguments(value)
    assert decoded is value and kind=='object'
def test_one_layer_json_does_not_rewrite_content():
    import json
    original={'content':'literal\\n','path':'/fixture/a'}
    decoded,kind=module.decode_arguments(json.dumps(original))
    assert decoded==original and kind=='one_json_string_layer'
def test_invalid_and_non_object_arguments_remain_invalid():
    import json
    for value in ['not json','[1,2]','null',[],None,json.dumps(json.dumps({'x':1}))]:
        assert module.decode_arguments(value)[0] is None
