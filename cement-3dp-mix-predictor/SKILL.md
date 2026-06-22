---
name: cement-3dp-mix-predictor
description: 水泥基3D打印类岩相似材料的通用配比-性能预测技能。用于正向预测、逆向反求、文献建库、信息抽取和模型自动选型；按当前任务先复用已有文献库，不足时再补充检索，模型每次由智能体根据当前数据与评估指标现场选择，不预置固定数据集或固定模型。
---

# cement-3dp-mix-predictor

本技能把“文献获取 -> 信息抽取 -> 建模预测 -> 正向预测/逆向反求”封装为一个可被智能体按需调用的通用流程。用户只需用自然语言给出材料体系、目标性能和约束条件，智能体读取本文件后依次调度 `retrieve/`、`extract/`、`model/` 三个板块中的提示词与脚本。

## 何时使用

- 正向预测：用户给出配比，想预测抗压强度、弹性模量或其他目标性能。
- 逆向反求：用户给出目标性能与材料约束，想反推满足要求的配比。
- 迁移建模：用户更换材料体系、组分、性能指标或约束条件，需要重新构建数据集并自动选型。

## 核心原则

- 流程通用：脚本和提示词面向“水泥基3D打印类岩相似材料”这一类任务，不绑定某一具体论文、配比、数据集或模型。
- 文献先复用：新任务引入关键词、组分或性能指标时，先在已有文献库中按题名、摘要、关键词和已抽取字段查找候选条目，再用 `retrieve/paperchoose.txt` 重新判别相关性；只有当已有库的文献数量、材料体系覆盖或可抽取字段不足以支撑建模时，才调用 `retrieve/papersearch.txt` 跨库补充检索。
- 模型不写死：最终模型由 `model/modelselect.txt` 引导智能体根据当次数据特征和交叉验证指标现场选择；不得预设某一模型必然最优。
- 正逆统一：逆向反求不另建独立模型，而是载入当次正向预测模型作为打分器，在约束范围内搜索候选配比。
- 数据诚信：缺失字段留空，无法访问或无法核验的文献标记待查；不得伪造文献、DOI、实验数据、模型指标或预测结果。

## 目录结构

```text
retrieve/
  papersearch.txt      跨库检索提示词，按 keywords.csv 生成 index_raw
  metaclean.txt        元数据清洗提示词，驱动生成/调整 clean_index.py
  clean_index.py       元数据清洗脚本，index_raw -> index_clean + clean_log
  paperchoose.txt      文献筛选提示词，逐条判“有关/无关”
  integrate_api.py     开源全文下载脚本，OA 条目下载到 corpus/

extract/
  textprep.py          文本预处理脚本，PDF/XML/HTML/TXT -> 干净 TXT
  paraseg.txt          段落划分提示词，重构语义完整段落
  keywords_prefilter.py 关键段落初筛脚本，标记 high/candidate 段落
  paracheck.txt        段落语义校验提示词，剔除无实质数据或引文式段落
  dataextract.txt      结构化信息抽取提示词，段落 -> 配比-性能数据表

model/
  preprocess.py        数据预处理脚本，清洗/标准化/划分 -> dataset.npz + meta.json
  modelselect.txt      模型选型提示词，按当前数据与指标择优
  predict.py           正向预测脚本，训练选定模型并保存 model.joblib
  inverse_design.py    逆向反求脚本，以正向模型为打分器搜索配比
```

## 执行流程

### A. 文献获取

1. 明确当前任务的 `{topic}`、关键词表 `keywords.csv`、目标数据库和可用权限。
2. 先查已有文献库：用新关键词、组分和性能指标在已入库文献的题名、摘要、关键词和已抽取字段中形成候选条目。
3. 用 `retrieve/paperchoose.txt` 对候选条目重新判别“有关/无关”。若已有候选在数量和字段覆盖上足够支撑建模，直接复用该文献子集。
4. 若已有库不足，用 `retrieve/papersearch.txt` 生成跨库检索策略，得到 `index_raw`。
5. 用 `retrieve/metaclean.txt` 诊断元数据质量，并运行或调整 `retrieve/clean_index.py`，输出 `index_clean` 与 `clean_log`。
6. 用 `retrieve/paperchoose.txt` 筛选 `index_clean`，得到 `index_screened`。
7. 运行 `retrieve/integrate_api.py` 下载 OA 全文到 `corpus/`；非 OA 条目汇总到 `nonOA.csv` 清单，供人工凭权限登录数据库补齐，不绕过权限。
8. 将新确认相关的文献补入可累积文献库，保留来源、筛选结果和清洗日志。

### B. 信息抽取

1. 运行 `extract/textprep.py`，将 `corpus/` 中的 PDF/XML/HTML/TXT 解析为干净 TXT。
2. 用 `extract/paraseg.txt` 对 TXT 进行段落重构，保持原文语义，不改写正文。
3. 运行 `extract/keywords_prefilter.py`，按当前任务的配比类和性能类关键词标记 `high` / `candidate` 段落。
4. 用 `extract/paracheck.txt` 对候选段落做语义校验，剔除仅有定性描述、单位不明、配比与性能不成对、综述或引文式段落。
5. 用 `extract/dataextract.txt` 按当前字段清单抽取结构化数据。新组分只追加字段，不把新组分硬塞进旧字段。
6. 输出 `dataset.csv`，并保留文献标识、页码/表号/段落号等可追溯信息。

### C. 建模预测

1. 运行 `model/preprocess.py`，用 `--targets` 指定本次目标性能列，生成 `processed/dataset.npz` 与 `processed/meta.json`。
2. 运行 `model/predict.py -d processed/dataset.npz --compare --cv 5`，对全部候选模型做交叉验证，得到各自 R²/RMSE/MAE 的均值±std。
3. 用 `model/modelselect.txt` 分析样本量、特征数、来源异质性、缺失情况，结合第 2 步的候选指标选出本次模型。若结果欠拟合或对划分敏感，可调整候选/参数后回到第 2 步重新评估，迭代至定型——**每次按当前数据现挑，不预设固定模型**。
4. 运行 `model/predict.py -d processed/dataset.npz -m <selected_model> -o model.joblib`，用选定模型在训练集训练、在独立验证集评估，保存 `model.joblib`。
5. 正向任务：用 `model.joblib` 对用户给定配比预测目标性能，并报告适用域风险。
6. 逆向任务：运行 `model/inverse_design.py`，传入 `--targets`、`--bounds`、`--fixed` 等约束，以 `model.joblib` 为打分器反求配比。

## 迁移到新体系

更换材料体系或预测目标时，通常只需要：

- 更新 `keywords.csv` 和提示词中的 `{topic}`、`{positive_examples}`、`{negative_examples}`；
- 在 `extract/dataextract.txt` 的字段清单中追加新组分或新性能字段；
- 给 `extract/keywords_prefilter.py` 传入新的关键词 JSON；
- 给 `model/preprocess.py` 用 `--targets` 指定新的目标性能列；
- 让 `model/modelselect.txt` 依据新数据重新选型。

## 输出要求

- 文献阶段：报告已有库复用情况、新增检索范围、筛选数量、保留/剔除依据。
- 抽取阶段：报告字段清单、单位规范、抽取记录数、无法解析和需人工复核项。
- 建模阶段：报告样本数、特征数、候选模型、评价指标、最终选型理由。
- 正向/逆向结果：报告输入约束、模型依据、预测性能、推荐配比和实验复核建议。
