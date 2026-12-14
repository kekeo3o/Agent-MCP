"""Write Chinese completion reports from actual completed runs and recorded blockers."""
import json,datetime
import pandas as pd
from .common import ROOT,REPORT,RESULT,load,dump,sha

def write(name,text):(REPORT/name).write_text(text,encoding='utf8')
def main():
 exp19=load(RESULT/'exp19/analysis_v1/metrics.json');l1=load(RESULT/'exp20_l1/analysis_v1/metrics.json');preservation=load(REPORT/'preservation_verification.json');remote=load(REPORT/'final_remote_audit.json');transport=load(REPORT/'qwen14b_final_transport_status.json');assert preservation['status']=='passed' and remote['own_gpu_services_released'];budget=pd.read_csv(RESULT/'exp21_analysis/native8b_budget_v1/summary.csv');feedback=pd.read_csv(RESULT/'exp21_analysis/native8b_stopfeedback_v1/summary.csv');regression=pd.read_csv(RESULT/'exp21_analysis/native8b_regression_v1/summary.csv')
 assert (budget.official_task_success==0).all() and (feedback.official_task_success==0).all() and abs(regression.official_task_success.iloc[0]-.1)<1e-12
 baseline='# AllTools执行基线：实际结果与门槛\n\n30个新公开standard filesystem任务按固定hash及类别轮转冻结10开发/20holdout；旧10个easy只作回归。开发集不使用Router。任务、真实Schema和官方验证器均来自固定MCPMark revision cd45b7f57923b9b3985467f5139927575f83141c。没有按模型成功筛选任务。受当前安全可执行兼容任务池限制，未达到建议的20–30开发/≥30holdout；报告小样本局限，不造多Server任务。\n\n|开发条件|成功/任务|平均真实调用|平均工具错误|平均完全重复|长度上限输出/任务|上下文驱逐轮/任务|延迟中位秒|\n|---|---:|---:|---:|---:|---:|---:|---:|\n'
 for r in budget.itertuples():baseline+=f'|{r.stage}|0/{r.tasks}|{r.tool_calls:.2f}|{r.failed_tool_calls:.2f}|{r.repeated_exact_calls:.2f}|{r.length_outputs:.2f}|{r.context_drop_turns:.2f}|{r.latency_median:.2f}|\n'
 r=feedback.iloc[0];baseline+=f"|单列停止反馈修订|0/{int(r.tasks)}|{r.tool_calls:.2f}|{r.failed_tool_calls:.2f}|{r.repeated_exact_calls:.2f}|{r.length_outputs:.2f}|{r.context_drop_turns:.2f}|{r.latency_median:.2f}|\n"
 baseline+='\n全部四阶段均为0/10，没有观察到单纯增加输出、上下文或可见返回使该开发集通过。50次开发尝试只有10个独立任务；不能把它们当50个独立失败样本。零成功的普通bootstrap会退化为[0,0]，不证明总体成功概率为0；作为精度参考，0/10的Wilson95%上界约27.8%。工程门槛60%（6/10）未通过，20个holdout保留且未执行。\n\n四阶段温度0、seed0、Qwen3-8B FP16原生tools模板，工具14项来自实际MCP发现。相对路径由真实服务直接解析，参数不修补；部分原生返回仍包含实际绝对根目录，不能宣称完全消除了路径token混淆。旧配置8192/1024/1800依次改为8192/4096/1800、16384/4096/1800、16384/4096/完整返回。完整调用/结果批次一起驱逐，原始结果始终保存。每trial600秒，单次生成最多300秒；正在运行的请求可能越过trial墙钟截止。\n\n这10个开发任务没有输出触及token长度上限，因此本数据不能验证增加输出长度对原pattern_matching极端案例的修复。没有系统性原生解析失败；基线阶段记录1次被拦截的越界路径尝试（未分发），其他开发阶段未出现此类尝试。不能将工具分发稳定等同于任务能力合格。\n\n停止反馈是看过开发证据后的单独修订：模型无调用地宣布下一步动作，最多两次通用继续反馈，不读取官方验证结果指导模型、不补写正确答案。该条件仍0/10。详见EXECUTOR_STOP_FEEDBACK_AMENDMENT.md；不能当成原预注册四阶段的一部分。\n\n旧10任务在16k/4096/完整反馈下回归为1/10。该数既不是新holdout，也不证明优于PhaseIII原生2/10；根路径和预算条件均变化，样本很小。确定性公开uppercase工程测试通过官方验证（13次真实MCP调用），但它不是LLM成功。真实相对读写、错误参数反馈、独立并行调用和边界拦截均通过，说明工具/验证链至少在明确工程任务上可工作，不能据此判定全部模型失败都是同一原因。\n\n## 更强模型与环境边界\n\n预选Qwen3-14B已锁定官方HF revision 40c069824f4251a91eefaf281ebe4c544efd3e18，Apache2.0，17文件共29,552,612,206字节。权重运输元数据交叉核对官方ModelScope SHA和HF LFS；计划FP16双V100，未实际加载推理。DGX HF及镜像短连接超时，ModelScope下载出现超时/重置；本地同源探测曾8MiB约1.7秒，但持续并发下载仍多次超时。\n\n'
 baseline+=f"本地约30分钟有界尝试后保留{transport['retained_complete_range_records']}条完整Range记录、{transport['range_bytes']:,}字节，远程此前断点也保留。Range响应/长度及本地块摘要不等于完整官方权重SHA校验；未完成全文件校验，14B未评估，不能称其能力失败。停止仅针对本项目已核实PID，不修改网络/驱动/认证，不关闭TLS。下载脚本与进度可供后续明确恢复。\n\n"
 baseline+='PostgreSQL17.12在项目目录内从官方SHA验证源码构建成功，但原生postgres-mcp要求Python≥3.12，与3.11约束冲突；没有强装、升级SDK或给模型数据库超管权限。Docker socket无权限，不提权。构建可用不等于Postgres Benchmark执行就绪，未把31个PG源码任务计作实际试验。\n\n目前无法用此执行器可靠估计全任务路由因果效应。未使用付费API。若未来获准采用其他Executor，应先固定开发任务与新能力门槛；按本轮逐trial实测prompt/completion token及调用分布估计成本，不能用一个极端trial均值臆算费用。\n\n本轮60个真实模型trial合计673次实际MCP调用、755次模型生成、3,035,353输入token、54,273输出token。混合诊断trial平均约50,589输入/905输出token，不能视为未运行14B或正式holdout的成本预测。详见actual_executor_usage.json。\n\n真实模型输出、完整MCP请求/响应、初末sandbox、官方verify日志及固定配置见results/phase4/exp21_baseline；分条件审计与任务配对矩阵见results/phase4/exp21_analysis。\n'
 write('EXECUTOR_BASELINE_REPORT.md',baseline)
 write('AGENT_EXECUTION_REPORT.md','# 正式Agent路由评价状态\n\nExp21-C **blocked：AllTools工程门槛未通过**。新开发10任务在四种预算与单列停止反馈下均0/10；旧10任务回归1/10。没有运行20个新holdout上的正式五组路由评价，没有新真实多Server任务成功率，没有L2/L3候选恢复进度数据。\n\n本轮实际执行了50次新开发AllTools尝试和10次旧任务回归，均为真实filesystem MCP；这些是执行器诊断，不是Router处理效应。原150条结果不改写。Agent使用自身真实历史、每trial独立沙箱和新服务进程；原始全返回与官方验证日志保存。\n\nExp20另有255个离线下一动作尝试，但没有MCP分发，不能计入Agent执行次数或成功率。公开任务只有一个逻辑Server；stdio工具跨进程运行不等于跨Server完成任务。没有恢复Dynamic录制世界，未把参考反馈伪装成live结果。\n\n真实路由评价重启条件：取得通过固定开发门槛的Executor、冻结协议，在未调试holdout确认能力，再确定可恢复中间状态及官方子目标验证。当前不启用Oracle指导正常执行，不扩大模型比较寻找有损Router，不对未执行方案作效果结论。\n')
 write('DGX_ENVIRONMENT.md',f'''# Phase IV环境与资源

复用授权目录`/home/pcl/txk`，旧phase3只读，新文件位于phase4。SSH主机指纹与旧记录核验一致，不在源码、配置或报告保存密码。当前系统记录：`{remote['platform']}`。

DGX实际16张Tesla V100-SXM3-32GB，使用FP16，PyTorch2.6.0+cu124、Transformers4.51.3、Python3.11.14。Qwen3-8B官方revision b968826d9c46dd6066d109eabc6255188de91218；Mistral-7B-Instruct-v0.3 revision c170c708c41dac9275d15a8fff4eca08d52bab71。原生模板及强制Top10排序协议沿用PhaseIII，原权重只读。运行后对两个实际模型24个文件逐项重算完整SHA256，均与固定公开manifest一致，见model_integrity_postrun.json。

Exp19先单卡协议smoke与两tokenizer完整输入审计，再使用Qwen GPU0/1/2、Mistral4/5/6。8B开发用3/7，之后离线L1用0/1、旧任务回归2/4；启动前逐卡检查空闲，不终止其他用户进程，最高8卡同时使用。未发现Slurm命令，未修改任何调度配置。

原推理和MCP环境复用，不升级全局或旧虚拟环境。MCP1.30.0的ClientSession/stdio_client实际签名及真实集成检查通过。分析额外依赖仅装在本项目.venv，全部直接/传递pin见requirements-phase4-analysis-lock.txt，已有版本变化0。

初始DGX磁盘约47GB可用。PostgreSQL17.12项目内源码编译成功（官方SHA9cf136a703d8ee2f83465c43be4e9e8e7930c82b0bfba13be7e2537be769ac55）；初版无效configure参数失败后另开v2构建保留旧日志。Docker socket拒绝访问，没有sudo、系统服务或用户组变更。postgres-mcp的Python约束冲突被保留为失败安装候选，未安装进旧环境。

14B下载未完成，没有推理。DGX和本地部分权重及完整Range journal保留，不能作为已校验模型加载。公开下载不上传私人文件，不关闭TLS，不配置代理或改系统DNS；观测到的超时/重置不足以确定具体防火墙原因。

本轮结束已核查全部本项目模型服务PID退出，GPU计算进程列表为空，16卡均0MiB。实际时间、包版本、磁盘余量、PID及原始nvidia-smi输出见[final_remote_audit.json](final_remote_audit.json)。保留所有远程原始结果与断点，不清理旧研究成果。
''')
 validation='''# Phase IV验证记录

实际完成：本项目测试58通过；父项目测试10通过（49.06秒，含真实stdio与离线模型传输测试）。所有测试临时目录/缓存位于项目内。测试通过只验证工程约束，不代替科学结论。

## 输入与统计

- 旧100任务pilot、新20协议任务、700步正式面板按task_id不重叠；正式469任务，Cross400任务、Same200匹配任务、Repeat100任务。同任务多个分组不当独立任务。
- 逐条从公开task.batches[:step_id]重建5600个实际输入，全部与冻结jobs逐字一致；目标集合、上一批及全部seen集合逐条比对。未使用目标参数/反馈、未来批次、GTFA或事后助手摘要。
- AO和菜单配对哈希一致，删除身份不重新分配AO预算。两原生tokenizer审计所有dev/formal唯一输入，通过上下文上限；报告压缩Schema视图和历史字段截断，不能称完整工具Schema全量输入。
- 两模型各5138唯一生成、5600评价行，原始归档与本地SHA一致；0非法输出。运行后24个模型文件完整字节SHA逐项通过，不只检查manifest文件本身。独立从原始ID数组复算Hit5与所有组净效应，全部与主分析一致。
- 每步骤内平均背景/排列，然后10000次task-level bootstrap；主家族8项Holm。Same是匹配Cross任务的条件子集。bootstrap区间未作多重校正，探索性比较单列。

## 候选恢复和真实工具

- L0 C/D同一最后槽位、K5不变；真实Schema和前缀SHA保留。稳定子集是显式无变化对照。普通B/E不使用参考标签，C/D为不可部署诊断构造；替代路径与被移除工具必要性unknown。
- L1消息在五菜单组相同，当前目标参数/未来观察均未提供。原生token预算审计在生成前共同排除9状态，保留51任务255实际尝试；结构验证禁用外部Schema引用。没有真实MCP分发，未把参考匹配写成进度成功。
- 真实MCP1.30.0发现14工具，相对路径读写与返回字节一致，错误参数/不存在路径保持官方错误，独立并行调用不消费同批结果，新进程可读原状态，边界拦截通过。
- 确定性公开uppercase工程测试13次真实调用，官方verify返回0；属于工程控制器，不是LLM成功。新60次真实AllTools开发/回归均保留初末sandbox、全文件SHA及官方验证日志，没有自动补写正确内容。
- 10开发/20holdout固定hash，无verifier哈希重复，旧10easy排除。四预算40尝试及停止反馈10尝试均0/10，holdout未执行。旧任务回归1/10，不算新泛化证据。
- 150旧正式trial全部审计，7成功也纳入，调用数与wire计数差异0。旧1.7B缺同期末状态50条，本轮只读恢复的50状态单独标记读取时刻，传输SHA及源result.json哈希全部核验。9条预期产物FileNotFound不再错列基础设施故障，v1/v2审计均保留。

## 复现命令

从mcp-routing-inertia目录使用`.venv/Scripts/python.exe`，设置PYTHONUTF8=1、PYTHONDONTWRITEBYTECODE=1以及项目TEMP/TMP：

```powershell
./.venv/Scripts/python.exe -m routing_inertia.phase4 status
./.venv/Scripts/python.exe -m routing_inertia.phase4.verify_exp19
./.venv/Scripts/python.exe -m pytest -q -o cache_dir=.cache/phase4/pytest
```

实际原始运行入口：`scripts/phase4_preflight.py`、`phase4_fetch_benchmark.py`、`-m routing_inertia.phase4.exp19_prepare`；DGX `phase4_exp19_pipeline.py`（两模型smoke→formal）、`phase4_executor_pipeline.py`（四阶段）、`phase4_stopfeedback_pipeline.py`、`phase4_regression_pipeline.py`、`phase4_l1_pipeline.py`。完整运行须使用各run已保存配置、原始输入和相同模型版本，另选独立run名，不覆盖v1。分析器的run_config保存master研究配置，其中顶层上下文/输出是Exp19默认；执行器和L1实际参数以producer配置、manifest及raw payload为准，全部索引见effective_run_config_index.json，不应将master默认误认为已执行预算。环境和下载错误详见DGX_ENVIRONMENT及各日志。

实际分析入口：exp19_analyze、audit_report、executor_analyze、exp20_visibility、exp20_actions_prepare/analyze、exp19_report、exp20_report。本轮原始结果已固定；分析器在已有目录会拒绝覆盖。复算验证器只读原结果，不重复推理。

## 保留、同步及资源

4963个原PhaseI–III文件、10,142,675,141字节逐项SHA复核，变化0。无git记录则commit=null，以source SHA和snapshot为准。Exp19、旧状态恢复、8B开发、补充开发/回归、L1归档均核对远程manifest SHA再安全导入，本地结果完整。Windows导入遇到长路径，加入仅在canonical边界检查后的长路径前缀后成功；未改系统长路径设置。

JSON Schema分析依赖新装5包，原有包版本变化0，完整闭包锁定。postgres-mcp与Python3.11冲突未安装；Postgres初次configure失败及后续v2成功日志保留。14B局部下载保留，完整权重SHA未通过、未做推理，不伪造结果。

所有本项目GPU服务退出，最终GPU0–15均0MiB，原始核查见final_remote_audit.json。未停止其他用户进程，未删除远程结果。
'''
 write('VALIDATION.md',validation)
 findings='''# 研究发现与决策

当前决策：**INCONCLUSIVE（下游因果链未建立），且新增外部强模型结果反对普遍净损害假设。**

1. **Dynamic上是否复现具有实际意义的较强LLM候选损害？** 没有。Cross400任务：Qwen净+3.125pp，未校正95%CI[+0.813,+5.500]、八项Holm p=0.0606；Mistral净+6.188pp，CI[+3.813,+8.688]、Holm p=0.0008。Mistral的稳健正效应是重要反例。不能用局部Harm掩盖净提升，也不能把Qwen未通过校正写成零效应证明。
2. **是否Server特异？** 两模型200个任务内Cross−Same CI均跨0；Atlas先前结果同样不能确证特异性。本轮不支持独立于一般工具切换、语义/名称重合与阶段线索的Server认知机制。
3. **退出、净效应、替代性有何不同？** Exp19 Cross工具Harm Qwen6.875%、Mistral6.250%，Gain10.000%和12.438%；目标Server Exit3.125%和5.750%，均有更多Server Gain。退出事件不是净损害或实际失败；真实替代路径仍unknown。自然保留分布中两背景BGE Cross净−3.704pp、Hybrid−1.709pp、BM25+0.546pp，说明路由器异质性，不能称所有模型一致。
4. **旧150次失败主要是什么？** 参数/路径事件、重复模式、停止/遗漏及内容错误均有日志支持，原生协议缓解分发但未带来合格能力。预算压力确实存在于部分旧trial，却不是所有失败根因。多标签/首阻塞/归因未知分别保留，不把43/45初次smoke解析问题冒充v2正式问题。50个旧末状态只有本轮读取时刻副本，不能改称同期记录。
5. **修复AllTools是否独立有效？** 新10开发任务四预算及停止反馈均0/10；旧10回归1/10。无独立holdout改进证据，门槛失败，20holdout未执行。确定性13调用通过验证仅证明具体工具/验证链可用。14B权重下载未完成，能力未测试。
6. **Oracle等K是否改善真实任务进度且超过普通替换？** 尚不能回答。L0真实菜单已构建；L1的26 Exit任务，结构合法参考动作C为7/26、B/D为0、E为6/26。但B/D不含参考工具，零参考匹配部分是构造决定，C−D匹配差不能证明实际进度特异性。没有L2/L3，不宣称Oracle Rescue方法有效。
7. **普通重检索是否足以缓解、成本如何？** 本轮没有合格Executor上的真实配对证据，不能回答。旧trial的重检索使用率不能代替净恢复效应。应在恢复可执行状态后统一给各组同预算再研究。
8. **多Server执行与最高证据层级？** 新公开实际执行全为单filesystem Server；stdIO跨进程不等于多Server任务。新候选恢复最高L1，真实MCP工程成功另列。Dynamic录制世界未接为live服务。
9. **值得继续training-free方法吗？** 当前不值得先设计复杂中间件。优先解决有界执行器能力与可恢复公开状态；随后比较简单增K、重检索、同槽普通替换。没有合格基线时追加更多排名无法完成核心因果论证，也不能据这些初步数据宣称ACL创新点。
10. **哪些反对假设，余下混淆？** Dynamic两强模型方向为正、BM25自然净效应近零/正、任务内Server对照不明确、预算与通用停止反馈没有提升新开发成功，都是必须保留的反例。成功参考轨迹派生任务、任务阶段、不同数据语义、菜单压缩、历史预算、上下文筛选、条件性Exit选择和未知替代路径仍限制外推。

最值得继续的是：在能稳定完成任务的冻结Executor上，候选缺失是否真的阻止可验证子目标，恢复是否超过普通替换。最应暂缓的是：Server特有机制叙事、大型新防御框架、未校验轨迹上的全任务因果比较，以及靠继续调同一holdout取得正结果。

若后续权重获取和能力门槛仍不能解决，明确更强本地/商业模型需求后再由用户决定资源；本轮没有调用付费API。下一步成功标准是新增真实进度证据，不是更显著的检索p值。
'''
 write('RESEARCH_FINDINGS.md',findings)
 write('EXPERIMENT_REPORT.md','''# Phase IV实验报告

本轮在保留Phase I–III全部结果的前提下，实际完成Exp19两模型独立数据面板、150条旧Agent正式trial原始审计、四阶段8B开发与停止反馈/旧任务回归、Exp20自然分布候选构造及离线下一动作预测。真实进度恢复和正式路由评价按前置门槛停止，未制造成功结果。

|实验|实际规模|主要结果|证据边界|
|---|---|---|---|
|Exp19|两模型×700步/469任务，各5600评价行|Cross身份效应Qwen+3.125pp、Mistral+6.188pp|不支持普遍净损害；非Agent执行|
|Exp21-A|150旧正式trial、10独立任务|7成功；分协议失败证据完整审计|多标签事件不等于因果根因|
|Exp21-B预算|10新开发任务×4条件|四条件均0/10|原生分发稳定仍有能力地板|
|Exp21-B修订|同10开发任务，最多两次通用停止反馈|0/10|开发后修订，非独立确认|
|回归诊断|旧10任务|1/10|不是新holdout，未证实改进|
|Exp20 L0|7855步/1390任务、三检索器；180菜单状态|自然Exit/Gain及同K C/D菜单已固定|可替代性未核验|
|Exp20 L1|51任务×5组=255实际尝试|Exit C合法参考动作7/26，B/D0/26，E6/26|没有实际工具分发或进度验证|
|Exp20 L2/L3、Exp21-C|未运行|AllTools门槛未通过|不能得出真实路由损害因果结论|

统计先平均同一步背景/排列，使用10000次task-level paired bootstrap；Exp19八项Holm家族预先冻结。Qwen Cross未经校正CI为[+0.813,+5.500]pp但Holm p≈0.0606；Mistral为[+3.813,+8.688]pp、p≈0.0008。两个模型任务内Cross−Same差均不明确。保留全尝试/合法输出两口径，非法生成0，两口径一致。

Exp19的收益事件多于损害事件；强模型外部验证没有延续Atlas上Mistral的负方向。这是实质性反例，不能为延续原假设再调模型或样本。BGE/Hybrid的自然候选净损害仍存在于特定检索器口径，不能外推到所有LLM。

旧150审计区分协议、Schema/路径、重复、停止/遗漏、保真、预算、候选缺失观察、环境、未知因果九类；成功例同样审查，smoke单列。13个审查案例及20个Exp19 Gain/Harm案例保留真实前缀和排名。自动辅助审查不冒充独立人工裁决。初版误将9条缺少预期输出的验证异常归为环境故障，修订为任务未完成证据，两个版本均保留。

预算增加不能消除模型停止判断或内容/任务理解错误。通用继续反馈也没有使新开发集通过。没有把控制器写出正确文件当成LLM成功，也没有让验证器答案进入模型。14B有界公开下载未完成；只报告网络实测、断点和未测试，不声称较大模型无效。

Oracle动作匹配提升是L1诊断，不是任务成功效应。B/D缺参考工具时不能输出结构合法参考动作几乎是构造事实；只有在可恢复live状态下检查独立子目标，才能判断真正瓶颈和替代路径。现有结果尚不能区分“参考路径与实际可行替代不同”和“必要工具被历史挤出”。

详细设置与实际结果分别见EXTERNAL_LLM_CONFIRMATION、AGENT_FAILURE_ANALYSIS、EXECUTOR_BASELINE_REPORT、CANDIDATE_RESTORATION_REPORT。验证、模型/数据版本、配置、源SHA与资源释放见VALIDATION和DGX_ENVIRONMENT。最终决策及十项问题回答见RESEARCH_FINDINGS。
''')
 dump(REPORT/'PHASE4_STATUS.json',dict(updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),decision='INCONCLUSIVE_WITH_EXTERNAL_COUNTEREVIDENCE',exp19='completed',exp21_audit='completed150',executor_development='completed_gate_failed',executor_holdout='not_run_gate_failed',fallback14b='not_evaluated_incomplete_download',exp20_L0='completed',exp20_L1='completed51tasks255attempts',exp20_L2_L3='blocked_executor_gate_and_no_live_dynamic_backend',exp21_C='blocked_executor_gate',old_artifacts=preservation,own_gpu_services_released=True,scope='Single-server public filesystem real execution; no new multi-server success evidence'))
 print('Wrote factual Chinese PhaseIV reports; conditional blocked stages explicit')
if __name__=='__main__':main()
