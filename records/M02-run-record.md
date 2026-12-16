# M02 运行记录

## 0. 状态与缺口（如实说明）

- **未产出 P01 公开开发案例的正式运行记录**：本次备赛环境拿不到 P01 的 `input.json` 与 `P01_公开开发案例.docx`（数据集拉取被拒：`cannot launch wenyon: no injected Vouch credential in this managed session`），因此无法对 P01 做真实运行、无法填入真实输入哈希与逐候选输出。
- 本文件记录**实际做过**的离线冒烟测试（自造合成样例，非 P01），并给出拿到 P01 后的复现步骤与记录模板。合成样例的结论不得当作 P01 结果引用。

## 1. 环境

| 项 | 值 |
|---|---|
| 操作系统 | Windows 11 (10.0.26300) |
| Python | 3.12.10 |
| 第三方依赖 | 无（`read_case.py` 用 `zipfile` + `xml.etree.ElementTree` 读 docx；`validate_result.py` 只用标准库） |
| 联网 | 不需要 |
| 模型/随机设置 | 本 Skill 不含模型调用，无随机性；判定由运行平台的 AI 完成，随机设置随平台 |

## 2. 实际执行过的步骤与结果

### 2.1 生成合成样例

```
python scripts/make_smoke_case.py --out smoke
```

输出：`smoke/P01_synthetic.docx`、`smoke/input.json`（4 个候选：值得注意的是 / 综上所述 / 因此 / 仅纳入随机对照试验的敏感性分析；`locked`=第 1 段）。

`input.json` 的 SHA-256（此次运行）：`487B5C9CD7EF566B4FA71EDD25BEF2A56AA46CB181AE061EE941903F48503EE5`

### 2.2 读入与定位

```
python scripts/read_case.py --input smoke/input.json --out smoke/digest.json
```

输出：`{"case_id": "P01-synthetic", "n_candidates": 4, "n_paragraphs": 4, "warnings": []}`
定位结果：候选 1 → 第 2 段；候选 2、3 → 第 3 段（两个候选同段）；候选 4 → 第 4 段。`locked` 与 `editing_scope` 原样带入 digest。

### 2.3 结构自检

```
python scripts/validate_result.py --result records/sample_result_good.json --digest smoke/digest.json
```

- 合规样例：`{"ok": true, "errors": [], "warnings": []}`（退出码 0）
- 故意写坏的样例（verdict 写了「可改可不改」、缺 `evidence`、handling 里写「建议改为……」、`status=partial` 但 `uncertainties` 为空、只判了 4 个候选中的 2 个）：`ok=false`，报出 6 条 error 与 4 条 warning（缺字段、非二元判断、改写措辞、空泛 context_function、应修改未写保留内容、漏判候选），退出码 1。

## 3. 拿到 P01 后的复现步骤（待填）

```
python scripts/read_case.py --input <P01 目录或 input.json> --out work/P01_digest.json
python scripts/validate_result.py --result <result.json> --digest work/P01_digest.json
```

| 记录项 | 待填内容 |
|---|---|
| P01 输入哈希 | `input.json` 与 `P01_公开开发案例.docx` 的 SHA-256 |
| 候选数 / 实际判数 | 由 `P01_digest.json` 给出 |
| 逐候选输出 | `result.json` 的 `result[]` |
| 与公开参考判定的一致性 | 逐候选对比，列出不一致项及理由 |
| 异常 | `warnings`/`uncertainties` 全文 |

## 5. 本目录文件

| 文件 | 内容 |
|---|---|
| `M02-run-record.md` | 本记录（缺口说明、环境、已执行步骤、复现步骤） |
| `smoke_digest.json` | 合成样例的一次真实 digest 输出（4 候选、4 段，含 paragraph_index / sentence_index） |
| `sample_result_good.json` | 合成样例的合规 `result.json` 样例（通过 `validate_result.py`，ok=true） |

（合成样例的 docx 依题目文件类型规定不入包，可用 `scripts/make_smoke_case.py` 一键重建。）

## 4. 设计核验要点对照（S4）

- **加载方式**：`SKILL.md` 为入口；三个脚本相对路径调用，无需安装；`python scripts/read_case.py --help` 可见参数。
- **依赖**：仅 Python 标准库（已在上表列明版本）。
- **冻结输入关联**：`digest.json` 保留 `source`（用了哪个 docx/json）与 `case_id`；`result.json` 的 `case_id` 与之一一对应。
- **完成与异常状态**：`status` 取 `success`/`partial`/`failed`；`partial` 时 `uncertainties` 不得为空（校验脚本强制）。
