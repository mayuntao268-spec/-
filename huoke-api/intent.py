"""Rule-based purchase-intent extraction for public/authorized social comments.

This module is deliberately deterministic and does not call an external model.
"""
import re

BUY = ("给我来", "我要", "买", "下单", "订购", "来一", "要一", "拍一", "收一")
PRICE = ("多少钱", "什么价", "报价", "价格", "售价", "几钱")
BARGAIN = ("便宜点", "能便宜", "优惠", "最低价", "打折", "少点", "降价")
LOW = ("了解一下", "随便问问", "科普", "是什么", "有官网吗")

def classify_comment(text: str) -> dict:
    raw = (text or "").strip()
    s = raw.lower()
    if not raw:
        return {"intent_type":"irrelevant","intent_score":0,"intent_reason":"空内容","product_terms":[],"quantity":None,"unit":None,"price_mentioned":None}
    terms = []
    for term in ("金条","黄金","银条","白银","金币","银币","金砖"):
        if term in raw and term not in terms:
            terms.append(term)
    qty = unit = None
    m = re.search(r"(\\d+(?:\\.\\d+)?)\\s*(千克|公斤|kg|克|g|吨|件|根|个|条)", s, re.I)
    if m:
        qty, unit = m.group(1), m.group(2)
    price = None
    pm = re.search(r"(?:¥|￥|人民币)?\\s*(\\d+(?:\\.\\d+)?)\\s*(元|块|¥|￥)", raw)
    if pm:
        price = pm.group(1) + pm.group(2)
    has_buy = any(x in raw for x in BUY)
    has_price = any(x in raw for x in PRICE)
    has_bargain = any(x in raw for x in BARGAIN)
    low = any(x in raw for x in LOW)
    if has_buy:
        kind, score = "purchase", 95
        reason = "明确表达购买/下单意向"
    elif has_price and has_bargain:
        kind, score = "price_and_bargain", 90
        reason = "主动询价并表达议价意愿"
    elif has_price:
        kind, score = "inquiry", 75
        reason = "明确询问商品价格"
    elif has_bargain:
        kind, score = "bargain", 80
        reason = "表达议价或优惠诉求"
    elif low:
        kind, score = "low_intent", 25
        reason = "泛泛了解，购买信号较弱"
    else:
        kind, score = "uncertain", 10
        reason = "未识别到明确购买信号"
    if terms and (has_buy or has_price or has_bargain):
        score = min(100, score + 5)
    return {"intent_type":kind,"intent_score":score,"intent_reason":reason,
            "product_terms":terms,"quantity":qty,"unit":unit,"price_mentioned":price}
