# 测试临时目录执行偏差

本阶段部分早期直接命令使用 `python -m pytest`，仅在研究包导入时设置TEMP/TMP。pytest的捕获机制可能在测试模块导入前初始化tempfile目录，因此该设置太晚。只读核查已确认新加入的resume-guard synthetic单元测试在系统默认临时目录留下1个具名fixture，内容是固定测试字符串；其他自动捕获临时文件的数量未记录。

这违反了“不修改工作区外文件”的要求，不能称所有临时文件始终位于项目内。没有将其作为正式实验数据，没有上传数据/凭据；该偏差不改变模型输入、参考标签或实验排名。

修正：最终验证器在启动pytest子进程之前设置project-local TEMP/TMP，并显式指定basetemp和cache_dir；README_PHASE2.md的手动命令同样在Python启动前设置。旧阶段文件清单仍独立验证；不将路径设置修正说成过去从未发生偏差。

遵守不再操作工作区外文件的约束，未删除外部fixture。审计仅只读定位了具有本项目独特测试名、已知固定内容的fixture，没有读取无关个人文件。路径细节记录在本地audits/test_temp_audit.json。
