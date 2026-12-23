# Forest-LLaVA 数据集构建脚本

English version：[README.md](README.md)

这些脚本对应论文第 3 章的数据流程。请在 `dataset_build/` 目录下运行命令；输入路径和输出路径均通过命令行参数提供。

本仓库不包含 GlobalGeoTree 原始记录、NAIP/Sentinel 原始影像或标签 JSON 文件。请从原发布方获取，并遵守根目录[数据集说明](../README.zh-CN.md)中的数据来源与许可条款。

## 运行环境

Python 3.10，需要 `pandas`、`numpy`、`rasterio`、`pyproj`、`matplotlib`、`requests` 和 `earthengine-api`，并完成 Google Earth Engine 认证。

```bash
pip install -r requirements.txt
```

## 1. 选择点位记录

```bash
python select_species.py \
  --input /path/to/GlobalGeoTree.csv \
  --output-dir /path/to/build/us50 \
  --top-k 50 --samples-per-species 1000 --seed 42
```

`configs/formal_species_lists.csv` 保存正式 US-50/US-200 的类别清单和中文名，其中的物种集合已与 `splits/us50_formal/` 和 `splits/us200_common_oms/` 核对一致。要复现已报告的类别集合，可在命令中增加 `--species-list configs/formal_species_lists.csv`。将 `--top-k` 改为 `200` 可构建 US-200。脚本先保留美国境内且关键字段完整的记录，再按美国境内出现记录数降序选择物种（提供类别清单时按清单选择），最后为每个物种抽取目标数量的点位。输出的 `US-50_records.csv` 或 `US-200_records.csv` 是后续步骤的输入。

## 2. 生成初始划分

```bash
python build_splits.py \
  --input /path/to/build/us50/US-50_records.csv \
  --output-dir /path/to/build/us50/splits \
  --seed 42
```

脚本分别在每个物种中打乱记录，并按 8:1:1 切分。训练集使用 `floor(0.8n)` 条记录，验证集使用 `floor(0.1n)` 条记录，余下记录进入测试集。对于每个物种 1,000 个点位的 US-50，初始划分包含训练集 40,000 条、验证集 5,000 条和测试集 5,000 条记录。`sample_id` 不跨集合重复。

## 3. 通过 Earth Engine 下载影像

```bash
python download_imagery.py \
  --csv /path/to/build/us50/US-50_records.csv \
  --imagery-root /path/to/build/us50/imagery \
  --split all --ee-project YOUR_PROJECT_ID --workers 4
```

脚本先查记录当年 6 月 1 日至 9 月 29 日。若无影像覆盖点位，依次扩展到前一年 6 月 1 日至后一年 9 月 29 日、前一年 3 月 1 日至后一年 11 月 29 日。各窗口包含首尾日期，在首个有覆盖的窗口选取拍摄时间最新的 NAIP 影像。脚本会跳过已经下载齐全的样本。

影像文件名采用 `{sample_id}_{物种学名}_{中文名}_US_{模态}.tif`，学名中的空格替换为下划线，模态分别为 `光学`、`多光谱`、`SAR`。例如，`5006951_Schefflera_macrophylla_大叶鹅掌柴_US_光学.tif`。输入 CSV 可通过 `species_cn` 提供中文名，缺省时使用 `configs/formal_species_lists.csv` 中的对应名称。其他物种若未提供中文名，则以学名填充该字段。

Sentinel-2 和 Sentinel-1 使用参考 NAIP 的年份和月份构造时间窗口。三类影像均以点位为中心导出到同一 `60 m × 60 m` 范围，输出尺寸为 Optical `100×100`、MSI `6×6`、SAR `6×6`。不存在可用影像的记录会写入失败清单，脚本不会用空文件替代失败结果。下载清单和失败清单保存在 `{imagery-root}/manifests/{split}_download_manifest.csv` 和 `{split}_failed.csv`。上述命令生成 `all_download_manifest.csv` 和 `all_failed.csv`。如需按集合生成清单，可分别使用 `--split train`、`val` 或 `test` 与对应的初始划分 CSV 运行脚本。

在当前公开脚本中，Sentinel-2 对时间窗口内的 12 个波段执行逐像元中位数合成，Sentinel-1 先将 VV/VH 从 dB 转到功率域求均值，再转回 dB。NAIP 直接导出选中的 R、G、B、N 四个波段。

## 4. 自动质量核验

```bash
python quality_control.py \
  --records /path/to/build/us50/US-50_records.csv \
  --imagery-root /path/to/build/us50/imagery \
  --labels-root /path/to/labels \
  --output-dir /path/to/build/us50/qc
```

`quality_control.py` 只执行自动核验。它检查记录中的 `sample_id`、年份、坐标和四层级标签，检查三个模态目录中的文件、波段数、空间尺寸、有限值、全零和全常数像素，并检查两类标签 JSON 中的 27 项 Geo 字段与 `sample_id` 的对应关系。标签文件可使用 `sample_id.text.json` 与 `sample_id.auxiliary.json`，也兼容 GGT 常见的无 `.json` 后缀形式。输出文件为 `qc_manifest.csv` 和 `qc_summary.json`，其中 `automatic_valid` 表示是否通过自动核验。

## 5. 过滤有效划分

```bash
python filter_valid_splits.py \
  --qc-manifest /path/to/build/us50/qc/qc_manifest.csv \
  --input-dir /path/to/build/us50/splits \
  --output-dir /path/to/build/us50/splits_formal
```

脚本从 `--input-dir` 读取 `train.csv`、`val.csv` 和 `test.csv`，仅保留在质量核验清单中 `automatic_valid` 为真的 `sample_id` 记录，并将过滤后的文件写入 `--output-dir`。过滤后，公开的 US-50 正式配置 `splits/us50_formal/` 包含训练集 36,312 条、验证集 4,552 条和测试集 4,551 条样本。

## 6. 导出预览图册

```bash
python preview_review.py \
  --qc-manifest /path/to/build/us50/qc/qc_manifest.csv \
  --imagery-root /path/to/build/us50/imagery \
  --output-dir /path/to/build/us50/qc/preview
```

该工具只导出三模态预览图和 `preview_index.csv`，用于检查影像内容和快速浏览样本。

## 与论文流程的对应关系

- 记录确认和索引：`select_species.py`、`build_splits.py`
- 三类影像下载：`download_imagery.py`
- 空间裁剪和时间合成：`download_imagery.py`
- 文件、标签和像素质量核验：`quality_control.py`
- 有效划分过滤：`filter_valid_splits.py`
- 预览图导出：`preview_review.py`

运行产生的缓存、失败重试文件和临时清单由用户通过命令行指定输出位置。
