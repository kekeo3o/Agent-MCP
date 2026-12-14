# 开发期停止反馈对照（正式holdout前）

四阶段预算对照均为0/10后，读取完整日志发现明确的停止问题：`threestudio/requirements_completion`读取文件后用自然语言宣布“接下来添加依赖”，却没有调用写入工具；控制器随后按无工具调用结束。官方检查发现所需依赖仍缺失。这是直接观察，不能据此归因全部40条失败。

依据用户计划6.2-F，在同一开发集新增且仅新增一个停止反馈条件。保持最终阶段16k/4096/完整返回、同一模型/原生模板/系统提示/任务/工具/45轮30调用预算不变。若模型返回自然语言而无工具动作，最多两次反馈：“Your previous response contained no tool call. If the task requires an operation you have not executed, continue with the available tools; otherwise state completion.” 不调用官方验证器指导模型，不传参考标签或正确内容，不补写参数和文件。全部10个开发任务运行，不仅挑该案例。

这属于看过开发结果后的工程修订，不能作为预注册四阶段纯预算对照或独立确认。旧40条全部保留。新20个holdout未执行、不用于修订；门槛仍为6/10且协议稳定、无系统性边界问题。若仍不合格，保持L2/L3和正式路由实验关闭，继续预选14B的合规下载/验证尝试。
