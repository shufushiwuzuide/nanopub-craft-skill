# 阅读14｜微型出版物（Nanopublication）作品说明

## 好任务

科研论文的结论往往写成一段话：多个断言缠在一起，读者无法逐条判断真假，也无法定位每句话的证据。本任务解决的问题是：把论文结论拆成**各自可独立判断真假的原子断言**，为每条断言绑定**最小充分证据片段与原文位置**，记录**论文/作者/年份/版本/标识符**的完整链路，并输出**下游程序可直接解析**的机器可读结构。

这一问题的价值在于：Nanopublication 是知识图谱与检索系统的入口单位。没有断言级结构化，知识库只能存整段摘要，无法支持「哪一句有证、哪一句需要复核」的机器判断，也无法做去重、合并与版本回溯。值得做，是因为它把「读论文」从一次性理解升级为可复用、可核验的知识资产。

## 好作品

方案是 `nanopub-craft`：一个「解析 → 抽取 → 读回核验」的三段式 Skill。

- **输入**：一篇论文 PDF（或 md/txt）+ 任务说明（`/input/case.json`）。
- **流程**：
  1. `parse_paper.py` 把论文解析成按真实章节切分、带页码的索引（确定性编译器）；
  2. Agent 按 `references/nanopub-schema.md` 与 `references/relation-vocab.json` 抽取 `nanopubs.json`——每条含 `assertion`（subject/relation/object/conditions/claim_text）、`evidence`（逐字 quote + section/page + directness）、`provenance`（论文/作者/年份/版本/DOI）、`metadata`（confidence + 依据）；
  3. `nanopub_verify.py` 逐条读回：quote 必须逐字出现在原文（否则硬失败）、必填字段齐全、id 唯一、relation 必须来自受控词表。
- **输出**：`nanopubs.json`（机器可读）+ 可选 `nanopubs.md`（人工可读）+ 契约化的 `result.json`（含运行状态、不确定性、修改记录）。
- **适用条件**：有文本层的论文；扫描版先 OCR（见 `references/reading-playbook.md` 异常矩阵）。不依赖网络或个人文件，Python 标准库即可运行。
- **关键方法**：受控关系词表（约 30 个 relation id，按因果/相关/比较/定量/定义/方法/否定分组）约束断言方向；「direct vs inferred」区分直接引用与推理；读回核验让「对得上、追得回」可被机器判定。

## 好效果

- **可核验性（对得上/追得回）**：`nanopub_verify.py` 对每条 quote 做逐字读回。示例中 6 条断言 6/6 精确命中（coverage=1.0）；把一条 quote 改一个字（如 `reaching 72.4%`→`reaching 73.4%`）即报 `n_missing_quote=1` 并退出码 1——基础 Agent 只产整段摘要，没有 quote 与位置，就**不可能**做这种核验。
- **机器可读（读得懂）**：固定字段名 + 受控 relation + 合法 JSON + 唯一 id，下游程序无需人工清洗即可解析；`nanopub_verify.py` 会拒绝缺字段/重 id/越界 relation。
- **对比基础 Agent**：基础 Agent 的典型失败是「整段结论塞进一个 assertion 字段」；本方案把复合句拆成多条（示例里「升温→产率上升」「产率峰值」「80°C 数值」分列三条），并强制每条带最小证据，直接针对「拆得细、对得上」两个命门。
- **自查方法**：`python scripts/smoke_test.py` 在示例上复跑 parse+verify，任何回归立即失败。

（示例 `examples/sample-paper.md` 是**合成夹具，明确标注非真实论文**，仅用于演示接口，不冒充正式案例结果；正式案例由平台提供。）
