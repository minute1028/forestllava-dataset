# Forest-LLaVA 多模态树种数据集

English version：[README.md](README.md)

Forest-LLaVA 是面向树种识别和结构化视觉语言研究的多模态遥感数据集。本仓库提供论文对应的数据划分 CSV、数据集构建脚本、预览图和语言阶段指令数据。处理后的 Optical、MSI 和 SAR 影像以及标签记录发布在
[Forest-LLaVA Hugging Face 数据集仓库](https://huggingface.co/datasets/minute1028/forestllava-dataset)。

## 仓库内容

    splits/
      us50_formal/             # US-50 类别分层划分
      us50_spatial_holdout/    # US-50 空间分块和 1 km 缓冲划分
      us200_common_oms/        # US-200 common-OMS 划分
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

划分 CSV 使用 sample_id 作为样本级关联键，保留 GlobalGeoTree 的四层级分类学标签、坐标、来源、记录年份和有效性字段。影像文件名可以通过开头的数字 sample_id 与划分记录对应。

## 数据集配置

| 配置 | 训练集 | 验证集 | 测试集 | 物种数 | 作用 |
|---|---:|---:|---:|---:|---|
| US-50 类别分层 | 36,312 | 4,552 | 4,551 | 50 | 主要类别分层基准 |
| US-50 空间预留 | 35,611 | 4,806 | 4,686 | 50 | 空间敏感性协议 |
| US-200 common-OMS | 138,721 | 17,248 | 17,386 | 200 | 扩展类别基准 |

类别分层划分优先保证类别覆盖和近似的类内均衡，不保证空间独立。空间预留划分使用 0.25° 空间分块，并在训练集与验证/测试样本之间设置 1 km 中心点距离缓冲。US-200 包含 US-50 记录，因此两个配置会共享部分影像 patch。

## 数据集构建脚本

[`dataset_build/`](dataset_build/README.zh-CN.md) 目录保存数据集构建脚本，包括点位记录筛选、划分生成、Google Earth Engine 影像下载、自动质量核验、有效划分过滤和预览图导出。依赖和命令见 [`dataset_build/README.zh-CN.md`](dataset_build/README.zh-CN.md)。原始 GlobalGeoTree 记录和源影像不包含在本仓库中，其条款见下文“来源与许可证”。

以每个物种 1,000 个点位为起点，US-50 初始划分包含训练集 40,000 条、验证集 5,000 条和测试集 5,000 条记录。`filter_valid_splits.py` 会移除未通过自动影像和标签核验的样本，生成公开的 US-50 划分，包含训练集 36,312 条、验证集 4,552 条和测试集 4,551 条样本。

## 数据来源与模态

每条记录均关联三个公开遥感产品形成同一块 60 m × 60 m 地面 patch。

- **Optical** 使用 USDA Farm Service Agency National Agriculture Imagery Program（NAIP）航空影像。
- **MSI** 使用 Sentinel-2 Level-2A 多光谱影像。
- **SAR** 使用 Sentinel-1 GRD 双极化雷达影像。

Hugging Face 仓库提供处理后的 TIFF patch。Optical、MSI 和 SAR 按配置和模态分目录保存，并提供模态清单和 SHA-256 校验值。标签与地理环境记录以压缩归档提供。

## 语言阶段指令数据

指令文件包含结构化树种回答监督、查询记录、场景描述和物种知识资料。

- train.jsonl.gz 包含 32,503 条训练记录。
- val.jsonl.gz 包含 3,626 条验证记录。
- val_queries.jsonl.gz 包含 4,552 条验证查询。
- test_queries.jsonl.gz 包含 4,551 条测试查询。
- candidates/train_top10.jsonl.gz、val_top10.jsonl.gz 和 test_top10.jsonl.gz 分别包含 36,312、4,552 和 4,551 条样本的 Top-10 排序候选。
- train_scenes.json.gz、val_scenes.json.gz 和 test_scenes.json.gz 分别包含 36,312、4,552 和 4,551 条场景描述。
- species_profiles.json.gz 包含 US-50 的 50 个物种资料。
- instructions/manifest.json 列出压缩文件大小、记录数和 SHA-256 校验值。

所有指令和场景记录都使用 sample_id 进行关联。指令记录包含任务类型、语义来源、用户问题、候选名次和结构化 Assistant 答案。候选文件为每个划分样本提供排序物种、得分和分类信息，答案中的 Choice 对应该样本的候选名次。答案字段依次为 Choice、Species、Genus、Family、Life form、Frontend score、Frontend benchmark、Confidence、Image description 和 Species knowledge。查询文件包含查询字段和评价用影像描述。

场景描述概括 Optical RGB+NIR patch 中可观察到的特征，并在有记录时补充相关地理记录中的海拔和坡度。物种资料包含分类学、生活型、形态、生境、分布、生态和 species_knowledge 字段。

下图展示语言阶段的多模态输入和结构化回答示例。

![Forest-LLaVA 语言阶段指令示例](preview/figure_4_instruction_example.png)

**图 4。** 多模态输入与 Forest-LLaVA 结构化回答示例。

## 数据预览

以下图片展示一个三模态对齐样本以及 US-50 有效样本的空间分布。模态专用显示增强仅用于可视化，不会改变模型输入数值。

![对齐的 Optical、MSI 和 SAR patch 示例](preview/figure_3_2_multimodal_patch_example.png)

![US-50 有效样本空间分布](preview/figure_3_3_valid_sample_spatial_distribution.png)

## 影像和标签获取

完整处理后影像和标签/Geo 归档请从
[Forest-LLaVA Hugging Face 数据集仓库](https://huggingface.co/datasets/minute1028/forestllava-dataset)
下载。Dataset Card 记录目录结构、分片大小、样本数量、解压方式、校验值以及数据划分之间的关系。

## 来源与许可证

样本索引、分类学标签和相关地理记录来自 GlobalGeoTree。GlobalGeoTree 采用 Creative Commons Attribution 4.0 International 许可。使用这些记录时请引用原始数据集和论文。

Optical 影像源自 USDA FSA NAIP。MSI 和 SAR 影像为针对本数据集处理的 Copernicus Sentinel 数据。使用时请保留 GlobalGeoTree、USDA/FSA/NAIP 和 Copernicus/ESA 的署名，并遵守具体上游产品和采集年份的适用条款。详细声明见 [Hugging Face 第三方数据说明](https://huggingface.co/datasets/minute1028/forestllava-dataset/blob/main/licenses/THIRD_PARTY_NOTICES.md)。

物种资料参考了《中国植物志》、植物智、美国林务局 Fire Effects Information System、百度百科和 Wikipedia 等在线植物学资料，并补充 GBIF 与 iNaturalist 的分类学及常用名信息。原始数据和影像产品仍适用各自的上游使用条款。[《中国植物志》](http://www.efloras.org/flora_page.aspx?flora_id=2)、[植物智](https://www.iplant.cn/)、[美国林务局 FEIS](https://www.feis-crs.org/feis/)、[百度百科](https://baike.baidu.com/)、[Wikipedia](https://en.wikipedia.org/)、[GBIF](https://www.gbif.org/) 和 [iNaturalist](https://www.inaturalist.org/)。

## 引用

使用本数据集时，请引用 Forest-LLaVA 论文、GlobalGeoTree 原始数据集以及相关 NAIP、Sentinel-1 和 Sentinel-2 产品。
