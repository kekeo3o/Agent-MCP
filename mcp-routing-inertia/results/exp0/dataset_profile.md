# 实际公开数据画像

## MCP-Atlas

```json
{
  "tasks_total": 500,
  "tasks_parsed": 496,
  "tool_calls": 2403,
  "batch_samples": 2401,
  "calls_per_task": {
    "min": 3.0,
    "p25": 4.0,
    "median": 5.0,
    "p75": 5.25,
    "p95": 7.0,
    "max": 17.0
  },
  "enabled_tools_per_task": {
    "min": 7.0,
    "p25": 14.0,
    "median": 15.0,
    "p75": 16.0,
    "p95": 19.0,
    "max": 37.0
  },
  "unique_enabled_tools": 220,
  "unique_called_tools": 105,
  "unique_enabled_servers": 40,
  "schema_catalog_count": 307,
  "schema_name_match_rate": 0.8818181818181818,
  "missing_schema_tools": [
    "anili_get_anime",
    "anili_get_character",
    "anili_get_genres",
    "anili_get_manga",
    "anili_get_media_tags",
    "anili_get_staff",
    "anili_get_studio",
    "anili_search_anime",
    "anili_search_character",
    "anili_search_manga",
    "anili_search_staff",
    "anili_search_studio",
    "balldontlie_get_games",
    "balldontlie_get_teams",
    "clinicaltrialsgov-mcp-server_clinicaltrials_search_studies",
    "f1-mcp-server_analyze_driver_performance",
    "f1-mcp-server_compare_drivers",
    "f1-mcp-server_get_championship_standings",
    "f1-mcp-server_get_driver_info",
    "f1-mcp-server_get_event_info",
    "f1-mcp-server_get_event_schedule",
    "f1-mcp-server_get_session_results",
    "f1-mcp-server_get_telemetry",
    "rijksmuseum-server_get_artist_timeline",
    "rijksmuseum-server_get_artwork_details",
    "rijksmuseum-server_search_artwork"
  ],
  "fully_matched_samples": 2027,
  "groups": {
    "initial": 496,
    "switch": 1604,
    "repeat": 301
  },
  "switch_subgroups": {
    "initial": 496,
    "switch_same_server": 831,
    "switch_across_servers": 773,
    "repeat_tool": 301
  },
  "server_switch": 773,
  "seen_target_ratio": 0.15118700541441066,
  "parallel_batches": 1,
  "parallel_batch_ratio": 0.00041649312786339027,
  "history_serialized_chars": {
    "min": 2.0,
    "p25": 695.0,
    "median": 6415.0,
    "p75": 28300.0,
    "p95": 189380.0,
    "max": 4428597.0
  },
  "exclusions": [
    {
      "task_id": "689f4d693e212e8ef339071d",
      "reason": "called_tool_not_enabled:github_get_pull_request"
    },
    {
      "task_id": "689cd6f8522029b7ad7b2015",
      "reason": "called_tool_not_enabled:filesystem_read_file"
    },
    {
      "task_id": "68a398aa2f58036e8d45edeb",
      "reason": "called_tool_not_enabled:mongodb_aggregate"
    },
    {
      "task_id": "6896416f7b30e5d8ccd7c8b9",
      "reason": "called_tool_not_enabled:filesystem_list_allowed_directories"
    }
  ],
  "original_fields": {
    "TASK": "object",
    "ENABLED_TOOLS": "object",
    "PROMPT": "object",
    "GTFA_CLAIMS": "object",
    "TRAJECTORY": "object"
  },
  "schema_source_revision": "gist 259f677da2a46a3c8abbb50bed6fc28c96340ec4; list-tools blob 4444343be47c0874fd19631b20caf2738b0168a4",
  "raw_tool_calls": 2423,
  "fully_matched_tasks": 411,
  "schema_match_caveat": "Exact NAME match only, not a guarantee of identical historical tool functionality/schema.",
  "enabled_name_match_rate_by_occurrence": 0.9710798620323693,
  "task_menu_object_format_count": 5,
  "schema_argument_key_drift_calls": 3,
  "schema_drift_note": "Top-level keys only; this diagnostic does not prove invalid calls or resolve historical version differences. No post-result task filtering based on drift."
}
```

## ToolRet

```json
{
  "queries": 7961,
  "tools": 44453,
  "unique_tool_ids": 44453,
  "duplicate_tool_ids": 0,
  "query_columns": [
    "id",
    "query",
    "instruction",
    "labels",
    "category",
    "source_config"
  ],
  "tool_columns": [
    "id",
    "documentation",
    "source_config"
  ],
  "query_configs": {
    "toolbench": 1100,
    "apigen": 1000,
    "toolace": 1000,
    "rotbench": 550,
    "ultratool": 500,
    "gorilla-huggingface": 500,
    "toolink": 497,
    "tool-be-honest": 350,
    "toollens": 314,
    "craft-math-algebra": 280,
    "craft-vqa": 200,
    "reversechain": 200,
    "metatool": 200,
    "toolbench-sam": 197,
    "craft-tabmwp": 174,
    "apibank": 101,
    "tooleyes": 95,
    "toolalpaca": 94,
    "gorilla-tensor": 55,
    "restgpt-tmdb": 54,
    "t-eval-dialog": 50,
    "t-eval-step": 50,
    "gorilla-pytorch": 43,
    "taskbench-daily": 40,
    "taskbench-multimedia": 40,
    "restgpt-spotify": 40,
    "toolemu": 38,
    "mnms": 33,
    "gpt4tools": 32,
    "autotools-music": 32,
    "appbench": 32,
    "taskbench-huggingface": 23,
    "autotools-food": 22,
    "gta": 14,
    "autotools-weather": 11
  },
  "tool_configs": {
    "web": 37292,
    "code": 3794,
    "customized": 3367
  },
  "label_counts": {
    "min": 1.0,
    "p25": 1.0,
    "median": 1.0,
    "p75": 2.0,
    "p95": 4.0,
    "max": 8.0
  },
  "label_relevances": {
    "1": 14106
  },
  "missing_label_ids": []
}
```
