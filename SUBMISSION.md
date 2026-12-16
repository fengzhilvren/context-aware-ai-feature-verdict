# SUBMISSION

## 好任务

**任务类型**：科研写作编辑复核中的「AI 特征语境判别」——把「命中了某种形式」与「应该修改」分开。

**适用对象与场景**：科研编辑团队先用确定性脚本圈出疑似 AI 式表达，再由 AI 逐项复核。输入是带候选锚点的 Word 原稿 + 脚本候选清单（候选编号、锚点原文）+ 作者编辑范围/锁定要求（必要时附术语说明或研究设计说明）。典型场景包括医学文献综述、生态学论文、社会学项目论证。

**典型输入**：`input.json`（含 `candidates`、可选的 `locked`、`editing_scope`）+ `*.docx`（黄色高亮标记候选）。

**期望产出**：每个候选一条记录，严格二选一「应修改 / 应保留」，并给出观察到的表达特征、语境功能、可回查依据（定位 + 原文短引 + 依据）、处理方向；外层字段 `case_id / result / evidence / status / uncertainties`；不改写原文，不越出候选清单。

**不处理的情况**：全文润色、改写、翻译、摘要；对候选之外句子的评语；替作者写替代句；对没有候选清单的纯文稿做「AI 味」打分。

**为什么值得做**：这类复核的风险是双向的——把承担定义、条件、方法顺序、否定范围、证据边界的正常表达误删，代价远大于少删几个套语；反过来把无信息包装一律「保守保留」，等于没有复核。把它做成可复用的 Skill，让判断单位回到锚点本身、让「保留」必须举证、「修改」必须证明删后信息不损失，是把这项编辑工作从主观感觉变成可复核流程的关键一步。

## 好作品

**分工**

| 文件 | 作用 |
|---|---|
| `SKILL.md` | 入口：适用/不适用、五步运行流程、判定核心规则、输出契约、异常处理、复用配置 |
| `references/decision-gates.md` | Gate 0–5 判定闸门（范围锁定 → 定位与形式核验 → 受保护功能扫描 → 过度推断 → 删除测试 → 混合锚点消歧），附「判修改前/判保留前」的红线自检 |
| `references/taxonomy.md` | 受保护功能 P1–P13、可清理 Q1–Q6、过度推断 O1–O4，六族易混对照表（连接词/程度词/限制语/编号/对称句/模糊断言） |
| `references/genre-notes.md` | 医学、生态学、社会学三种体裁的检索提示（只提示去哪儿找受保护功能，不做词→结论映射） |
| `references/output-and-check.md` | 字段模板、八条常见错误、`uncertainties` 写法 |
| `scripts/read_case.py` | 读 docx（zipfile + xml.etree，零第三方依赖）与 input.json，输出 digest：候选清单、段落全文、候选定位（段落 + 句序）、锁定区、编辑范围、warnings |
| `scripts/make_skeleton.py` | 由 digest 生成含全部候选编号的 `result.json` 骨架（candidate_id / anchor_text / location 预填），保证不漏候选、字段齐全 |
| `scripts/validate_result.py` | 结构自检：顶层字段、二元判断字面值、候选覆盖（漏/多/重）、改写措辞、空泛语境功能、handling 是否写明保留/保护对象 |
| `scripts/make_smoke_case.py` | 生成合成冒烟样例（docx + input.json），用于离线自测 |
| `records/M02-run-record.md`、`records/sample_result_good.json` | 运行记录与参考输出样例（明确标注为合成样例，非 P01） |

**主要判断规则（每候选按序走，顺序不可换）**

1. **Gate 0 范围/锁定**：候选在锁定区或编辑范围外 → 应保留，写「受锁定/范围约束，不主张改动」。
2. **Gate 1 定位与形式核验**：在原文定位锚点；排除技术术语（显著水平、极大似然、第一作者）、引文内文字、否定结构内部、复合词成分。
3. **Gate 2 受保护功能扫描**（只看锚点本身）：P1 定义、P2 方法步骤、P3 适用条件、P4 否定范围、P5 证据边界、P6 测量互证、P7 临床边界、P8 伦理边界、P9 承重逻辑、P10 实质分类、P11 章节功能、P12 价值立场、P13 必要复现。命中 → 应保留。
4. **Gate 3 过度推断**：观察性设计写成「证明/导致/必然/应全面推广」、无检验称「显著」、单一人群推「普遍」→ 应修改，处理方向必须保留实际关联、效应量与设计限制。
5. **Gate 4 删除测试**：删去锚点后命题、逻辑关系、步骤可执行性、分类区分度都不变 → 应修改；有损失 → 应保留。
6. **Gate 5 混合锚点消歧**：可分离外壳 → 修改并写全核心；核心受保护且不可分离 → 保留；同一功能已由「可见/但」等承担 → 修改；仍不能定 → 能引原文证明受保护就保留，完全指不出就修改。

**调用与复用**：换案例只换 `--input`；`case_id` 自动识别；`read_case.py` 对 JSON 键名做了兼容搜索（`candidates`/`candidate_list`/`items`/`候选` 等）；无 docx 时退化为纯文本，并在 `warnings` 里说明。每次运行留 `digest.json`，与 `result.json` 一一对应。

**固定流水线**：`read_case.py`（digest，含段落号/句序）→ `make_skeleton.py`（含全部候选的 result.json 骨架）→ 逐候选填空 → `validate_result.py`（0 error）。

**加载、依赖、模型与随机设置**

- 加载：把整个目录放到 `/skills/weekly-skill`（或任意目录），入口是根目录 `SKILL.md`；平台按 frontmatter 的 `name`/`description` 识别技能，其余文件由 SKILL.md 的路径引用调用。
- 依赖：仅 Python 3 标准库（`json`、`re`、`zipfile`、`xml.etree.ElementTree`、`argparse`、`io`、`os`、`sys`），无网络、无第三方包、无编译步骤；不需要 GPU。
- 模型：本 Skill 不含模型权重、不调用外部模型；判定由运行平台的 AI 按 SKILL.md 的 Gate 0–5 完成。
- 随机设置：无随机步骤（不设种子也不依赖种子），同一输入重复运行得到同一份 `digest.json`；`result.json` 中判断与理由由平台 AI 生成，这是唯一非确定性来源。

**可配置项**

| 配置 | 位置 | 作用 |
|---|---|---|
| 案例输入 | `--input <案例目录|input.json|docx>` | 换案例只换这个参数；`case_id` 自动识别（JSON 的 `case_id`/`id`/`case` 键或目录名） |
| 体裁 | `references/genre-notes.md` + SKILL.md 体裁节 | 指定医学综述 / 生态学论文 / 社会学论证等；体裁只决定"去哪儿找受保护功能"，不改变判定标准，可增删条目复用到新体裁 |
| 作者编辑范围 | `input.json` 的 `editing_scope`（兼容 `edit_scope`/`scope`/`author_scope`/`range`） | 范围外的候选按 Gate 0 判「应保留」并注明受范围约束 |
| 锁定区 | `input.json` 的 `locked`（兼容 `lock`/`locked_ranges`/`锁定`/`锁定区` 等） | 锁定区内候选一律判「应保留」，不主张改动 |
| 候选清单 | `input.json` 的 `candidates`（兼容 `candidate_list`/`items`/`候选` 等） | 提供候选编号与锚点原文；清单外的句子不得进入输出 |

**评分要点对照**

| 要点 | 落点 |
|---|---|
| S1 语境化判断：读锚点与上下文；形式命中与编辑结论分开；理由回指原文；不机械判错 | `read_case.py` 输出锚点 + 段落 + 句序；SKILL.md「形式命中 ≠ 编辑问题」；`evidence` 模板要求定位 + 原文短引 + 依据；`validate_result.py` 拦截无引文/空泛理由 |
| S2 边界保护：强制二元、不越出候选；保护定义/条件/否定/方法顺序/证据与结论边界；修改项说明保留内容 | 每候选 `verdict` 只许「应修改/应保留」；校验器拦截漏判、多判、越界；Gate 2 的 P1–P13 清单；handling 模板「清理对象 / 不可丢失信息」 |
| S3 输入与复用：明确 Word 锚点与候选清单读取方式；可配置体裁、作者范围、指定语境；输出字段稳定完整 | `read_case.py` 解析 `word/document.xml` 段落与 `w:highlight` 高亮 + JSON 候选清单；上表「可配置项」；`make_skeleton.py` 预填全部候选，字段表固定 8 个键 |
| S4 复现与记录：加载方式、依赖、模型与随机设置；关联冻结输入、运行记录与输出；定义完成与异常状态 | 上文「加载、依赖、模型与随机设置」；`records/M02-run-record.md`（含缺口与复现命令）、`records/smoke_digest.json`、`records/sample_result_good.json`；`status` 取 success / partial / failed 三态并在 `uncertainties` 逐条记异常 |

## 好效果

**实际做过的验证**（均为本机运行，样例由 `scripts/make_smoke_case.py` 自造，不是官方隐藏案例）：

| 步骤 | 命令 | 结果 |
|---|---|---|
| 生成合成样例 | `python scripts/make_smoke_case.py --out smoke` | 产出合成 docx（4 段、4 个黄色高亮锚点）+ input.json（4 候选，锁定第 1 段） |
| 读入与定位 | `python scripts/read_case.py --input smoke/input.json --out smoke/digest.json` | `case_id=P01-synthetic`，4 候选全部定位（候选 1→第 2 段；候选 2、3 同段均命中；候选 4→第 4 段），`warnings=[]` |
| 合规输出自检 | `python scripts/validate_result.py --result records/sample_result_good.json --digest smoke/digest.json` | `ok=true`，`errors=[]`，`warnings=[]`，退出码 0 |
| 故障注入自检 | 同上，换一份故意写坏的结果 | `ok=false`，报出 6 条 error + 4 条 warning：verdict 非二元、缺 evidence、出现「建议改为……」、`status=partial` 但 `uncertainties` 为空、context_function 空泛、应修改未写保留内容、漏判 2 个候选；退出码 1 |

**仍会失败或有局限的情况**（如实列出）：

- **没有 P01 正式运行记录**：本环境拿不到 P01 的 `input.json` 与 docx（数据集拉取被拒），无法产出真实的 M02 用例记录，也无法与公开参考判定做一致性核对；`records/M02-run-record.md` 已写明缺口、环境、已完成步骤和拿到 P01 后的复现命令。合成样例的结果不能当作 P01 结果。
- **R1 标签正确性未经验证**：本 Skill 不含固定答案，判定由运行平台的 AI 按规则完成；我们只验证了规则自洽、字段合规与脚本可用，未在真实案例上测过正确率。
- **候选定位依赖锚点文本**：锚点被改写、跨 run 拆字或含特殊符号时可能定位不到，此时按「候选清单第 k 条（原文未定位）」记录并写入 `uncertainties`，不编造段落号。
- **docx 解析覆盖面有限**：只读 `word/document.xml` 的段落文本与 `w:highlight` 高亮；文本框、脚注、批注里的候选不会进入段落列表（会进 `warnings`）。
- **输入字段名未见过官方 schema**：`read_case.py` 用启发式键名搜索定位候选清单，若官方 `input.json` 结构特殊，可能要先人工看一眼 `digest.json` 再继续。
