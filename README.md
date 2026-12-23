# Forest-LLaVA Multimodal Tree-Species Dataset

中文版：[README.zh-CN.md](README.zh-CN.md)

Forest-LLaVA is a multimodal remote-sensing dataset for tree-species
recognition and structured vision-language research. This repository provides
the paper-aligned split CSV files, dataset construction scripts, lightweight
previews, and language-stage instruction data. Processed Optical, MSI and SAR
image archives together with the annotation records are available from the
[Forest-LLaVA Hugging Face Dataset repository](https://huggingface.co/datasets/minute1028/forestllava-dataset).

## Repository contents

    splits/
      us50_formal/             # US-50 class-stratified split
      us50_spatial_holdout/    # US-50 spatial-block split with a 1 km buffer
      us200_common_oms/        # US-200 common-OMS split
    preview/
      figure_3_2_multimodal_patch_example.png
      figure_3_3_valid_sample_spatial_distribution.png
      figure_4_instruction_example.png
    instructions/
      train.jsonl.gz
      val.jsonl.gz
      val_queries.jsonl.gz
      test_queries.jsonl.gz
      candidates/
        train_top10.jsonl.gz
        val_top10.jsonl.gz
        test_top10.jsonl.gz
      train_scenes.json.gz
      val_scenes.json.gz
      test_scenes.json.gz
      species_profiles.json.gz
      manifest.json
    dataset_build/
      README.md
      README.zh-CN.md
      requirements.txt
      select_species.py
      build_splits.py
      download_imagery.py
      quality_control.py
      filter_valid_splits.py
      preview_review.py
      configs/
        formal_species_lists.csv

Split CSV files use sample_id as the sample-level join key. They retain the
four GlobalGeoTree taxonomy levels, coordinates, source, observation year and
validity fields. Image filenames can be matched to split records through their
numeric sample_id prefix.

## Dataset configurations

| Configuration | Train | Validation | Test | Species | Role |
|---|---:|---:|---:|---:|---|
| US-50 class-stratified | 36,312 | 4,552 | 4,551 | 50 | Main class-stratified benchmark |
| US-50 spatial hold-out | 35,611 | 4,806 | 4,686 | 50 | Spatial-sensitivity protocol |
| US-200 common-OMS | 138,721 | 17,248 | 17,386 | 200 | Expanded-class benchmark |

The class-stratified split prioritizes class coverage and approximate
within-class balance. It does not guarantee spatial independence. The spatial
hold-out uses 0.25° spatial blocks and a 1 km centre-to-centre buffer between
training and validation/test samples. US-200 includes the US-50 records, so
the two configurations share some image patches.

## Dataset construction scripts

The [`dataset_build/`](dataset_build/README.md) directory contains the scripts used to construct the dataset: point-record selection, split generation, Google Earth Engine imagery download, automatic quality control, valid-split filtering, and preview export. See [`dataset_build/README.md`](dataset_build/README.md) for dependencies and commands. Raw GlobalGeoTree records and source imagery are not included; see the "Sources and licensing" section below.

Starting from 1,000 points per species, the initial US-50 split contains 40,000 training, 5,000 validation, and 5,000 test records. `filter_valid_splits.py` removes samples that fail the automatic image and label checks and produces the released US-50 split of 36,312 training, 4,552 validation, and 4,551 test samples.

## Data sources and modalities

Each record is associated with a common 60 m × 60 m ground patch from three
public remote-sensing products.

- **Optical** uses USDA Farm Service Agency National Agriculture Imagery
  Program (NAIP) aerial imagery.
- **MSI** uses Sentinel-2 Level-2A multispectral imagery.
- **SAR** uses Sentinel-1 GRD dual-polarization radar imagery.

The Hugging Face release contains processed TIFF patches. Optical, MSI and SAR
files are organized under separate configuration and modality directories,
with per-modality manifests and SHA-256 checksums. Labels and geographic
environment records are provided as compact archives.

## Language-stage instruction data

The instruction files contain structured species-answer supervision, query
records, sample-level scene descriptions and species knowledge profiles.

- train.jsonl.gz contains 32,503 training records.
- val.jsonl.gz contains 3,626 validation records.
- val_queries.jsonl.gz contains 4,552 validation queries.
- test_queries.jsonl.gz contains 4,551 test queries.
- candidates/train_top10.jsonl.gz, val_top10.jsonl.gz and test_top10.jsonl.gz
  contain ranked Top-10 lists for all 36,312, 4,552 and 4,551 split samples.
- train_scenes.json.gz, val_scenes.json.gz and test_scenes.json.gz contain
  36,312, 4,552 and 4,551 scene descriptions.
- species_profiles.json.gz contains profiles for 50 US-50 species.
- instructions/manifest.json lists compressed file sizes, record counts and
  SHA-256 checksums.

All instruction and scene records use sample_id for joining. The instruction
records contain the task type, semantic source, user question, candidate rank
and structured Assistant target. Candidate files provide the ranked species,
scores and taxonomy for every split sample. The Choice field points to the
corresponding candidate rank. The target fields are ordered as Choice,
Species, Genus, Family, Life form, Frontend score, Frontend benchmark,
Confidence, Image description and Species knowledge. Query files contain the
query fields and an evaluation image description.

Scene descriptions summarize observable Optical RGB+NIR patch characteristics
and, when available, elevation and slope from the associated geographic record.
Species profiles contain taxonomy, life form, morphology, habitat, distribution,
ecology and the composed species_knowledge field.

The language-stage input and structured response are illustrated below.

![Forest-LLaVA language-stage instruction example](preview/figure_4_instruction_example.png)

**Figure 4.** Example of a multimodal input and structured Forest-LLaVA response.

## Preview

The preview images show one aligned three-modality sample and the spatial
distribution of valid US-50 records. Modality-specific display enhancement is
used only for visualization and does not change model input values.

![Example of aligned Optical, MSI and SAR patches](preview/figure_3_2_multimodal_patch_example.png)

![US-50 valid-sample spatial distribution](preview/figure_3_3_valid_sample_spatial_distribution.png)

## Image and annotation access

Download the processed images and annotation archives from the
[Forest-LLaVA Hugging Face Dataset](https://huggingface.co/datasets/minute1028/forestllava-dataset).
The Dataset Card documents directory layout, shard sizes, sample counts,
extraction commands, checksums and the relationship between the split
protocols.

## Sources and licensing

Sample indices, taxonomy labels and associated geographic records originate
from GlobalGeoTree. GlobalGeoTree is distributed under the Creative Commons
Attribution 4.0 International licence. Please cite the original dataset and
paper when using these records.

Optical patches were derived from USDA FSA NAIP imagery. MSI and SAR patches
contain modified Copernicus Sentinel data processed for this dataset. Please
retain the attribution of GlobalGeoTree, USDA/FSA/NAIP and Copernicus/ESA and
comply with the terms of the applicable upstream product and acquisition year.
The detailed notices are maintained in the [Hugging Face third-party data
notice](https://huggingface.co/datasets/minute1028/forestllava-dataset/blob/main/licenses/THIRD_PARTY_NOTICES.md).

Species profiles were compiled from online botanical references, including
Flora of China, iPlant, the USDA Forest Service Fire Effects Information System,
Baidu Baike and Wikipedia. Taxonomic and common-name metadata were supplemented
from GBIF and iNaturalist. The terms of each upstream dataset and imagery
product continue to apply to those materials. [Flora of China](http://www.efloras.org/flora_page.aspx?flora_id=2),
[iPlant](https://www.iplant.cn/), [USDA Forest Service FEIS](https://www.feis-crs.org/feis/),
[Baidu Baike](https://baike.baidu.com/), [Wikipedia](https://en.wikipedia.org/),
[GBIF](https://www.gbif.org/) and [iNaturalist](https://www.inaturalist.org/).

## Citation

When using this dataset, cite the Forest-LLaVA paper, the GlobalGeoTree source
dataset and the relevant NAIP, Sentinel-1 and Sentinel-2 products.
