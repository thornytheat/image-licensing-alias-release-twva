# 影像授权续期规程问答业务模块和回归

- 领域为 AI/ML - 搜索与推荐。
- 文化档案授权专员由影像续期合同与条款修订生成附有效合同引文的续期答复。
- 状态路径为 合同修订与授权撤回 → 权限先裁剪 → 条款排序与过期引用失效 → 续期答复。

## 功能模块

| 模块 | 工作内容 | 入口 | 核心文件 | 测试 |
| --- | --- | --- | --- | --- |
| M1 授权文档簿 | 授权文档簿 | `/api/rights/answer` | `src/image_licensing/rights_revisions/contracts.py` `src/image_licensing/rights_revisions/index_storage.py` `src/image_licensing/rights_revisions/service.py` | `tests/test_rights_revisions.py` |
| M2 续期语境 | 续期语境 | `/api/rights/answer` | `src/image_licensing/renewal_questions/contracts.py` `src/image_licensing/renewal_questions/formulation.py` `src/image_licensing/renewal_questions/service.py` | `tests/test_renewal_questions.py` |
| M3 条款段落索引 | 条款段落索引 | `/api/rights/answer` | `src/image_licensing/contract_passages/contracts.py` `src/image_licensing/contract_passages/matching.py` `src/image_licensing/contract_passages/service.py` | `tests/test_contract_passages.py` |
| M4 合同方访问 | 合同方访问 | `/api/rights/answer` | `src/image_licensing/asset_clearance/contracts.py` `src/image_licensing/asset_clearance/conditions.py` `src/image_licensing/asset_clearance/service.py` | `tests/test_asset_clearance.py` |
| M5 有效合同证据 | 有效合同证据 | `/api/rights/answer` | `src/image_licensing/license_evidence/contracts.py` `src/image_licensing/license_evidence/observations.py` `src/image_licensing/license_evidence/service.py` | `tests/test_license_evidence.py` |
| M6 引文挑选 | 引文挑选 | `/api/rights/answer` | `src/image_licensing/renewal_cites/contracts.py` `src/image_licensing/renewal_cites/selection.py` `src/image_licensing/renewal_cites/service.py` | `tests/test_renewal_cites.py` |
| M7 续期答复 | 续期答复 | `/api/rights/answer` | `src/image_licensing/renewal_reply/contracts.py` `src/image_licensing/renewal_reply/receipt.py` `src/image_licensing/renewal_reply/service.py` | `tests/test_renewal_reply.py` |

## 边界条件与证据

| 类型 | 触发 | 影响 | 处理 | 处理位置 | 测试 |
| --- | --- | --- | --- | --- | --- |
| TRAP-54 | 发布版本与倒排错配 | 变更后历史版误用新倒排 | 按历史版本读取索引并验证回滚 | `src/image_licensing/rights_revisions/index_storage.py` | `tests/test_rights_revisions.py::TestReleaseLedger::test_release_restores_previous_postings` |
| TRAP-45 | Unicode 展开偏移 | 用归一化字符位置切原文 | 保留原始字符区间 | `src/image_licensing/renewal_questions/formulation.py` | `tests/test_renewal_questions.py::TestQueryIntake::test_offsets_point_back_to_original_input` |
| TRAP-53 | 批次内输入顺序变化 | 同一个检索被同批其他记录影响 | 按独立查询评分并确定性打破并列 | `src/image_licensing/contract_passages/matching.py` | `tests/test_contract_passages.py::TestRetrieval::test_permuting_visible_records_keeps_same_order` |
| TRAP-44 | 异常行污染候选 | 无效时钟越过资格筛选 | 逐条掩码和记录原因 | `src/image_licensing/asset_clearance/conditions.py` | `tests/test_asset_clearance.py::TestEligibility::test_malformed_dates_are_masked_independently` |
| TRAP-42 | 观察数据发生在请求以后 | 未来记录抬高线上值 | 观测和接收时间同时对齐 | `src/image_licensing/license_evidence/observations.py` | `tests/test_license_evidence.py::TestOperationalSignals::test_invalid_source_clock_is_excluded` |
| TRAP-32 | 无效排序数值 | NaN 破坏顺序和 JSON | 在排序前拦截非有限值 | `src/image_licensing/renewal_cites/selection.py` | `tests/test_renewal_cites.py::TestLiveSelection::test_irrelevant_numeric_outlier_does_not_propagate` |
| TRAP-19 | 异常发布中的业务前置条件 | 按正常流程继续下发项目 | 输出领域兜底或对应经核验的备用估算 | `src/image_licensing/renewal_reply/receipt.py` | `tests/test_renewal_reply.py::TestIssuedResult::test_malformed_input_yields_an_auditable_fallback` |
| TRAP-61 | 简称修订改写带编号问法 | 改简称后旧作品引文丢失 | 带作品编号的检索词不改写，发布时试查失败则整单拒绝 | `src/image_licensing/renewal_questions/formulation.py` `src/image_licensing/alias_impact.py` | `tests/test_alias_impact.py::TestAliasRevisionImpact::test_failed_trial_keeps_the_previous_release_for_formal_answers` |
