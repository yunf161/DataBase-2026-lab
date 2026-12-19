# 课程实验索引

[项目首页](../README.md) · [数据库安装顺序](../database/README.md) · [原始项目需求](requirements/要求.md)

按周次查找设计、可执行脚本和报告。历史报告、截图和日志记录当时的运行路径。复现当前代码时使用本页及各阶段 README 的新路径。

| 阶段 | 主要任务 | 实验报告 | 分工 | 结果 |
| --- | --- | --- | --- | --- |
| [v0.1 · 第 1–4 周](phase1/README.md) | 业务边界、关系模式、建库、CRUD、视图与权限 | [第一阶段](phase1/report/第一阶段实验报告.docx) | [分工](phase1/report/小组分工.md) | [截图](phase1/results/) |
| [v1.0 · 第 5–9 周](phase2/README.md) | ER、规范化、迁移与 Web 应用 | [第二阶段](phase2/report/第二阶段实验报告.docx) | [分工](phase2/report/小组分工.md) | [迁移和应用](phase2/results/) |
| [v2.0 · 第 10–13 周](phase3/README.md) | 函数、过程、触发器、查询、事务和并发 | [第三阶段](phase3/report/第三阶段实验报告.docx) | [分工](phase3/report/小组分工.md) | [验收记录](phase3/results/README.md) |
| [v3.0 · 第 14–17 周](phase4/README.md) | 自然语言查询、销量数据集、一元回归与预测补货 | [第四阶段](phase4/report/week17.md) · [学期总结](phase4/report/学期项目总结.md) | [分工](phase4/report/小组分工.md) | [演示](phase4/results/week17/demo.html) · [入库反馈](phase4/results/week17/feedback.csv) |

第四阶段 AI 记录见[第 14 周](phase4/ai_log/week14.md)、[第 15 周](phase4/ai_log/week15.md)、[第 16 周](phase4/ai_log/week16.md)及[第 17 周](phase4/ai_log/week17.md)。[个人总结模板](phase4/report/个人课程总结模板.md)由每位同学独立填写。

## AI 使用记录

| 成员 | 第 1–4 周 | 第 5–9 周 | 第 10–13 周 |
| --- | --- | --- | --- |
| 梁云飞 | [第一阶段](phase1/ai_log/梁云飞.md) | [第二阶段](phase2/ai_log/梁云飞.md) | [第三阶段](phase3/ai_log/梁云飞.md) |
| 冷子谦 | [第一阶段](phase1/ai_log/冷子谦.md) | [第二阶段](phase2/ai_log/冷子谦.md) | [第三阶段](phase3/ai_log/冷子谦.md) |
| 廖文泰 | [第一阶段](phase1/ai_log/廖文泰.md) | [第二阶段](phase2/ai_log/廖文泰.md) | [第三阶段](phase3/ai_log/廖文泰.md) |
| 小组公共记录 | 见各成员记录 | [第 6–9 周](phase2/ai_log/shared/) | [第 10–13 周](phase3/ai_log/shared/) |

## 历史路径对照

| 报告中的旧位置 | 当前入口 |
| --- | --- |
| `sql/`、`sql/week6/` | [基础 SQL](../database/README.md)、[迁移](../database/migrations/v0.1_to_v1.0/) |
| `sql/week7/` 至 `sql/week9/` | [应用增量](../database/migrations/application/) |
| `sql/week10/` 至 `sql/week12/` | [程序对象和业务事务清单](phase3/design/README.md) |
| `sql/week13/` | [双会话脚本](../tests/concurrency/) |
| `docs/week5-er/`、`docs/week6-normalization/` | [ER 模型](phase2/design/er/README.md)、[规范化](phase2/design/normalization/README.md) |
| `docs/week7-application/`、`docs/week8-application/` | [应用设计](phase2/design/application/README.md)、[第 8 周记录](phase2/design/week8/README.md)、[当前操作手册](../docs/user-manual.md) |
| `tests/week7/` | [Web 测试](../tests/application/)、[数据库测试](../tests/database/) |
| `tools.prepare_week7`、`tools.upgrade_week9` | `tools.setup_database`、`tools.migrate_database` |
| `tools.verify_week7`、`tools.verify_week12`、`tools.verify_week13` | `tools.verify_application`、`tools.verify_database`、`tools.verify_concurrency` |
| `tools.package_final`、`tools.smoke_package` | `tools.package`、`tools.verify_package` |

原提交版本保存在[历史包目录](../submissions/README.md)。`requirements/` 收录原项目需求和第 5–9 周历史包自带的讲解，完整课程讲解仍在仓库外由课程资料目录管理。
