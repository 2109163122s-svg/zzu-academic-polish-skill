# academic-language-polish · 学术语言润色 Skill

围绕真实学术文本开发的可被 Agent 调用的 Skill。核心纪律：**改得对、说得像、没改坏、讲得清**。

## 用途

- 润色期刊论文、学位论文、基金申请书、英文摘要、审稿回复。
- 最小编辑 + 逐句留痕 + 术语冻结 + 限定强度守恒，不整段重写、不改变作者主张。

## 文件结构

```
SKILL.md                              # 主 Skill（入口，含 result.json 契约）
references/hedge-strength.md          # 限定词强度分级与守恒（没改坏核心）
references/register-guide.md          # 五种文体语气与语域速查（说得像）
references/terminology-template.md    # 术语表字段与样例（说得像）
examples/polish-examples.md           # 标注为示例的 原文→改文 对照
src/reproduce.py                      # 自检入口
```

## 调用方式

加载 Skill 后，Agent 按 SKILL.md 六步流程：读输入分类→术语抽取冻结→分句最小编辑→限定强度守恒→回读校验→输出 result.json。

## 输出契约

`/app/output/result.json` 必含：`case_id`、`register`、`language`、`status`、`status_reason`、`polished_text`、`edits[]`（location/original/revised/type/reason）、`terminology[]`、`hedge_changes[]`、`uncertainties`。

## 依赖

无强制第三方包；润色由加载 Skill 的 LLM 执行，`references/` 提供规则。

## 异常处理与限制

- 乱码 → unable；公式混排 → 公式原样保留；术语冲突 → 多数派；文体不明 → unknown；强度改动 → hedge_changes 记录。
- 本 Skill 只做语言层编辑，不做研究内容判断。

## 最小调用示例（示意，非正式案例）

输入 `/input/case.json`：`{"case_id":"demo","output_contract":{"register":"journal"},"text":"..."}`

输出结构见 SKILL.md 输出契约与 `examples/polish-examples.md`。
