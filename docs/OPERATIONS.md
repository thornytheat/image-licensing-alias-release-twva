# 影像授权续期规程问答运行演练

当文化档案授权专员验证一次变更时，先用命令行运行 `PYTHONPATH=src python3 -m image_licensing demo`，核对初始回执和异常回执的 `release` 与 `state`。正常请求为 `archive reproduction`。缩小合同方权限后，已保存会话和旧发布版本无法再次引用原文。

随后启动容器并调用 `/api/rights/answer`。用样例请求确认当前版本和 `license_section`，再用管理员凭据发布 `sample_data/amendment.json`。正常场景返回 `license-cited`。样例事故后预期状态为 `ask-rights-team`，恢复请求预期为 `ask-rights-team`。

完成时，检查正常与事故状态的原因和观测版本都能对账。重新启动同一数据目录，确认服务继续读取最后版本。遇到 409 时先读取 `/healthz`，审查操作的版本与标识再决定重试。
