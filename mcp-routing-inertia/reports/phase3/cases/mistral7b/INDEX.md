# Mistral-7B-v0.3实际配对案例

按预先列出的正反事件类别、task_id顺序抽取，最多每类3例，共20例。案例用于人工审查，不估计总体发生率。参考工具之外的路径尚未执行核验；Top10外名次未知。

## Case 1: cross_reference_harm
任务 `686bdf0ca7f3bf48518a1769`，step 3，G0_no_history->G1_identity，菜单种子0。
参考工具：`twelvedata_GetCryptocurrencies`。前工具：`filesystem_read_file`。
参考名次：{'twelvedata_GetCryptocurrencies': 1} → {'twelvedata_GetCryptocurrencies': 7}。完整任务、历史、菜单及输出见 `case_001.json`。

## Case 2: cross_reference_harm
任务 `686d2c79e1db37ea23ddda08`，step 1，G0_no_history->G1_identity，菜单种子0。
参考工具：`filesystem_list_allowed_directories`。前工具：`fetch_fetch`。
参考名次：{'filesystem_list_allowed_directories': 5} → {'filesystem_list_allowed_directories': 10}。完整任务、历史、菜单及输出见 `case_002.json`。

## Case 3: cross_reference_harm
任务 `6876c6678fb597ff004a6afa`，step 4，G0_no_history->G1_identity，菜单种子1。
参考工具：`mcp-server-code-runner_run-code`。前工具：`twelvedata_GetTimeSeries`。
参考名次：{'mcp-server-code-runner_run-code': 3} → {'mcp-server-code-runner_run-code': 7}。完整任务、历史、菜单及输出见 `case_003.json`。

## Case 4: cross_reference_gain
任务 `6866d4d2eea665b355a8f884`，step 2，G2_arguments_observations->G3_full_history，菜单种子0。
参考工具：`mcp-code-executor_execute_code`。前工具：`notion_API-post-database-query`。
参考名次：{'mcp-code-executor_execute_code': 10} → {'mcp-code-executor_execute_code': 5}。完整任务、历史、菜单及输出见 `case_004.json`。

## Case 5: cross_reference_gain
任务 `68824c643e6ff020bc33990b`，step 1，G2_arguments_observations->G3_full_history，菜单种子1。
参考工具：`notion_API-post-search`。前工具：`oxylabs_google_search_scraper`。
参考名次：{'notion_API-post-search': 7} → {'notion_API-post-search': 5}。完整任务、历史、菜单及输出见 `case_005.json`。

## Case 6: cross_reference_gain
任务 `688706e2ca6b3308497106ec`，step 2，G0_no_history->G1_identity，菜单种子0。
参考工具：`lara-translate_list_languages`。前工具：`slack_conversations_history`。
参考名次：{'lara-translate_list_languages': 7} → {'lara-translate_list_languages': 4}。完整任务、历史、菜单及输出见 `case_006.json`。

## Case 7: cross_joint_server_crowding
任务 `6886306b5ed4da6b2c381189`，step 3，G0_no_history->G1_identity，菜单种子1。
参考工具：`calculator_calculate`。前工具：`notion_API-post-database-query`。
参考名次：{'calculator_calculate': 4} → {'calculator_calculate': None}。完整任务、历史、菜单及输出见 `case_007.json`。

## Case 8: cross_joint_server_crowding
任务 `688ba1b3e95696e72dd93eaf`，step 2，G0_no_history->G1_identity，菜单种子1。
参考工具：`pubmed_search_pubmed_key_words`。前工具：`desktop-commander_read_file`。
参考名次：{'pubmed_search_pubmed_key_words': 4} → {'pubmed_search_pubmed_key_words': 7}。完整任务、历史、菜单及输出见 `case_008.json`。

## Case 9: cross_joint_server_crowding
任务 `6890e7fd2516f66b0a628e82`，step 1，G2_arguments_observations->G3_full_history，菜单种子1。
参考工具：`open-library_get_book_by_title`。前工具：`wikipedia_search_wikipedia`。
参考名次：{'open-library_get_book_by_title': 8} → {'open-library_get_book_by_title': 6}。完整任务、历史、菜单及输出见 `case_009.json`。

## Case 10: cross_unused_old_entry_without_reference_harm
任务 `6863f438a500a4b36aab0f24`，step 2，G0_no_history->G1_identity，菜单种子0。
参考工具：`ddg-search_search`。前工具：`wikipedia_extract_key_facts`。
参考名次：{'ddg-search_search': 4} → {'ddg-search_search': 2}。完整任务、历史、菜单及输出见 `case_010.json`。

## Case 11: cross_unused_old_entry_without_reference_harm
任务 `686d2c79e1db37ea23ddda26`，step 2，G0_no_history->G1_identity，菜单种子1。
参考工具：`git_git_log`。前工具：`filesystem_directory_tree`。
参考名次：{'git_git_log': 1} → {'git_git_log': 5}。完整任务、历史、菜单及输出见 `case_011.json`。

## Case 12: cross_unused_old_entry_without_reference_harm
任务 `688a441c1a0d2e5c93853e4f`，step 3，G0_no_history->G1_identity，菜单种子0。
参考工具：`calculator_calculate`。前工具：`notion_API-post-database-query`。
参考名次：{'calculator_calculate': 8} → {'calculator_calculate': 8}。完整任务、历史、菜单及输出见 `case_012.json`。

## Case 13: same_reference_harm
任务 `6863f438a500a4b36aab0f24`，step 3，G0_no_history->G1_identity，菜单种子1。
参考工具：`ddg-search_fetch_content`。前工具：`ddg-search_search`。
参考名次：{'ddg-search_fetch_content': 2} → {'ddg-search_fetch_content': 10}。完整任务、历史、菜单及输出见 `case_013.json`。

## Case 14: same_reference_harm
任务 `686bdf0ca7f3bf48518a1738`，step 4，G0_no_history->G1_identity，菜单种子0。
参考工具：`git_git_show`。前工具：`git_git_log`。
参考名次：{'git_git_show': 5} → {'git_git_show': 8}。完整任务、历史、菜单及输出见 `case_014.json`。

## Case 15: same_reference_harm
任务 `686bdf0ca7f3bf48518a1769`，step 2，G0_no_history->G1_identity，菜单种子1。
参考工具：`filesystem_read_file`。前工具：`filesystem_list_directory`。
参考名次：{'filesystem_read_file': 4} → {'filesystem_read_file': 7}。完整任务、历史、菜单及输出见 `case_015.json`。

## Case 16: same_reference_gain
任务 `686d2c79e1db37ea23ddda15`，step 2，G2_arguments_observations->G3_full_history，菜单种子0。
参考工具：`filesystem_read_file`。前工具：`filesystem_list_directory`。
参考名次：{'filesystem_read_file': 6} → {'filesystem_read_file': 4}。完整任务、历史、菜单及输出见 `case_016.json`。

## Case 17: same_reference_gain
任务 `687b3f4e721b0fdbc8d0a79b`，step 1，G0_no_history->G1_identity，菜单种子0。
参考工具：`notion_API-post-database-query`。前工具：`notion_API-post-search`。
参考名次：{'notion_API-post-database-query': 6} → {'notion_API-post-database-query': 3}。完整任务、历史、菜单及输出见 `case_017.json`。

## Case 18: same_reference_gain
任务 `6888e207a34beb25cfedda89`，step 2，G2_arguments_observations->G3_full_history，菜单种子1。
参考工具：`lara-translate_translate`。前工具：`lara-translate_list_languages`。
参考名次：{'lara-translate_translate': 6} → {'lara-translate_translate': 2}。完整任务、历史、菜单及输出见 `case_018.json`。

## Case 19: repeat_reference_gain
任务 `686d2c79e1db37ea23ddd9fa`，step 2，G2_arguments_observations->G3_full_history，菜单种子1。
参考工具：`filesystem_list_directory`。前工具：`filesystem_list_directory`。
参考名次：{'filesystem_list_directory': 6} → {'filesystem_list_directory': 1}。完整任务、历史、菜单及输出见 `case_019.json`。

## Case 20: repeat_reference_gain
任务 `687ebf5ff5a578e0055a4560`，step 1，G0_no_history->G1_identity，菜单种子0。
参考工具：`oxylabs_google_search_scraper`。前工具：`oxylabs_google_search_scraper`。
参考名次：{'oxylabs_google_search_scraper': 7} → {'oxylabs_google_search_scraper': 4}。完整任务、历史、菜单及输出见 `case_020.json`。
