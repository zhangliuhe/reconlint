"""评价依据库。

说明：
1. 目前没有统一的“三维重建模型质量”行业标准，因此报告需要同时给出
   “指标定义的方法学出处”和“阈值的项目来源”。
2. 这里只收录可公开核对的论文、标准、软件文档与厂商文档。
3. 引用用于说明指标如何定义、为什么合理，不等同于对某项标准的合规声明。
4. 具体验收限差仍以合同、技术设计书或项目约定为准。
"""

from __future__ import annotations

REFERENCES: list[dict] = [
    {
        "id": "ISO19157",
        "type": "国际标准",
        "citation": (
            "ISO 19157-1:2023, Geographic information — Data quality — "
            "Part 1: General requirements. ISO, 2023."
        ),
        "url": "",
        "note": "定义完整性、位置精度、主题精度等数据质量元素；不规定具体限差。",
    },
    {
        "id": "ASPRS2014",
        "type": "行业标准",
        "citation": (
            "ASPRS Positional Accuracy Standards for Digital Geospatial Data, "
            "Edition 1, Version 1.0. American Society for Photogrammetry and "
            "Remote Sensing, 2014."
        ),
        "url": (
            "https://www.asprs.org/divisions-committees/"
            "professional-practice-division/positional-accuracy-standards"
        ),
        "note": "以 RMSE 为核心的位置精度分级方法；后续版本请核对现行有效版。",
    },
    {
        "id": "NSSDA1998",
        "type": "行业标准",
        "citation": (
            "FGDC-STD-007.3-1998, Geospatial Positioning Accuracy Standards, "
            "Part 3: National Standard for Spatial Data Accuracy. "
            "U.S. Federal Geographic Data Committee, 1998."
        ),
        "url": "",
        "note": "给出 RMSE 与 95% 置信度精度的换算关系。",
    },
    {
        "id": "GBT24356",
        "type": "国家标准",
        "citation": "GB/T 24356-2009《测绘成果质量检查与验收》. 中国国家标准化管理委员会, 2009.",
        "url": "",
        "note": "测绘成果质量检查与验收的一般规定；具体限差需结合成果类型与比例尺。",
    },
    {
        "id": "CHZ3003",
        "type": "行业标准",
        "citation": "CH/Z 3003-2010《低空数字航空摄影测量内业规范》. 国家测绘局, 2010.",
        "url": "",
        "note": "低空数字航空摄影测量内业成果规范；适用版本与条款需项目确认。",
    },
    {
        "id": "CHZ3004",
        "type": "行业标准",
        "citation": "CH/Z 3004-2010《低空数字航空摄影测量外业规范》. 国家测绘局, 2010.",
        "url": "",
        "note": "低空数字航空摄影测量外业规范；控制点布设与精度要求需按项目确认。",
    },
    {
        "id": "DTU2016",
        "type": "论文",
        "citation": (
            "Aanæs, H., Jensen, R. R., Vogiatzis, G., Tola, E., & Dahl, A. B. "
            "(2016). Large-Scale Data for Multiple-View Stereopsis. "
            "International Journal of Computer Vision, 120(2), 153–168."
        ),
        "url": "https://doi.org/10.1007/s11263-016-0902-9",
        "note": "MVS 基准；使用准确度（accuracy）与完整度（completeness）评价重建结果。",
    },
    {
        "id": "Tanks2017",
        "type": "论文",
        "citation": (
            "Knapitsch, A., Park, J., Zhou, Q.-Y., & Koltun, V. (2017). "
            "Tanks and Temples: Benchmarking Large-Scale Scene Reconstruction. "
            "ACM Transactions on Graphics, 36(4), Article 78."
        ),
        "url": "https://www.tanksandtemples.org/",
        "note": "大规模场景重建基准；使用 precision/recall/F-score 与完整度。",
    },
    {
        "id": "ETH3D2017",
        "type": "论文",
        "citation": (
            "Schöps, T., Schönberger, J. L., Galliani, S., Sattler, T., "
            "Schindler, K., Pollefeys, M., & Geiger, A. (2017). "
            "A Multi-View Stereo Benchmark with High-Resolution Images and "
            "Multi-Camera Videos. CVPR 2017."
        ),
        "url": "https://www.eth3d.net/",
        "note": "高分辨率 MVS 基准；强调准确度与完整度的联合评价。",
    },
    {
        "id": "M3C2_2013",
        "type": "论文",
        "citation": (
            "Lague, D., Brodu, N., & Leroux, J. (2013). Accurate 3D comparison "
            "of complex topography based on 3D point cloud analysis. "
            "ISPRS Journal of Photogrammetry and Remote Sensing, 82, 10–26."
        ),
        "url": "https://doi.org/10.1016/j.isprsjprs.2013.04.009",
        "note": "M3C2 方法；用于降低点云密度差异对距离比较的影响。",
    },
    {
        "id": "CloudCompare",
        "type": "软件文档",
        "citation": (
            "CloudCompare Documentation: Cloud-to-Cloud Distance and "
            "Cloud-to-Mesh Distance. CloudCompare project."
        ),
        "url": "https://www.cloudcompare.org/doc/wiki/index.php/Cloud-to-Cloud_Distance",
        "note": "C2C / C2M 距离计算的工程实现说明。",
    },
    {
        "id": "trimesh",
        "type": "软件文档",
        "citation": "trimesh Documentation: is_watertight, euler_number, split. trimesh project.",
        "url": "https://trimesh.org/",
        "note": "网格封闭性、欧拉数与连通分量的实现依据。",
    },
    {
        "id": "ODM",
        "type": "软件文档",
        "citation": (
            "OpenDroneMap Documentation: Ground Control Points and Accuracy. "
            "OpenDroneMap project."
        ),
        "url": "https://docs.opendronemap.org/",
        "note": "无人机影像重建与 GCP 工作流的工程参考。",
    },
    {
        "id": "GUM2008",
        "type": "国际规范",
        "citation": (
            "JCGM 100:2008, Evaluation of measurement data — Guide to the "
            "expression of uncertainty in measurement (GUM). JCGM, 2008."
        ),
        "url": "",
        "note": "测量不确定度表达的一般框架；说明 RMSE 不是唯一的不确定度指标。",
    },
    {
        "id": "PechPacheco2000",
        "type": "论文",
        "citation": (
            "Pech-Pacheco, J. L., Cristóbal, G., Chamorro-Martínez, J., & "
            "Fernández-Valdivia, J. (2000). Diatom autofocusing in brightfield "
            "microscopy: a comparative study. ICPR 2000."
        ),
        "url": "",
        "note": "比较了基于 Laplacian 的清晰度评价；本工具的 sharpness 为相对指标。",
    },
    {
        "id": "3DGS2023",
        "type": "论文",
        "citation": (
            "Kerbl, B., Kopanas, G., Leimkühler, T., & Drettakis, G. (2023). "
            "3D Gaussian Splatting for Real-Time Radiance Field Rendering. "
            "ACM Transactions on Graphics, 42(4)."
        ),
        "url": "https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/",
        "note": "3DGS 原始论文；常用 PSNR/SSIM/LPIPS 评价新视角合成。当前版本尚未内置这些指标。",
    },
    {
        "id": "NeRF2020",
        "type": "论文",
        "citation": (
            "Mildenhall, B., Srinivasan, P. P., Tancik, M., Barron, J. T., "
            "Ramamoorthi, R., & Ng, R. (2020). NeRF: Representing Scenes as "
            "Neural Radiance Fields for View Synthesis. ECCV 2020."
        ),
        "url": "https://arxiv.org/abs/2003.08934",
        "note": "NeRF 原始论文；新视角合成评价的常用基线。",
    },
    {
        "id": "SSIM2004",
        "type": "论文",
        "citation": (
            "Wang, Z., Bovik, A. C., Sheikh, H. R., & Simoncelli, E. P. (2004). "
            "Image Quality Assessment: From Error Visibility to Structural "
            "Similarity. IEEE Transactions on Image Processing, 13(4), 600–612."
        ),
        "url": "https://doi.org/10.1109/TIP.2003.819861",
        "note": "SSIM 指标；用于影像/渲染质量评价。",
    },
    {
        "id": "LPIPS2018",
        "type": "论文",
        "citation": (
            "Zhang, R., Isola, P., Efros, A. A., Shechtman, E., & Wang, O. "
            "(2018). The Unreasonable Effectiveness of Deep Features as a "
            "Perceptual Metric. CVPR 2018."
        ),
        "url": "https://arxiv.org/abs/1801.03924",
        "note": "LPIPS 感知相似度；用于渲染质量评价。",
    },
    {
        "id": "DJI_Terra",
        "type": "厂商文档",
        "citation": (
            "DJI Terra 官方用户手册（版本与年份以当期发布为准）. "
            "深圳市大疆创新科技有限公司."
        ),
        "url": "https://www.dji.com/terra",
        "note": "厂商精度声明通常依赖 GCP、飞行参数与场景；引用时须注明版本与章节。",
    },
    {
        "id": "Agisoft_Metashape",
        "type": "厂商文档",
        "citation": (
            "Agisoft Metashape Professional User Manual（版本与年份以当期发布为准）. "
            "Agisoft LLC."
        ),
        "url": "https://www.agisoft.com/",
        "note": "厂商精度声明通常依赖 GCP、相机标定与处理参数；引用时须注明版本与章节。",
    },
    {
        "id": "Pix4D",
        "type": "厂商文档",
        "citation": (
            "Pix4Dmapper / Pix4Dmatic 官方文档与精度说明（版本与年份以当期发布为准）. "
            "Pix4D SA."
        ),
        "url": "https://www.pix4d.com/",
        "note": "厂商精度声明通常依赖 GCP、飞行参数与场景；引用时须注明版本与章节。",
    },
]

_BASE_ROWS: list[dict] = [
    {
        "metric": "点云 RMSE（C2C）",
        "method": "结果点到参考点的最近邻距离，取 RMSE / MAE / P95 / Max",
        "refs": ["ISO19157", "ASPRS2014", "DTU2016", "Tanks2017"],
    },
    {
        "metric": "完整度",
        "method": "参考点在容差内被结果覆盖的比例",
        "refs": ["ISO19157", "DTU2016", "ETH3D2017"],
    },
    {
        "metric": "最大未覆盖距离",
        "method": "参考点到结果点的最大最近邻距离",
        "refs": ["ISO19157", "CloudCompare"],
    },
    {
        "metric": "密度 / 配准",
        "method": "中位最近邻间距、包围盒 IoU",
        "refs": ["M3C2_2013", "CloudCompare"],
    },
]

_OPTIONAL_ROWS: dict[str, dict] = {
    "gcp": {
        "metric": "检查点 RMSE（GCP）",
        "method": "已知对应点的坐标差，取 RMSE / MAE / P95",
        "refs": ["ASPRS2014", "NSSDA1998", "GBT24356"],
    },
    "c2m": {
        "metric": "C2M 精度（点云到网格）",
        "method": "结果点到参考网格表面的最近距离，取 RMSE / P95",
        "refs": ["ISO19157", "ASPRS2014", "CloudCompare"],
    },
    "partitions": {
        "metric": "分区统计",
        "method": "按空间网格分块统计精度与完整度，定位局部超限",
        "refs": ["ISO19157", "ASPRS2014"],
    },
    "mesh": {
        "metric": "网格拓扑",
        "method": "watertight / euler_number / 连通分量",
        "refs": ["trimesh"],
    },
    "texture": {
        "metric": "纹理清晰度",
        "method": "Laplacian 方差（相对指标）",
        "refs": ["PechPacheco2000"],
    },
}


def get_reference(ref_id: str) -> dict | None:
    return next((item for item in REFERENCES if item["id"] == ref_id), None)


def build_evaluation_basis(
    *,
    has_gcp: bool = False,
    has_c2m: bool = False,
    has_mesh: bool = False,
    has_partitions: bool = False,
    has_texture: bool = False,
    extra: list[str] | None = None,
) -> dict:
    """按本次实际计算的指标，组装评价依据。"""
    rows = list(_BASE_ROWS)
    if has_partitions:
        rows.append(_OPTIONAL_ROWS["partitions"])
    if has_gcp:
        rows.append(_OPTIONAL_ROWS["gcp"])
    if has_c2m:
        rows.append(_OPTIONAL_ROWS["c2m"])
    if has_mesh:
        rows.append(_OPTIONAL_ROWS["mesh"])
    if has_texture:
        rows.append(_OPTIONAL_ROWS["texture"])

    used_ids: list[str] = []
    for row in rows:
        for ref_id in row["refs"]:
            if ref_id not in used_ids:
                used_ids.append(ref_id)

    references = [get_reference(ref_id) for ref_id in used_ids]
    references = [item for item in references if item is not None]

    return {
        "statement": (
            "目前没有统一的“三维重建模型质量”行业标准。本报告采用"
            "“指标定义有公开文献/标准出处 + 阈值由合同或项目给定 + "
            "默认值仅用于工程自检”的方式。以下引用说明指标如何定义、"
            "为什么合理，不构成对某项标准的合规声明。"
        ),
        "metric_refs": rows,
        "references": references,
        "extra": list(extra or []),
    }


def build_rendering_basis(extra: list[str] | None = None) -> dict:
    """3DGS / NeRF 渲染质量评估的方法学依据。"""
    rows = [
        {
            "metric": "PSNR",
            "method": "均方误差的对数变换，越高越好",
            "refs": ["3DGS2023", "NeRF2020"],
        },
        {
            "metric": "SSIM",
            "method": "结构相似度，越高越好",
            "refs": ["SSIM2004", "3DGS2023"],
        },
        {
            "metric": "LPIPS",
            "method": "感知相似度，越低越好（可选依赖）",
            "refs": ["LPIPS2018", "3DGS2023"],
        },
    ]

    used_ids: list[str] = []
    for row in rows:
        for ref_id in row["refs"]:
            if ref_id not in used_ids:
                used_ids.append(ref_id)
    references = [get_reference(ref_id) for ref_id in used_ids]
    references = [item for item in references if item is not None]

    return {
        "statement": (
            "3DGS / NeRF 的新视角合成通常使用 PSNR、SSIM、LPIPS 评价。"
            "PSNR/SSIM 衡量图像相似度，LPIPS 衡量感知差异；"
            "三者都不能替代几何精度或法定验收。"
        ),
        "metric_refs": rows,
        "references": references,
        "extra": list(extra or []),
    }
