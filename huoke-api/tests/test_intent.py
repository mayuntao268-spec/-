import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("intent", ROOT / "intent.py")
intent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intent)

def test_explicit_purchase_with_quantity():
    result = intent.classify_comment("银条10元，给我来一千克")
    assert result["intent_type"] == "high_intent"
    assert result["intent_score"] >= 95
    assert result["product_terms"] == ["银条"]
    assert result["quantity"] == "一"
    assert result["unit"] == "千克"

def test_price_and_bargain():
    result = intent.classify_comment("10克金条多少钱？能不能便宜点？")
    assert result["intent_type"] == "medium_intent"
    assert result["product_terms"] == ["金条"]
    assert result["quantity"] == "10"
    assert result["unit"] == "克"

def test_low_intent_is_not_promoted():
    assert intent.classify_comment("我就了解一下")["intent_type"] == "irrelevant"

def test_empty_comment():
    assert intent.classify_comment("")["intent_score"] == 0


def test_market_mentions_without_a_buyer_question_are_excluded():
    assert intent.classify_comment("黄金价格走势怎么样")["intent_type"] == "irrelevant"
    assert intent.classify_comment("白银行情和投资价值")["intent_type"] == "irrelevant"
    assert intent.classify_comment("黄金价格")["intent_type"] == "irrelevant"


def test_explicit_gold_price_question_is_kept():
    result = intent.classify_comment("金条多少钱一克？")
    assert result["intent_type"] == "medium_intent"
