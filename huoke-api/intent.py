"""Strict gold/silver buyer-intent classifier. Only qualified buyers and price inquirers survive."""
import re

PRODUCTS = (
    "投资金条", "金条", "实物黄金", "黄金", "金砖", "金币",
    "投资银条", "银条", "实物白银", "白银", "银砖", "银币",
)
SELL = (
    "回收", "出售", "卖出", "出手", "转让", "卖金", "卖银",
    "回购", "收黄金", "收白银", "黄金回收", "白银回收",
)
BUY = (
    "我要买", "想买", "要买", "购买", "求购", "采购", "订购",
    "下单", "买入", "买一", "买点", "来一", "给我来", "要一批",
    "批量买", "大量采购", "拿货", "订一批",
)
PRICE = (
    "多少钱", "什么价", "报价", "报个价", "几钱",
    "多少钱一克", "一克多少", "批发价", "拿货价", "怎么卖",
)
BARGAIN = ("便宜点", "能便宜", "优惠", "最低价", "打折", "少点", "降价", "批量优惠")
LOW = ("了解一下", "随便问问", "科普", "是什么", "行情", "涨了吗", "跌了吗", "走势", "投资价值")

def classify_comment(text: str) -> dict:
    raw = (text or "").strip()
    empty = {"intent_type": "irrelevant", "intent_score": 0, "intent_reason": "空内容",
             "product_terms": [], "quantity": None, "unit": None, "price_mentioned": None}
    if not raw:
        return empty

    terms = [term for term in PRODUCTS if term in raw]
    # A sale/recycling request is never a buyer lead, even if it mentions price.
    if any(word in raw for word in SELL):
        return {**empty, "intent_type": "sell_or_recycle", "intent_reason": "回收/出售/转让，不属于购买客户",
                "product_terms": terms}

    lower = raw.lower()
    qty = unit = None
    match = re.search(r"(\d+(?:\.\d+)?|[一二三四五六七八九十两]+)\s*(千克|公斤|kg|克|g|吨|件|根|个|条)", lower, re.I)
    if match:
        qty, unit = match.group(1), match.group(2)
    price = None
    pm = re.search(r"(?:¥|￥|人民币)?\s*(\d+(?:\.\d+)?)\s*(元|块|¥|￥)", raw)
    if pm:
        price = pm.group(1) + pm.group(2)

    has_buy = any(word in raw for word in BUY)
    has_price = any(word in raw for word in PRICE)
    has_bargain = any(word in raw for word in BARGAIN)
    explicit_price_question = any(word in raw for word in (
        "多少钱", "什么价", "报价", "报个价", "几钱", "一克多少",
        "批发价", "拿货价", "怎么卖",
    ))
    # Generic mentions such as "黄金价格走势/黄金行情" are market discussion,
    # not a buyer inquiry. Require an actual purchase, explicit price question,
    # or bargaining signal before retaining the comment.
    if not terms:
        kind, score, reason = "irrelevant", 0, "未涉及黄金/白银目标商品"
    elif any(word in raw for word in LOW) and not has_buy and not explicit_price_question and not has_bargain:
        kind, score, reason = "irrelevant", 0, "行情/科普/走势讨论，不属于明确购买询价"
    elif has_buy:
        kind, score, reason = "high_intent", 95, "明确表达购买/采购意向"
    elif has_price and has_bargain:
        kind, score, reason = "medium_intent", 90, "主动询价并表达议价意愿"
    elif has_price:
        kind, score, reason = "medium_intent", 75, "明确询问黄金/白银商品价格"
    elif has_bargain:
        kind, score, reason = "medium_intent", 80, "表达目标商品议价/优惠诉求"
    else:
        kind, score, reason = "irrelevant", 0, "没有明确购买、询价或议价信号"

    if score:
        score = min(100, score + 5)
    return {"intent_type": kind, "intent_score": score, "intent_reason": reason,
            "product_terms": terms, "quantity": qty, "unit": unit, "price_mentioned": price}
