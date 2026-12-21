# Forest-LLaVA Language Instruction Data

This directory contains the language-stage supervision, evaluation queries, sample-level scene descriptions, species profiles, and ranked candidate lists. Text files use UTF-8 encoding and gzip compression.

## Files

| File | Records | Content |
|---|---:|---|
| `train.jsonl.gz` | 32,503 | Training prompts and structured target responses |
| `val.jsonl.gz` | 3,626 | Validation prompts and structured target responses |
| `val_queries.jsonl.gz` | 4,552 | Validation queries |
| `test_queries.jsonl.gz` | 4,551 | Test queries |
| `candidates/train_top10.jsonl.gz` | 36,312 | Ranked candidates for every training sample |
| `candidates/val_top10.jsonl.gz` | 4,552 | Ranked candidates for every validation sample |
| `candidates/test_top10.jsonl.gz` | 4,551 | Ranked candidates for every test sample |
| `train_scenes.json.gz` | 36,312 | Training-split scene descriptions keyed by sample ID |
| `val_scenes.json.gz` | 4,552 | Validation-split scene descriptions keyed by sample ID |
| `test_scenes.json.gz` | 4,551 | Test-split scene descriptions keyed by sample ID |
| `species_profiles.json.gz` | 50 | US-50 taxonomy and species knowledge profiles |
| `manifest.json` | — | File sizes, record counts, and SHA-256 checksums |

All records join to `splits/us50_formal/` through `sample_id`. Supervised examples are included only when the reference species appears in the model-ranked Top-10. Validation and test query files cover every sample in their respective splits and contain no answer target.

## Candidate records

Each line in a candidate file is a JSON object with a `sample_id` and a `candidates` array. Candidate objects contain `rank`, `species`, `score`, `genus`, `family`, and `life_form`. Candidates follow the model score order. Scores are softmax probabilities rounded to three decimal places, matching the precision used in the language prompt. The `Choice` field in a supervised target points to the corresponding rank in the candidate record with the same sample ID.

Example:

```json
{"sample_id":"4306810","candidates":[{"rank":1,"species":"Acer saccharum","score":0.241,"genus":"Acer","family":"Sapindaceae","life_form":"Deciduous Broadleaf"}]}
```

The actual files contain ten candidates per sample.

## Instruction records

Training and validation records contain `sample_id`, `task_type`, `semantic_source`, `user_question`, `choice_rank`, and `assistant_target`. Targets use the ordered fields `Choice`, `Species`, `Genus`, `Family`, `Life form`, `Frontend score`, `Frontend benchmark`, `Confidence`, `Image description`, and `Species knowledge`.

Query records contain `sample_id`, `task_type`, `semantic_source`, `user_question`, `frontend_benchmark_top1`, and `evaluation_image_description`. The evaluation description is a reference field for analysis. It is not part of the generated answer target.

## Scene descriptions and species profiles

Scene records are JSON objects keyed by sample ID. Each entry contains `attributes` and `image_description`, plus a `source` object with the associated sample ID and modalities. Scene descriptions summarize observable Optical RGB+NIR patch characteristics and may include elevation and slope from the geographic record.

Species profiles are keyed by scientific name. Each profile includes common name, genus, family, life form, morphology, habitat, distribution, ecology, and the composed `species_knowledge` text used in the response targets.

## Reading the files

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

Species profiles were compiled from online botanical references, including Flora of China, iPlant, the USDA Forest Service Fire Effects Information System, Baidu Baike and Wikipedia. Taxonomic and common-name metadata were supplemented from GBIF and iNaturalist. Please retain the acknowledgements in the repository README and follow the terms that apply to each upstream data source. [Flora of China](http://www.efloras.org/flora_page.aspx?flora_id=2), [iPlant](https://www.iplant.cn/), [USDA Forest Service FEIS](https://www.feis-crs.org/feis/), [Baidu Baike](https://baike.baidu.com/), [Wikipedia](https://en.wikipedia.org/), [GBIF](https://www.gbif.org/) and [iNaturalist](https://www.inaturalist.org/).
