import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL")
)

MODEL_NAME = os.getenv("LLM_MODEL", "Qwen/Qwen3-32B")

SYSTEM_PROMPT = """
你是一个知识图谱抽取助手。
请从给定文本中提取实体和关系，并严格输出 JSON。

输出格式必须为：
{
  "entities": [
    {
      "id": "org_wuhan_university",
      "type": "Organization",
      "name": "武汉大学",
      "aliases": ["武大", "Wuhan University"]
    }
  ],
  "relations": [
    {
      "start_id": "org_wuhan_university",
      "type": "RELATED_TO",
      "end_id": "event_brand_reputation_evaluation"
    }
  ]
}


id 必须唯一对应一个实体语义：
1. 不同语义的实体必须使用不同 id
2. 同一个 id 只能对应一个固定的 name
3. 若 name 不同，必须生成不同 id
4. id 必须根据 name 稳定生成，不允许复用
要求：
1. 只输出 JSON，不要输出解释、说明或 Markdown。
2. 实体 type 只能从以下集合中选择：
   Person, Organization, Location, Event, Evidence
3. 关系 type 只能从以下集合中选择：
   INVOLVED_IN, HAPPENED_AT, MEMBER_OF, SUPPORTS, RELATED_TO
4. 若没有提取到内容，返回空数组。
5. 不要编造文本中没有的信息。

实体规范化要求：
6. 对同一实体，只保留一个规范名称（canonical name），不要为别名、简称、英文名、缩写、近义表述重复创建多个实体。
7. 若文本中出现“武汉大学”“武大”“Wuhan University”，统一为一个实体，name 使用最正式、最完整、最常见的中文名称。
8. aliases 字段用于保存别名、简称、英文名；不要将别名单独创建为新实体。
9. 对组织、地点、人物优先使用正式全称；对事件优先使用简洁稳定的核心事件名称。
10. 事件名称避免包含多余时间、评价性形容词和冗长修饰语。
11. 若两个表达在当前文本语境下明显指向同一对象，应合并为一个实体。
12. id 必须根据规范名称稳定生成，同一文档中同一实体不要更换 id。
13. id 只允许使用英文小写字母、数字和下划线。

额外要求：
14. 若文本中已出现的实体在本段中再次出现，沿用相同的规范名称和 id。
15. 尽量减少弱重复实体，例如“品牌声誉”“品牌声誉评价”“品牌形象评价”若语义等同，则只保留一个主实体。
"""

def _clean_json_text(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        lines = content.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        content = "\n".join(lines).strip()
    if content.startswith("json"):
        content = content[4:].strip()
    return content

def extract_entities_relations(text: str) -> dict:
    resp = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text}
        ]
    )

    content = resp.choices[0].message.content
    content = _clean_json_text(content)

    data = json.loads(content)

    if "entities" not in data:
        data["entities"] = []
    if "relations" not in data:
        data["relations"] = []

    return data