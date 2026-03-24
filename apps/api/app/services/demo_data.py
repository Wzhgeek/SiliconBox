from pathlib import Path


def get_demo_document_payload(demo_dataset_code: str) -> dict:
    demos = {
        "case_demo_001": {
            "name": "案件推理示例材料.md",
            "file_type": "md",
            "storage_filename": "case_demo_001.md",
            "content_text": (
                "# 校园失踪案\n\n"
                "案发当晚，学生林某在教学楼附近失去联系。"
                "调查者发现监控中出现一辆可疑车辆，"
                "证人王某称当晚曾听到激烈争吵。"
            ),
            "meta_json": {"source": "demo", "scenario_type": "case_reasoning"},
        },
        "social_demo_001": {
            "name": "舆情推演示例材料.md",
            "file_type": "md",
            "storage_filename": "social_demo_001.md",
            "content_text": (
                "# 政策争议事件\n\n"
                "某地新政策发布后，媒体、自媒体和公众账号迅速转发。"
                "核心意见领袖对政策公平性提出质疑，"
                "官方账号随后发布解释声明。"
            ),
            "meta_json": {"source": "demo", "scenario_type": "social_opinion"},
        },
    }
    if demo_dataset_code not in demos:
        raise KeyError(demo_dataset_code)
    return demos[demo_dataset_code]


def ensure_demo_storage(project_code: str, storage_filename: str, content_text: str) -> str:
    base_dir = Path("data/uploads") / project_code / "documents"
    base_dir.mkdir(parents=True, exist_ok=True)
    file_path = base_dir / storage_filename
    file_path.write_text(content_text, encoding="utf-8")
    return str(file_path)
