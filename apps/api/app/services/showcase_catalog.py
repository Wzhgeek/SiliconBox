"""Deterministic graph-only showcase projects for the SiliconBox project library.

The catalog is intentionally self-contained: no LLM call, no external document,
and no file storage are needed.  Every project, document, entity, and
relationship receives a deterministic UUID/dedup key derived from its showcase
code, so re-running the seed is idempotent.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.models.extraction import Entity, Relationship
from app.models.project import Document, Project

SHOWCASE_SCENARIO_TYPE = "showcase_case"
SHOWCASE_CREATED_BY = "showcase_catalog"
SHOWCASE_NAMESPACE = uuid.UUID("4f0b1c3d-75c0-4f5b-9e25-b0c7b87151a9")
UTC_PLUS_8 = timezone(timedelta(hours=8))

TYPE_ORDER = ("person", "org", "place", "resource", "order", "constraint", "event", "offer", "evidence")
TYPE_LABELS = {
    "person": "责任角色",
    "org": "组织",
    "place": "地点",
    "resource": "资源",
    "order": "需求",
    "constraint": "约束",
    "event": "事件",
    "offer": "方案",
    "evidence": "证据",
}
TYPE_WEIGHTS = {
    "person": 0.05,
    "org": 0.22,
    "place": 0.10,
    "resource": 0.22,
    "order": 0.15,
    "constraint": 0.11,
    "event": 0.06,
    "offer": 0.05,
    "evidence": 0.04,
}

# Directed pair -> relationship label.  The spanning-tree step falls back to
# 关联 when a pair is missing; extra edges are sampled only from this map.
RELATION_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("person", "org", "负责"),
    ("person", "order", "协调"),
    ("person", "resource", "调度"),
    ("org", "place", "布局"),
    ("org", "resource", "持有"),
    ("org", "resource", "供给"),
    ("org", "order", "履约"),
    ("org", "org", "协同"),
    ("org", "event", "遭遇"),
    ("place", "resource", "承载"),
    ("place", "order", "送达"),
    ("resource", "resource", "流转"),
    ("resource", "order", "交付"),
    ("resource", "place", "调往"),
    ("order", "resource", "需求"),
    ("order", "constraint", "受约束"),
    ("order", "event", "受影响"),
    ("constraint", "order", "约束"),
    ("constraint", "resource", "限制"),
    ("constraint", "org", "约束"),
    ("event", "resource", "影响"),
    ("event", "order", "扰动"),
    ("event", "org", "影响"),
    ("event", "offer", "触发"),
    ("offer", "event", "应对"),
    ("offer", "constraint", "缓解"),
    ("offer", "order", "服务"),
    ("offer", "resource", "投入"),
    ("offer", "evidence", "记录"),
    ("evidence", "event", "印证"),
    ("evidence", "order", "印证"),
    ("evidence", "resource", "印证"),
)
RELATION_BY_PAIR = {(src, dst): label for src, dst, label in RELATION_PAIRS}


@dataclass(frozen=True)
class ShowcaseCase:
    level: str
    name: str
    domain: str
    summary: str
    node_count: int
    edge_count: int
    pools: dict[str, tuple[str, ...]]


def _pools(**kwargs: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    missing = set(TYPE_ORDER) - set(kwargs)
    if missing:
        raise ValueError(f"missing entity pools: {sorted(missing)}")
    return {key: tuple(value) for key, value in kwargs.items()}


SHOWCASE_CASES: tuple[ShowcaseCase, ...] = (
    ShowcaseCase(
        level="L01",
        name="社区门店周末补货",
        domain="城市即时零售",
        summary="华东区域 12 家社区门店周五晚间补货，围绕区域仓库存与在途运力安排周六营业所需商品。",
        node_count=8,
        edge_count=10,
        pools=_pools(
            person=("区域补货负责人",),
            org=("华东前置仓", "禾丰食品", "同城冷链承运商"),
            place=("上海浦东", "苏州工业园"),
            resource=("门店库存", "在途补货", "区域仓可用量"),
            order=("周六补货单",),
            constraint=("到货时限", "补货预算"),
            event=("冷链车辆晚点",),
            offer=("同城急配",),
            evidence=("补货日报",),
        ),
    ),
    ShowcaseCase(
        level="L02",
        name="连锁餐饮周末原料保供",
        domain="连锁餐饮",
        summary="中央厨房为杭州、宁波 36 家门店准备周末食材，比较提前分拨、铁路冷链与本地采购三种保供路径。",
        node_count=14,
        edge_count=19,
        pools=_pools(
            person=("区域供应链经理", "中央厨房计划员"),
            org=("杭州中央厨房", "蔬菜供应商", "肉品供应商", "铁路冷链承运商", "宁波门店群"),
            place=("杭州钱塘仓", "宁波鄞州仓", "沪昆铁路"),
            resource=("净菜库存", "肉品库存", "冷库库容", "冷藏车次"),
            order=("周末门店补货单", "备选菜单需求"),
            constraint=("开餐时限", "采购预算", "到货温度"),
            event=("大雾高速管制", "叶菜到货延迟"),
            offer=("提前分拨", "铁路冷链", "本地应急采购"),
            evidence=("周末保供简报",),
        ),
    ),
    ShowcaseCase(
        level="L03",
        name="医院集团急救耗材调拨",
        domain="医疗应急",
        summary="区域医共体在急救高峰前核对各院区库存与转运能力，优先保障急诊和 ICU 的耗材供给。",
        node_count=22,
        edge_count=32,
        pools=_pools(
            person=("医务处协调人", "总值班", "库房管理员"),
            org=("鼓楼总院", "江宁院区", "医共体耗材中心", "急救转运队", "耗材供应商"),
            place=("南京鼓楼", "江宁院区", "苏州分库", "沪宁高速"),
            resource=("急救包库存", "呼吸机库存", "负压救护车", "ICU 床位", "血液库存"),
            order=("急诊补货单", "ICU 调拨单", "车载急救包补货单"),
            constraint=("临床优先级", "调拨时限", "无菌要求", "车辆消毒时限"),
            event=("高速追尾事故", "呼吸道疾病高发", "供氧设备检修"),
            offer=("跨院调拨", "供应商直送", "启用备用急救包", "负压车转院"),
            evidence=("急诊周报",),
        ),
    ),
    ShowcaseCase(
        level="L04",
        name="跨境电商海外仓补货",
        domain="跨境电商",
        summary="深圳卖家在大促前把热销 SKU 备到洛杉矶与纽约海外仓，平衡头程舱位、入仓截止时间和尾程时效。",
        node_count=32,
        edge_count=48,
        pools=_pools(
            person=("跨境运营负责人", "海外仓经理", "物流计划员"),
            org=("深圳卖家", "洛杉矶海外仓", "纽约分拨中心", "头程货代", "尾程快递", "平台运营"),
            place=("深圳仓", "洛杉矶港", "纽约港", "美西铁路枢纽"),
            resource=("在库 SKU", "海运舱位", "拣货车位", "尾程面单", "空箱库存", "铁运舱位"),
            order=("黑五补货单", "FBA 入仓单", "促销备货单", "退货翻新单"),
            constraint=("入仓截止日", "头程预算", "库容上限", "禁售清单"),
            event=("港口拥堵", "平台限仓", "墨西哥湾飓风", "尾程爆仓"),
            offer=("铁运替代", "空派补货", "东岸库存调拨", "调整入仓批次"),
            evidence=("大促备货周报",),
        ),
    ),
    ShowcaseCase(
        level="L05",
        name="港口拥堵疏港调度",
        domain="港航物流",
        summary="洋山港区受台风与系统切换叠加影响，疏港计划在泊位、堆场、集卡与驳船之间寻找可用窗口。",
        node_count=48,
        edge_count=75,
        pools=_pools(
            person=("港区调度长", "码头值班经理", "集卡调度员", "货主联络人"),
            org=("洋山港码头", "船公司", "集卡平台", "货主联盟", "海关监管", "驳船公司"),
            place=("洋山港区", "外高桥堆场", "苏州工厂", "东海大桥", "芦潮港"),
            resource=("堆场容量", "集卡运力", "泊位窗口", "集装箱存量", "驳船船次", "冷藏插电口"),
            order=("进口疏港计划", "出口装船清单", "冷链箱提离单", "空箱调回计划"),
            constraint=("潮汐窗口", "堆存费用上限", "危险品禁排", "集卡限行时段"),
            event=("台风封航", "道口系统切换", "集卡集中到港", "雾航管制"),
            offer=("水水中转", "错峰提箱", "增加夜班集卡", "改靠外高桥"),
            evidence=("港区日报",),
        ),
    ),
    ShowcaseCase(
        level="L06",
        name="台风过境电网抢修",
        domain="电力应急",
        summary="台风登陆后沿海片区多条线路跳闸，抢修队伍在复电优先级、道路通行和物资周转之间组织跨区支援。",
        node_count=72,
        edge_count=118,
        pools=_pools(
            person=("应急指挥长", "抢修队长", "物资库管", "客户经理", "安全员"),
            org=("市供电公司", "城区供电所", "沿海供电所", "抢修队", "物资仓库", "发电车租赁商", "市政排水队", "通信运营商"),
            place=("沿海片区", "城区变电站", "山岛片区", "高新区", "医院片区", "泵站片区", "物流园", "老城区"),
            resource=("变压器备件", "电缆库存", "发电车", "抢修人员", "抢修车辆", "移动通信基站", "应急照明", "临时杆塔"),
            order=("医院保电清单", "居民复电计划", "泵站保电清单", "学校复电计划"),
            constraint=("复电优先级", "夜间作业安全", "道路通行条件", "带电作业审批", "物资调拨上限"),
            event=("台风登陆", "山体滑坡", "道路积水", "线路舞动", "通信中断"),
            offer=("发电车前置", "跨区调兵", "临时旁路供电", "分段隔离抢修", "无人机巡线"),
            evidence=("台风抢修日报",),
        ),
    ),
    ShowcaseCase(
        level="L07",
        name="医药冷链跨省应急保供",
        domain="医药冷链",
        summary="疫苗、血液制品与常用冷藏药品在四省间联动调拨，围绕温控、批签发与干线运力安排到货批次。",
        node_count=110,
        edge_count=185,
        pools=_pools(
            person=("省级调拨负责人", "温控质量员", "干线调度员", "接种点联络员", "验收员", "仓库值班经理"),
            org=("疫苗生产企业", "省级疾控中心", "冷链承运商", "区域配送中心", "零售药房", "医院药学部", "第三方验收机构", "市级疾控中心"),
            place=("上海生产基地", "江苏仓", "浙江仓", "安徽仓", "杭州配送中心", "南京配送中心", "合肥配送中心", "宁波港", "上海港", "无锡转运站"),
            resource=("疫苗库存", "冷藏箱", "冷藏车", "温控标签", "冷库库容", "干线舱位", "冷链托盘", "备用冷机", "温度记录仪"),
            order=("省级调拨单", "接种点配送单", "医院补货单", "应急储备补货单", "退回重检单"),
            constraint=("2–8℃温控", "批签发时限", "交接验收", "运输资质", "备用冷源要求", "在途温度上限"),
            event=("高速团雾", "冷机故障", "电力检修", "订单激增", "拥堵延误", "温度报警"),
            offer=("跨省直调", "备用冷藏车", "分仓拆单", "温度复核", "航空冷链", "隔夜发运"),
            evidence=("冷链保供日报",),
        ),
    ),
    ShowcaseCase(
        level="L08",
        name="精密制造晶圆排产",
        domain="精密制造",
        summary="车规 MCU、功率器件与传感器订单叠加，晶圆厂在机台、良率、换型时间和外协封测之间排定周度产线计划。",
        node_count=160,
        edge_count=270,
        pools=_pools(
            person=("生产计划经理", "机台调度员", "良率工程师", "设备维护主管", "客户计划员", "外协协调员"),
            org=("8 英寸晶圆厂", "12 英寸晶圆厂", "封装测试厂", "设备维保商", "特种气体供应商", "光刻胶供应商", "载板供应商", "客户质量团队"),
            place=("上海临港", "无锡高新区", "深圳龙岗", "西安高新", "苏州工业园", "合肥新站", "成都高新", "绍兴滨海"),
            resource=("光刻机台", "蚀刻产能", "薄膜产能", "光刻胶", "特种气体", "晶圆良率", "封装机台", "测试产能", "换型工装", "洁净室工时"),
            order=("车规 MCU 订单", "功率器件订单", "传感器订单", "模拟芯片订单", "工业控制订单"),
            constraint=("交付周期", "设备换型时间", "良率下限", "客户优先级", "安全库存", "设备保养窗口", "外协额度"),
            event=("设备故障", "停电检修", "良率波动", "气体断供", "光刻胶到货延迟"),
            offer=("换线排产", "外协封装", "延长班次", "跨厂转单", "提前备料", "工程批验证"),
            evidence=("晶圆厂排产周报",),
        ),
    ),
    ShowcaseCase(
        level="L09",
        name="新能源车电池供应链保供",
        domain="新能源汽车",
        summary="从锂盐、正负极、隔膜到电芯与 PACK 的多级供应网络，在涨价、限电与订单波动中安排材料、产能和运输。",
        node_count=230,
        edge_count=390,
        pools=_pools(
            person=("电池供应链总监", "材料采购经理", "基地计划员", "物流调度经理", "质量经理", "回收业务经理"),
            org=("电芯供应商", "正极材料厂", "负极材料厂", "隔膜供应商", "电解液供应商", "电池包工厂", "整车厂", "回收企业", "储能集成商", "锂盐供应商", "设备供应商"),
            place=("宁德基地", "上海超级工厂", "合肥工厂", "常州工厂", "宜宾工厂", "佛山仓库", "宁波港", "上海港", "重庆工厂", "武汉基地"),
            resource=("锂盐库存", "正极库存", "负极库存", "隔膜库存", "电解液库存", "电芯产能", "模组产能", "PACK 产能", "运输舱位", "电池良率", "回收锂料", "试验台架"),
            order=("Model X 电池订单", "紧凑车型电池订单", "储能电池订单", "售后备件订单", "出口电池订单"),
            constraint=("安全库存", "乘用车交付窗口", "预算上限", "危化品运输规则", "碳足迹要求", "产能爬坡约束", "供应商准入"),
            event=("碳酸锂涨价", "港口延误", "产线检修", "极端高温", "订单激增", "电力限供", "物流罢工"),
            offer=("切换供应商", "跨基地调拨", "锁价采购", "提高直供比例", "延长班次", "替代材料认证", "包船运输"),
            evidence=("电池供应周报",),
        ),
    ),
    ShowcaseCase(
        level="L10",
        name="城市暴雨内涝应急救援",
        domain="城市安全",
        summary="强降雨导致低洼小区、下穿隧道与危化品仓库同时告急，应急体系按人员受困、生命线保障与次生风险组织响应。",
        node_count=320,
        edge_count=550,
        pools=_pools(
            person=("应急指挥员", "街道负责人", "消防救援队长", "排水调度员", "医疗联络员", "通信保障员", "志愿者协调人"),
            org=("市应急管理局", "消防救援队", "市政排水队", "区级街道办", "民间救援队", "供水公司", "供电公司", "通信运营商", "交警支队", "红十字会", "气象台", "地铁运营公司"),
            place=("滨江低洼小区", "人民路下穿隧道", "城东危化品仓库", "市中心医院", "地铁二号线", "新区避难场所", "老城排水泵站", "江北水厂", "东部变电站", "火车站南广场", "高新区学校", "山体边坡"),
            resource=("排涝泵车", "冲锋舟", "救生衣", "应急照明", "饮用水", "移动电站", "通信基站", "抽水泵", "沙袋", "救援人员", "急救床位", "卫星电话", "应急避难床", "发电机组"),
            order=("被困人员救援单", "低洼小区排水任务", "危化品仓库巡检单", "避难场所开放任务", "医院保电任务", "地铁停运疏散任务", "供水保障任务"),
            constraint=("响应时限", "优先人群", "夜间安全", "道路积水深度", "危化品隔离距离", "通信可达性", "救援人员轮换", "交通管制范围"),
            event=("特大暴雨", "河水倒灌", "山洪预警", "道路塌方", "小区停电", "内涝积水", "地铁进水", "通信中断", "危化品泄漏风险"),
            offer=("预置泵车", "交通管制", "转移群众", "跨区增援", "关闭地下空间", "应急供水", "空中巡查", "移动通信车", "分批开学", "临时安置"),
            evidence=("防汛应急快报",),
        ),
    ),
    ShowcaseCase(
        level="L11",
        name="全球航运通道扰动",
        domain="全球供应链",
        summary="红海绕航、港口拥堵与运价上涨叠加，班轮、货主和港口围绕船期、舱位、库存与附加费调整全球运输网络。",
        node_count=420,
        edge_count=740,
        pools=_pools(
            person=("全球物流总监", "航线经理", "租船经理", "采购总监", "关务经理", "风险经理", "客户经理"),
            org=("班轮公司", "托运人联盟", "货代", "港口运营方", "保险机构", "能源贸易商", "制造业采购商", "海关监管", "铁路运营商", "港口工会", "船舶经纪商", "仓储企业"),
            place=("上海港", "新加坡港", "鹿特丹港", "洛杉矶港", "杰贝阿里港", "红海南口", "苏伊士运河", "好望角", "巴拿马运河", "汉堡港", "安特卫普港", "宁波舟山港", "釜山港", "巴生港", "比雷埃夫斯港", "纽约港"),
            resource=("20 尺柜舱位", "40 尺柜舱位", "冷藏舱位", "燃油库存", "转运能力", "码头堆场", "空箱", "铁路班次", "驳船能力", "在途货物", "保税仓容", "运力配额"),
            order=("欧洲旺季订单", "中东设备订单", "北美零售补货单", "能源长协货单", "汽车零部件订单", "冷链出口订单"),
            constraint=("船期履约窗口", "战争险附加费", "碳排放成本", "港口拥堵费", "货损率上限", "转船次数限制", "库存安全线", "现金流上限", "贸易合规"),
            event=("红海绕航", "苏伊士运河堵塞", "港口罢工", "台风", "油价飙升", "运价上涨", "空箱短缺", "地缘冲突", "巴拿马运河限行"),
            offer=("绕行好望角", "改走中欧铁路", "提前锁舱", "多港分流", "库存前置", "运价对冲", "空运转运", "调整订单优先级", "包船运输"),
            evidence=("全球航运周报",),
        ),
    ),
    ShowcaseCase(
        level="L12",
        name="全球半导体供应网络",
        domain="半导体",
        summary="从设备、材料、晶圆制造到先进封测与终端订单的全球网络，在多国节点、出口限制与产能瓶颈中模拟影响传导。",
        node_count=520,
        edge_count=920,
        pools=_pools(
            person=("全球供应链副总裁", "晶圆产能规划师", "设备采购总监", "材料采购经理", "封测运营经理", "出口合规负责人", "客户交付经理"),
            org=("晶圆代工厂", "IDM 芯片商", "EUV 设备商", "刻蚀设备商", "光刻胶供应商", "电子特气供应商", "载板供应商", "封测厂", "EDA 服务商", "分销商", "云厂商", "车规芯片采购商", "电子制造服务商", "材料回收商", "区域运营中心", "设备维护商"),
            place=("上海", "无锡", "合肥", "深圳", "西安", "成都", "新竹", "台南", "首尔", "平泽", "九州", "熊本", "新加坡", "槟城", "亚利桑那", "德累斯顿", "埃因霍温", "硅谷", "上海临港", "无锡高新区"),
            resource=("8 英寸晶圆产能", "12 英寸晶圆产能", "EUV 机台", "DUV 机台", "光刻胶库存", "电子特气库存", "硅片库存", "载板库存", "先进封装产能", "成熟制程产能", "测试机时", "高纯水供应", "洁净室面积", "工程师班次", "AI 加速卡库存", "HBM 库存"),
            order=("AI 加速器订单", "HBM 存储订单", "车规 MCU 订单", "射频芯片订单", "电源管理芯片订单", "手机 SoC 订单", "工业控制芯片订单", "通信基站芯片订单"),
            constraint=("晶圆交付周期", "出口管制清单", "良率下限", "客户要求产能", "设备交期", "矿源追溯", "碳排放上限", "资金占用额度", "双供要求", "洁净室安全库存"),
            event=("EUV 设备交付延迟", "氖气供应中断", "地缘限制升级", "港口罢工", "高纯水短缺", "寒潮停电", "订单急增", "地震停机", "网络攻击", "光刻胶批次异常"),
            offer=("跨晶圆厂转单", "提前锁产能", "替代材料认证", "加大成熟制程投产", "调整订单优先级", "分散封测基地", "战略备货", "包机运输", "回收料再利用", "设计改版"),
            evidence=("半导体风险月报",),
        ),
    ),
)


def _allocate_type_counts(case: ShowcaseCase) -> dict[str, int]:
    """Allocate the requested node total across the nine visual node types."""
    active = TYPE_ORDER if case.node_count >= len(TYPE_ORDER) else tuple(t for t in TYPE_ORDER if t != "person")
    if case.node_count < len(active):
        active = active[: case.node_count]
    counts = {t: (1 if t in active else 0) for t in TYPE_ORDER}
    remaining = case.node_count - sum(counts.values())
    while remaining > 0:
        target_type = max(
            active,
            key=lambda t: (
                case.node_count * TYPE_WEIGHTS[t] - counts[t],
                -TYPE_ORDER.index(t),
            ),
        )
        counts[target_type] += 1
        remaining -= 1
    return counts


def _unique_names(pool: tuple[str, ...], count: int, qualifiers: tuple[str, ...]) -> list[str]:
    """Expand small pools into readable, unique node labels."""
    names: list[str] = []
    for i in range(count):
        base = pool[i % len(pool)]
        if i < len(pool):
            names.append(base)
            continue
        q = qualifiers[(i // len(pool) - 1) % len(qualifiers)]
        names.append(f"{q}·{base} {i // len(pool) + 1}")
    return names


def _node_summary(entity_type: str, name: str, domain: str) -> str:
    frames = {
        "person": f"{name}负责{domain}中的跨节点协调与处置决策。",
        "org": f"{name}是{domain}网络中的业务主体，与资源、地点和订单形成多条供应链关系。",
        "place": f"{name}是{domain}网络中的地理节点，承载资源的储存、加工或流转。",
        "resource": f"{name}是{domain}中可调配的核心资源或能力，其可用量会向订单和下游节点传导。",
        "order": f"{name}记录{domain}的交付需求，并受资源、事件和约束共同影响。",
        "constraint": f"{name}定义了{domain}中的业务边界，用于筛选可执行方案与优先顺序。",
        "event": f"{name}是{domain}中的扰动事件，通过关系边影响资源和订单。",
        "offer": f"{name}是{domain}中的处置方案，可作用于事件、约束与资源。",
        "evidence": f"{name}是案例的来源记录，用于核对其余节点的字段和关系。",
    }
    return frames[entity_type]


# Four source documents per showcase project.  The fourth one powers the event
# and action section; all four are linked from entity attributes and DB rows.
DOCUMENT_SUFFIXES = (
    ("01", "场景简报", "md"),
    ("02", "资源台账", "csv"),
    ("03", "约束与时限", "md"),
    ("04", "事件与行动方案", "md"),
)
EVIDENCE_CODES = ("N01", "N02", "N03", "N04")


def _document_contents(case: ShowcaseCase, names_by_type: dict[str, list[str]]) -> list[str]:
    business = "\n".join(
        [
            f"# {case.name}",
            "",
            f"领域：{case.domain}",
            "",
            case.summary,
            "",
            f"网络规模：{case.node_count} 个节点 / {case.edge_count} 条关系。",
        ]
    )
    ledger_rows = ["节点,类型,关键属性"]
    for name in names_by_type.get("org", [])[:6]:
        ledger_rows.append(f"{name},组织,业务主体")
    for name in names_by_type.get("resource", [])[:10]:
        ledger_rows.append(f"{name},资源,可调配能力")
    for name in names_by_type.get("order", [])[:6]:
        ledger_rows.append(f"{name},需求,交付对象")
    ledger = "\n".join(ledger_rows)
    constraints = "\n".join(
        [f"- {name}：{case.domain}中必须满足的业务条件。" for name in names_by_type.get("constraint", [])]
    )
    events = "\n".join(
        [
            "## 扰动事件",
            *[f"- {name}" for name in names_by_type.get("event", [])],
            "",
            "## 处置方案",
            *[f"- {name}" for name in names_by_type.get("offer", [])],
            "",
            "## 关联记录",
            *[f"- {name}" for name in names_by_type.get("evidence", [])],
        ]
    )
    return [business, ledger, "# 约束与时限\n\n" + constraints, "# 事件与行动方案\n\n" + events]


def build_showcase_case(case: ShowcaseCase, *, now: datetime | None = None) -> dict:
    """Build ORM rows for one deterministic showcase project (no DB access)."""
    counts = _allocate_type_counts(case)
    places = case.pools["place"]
    names_by_type: dict[str, list[str]] = {}
    doc_names = [f"{suffix} {label}" for suffix, label, _ in DOCUMENT_SUFFIXES]
    for entity_type in TYPE_ORDER:
        if entity_type == "evidence":
            qualifiers = ("补充", "附录", "复核")
            names = _unique_names(tuple(doc_names), counts[entity_type], qualifiers)
        else:
            qualifiers = places if entity_type in {"org", "person", "order", "resource", "offer"} else ("片区", "站点", "节点")
            names = _unique_names(case.pools[entity_type], counts[entity_type], qualifiers)
        names_by_type[entity_type] = names
    assert sum(len(v) for v in names_by_type.values()) == case.node_count

    project_id = uuid.uuid5(SHOWCASE_NAMESPACE, f"project:{case.level}")
    timestamp = now or datetime.now(timezone.utc)
    # L01 is the newest entry so the default "newest first" list starts simple.
    order_index = int(case.level[1:]) - 1
    created_at = timestamp - timedelta(minutes=order_index * 7)
    project = Project(
        id=project_id,
        code=f"CASE-{case.level}",
        name=f"{case.level} · {case.name}",
        scenario_type=SHOWCASE_SCENARIO_TYPE,
        # "ready" is accepted both by the current schema and by older preview
        # databases that still carry the legacy projects_status_check constraint.
        status="ready",
        description=f"{case.domain}｜{case.summary} 图谱规模：{case.node_count} 个节点 / {case.edge_count} 条关系。",
        demo_dataset_code=f"showcase-{case.level.lower()}",
        created_by=SHOWCASE_CREATED_BY,
        created_at=created_at,
        updated_at=created_at,
    )

    contents = _document_contents(case, names_by_type)
    documents: list[Document] = []
    for i, ((suffix, label, file_type), content) in enumerate(zip(DOCUMENT_SUFFIXES, contents, strict=True)):
        file_name = f"{suffix}_{label}.{file_type}"
        documents.append(
            Document(
                id=uuid.uuid5(SHOWCASE_NAMESPACE, f"{case.level}:document:{suffix}"),
                project_id=project_id,
                name=f"{suffix} {label}",
                source_type="showcase_demo",
                file_type=file_type,
                storage_path=f"showcase/{case.level.lower()}/{file_name}",
                content_text=content,
                parse_status="success",
                meta_json={
                    "showcase": True,
                    "synthetic": True,
                    "level": case.level,
                    "domain": case.domain,
                    "evidence_code": EVIDENCE_CODES[i],
                },
                created_at=created_at + timedelta(seconds=i),
                updated_at=created_at + timedelta(seconds=i),
            )
        )
    doc_ids = [str(doc.id) for doc in documents]
    doc_by_code = dict(zip(EVIDENCE_CODES, documents, strict=True))

    entities: list[Entity] = []
    nodes_by_type: dict[str, list[Entity]] = {t: [] for t in TYPE_ORDER}
    global_index = 0
    for entity_type in TYPE_ORDER:
        for local_index, name in enumerate(names_by_type[entity_type]):
            global_index += 1
            entity_code = f"{case.level}-{entity_type[:3].upper()}-{local_index + 1:03d}"
            if entity_type == "evidence":
                evidence_i = (len(nodes_by_type["evidence"])) % len(EVIDENCE_CODES)
                evidence_codes = [EVIDENCE_CODES[evidence_i]]
            else:
                evidence_i = (global_index + local_index) % len(EVIDENCE_CODES)
                evidence_codes = [EVIDENCE_CODES[evidence_i]]
                if global_index % 5 == 0:
                    evidence_codes.append(EVIDENCE_CODES[(evidence_i + 1) % len(EVIDENCE_CODES)])
            source_ids = [str(doc_by_code[code].id) for code in evidence_codes]
            attrs = {
                "showcase_level": case.level,
                "showcase_domain": case.domain,
                "entity_type_label": TYPE_LABELS[entity_type],
                "evidence_codes": evidence_codes,
                "source": documents[evidence_i].name,
                "priority": 1 + (local_index % 5),
            }
            entity = Entity(
                id=uuid.uuid5(SHOWCASE_NAMESPACE, f"{case.level}:entity:{entity_code}"),
                project_id=project_id,
                entity_code=entity_code,
                entity_type=entity_type,
                name=name,
                summary=_node_summary(entity_type, name, case.domain),
                description=f"{case.domain} · {case.level} 合成案例节点",
                attrs_json=attrs,
                confidence_score=0.9,
                source_document_ids=source_ids,
                dedup_key=f"showcase:{case.level}:{entity_code}",
                first_seen_at=created_at,
                created_at=created_at,
                updated_at=created_at,
            )
            entities.append(entity)
            nodes_by_type[entity_type].append(entity)

    # First N-1 edges: a deterministic spanning tree over all entity types.
    spans: list[tuple[str, str, str, str]] = []
    seen_pairs: set[tuple[str, str]] = set()
    ordered = [entity for entity_type in TYPE_ORDER for entity in nodes_by_type[entity_type]]
    for target in ordered[1:]:
        source = None
        relation = None
        for candidate in reversed(ordered[: ordered.index(target)]):
            if candidate.id == target.id:
                continue
            rel = RELATION_BY_PAIR.get((candidate.entity_type, target.entity_type))
            if rel is not None:
                source, relation = candidate, rel
                break
        if source is None:
            source = ordered[0]
            relation = "关联"
        seen_pairs.add((str(source.id), str(target.id)))
        spans.append((str(source.id), str(target.id), relation, "tree"))

    rng = random.Random(f"siliconbox:{case.level}:{case.edge_count}")
    candidates: list[tuple[str, str, str]] = []
    for src_type, dst_type, rel in RELATION_PAIRS:
        for source_entity in nodes_by_type[src_type]:
            for target_entity in nodes_by_type[dst_type]:
                if source_entity.id == target_entity.id:
                    continue
                pair = (str(source_entity.id), str(target_entity.id))
                if pair not in seen_pairs:
                    candidates.append((pair[0], pair[1], rel))
    rng.shuffle(candidates)
    for source_id, target_id, relation in candidates:
        if len(spans) >= case.edge_count:
            break
        pair = (source_id, target_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        spans.append((source_id, target_id, relation, "extra"))
    if len(spans) < case.edge_count:
        # This should never happen with the current catalog, but keeps custom
        # cases satisfiable without silently shipping the wrong edge count.
        for source in ordered:
            for target in ordered:
                if source.id == target.id or len(spans) >= case.edge_count:
                    continue
                pair = (str(source.id), str(target.id))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                spans.append((pair[0], pair[1], "关联", "extra"))
        if len(spans) < case.edge_count:
            raise ValueError(f"{case.level}: only {len(spans)} unique edges are possible")

    relationships: list[Relationship] = []
    for index, (source_id, target_id, relation, origin) in enumerate(spans, start=1):
        source_entity = next(e for e in ordered if str(e.id) == source_id)
        target_entity = next(e for e in ordered if str(e.id) == target_id)
        if origin == "tree":
            doc_index = (index + len(str(source_id)) + len(str(target_id))) % len(documents)
        else:
            doc_index = (index * 3 + len(str(source_id))) % len(documents)
        evidence_codes = [EVIDENCE_CODES[doc_index]]
        if index % 4 == 0:
            evidence_codes.append(EVIDENCE_CODES[(doc_index + 1) % len(EVIDENCE_CODES)])
        relationships.append(
            Relationship(
                id=uuid.uuid5(SHOWCASE_NAMESPACE, f"{case.level}:relationship:{index:04d}"),
                project_id=project_id,
                relation_code=f"SC-{case.level}-{index:04d}",
                from_entity_id=source_entity.id,
                to_entity_id=target_entity.id,
                relation_type=relation,
                directionality="directed",
                weight=round(rng.uniform(0.6, 1.0), 2),
                confidence_score=round(rng.uniform(0.72, 0.98), 2),
                attrs_json={
                    "showcase_level": case.level,
                    "evidence_codes": evidence_codes,
                    "edge_origin": origin,
                    "summary": f"{source_entity.name} {relation} {target_entity.name}",
                },
                source_document_ids=[str(doc_by_code[code].id) for code in evidence_codes],
                dedup_key=f"showcase:{case.level}:relationship:{index:04d}",
                created_at=created_at,
                updated_at=created_at,
            )
        )

    return {
        "case": case,
        "project": project,
        "documents": documents,
        "entities": entities,
        "relationships": relationships,
        "counts": {"nodes": len(entities), "edges": len(relationships)},
    }
