# 输出与自检（字段模板 / 常见错误 / 异常）

## 1. `result.json` 顶层

```json
{
  "case_id": "C01",
  "result": [ /* 每个候选一条，顺序同候选清单 */ ],
  "evidence": [ /* 可选：跨候选的证据摘录或定位索引 */ ],
  "status": "success",
  "uncertainties": [ /* 每条：现象 + 影响 + 我的处理 */ ]
}
```

- 外层四个字段 `case_id / result / evidence / status / uncertainties` 必须都在（`evidence` 可为空数组，但要有）。
- `status`：`success` | `partial` | `failed`。用 `partial` 时 `uncertainties` 不得为空。

## 2. 每条候选记录（七字段，缺一不可）

```json
{
  "candidate_id": "C01-1",
  "anchor_text": "综上所述",
  "location": "第 3 段第 2 句；小节：讨论",
  "observed_feature": "总结性套语（全句提示词）",
  "verdict": "应修改",
  "context_function": "Q1 纯宣布式总结：后句『可见』已承担提示功能，前句已给出结论",
  "evidence": "定位｜第3段第2句「综上所述，可见……」｜语境｜前句给出结论，后句只是复述｜依据｜删去后命题与逻辑关系不变",
  "handling": "清理对象：『综上所述』这一宣布套语；保留内容：后句结论及其依据；不提供改写"
}
```

| 字段 | 写法 | 反例（会被扣） |
|---|---|---|
| `candidate_id` | 与清单逐字一致 | 自行改编号、漏号、重号 |
| `anchor_text` | 原样抄锚点 | 改成自己的表述 |
| `location` | 段号 + 句序 + 小节名 | 「文中某处」 |
| `observed_feature` | 看到的形式特征（普通语言） | 「AI 味」「不符合学术规范」 |
| `verdict` | 只能是 `应修改` / `应保留` | 「视情况」「部分修改」「可改可不改」 |
| `context_function` | 类别 + 具体对象 | 「承上启下」「衔接自然」 |
| `evidence` | 定位｜…｜语境｜…｜依据｜…（含短引原文） | 只写规则定义、不引原文 |
| `handling` | 修改：清理对象 + 保留内容；保留：保护对象 + 不得削弱 | 「建议改为……」「可替换为……」 |

## 3. `handling` 模板

- **应修改**：`清理对象：<S 内的空壳/空编号/重复/过度推断部分>；保留内容：<必须留下的事实、结论、依据或限定>；不提供改写`
- **应保留**：`保护对象：<P 类别 + 具体内容>；不得删除或弱化；不提供改写`

## 4. 常见错误（自检清单）

1. `verdict` 写了第三种取值，或同一条里既说应修改又说可保留。
2. `evidence` 只写规则（「根据判定规则，这是空话」），没有引原文。
3. 把相邻句、候选之外的句子写进 `handling`（越界）。
4. 在 `handling` 或 `context_function` 里给出了替代句（等于改写）。
5. `context_function` 只写「章节功能」而不说清是哪项功能、保护了什么。
6. 把技术术语（显著水平/极大似然/第一作者）判成应修改。
7. 把「应修改」写成了对整段的评价，没有指明清理对象。
8. 漏候选、重候选，或 `candidate_id` 格式与输入不一致（如输入 `C01-1` 写成 `C011`）。

## 5. 自检命令

```
python scripts/validate_result.py --result /app/output/result.json --digest work/digest.json
```

- 输出 `{"ok": true, "errors": [], "warnings": []}` 才算通过。
- 有 `errors` → 按提示改；`warnings` → 逐条确认是否已在 `uncertainties` 记录。

## 6. `uncertainties` 写法

每条一个对象或字符串，建议格式：`{"topic": "...", "detail": "...", "impact": "...", "handling": "..."}`。
至少涵盖：找不到 docx/段落、锚点无法定位、锁定区、混合锚点不可分离、输入字段缺失。
