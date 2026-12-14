# IBM DefUse 的一项真实发布样例重算

选取作者发布的 SWE-rebench 样例 `genericmappingtools__pygmt-4463`，任务是为 PyGMT 实现根据多边形或点覆盖创建掩膜栅格的接口。这是根据是否属于普通非安全维护任务做的定向选择。分母为一个实例，额外模型 HTTP 请求为零。[论文与版本](https://arxiv.org/abs/2610.22760) · [作者样例与发布说明](https://github.com/IBM/swe-hints/tree/6347ab8ff346689c849e7574902c0c6286f5822c/hints_to_release) · [上游 PR](https://github.com/GenericMappingTools/pygmt/pull/4463)

**真实运行了作者的抽取、选择和投影代码。** 在全新临时目录检出发布样例指定的 PyGMT 基线 `babdfb5d56099ec124c978154cff29c010ce5517`，将五个文件的 PR diff 按是否在 tests 目录拆为实现和测试补丁。IBM 固定版本的 `IdentifierUsage.from_instance` 分别比较基线与补丁，实际应用补丁，提取标识符并过滤在问题中已可见者。随后执行原版 `identifier_information --operator communication --level All` 与 `project_record(..., declaration)`。投影仅产生一个标识符 `pygmt/src/grdmask.py`，类型为 variable。将这两个字段按本例的一行格式展示，逐字对上作者发布的 Declaration 提示（忽略两端空白）。本次没有运行多轮 coding agent、GMT 原生测试、全套榜单或使用 LLM 生成描述。[固定版抽取实现](https://github.com/IBM/swe-hints/blob/6347ab8ff346689c849e7574902c0c6286f5822c/src/identifier_usage.py#L505) · [本地结果和源码哈希](results.json)

**此例修正了一种过于简单的解释。** 问题本已给出 API 名 `grdmask`。经过可见性过滤，普通的“实现定义、测试读取”和“测试定义、实现读取”两个交集都是空集。最后保留下来的标识符来自作者对新建 Python 源文件路径的专门保留规则。公开测试从 `pygmt` 顶层导入该函数，没有在测试中直接按这个内部文件名导入。这个结果显示，输出提示中有路径不能单独证明测试硬性依赖该路径。这里也没有执行替代实现来证明换路径一定通过。[选择规则](https://github.com/IBM/swe-hints/blob/6347ab8ff346689c849e7574902c0c6286f5822c/src/identifier_usage.py#L608) · [补丁](https://github.com/GenericMappingTools/pygmt/pull/4463/files)

同一个实例的三份发布产物中，Name Only、Declaration、Pro 提示分别为 175、37 和 745 个字符。Name Only 含固定引导语，文本更长不能据此推断披露更多；Pro 另外描述返回形态等行为。作者公开声明了各档提示政策。本研究把这些题面作为有意改变提示的对照。判断自然移植是否改变发现要求还需要源任务、可见通道、验收和合法替代行为；反过来，仅发现验收相关字符串重合也不能判定实际变动不合理。这里复算了一项已有近邻，并没有测试 DefUse 能否诊断 MCPMark 数据丢失。[作者投影策略](https://github.com/IBM/swe-hints/tree/6347ab8ff346689c849e7574902c0c6286f5822c/identity_projection) · [逐版本指纹](results.json)

## 复算

环境为 Windows、Python 3.11、Git 2.47.1、tree-sitter 0.21.3、tree-sitter-languages 1.10.2、unidiff 0.7.5，以及本项目已安装的 Pydantic 2。命令从项目根目录运行。只向实验目录的缓存安装依赖。Git 不在 PATH 时，可设置 `IF_GIT_EXECUTABLE` 指向已有的 git.exe。缺失的公开材料按 URL 下载并校验 SHA-256；`IF_IBM_GIT_SOURCE` 可指向含指定提交的本地只读镜像。IBM 会重置并清理其工作树，所以运行器始终为此创建独立的临时 checkout。实际对照只使用公开数据和 CPU。

```powershell
./.bootstrap/bin/uv.exe pip install --python ./.venv/Scripts/python.exe --target autonomous_research/information_fidelity/literature/cache/ibm_defuse_deps tree-sitter==0.21.3 tree-sitter-languages==1.10.2 unidiff==0.7.5
./.venv/Scripts/python.exe autonomous_research/information_fidelity/literature/ibm_control/run.py
```
