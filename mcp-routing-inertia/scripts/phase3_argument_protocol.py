"""Exactly one JSON wire-format layer; no argument repair or content rewriting."""
import json
def decode_arguments(value):
    if isinstance(value,dict):return value,'object'
    if isinstance(value,str):
        try:decoded=json.loads(value)
        except (ValueError,TypeError):return None,'invalid_json_string'
        if isinstance(decoded,dict):return decoded,'one_json_string_layer'
    return None,'not_an_object'
