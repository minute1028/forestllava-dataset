# Forest-LLaVA 语言指令数据

本目录包含语言阶段的监督指令、评价查询、样本级场景描述、物种资料和排序候选。文本文件采用 UTF-8 编码并以 gzip 压缩。

## 文件

| 文件 | 记录数 | 内容 |
|---|---:|---|
| `train.jsonl.gz` | 32,503 | 训练问题和结构化监督答案 |
| `val.jsonl.gz` | 3,626 | 验证问题和结构化监督答案 |
| `val_queries.jsonl.gz` | 4,552 | 验证查询 |
| `test_queries.jsonl.gz` | 4,551 | 测试查询 |
| `candidates/train_top10.jsonl.gz` | 36,312 | 所有训练样本的排序候选 |
| `candidates/val_top10.jsonl.gz` | 4,552 | 所有验证样本的排序候选 |
| `candidates/test_top10.jsonl.gz` | 4,551 | 所有测试样本的排序候选 |
| `train_scenes.json.gz` | 36,312 | 训练集场景描述，按样本 ID 关联 |
| `val_scenes.json.gz` | 4,552 | 验证集场景描述，按样本 ID 关联 |
| `test_scenes.json.gz` | 4,551 | 测试集场景描述，按样本 ID 关联 |
| `species_profiles.json.gz` | 50 | US-50 分类学和物种知识资料 |
| `manifest.json` | — | 文件大小、记录数和 SHA-256 校验值 |

所有记录都通过 `sample_id` 与 `splits/us50_formal/` 中的划分文件关联。仅当样本真实物种进入模型排序的 Top-10 时，才生成监督答案。验证和测试查询覆盖对应划分中的全部样本，不含答案目标。

## 候选记录

候选文件的每一行是一个 JSON 对象，包含 `sample_id` 和 `candidates` 数组。候选对象包含 `rank`、`species`、`score`、`genus`、`family` 和 `life_form`，按模型得分排序。`score` 是保留三位小数的 softmax 概率，与语言提示中的显示精度一致。监督答案中的 `Choice` 对应同一 `sample_id` 候选记录中的名次。

示例：

```json
{"sample_id":"4306810","candidates":[{"rank":1,"species":"Acer saccharum","score":0.241,"genus":"Acer","family":"Sapindaceae","life_form":"Deciduous Broadleaf"}]}
```

实际文件中的每个样本均包含十个候选。

## 指令记录

训练和验证记录包含 `sample_id`、`task_type`、`semantic_source`、`user_question`、`choice_rank` 和 `assistant_target`。答案字段依次为 `Choice`、`Species`、`Genus`、`Family`、`Life form`、`Frontend score`、`Frontend benchmark`、`Confidence`、`Image description` 和 `Species knowledge`。

查询记录包含 `sample_id`、`task_type`、`semantic_source`、`user_question`、`frontend_benchmark_top1` 和 `evaluation_image_description`。评价用影像描述用于分析参考，不属于模型生成的答案目标。

## 场景描述与物种资料

场景描述文件是以样本 ID 为键的 JSON 对象。每项包含 `attributes` 和 `image_description`，并提供关联样本 ID 与模态信息。场景描述概括 Optical RGB+NIR 影像块中可观察到的特征，并可包含地理记录中的海拔和坡度。

物种资料以科学名为键，每项包含常用名、属、科、生活型、形态、生境、分布、生态和回答中使用的 `species_knowledge` 文本。

## 读取示例

```python
import gzip
import json

with gzip.open("train.jsonl.gz", "rt", encoding="utf-8") as handle:
    training_records = [json.loads(line) for line in handle if line.strip()]

with gzip.open("candidates/train_top10.jsonl.gz", "rt", encoding="utf-8") as handle:
    candidate_records = [json.loads(line) for line in handle if line.strip()]

with gzip.open("species_profiles.json.gz", "rt", encoding="utf-8") as handle:
    species_profiles = json.load(handle)
```

物种资料参考了《中国植物志》、植物智、美国林务局 Fire Effects Information System、百度百科和 Wikipedia 等在线植物学资料，并补充 GBIF 与 iNaturalist 的分类学及常用名信息。使用时请保留仓库 README 中的来源署名，并遵守各上游数据源适用的条款。[《中国植物志》](http://www.efloras.org/flora_page.aspx?flora_id=2)、[植物智](https://www.iplant.cn/)、[美国林务局 FEIS](https://www.feis-crs.org/feis/)、[百度百科](https://baike.baidu.com/)、[Wikipedia](https://en.wikipedia.org/)、[GBIF](https://www.gbif.org/) 和 [iNaturalist](https://www.inaturalist.org/)。
