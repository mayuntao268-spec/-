import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("intent", ROOT / "intent.py")
intent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intent)

def test_explicit_purchase_with_quantity():
    result = intent.classify_comment("银条10元，给我来一千克")
    assert result["intent_type"] == "purchase"
    assert result["intent_score"] >= 95
    assert result["product_terms"] == ["银条"]
    assert result["quantity"] == "1"
    assert result["unit"] == "千克"

def test_price_and_bargain():
    result = intent.classify_comment("10克金条多少钱？能不能便宜点？")
    assert result["intent_type"] == "price_and_bargain"
    assert result["product_terms"] == ["金条"]
    assert result["quantity"] == "10"
    assert result["unit"] == "克"

def test_low_intent_is_not_promoted():
    assert intent.classify_comment("我就了解一下")["intent_type"] == "low_intent"

def test_empty_comment():
    assert intent.classify_comment("")["intent_score"] == 0
