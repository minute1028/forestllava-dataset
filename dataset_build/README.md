# Forest-LLaVA Dataset Construction Scripts

中文版：[README.zh-CN.md](README.zh-CN.md)

These scripts reproduce the data construction workflow described in Chapter 3 of the Forest-LLaVA paper. Run the commands from the `dataset_build/` directory. Input and output paths are supplied through command-line arguments.

The raw GlobalGeoTree records, NAIP/Sentinel imagery, and annotation JSON files are not redistributed in this repository. Obtain them from the original providers and follow the terms in the main [dataset README](../README.md).

## Requirements

Python 3.10 with `pandas`, `numpy`, `rasterio`, `pyproj`, `matplotlib`, `requests`, and `earthengine-api`, plus an authenticated Google Earth Engine account.

```bash
pip install -r requirements.txt
```

## 1. Select point records

```bash
python select_species.py \
  --input /path/to/GlobalGeoTree.csv \
  --output-dir /path/to/build/us50 \
  --top-k 50 --samples-per-species 1000 --seed 42
```

`configs/formal_species_lists.csv` stores the official US-50 and US-200 species lists and Chinese names. Add `--species-list configs/formal_species_lists.csv` to reproduce the reported class sets. The two lists match the species sets in `splits/us50_formal/` and `splits/us200_common_oms/`. Set `--top-k 200` to construct the US-200 subset. The script keeps records in the United States with complete key fields, ranks species by their number of US occurrences (or follows the supplied species list), and samples the target number of points per species. The resulting `US-50_records.csv` or `US-200_records.csv` is the input to the following steps.

## 2. Build the initial splits

```bash
python build_splits.py \
  --input /path/to/build/us50/US-50_records.csv \
  --output-dir /path/to/build/us50/splits \
  --seed 42
```

For each species, the script shuffles the records and splits them into 8:1:1 train/validation/test sets. The training set keeps `floor(0.8n)` records, the validation set keeps `floor(0.1n)` records, and the remaining records form the test set. For US-50 with 1,000 points per species, the initial splits contain 40,000 training, 5,000 validation, and 5,000 test records. `sample_id` values do not overlap across splits.

## 3. Download imagery through Earth Engine

```bash
python download_imagery.py \
  --csv /path/to/build/us50/US-50_records.csv \
  --imagery-root /path/to/build/us50/imagery \
  --split all --ee-project YOUR_PROJECT_ID --workers 4
```

The script first searches NAIP imagery from June 1 to September 29 of the record year. If no image covers the point, it expands the window to June 1 of the previous year through September 29 of the next year, and then to March 1 of the previous year through November 29 of the next year. Each window includes its first and last dates; within the first window with coverage, the most recent NAIP acquisition is selected. Samples with complete existing downloads are skipped.

Image filenames follow `{sample_id}_{species}_{species_cn}_US_{modality}.tif`, with spaces in the scientific name replaced by underscores and modality names `光学`, `多光谱`, and `SAR`. For example, `5006951_Schefflera_macrophylla_大叶鹅掌柴_US_光学.tif`. The input CSV can provide Chinese names through `species_cn`; missing values are filled from `configs/formal_species_lists.csv`. For other species without a Chinese name, the scientific name is used for that field.

Sentinel-2 and Sentinel-1 use time windows constructed from the NAIP reference year and month. All three modalities are exported around the point over the same 60 m × 60 m extent, with output dimensions 100 × 100 for Optical, 6 × 6 for MSI, and 6 × 6 for SAR. Records without usable imagery are written to the failure manifest; the script does not replace failed downloads with empty files. Download and failure manifests are written to `{imagery-root}/manifests/{split}_download_manifest.csv` and `{split}_failed.csv`. The command above writes `all_download_manifest.csv` and `all_failed.csv`; to produce per-split manifests, run the script separately with `--split train`, `val`, or `test` and the corresponding initial split CSV.

In the public scripts, Sentinel-2 computes a per-pixel median over the 12 bands within the time window, Sentinel-1 converts VV and VH from dB to power, averages them, and converts back to dB, and NAIP exports the selected R, G, B, and N bands directly.

## 4. Automatic quality control

```bash
python quality_control.py \
  --records /path/to/build/us50/US-50_records.csv \
  --imagery-root /path/to/build/us50/imagery \
  --labels-root /path/to/labels \
  --output-dir /path/to/build/us50/qc
```

`quality_control.py` performs automatic checks only. It checks `sample_id`, year, coordinates and the four taxonomy levels in the records; verifies the image files, band counts, spatial dimensions, finite values, all-zero and all-constant pixels in the three modality directories; and checks the 27 Geo fields and `sample_id` correspondence in the two label JSON files. Label files can use `<sample_id>.text.json` and `<sample_id>.auxiliary.json`, or the common GlobalGeoTree suffix-free forms. The outputs are `qc_manifest.csv` and `qc_summary.json`, where `automatic_valid` indicates whether a sample passed the automatic checks.

## 5. Filter valid splits

```bash
python filter_valid_splits.py \
  --qc-manifest /path/to/build/us50/qc/qc_manifest.csv \
  --input-dir /path/to/build/us50/splits \
  --output-dir /path/to/build/us50/splits_formal
```

The script reads `train.csv`, `val.csv`, and `test.csv` from `--input-dir`, keeps only rows whose `sample_id` is marked `automatic_valid` in the QC manifest, and writes the filtered files to `--output-dir`. After this filtering step, the released US-50 formal split under `splits/us50_formal/` contains 36,312 training, 4,552 validation, and 4,551 test samples.

## 6. Export preview sheets

```bash
python preview_review.py \
  --qc-manifest /path/to/build/us50/qc/qc_manifest.csv \
  --imagery-root /path/to/build/us50/imagery \
  --output-dir /path/to/build/us50/qc/preview
```

This tool exports three-modality preview sheets and `preview_index.csv` for checking image content and browsing samples.

## Mapping to the paper workflow

- Record confirmation and indexing: `select_species.py`, `build_splits.py`
- Download of the three imagery modalities: `download_imagery.py`
- Spatial cropping and temporal compositing: `download_imagery.py`
- File, label, and pixel quality checks: `quality_control.py`
- Valid-split filtering: `filter_valid_splits.py`
- Preview export: `preview_review.py`

Caches, retry files, and temporary manifests produced during execution are written to user-specified output locations.
