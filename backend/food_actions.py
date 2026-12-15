"""Structured planning and validation for text-driven food-library actions.

This module deliberately keeps food creation independent from the general chat
answer.  A single normalized payload is used to render the answer, the action
card and, after confirmation, the database row.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime
from typing import Any

from sqlmodel import Session, select

from .ai import NUTRITION_QUANTITY_CONTRACT, client, log_ai_call, runtime_settings, structured_json_completion
from .assistant_context import latest_session_action_candidate
from .models import FoodItem
from .services import FOOD_CATEGORIES, normalize_food_category


PLACEHOLDER_NAMES = {
    "", "到", "进", "入", "这个", "那个", "它", "这个食材", "那个食材",
    "进去", "进去吧", "待确认食材", "待确认食物", "食材", "食物",
}
FOOD_ADD_VERBS = (
    "新增", "添加", "加一个", "加一份", "加一条", "录入", "保存", "记录",
    "加到", "加进", "加入", "存到", "存进", "放到", "放进",
)
FOOD_PLAN_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "food_library_plan",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "foods": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 1,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "name": {"type": "string"},
                            "category": {"type": "string", "enum": FOOD_CATEGORIES},
                            "preparation_state": {"type": "string", "enum": ["raw", "cooked", "as_sold"]},
                            "nutrition_reference_state": {"type": "string", "enum": ["raw", "cooked", "as_sold"]},
                            "cooking_method": {"type": "string"},
                            "yield_rate": {"type": "number"},
                            "yield_min": {"type": "number"},
                            "yield_max": {"type": "number"},
                            "fat_retention_rate": {"type": "number"},
                            "ingredients_text": {"type": "string"},
                            "assumptions": {"type": "string"},
                            "estimation_basis": {"type": "string"},
                            "confidence": {"type": "number"},
                            "error_percent": {"type": "number"},
                            "zero_calorie_basis": {"type": "string"},
                            "calculation_mode": {"type": "string", "enum": ["per_100g_reference", "recipe_sum"]},
                            "requested_basis": {"type": "string", "enum": ["per_100g", "per_serving"]},
                            "recipe_total_weight_g": {"type": "number"},
                            "recipe_servings": {"type": "number"},
                            "serving_label": {"type": "string"},
                            "components": {
                                "type": "array",
                                "maxItems": 24,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "properties": {
                                        "name": {"type": "string"},
                                        "amount_g": {"type": "number"},
                                        "calories": {"type": "number"},
                                        "protein": {"type": "number"},
                                        "fat": {"type": "number"},
                                        "carbs": {"type": "number"},
                                        "fiber": {"type": "number"},
                                        "sugar": {"type": "number"},
                                        "sodium_mg": {"type": "number"},
                                        "calculation_basis": {"type": "string"},
                                    },
                                    "required": [
                                        "name", "amount_g", "calories", "protein", "fat", "carbs",
                                        "fiber", "sugar", "sodium_mg", "calculation_basis",
                                    ],
                                },
                            },
                            "nutrition": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "calories": {"type": "number"},
                                    "protein": {"type": "number"},
                                    "fat": {"type": "number"},
                                    "carbs": {"type": "number"},
                                    "fiber": {"type": "number"},
                                    "sugar": {"type": "number"},
                                    "sodium_mg": {"type": "number"},
                                },
                                "required": ["calories", "protein", "fat", "carbs", "fiber", "sugar", "sodium_mg"],
                            },
                        },
                        "required": [
                            "name", "category", "preparation_state", "nutrition_reference_state", "cooking_method", "yield_rate",
                            "yield_min", "yield_max", "fat_retention_rate", "ingredients_text", "assumptions",
                            "estimation_basis", "confidence", "error_percent", "zero_calorie_basis",
                            "calculation_mode", "requested_basis", "recipe_total_weight_g", "recipe_servings",
                            "serving_label", "components", "nutrition",
                        ],
                    },
                },
            },
            "required": ["foods"],
        },
    },
}


def normalize_food_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "").strip().casefold()
    normalized = re.sub(r"[\s\-_·•（）()]+", "", normalized)
    return normalized


def normalize_food_intent_text(text: str) -> str:
    """Normalize common speech/input variants without changing the food name."""
    value = unicodedata.normalize("NFKC", text or "").strip()
    return value.replace("素材库", "食材库")


def is_food_add_intent(text: str) -> bool:
    value = normalize_food_intent_text(text)
    if "食材库" in value or "食材" in value:
        return any(verb in value for verb in FOOD_ADD_VERBS) or bool(re.search(r"(?:^|帮我|请|想)加.*食材", value))
    # Short commands such as "加一个鸡胸肉" are treated as food-library
    # creation only when they contain no signals for another module or a meal log.
    if re.match(r"^(?:帮我|请)?(?:加一个|新增一个|添加一个)", value):
        other_intents = ("训练", "计划", "体重", "设置", "成员", "日志", "吃了", "喝了", "午餐", "晚餐", "早餐")
        return not any(marker in value for marker in other_intents)
    return False


def _strip_food_command(text: str) -> str:
    value = re.sub(r"[，。,.!?！？；;]+$", "", normalize_food_intent_text(text))
    value = re.sub(r"^(?:帮我|请|我想|麻烦|把这个|把那个|把它)?(?:新增|添加|录入|保存|记录|存|放|加)(?:一个|一份|一条)?", "", value).strip()
    value = re.split(r"(?:到|进|入)?(?:我的)?食材库", value, maxsplit=1)[0].strip()
    value = re.split(r"[，,；;]\s*(?:生熟都加|生的熟的都加|每?\s*100\s*(?:g|克)|热量|能量|蛋白|脂肪|碳水)", value, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    value = re.sub(r"(?:到|进|入)?(?:我的)?食材库$", "", value).strip()
    return value.strip(" ：:，,。")


def _history_food_name(history: list[dict[str, str]]) -> str:
    for item in reversed(history[-12:]):
        content = str(item.get("content") or "")
        for pattern in [
            r"食材方案「([^」]{1,40})」",
            r"食材[「『]([^」』]{1,40})[」』]",
            r"[「『]([^」』]{1,40})[」』].{0,12}(?:kcal|千卡|食材|营养)",
            r"^([^，,。？?]{1,30})的(?:热量|营养|蛋白)",
        ]:
            match = re.search(pattern, content)
            if match and normalize_food_name(match.group(1)) not in PLACEHOLDER_NAMES:
                return match.group(1).strip()
        if is_food_add_intent(content):
            candidate = _strip_food_command(content)
            if normalize_food_name(candidate) not in PLACEHOLDER_NAMES:
                return candidate
    return ""


def extract_requested_food_name(text: str, history: list[dict[str, str]]) -> str:
    candidate = _strip_food_command(text)
    candidate = re.sub(r"^(?:把)?(?:这个|那个|它)$", "", candidate).strip()
    if normalize_food_name(candidate) in PLACEHOLDER_NAMES:
        return _history_food_name(history)
    return candidate


def _plan_from_session_candidate(candidate: dict[str, Any] | None) -> dict[str, Any] | None:
    if not candidate:
        return None
    payload = candidate.get("payload") if isinstance(candidate.get("payload"), dict) else {}
    name = str(payload.get("name") or payload.get("food_name") or "").strip()
    if normalize_food_name(name) in PLACEHOLDER_NAMES:
        return None
    action_type = candidate.get("action_type")
    if action_type == "create_food_item":
        try:
            raw = json.loads(str(payload.get("raw_nutrition_json") or "{}"))
        except (TypeError, ValueError, json.JSONDecodeError):
            raw = {}
        try:
            components = json.loads(str(payload.get("recipe_components_json") or "[]"))
        except (TypeError, ValueError, json.JSONDecodeError):
            components = []
        nutrition = raw if isinstance(raw, dict) and raw else {
            "calories": payload.get("calories_per_100g"), "protein": payload.get("protein_per_100g"),
            "fat": payload.get("fat_per_100g"), "carbs": payload.get("carbs_per_100g"),
            "fiber": payload.get("fiber_per_100g"), "sugar": payload.get("sugar_per_100g"),
            "sodium_mg": payload.get("sodium_mg_per_100g"),
        }
        return {
            "name": name, "category": str(payload.get("category") or "待分类"),
            "preparation_state": str(payload.get("preparation_state") or "as_sold"),
            "nutrition_reference_state": str(payload.get("nutrition_reference_state") or payload.get("preparation_state") or "as_sold"),
            "cooking_method": str(payload.get("cooking_method") or ""),
            "yield_rate": float(payload.get("yield_rate") or 1),
            "yield_min": float(payload.get("yield_min") or payload.get("yield_rate") or 1),
            "yield_max": float(payload.get("yield_max") or payload.get("yield_rate") or 1),
            "fat_retention_rate": float(payload.get("fat_retention_rate") or 1),
            "ingredients_text": str(payload.get("ingredients_text") or ""),
            "assumptions": str(payload.get("cooking_assumptions") or "按当前聊天中的食材方案记录。"),
            "estimation_basis": f"当前聊天结构化动作 #{candidate.get('action_id')}",
            "confidence": float(payload.get("confidence") or 0.5),
            "error_percent": float(payload.get("estimate_error_percent") or 0),
            "zero_calorie_basis": str(payload.get("zero_calorie_basis") or ""),
            "serving_size_g": payload.get("serving_size_g"),
            "calculation_mode": str(payload.get("calculation_mode") or "per_100g_reference"),
            "requested_basis": "per_serving" if payload.get("basis_unit") == "serving" else "per_100g",
            "recipe_total_weight_g": float(payload.get("recipe_total_weight_g") or payload.get("serving_size_g") or 0),
            "recipe_servings": float(payload.get("recipe_servings") or 1),
            "serving_label": str(payload.get("serving_label") or "份"),
            "components": components if isinstance(components, list) else [],
            "nutrition": nutrition, "source_kind": str(payload.get("source_kind") or "ai"),
        }
    if action_type != "create_meal_log":
        return None
    try:
        grams = float(payload.get("grams") or 0)
    except (TypeError, ValueError):
        return None
    if grams <= 0:
        return None
    calories = float(payload.get("calories_estimate") or 0)
    minimum = float(payload.get("estimate_min_kcal") or calories)
    maximum = float(payload.get("estimate_max_kcal") or calories)
    error = max(abs(calories - minimum), abs(maximum - calories)) / calories * 100 if calories > 0 else 0
    return {
        "name": name, "category": "混合菜肴", "preparation_state": "as_sold", "cooking_method": "组合餐食",
        "yield_rate": 1.0, "yield_min": 1.0, "yield_max": 1.0, "fat_retention_rate": 1.0,
        "ingredients_text": str(payload.get("serving_description") or ""),
        "assumptions": str(payload.get("cooking_assumptions") or "按当前聊天中的整份餐食估算。"),
        "estimation_basis": f"当前聊天饮食方案 #{candidate.get('action_id')}，由每份营养按估算克重换算为每100g",
        "confidence": float(payload.get("confidence") or 0.5), "error_percent": error,
        "zero_calorie_basis": "", "serving_size_g": grams, "source_kind": "ai",
        "calculation_mode": "recipe_sum", "requested_basis": "per_100g",
        "recipe_total_weight_g": grams, "recipe_servings": 1, "serving_label": "份", "components": [],
        "nutrition": {
            "calories": calories, "protein": float(payload.get("protein_g") or 0),
            "fat": float(payload.get("fat_g") or 0), "carbs": float(payload.get("carbs_g") or 0),
            "fiber": float(payload.get("fiber_g") or 0), "sugar": float(payload.get("sugar_g") or 0),
            "sodium_mg": float(payload.get("sodium_mg") or 0),
        },
    }


def _number_after(text: str, labels: tuple[str, ...]) -> float | None:
    label_pattern = "|".join(re.escape(label) for label in labels)
    match = re.search(fr"(?:{label_pattern})(?:每\s*100\s*(?:g|克))?[^\d-]*(-?\d+(?:\.\d+)?)", text, re.IGNORECASE)
    return float(match.group(1)) if match else None


def local_complete_plan(text: str, name: str) -> dict[str, Any] | None:
    values = {
        "calories": _number_after(text, ("热量", "能量", "kcal", "千卡")),
        "protein": _number_after(text, ("蛋白质", "蛋白")),
        "fat": _number_after(text, ("脂肪",)),
        "carbs": _number_after(text, ("碳水化合物", "碳水")),
    }
    if not name or any(value is None for value in values.values()):
        return None
    category = next((category for category in FOOD_CATEGORIES if category in text), "待分类")
    return {
        "name": name,
        "category": category,
        "preparation_state": "cooked" if "熟" in name or "熟食" in text else "raw" if "生" in name else "as_sold",
        "nutrition_reference_state": "cooked" if "熟" in name or "熟食" in text else "raw" if "生" in name else "as_sold",
        "cooking_method": "用户未提供" if "熟" not in text else "用户提供为熟制",
        "yield_rate": 1.0,
        "yield_min": 1.0,
        "yield_max": 1.0,
        "fat_retention_rate": 1.0,
        "ingredients_text": "",
        "assumptions": "按用户明确提供的每 100g 数值录入，未做额外营养估算。",
        "estimation_basis": "用户提供的包装或手工数值",
        "confidence": 1.0,
        "error_percent": 0.0,
        "zero_calorie_basis": "",
        "nutrition": {**values, "fiber": 0.0, "sugar": 0.0, "sodium_mg": 0.0},
        "source_kind": "user",
    }


def plan_food_with_ai(
    session: Session,
    text: str,
    name: str,
    history: list[dict[str, str]],
    current_plan: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    api = client(session)
    if api is None:
        return None
    settings = runtime_settings(session)
    try:
        parsed = structured_json_completion(
            api,
            model=settings.ai_model_name,
            response_format=FOOD_PLAN_SCHEMA,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是食品营养结构化规划器。只规划用户要加入食材库的目标食材，顶层 foods 必须只有一项。"
                        + NUTRITION_QUANTITY_CONTRACT +
                        "calculation_mode=per_100g_reference 时 nutrition 是 nutrition_reference_state 对应状态的每100g数值，components 必须为空；"
                        "如果直接采用熟食数据库或熟制食物的每100g参考值，nutrition_reference_state 必须填 cooked，程序不会再除以出品率；"
                        "只有 nutrition_reference_state=raw 且目标 preparation_state=cooked 时，程序才按熟重/生重出品率折算。干大米约为340-360 kcal/100g，普通熟白米饭约为110-130 kcal/100g，不得把熟米饭参考值再除以吸水出品率；"
                        "calculation_mode=recipe_sum 时 nutrition 是整批配方的总营养，components 必须逐项填写实际配料克重和该克重对应的营养贡献，nutrition 必须等于 components 逐项求和。"
                        "requested_basis=per_serving 时必须填写成品总可食重量、实际份数和中文份量名；一盆/一锅默认是1份，除非用户明确说这批做了多盆。"
                        "requested_basis=per_100g 时，复合菜仍先求整批总营养，再由程序按成品总可食重量换算，不能让配料克重跟着600g等成品重量同比缩放。"
                        "用户明确说成品总重600g时，recipe_total_weight_g 必须是600；配料列出的300g、100g等仍保持各自实际值。"
                        "如果目标是单一熟食，同时给出合理的出品率和脂肪保留率，不要自己另造一套无依据的熟食营养。"
                        "无额外用油、无调味等假设必须写入 assumptions。数据不确定时给出误差和保守置信度，不得输出全零的普通食物。"
                    ),
                },
                {"role": "system", "content": f"已解析的目标食材名称：{name}"},
                {
                    "role": "system",
                    "content": (
                        "当前待修订的结构化对象（仅限本会话；用户最新修正必须覆盖它）："
                        + json.dumps(current_plan, ensure_ascii=False)
                        if current_plan else "当前会话没有待修订的结构化对象。"
                    ),
                },
                *history[-8:],
                {"role": "user", "content": text},
            ],
            max_tokens=1800,
        )
        foods = parsed.get("foods") if isinstance(parsed, dict) else None
        if not isinstance(foods, list) or len(foods) != 1 or not isinstance(foods[0], dict):
            raise ValueError("结构化食材方案数量异常")
        plan = foods[0]
        plan["name"] = name
        plan["source_kind"] = "ai"
        log_ai_call(session, "food_action_plan", settings.ai_model_name, True)
        return plan
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "food_action_plan", settings.ai_model_name, False, type(exc).__name__)
        return None


def _nutrition_payload(nutrition: dict[str, Any], *, factor: float = 1.0, fat_factor: float | None = None) -> dict[str, float]:
    fat_multiplier = factor if fat_factor is None else fat_factor
    return {
        "calories_per_100g": round(max(0.0, float(nutrition.get("calories") or 0)) * factor, 2),
        "protein_per_100g": round(max(0.0, float(nutrition.get("protein") or 0)) * factor, 2),
        "fat_per_100g": round(max(0.0, float(nutrition.get("fat") or 0)) * fat_multiplier, 2),
        "carbs_per_100g": round(max(0.0, float(nutrition.get("carbs") or 0)) * factor, 2),
        "fiber_per_100g": round(max(0.0, float(nutrition.get("fiber") or 0)) * factor, 2),
        "sugar_per_100g": round(max(0.0, float(nutrition.get("sugar") or 0)) * factor, 2),
        "sodium_mg_per_100g": round(max(0.0, float(nutrition.get("sodium_mg") or 0)) * factor, 2),
    }


def compile_food_actions(plan: dict[str, Any], request_text: str) -> list[dict[str, Any]]:
    nutrition = plan.get("nutrition") if isinstance(plan.get("nutrition"), dict) else {}
    state = str(plan.get("preparation_state") or "as_sold")
    reference_state = str(plan.get("nutrition_reference_state") or state)
    both = "生熟都加" in request_text or "生的熟的都加" in request_text or "生熟两个" in request_text
    yield_rate = float(plan.get("yield_rate") or 1.0)
    fat_retention = float(plan.get("fat_retention_rate") or 1.0)
    base_name = str(plan.get("name") or "").strip()
    calculation_mode = str(plan.get("calculation_mode") or "per_100g_reference")
    requested_basis = str(plan.get("requested_basis") or "per_100g")

    def number(value: Any, default: float = 0.0) -> float:
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            return default

    components = [item for item in (plan.get("components") or []) if isinstance(item, dict)]
    nutrient_names = ("calories", "protein", "fat", "carbs", "fiber", "sugar", "sodium_mg")
    if calculation_mode == "recipe_sum" and components:
        # The executable aggregate is derived from the component rows.  The model's
        # duplicated aggregate is evidence for validation, never a second source of truth.
        nutrition = {
            key: round(sum(number(item.get(key)) for item in components), 4)
            for key in nutrient_names
        }

    recipe_total_weight = number(plan.get("recipe_total_weight_g"))
    if calculation_mode == "recipe_sum" and recipe_total_weight <= 0:
        recipe_total_weight = sum(number(item.get("amount_g")) for item in components)
    recipe_servings = max(1.0, number(plan.get("recipe_servings"), 1.0))
    serving_label = str(plan.get("serving_label") or "份").strip() or "份"

    def payload_for(target_state: str) -> dict[str, Any]:
        basis_amount = 100.0
        basis_unit = "g"
        serving_size_g = number(plan.get("serving_size_g")) or None
        if calculation_mode == "recipe_sum":
            if requested_basis == "per_serving":
                factor = 1 / recipe_servings
                values = _nutrition_payload(nutrition, factor=factor)
                basis_amount = 1.0
                basis_unit = "serving"
                serving_size_g = recipe_total_weight / recipe_servings if recipe_total_weight > 0 else serving_size_g
                calculation = (
                    f"逐项合计 {len(components)} 种配料得到整批总营养，再除以 {recipe_servings:g} {serving_label}；"
                    f"当前基准为 1 {serving_label}"
                    + (f"（成品约 {serving_size_g:g}g）" if serving_size_g else "") + "。"
                )
            else:
                factor = 100 / recipe_total_weight if recipe_total_weight > 0 else 0
                values = _nutrition_payload(nutrition, factor=factor)
                serving_size_g = recipe_total_weight / recipe_servings if recipe_total_weight > 0 else serving_size_g
                calculation = (
                    f"逐项合计 {len(components)} 种配料得到整批总营养，再按成品总可食重量 {recipe_total_weight:g}g 换算："
                    "整批总营养 ÷ 成品总重 × 100。"
                )
        elif target_state == "cooked" and reference_state != "cooked":
            factor = 1 / yield_rate if yield_rate > 0 else 0
            values = _nutrition_payload(nutrition, factor=factor, fat_factor=fat_retention * factor)
            name = base_name if state == "cooked" and not both else f"{base_name}（熟）"
            calculation = f"原始每100g营养 ÷ 出品率 {yield_rate:.2f}；脂肪另按保留率 {fat_retention:.2f} 估算。"
        elif target_state == "cooked":
            values = _nutrition_payload(nutrition)
            name = base_name if state == "cooked" and not both else f"{base_name}（熟）"
            calculation = "直接采用熟制状态每100g可食部分参考值，不再按出品率重复折算。"
        else:
            values = _nutrition_payload(nutrition)
            calculation = "使用原始基准状态每100g营养值。"
        name = base_name if (calculation_mode == "recipe_sum" or (target_state == state and not both)) else f"{base_name}（{'熟' if target_state == 'cooked' else '生'}）"
        error = max(0.0, float(plan.get("error_percent") or 0))
        kcal = values["calories_per_100g"]
        return {
            "name": name,
            "normalized_name": normalize_food_name(name),
            "category": str(plan.get("category") or "待分类"),
            **values,
            "ingredients_text": str(plan.get("ingredients_text") or ""),
            "preparation_state": target_state,
            "nutrition_reference_state": reference_state,
            "cooking_method": str(plan.get("cooking_method") or ""),
            "cooking_assumptions": str(plan.get("assumptions") or ""),
            "yield_rate": yield_rate,
            "yield_min": float(plan.get("yield_min") or yield_rate),
            "yield_max": float(plan.get("yield_max") or yield_rate),
            "fat_retention_rate": fat_retention,
            "basis_amount": basis_amount,
            "basis_unit": basis_unit,
            "serving_size_g": serving_size_g,
            "serving_label": serving_label,
            "calculation_mode": calculation_mode,
            "recipe_total_weight_g": recipe_total_weight or None,
            "recipe_servings": recipe_servings,
            "recipe_components_json": json.dumps(components, ensure_ascii=False),
            "estimate_min_kcal": round(kcal * (1 - error / 100), 2),
            "estimate_max_kcal": round(kcal * (1 + error / 100), 2),
            "estimate_error_percent": error,
            "estimation_basis": str(plan.get("estimation_basis") or "") + (f"；{calculation}" if calculation else ""),
            "calculation_basis": calculation,
            "confidence": min(1.0, max(0.0, float(plan.get("confidence") or 0.5))),
            "source_kind": str(plan.get("source_kind") or "ai"),
            "zero_calorie_basis": str(plan.get("zero_calorie_basis") or ""),
            "raw_nutrition_json": json.dumps(nutrition, ensure_ascii=False),
        }

    states = ["raw", "cooked"] if both and calculation_mode != "recipe_sum" else [state if state in {"raw", "cooked", "as_sold"} else "as_sold"]
    return [
        {
            "module": "foods",
            "action_type": "create_food_item",
            "title": f"新增食材「{item['name']}」",
            "payload": item,
            "confidence": item["confidence"],
        }
        for item in (payload_for(target_state) for target_state in states)
    ]


def find_food_conflict(session: Session, payload: dict[str, Any]) -> dict[str, Any]:
    normalized = normalize_food_name(str(payload.get("name") or ""))
    if not normalized:
        return {}
    rows = session.exec(select(FoodItem).where(FoodItem.is_active == True)).all()  # noqa: E712
    existing = next((row for row in rows if (row.normalized_name or normalize_food_name(row.name)) == normalized), None)
    if existing is None:
        return {}
    fields = ("calories_per_100g", "protein_per_100g", "fat_per_100g", "carbs_per_100g")
    differences = [
        {"field": field, "existing": getattr(existing, field), "proposed": float(payload.get(field) or 0)}
        for field in fields
        if abs(float(getattr(existing, field) or 0) - float(payload.get(field) or 0)) > 0.1
    ]
    return {
        "existing_food_id": existing.id,
        "existing_name": existing.name,
        "existing": {field: getattr(existing, field) for field in fields},
        "proposed": {field: float(payload.get(field) or 0) for field in fields},
        "differences": differences,
        "allowed_resolutions": ["reuse", "update", "rename"],
        "requires_resolution": True,
    }


def validate_food_action_payload(payload: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    def add(field: str, message: str) -> None:
        errors.append({"field": field, "message": message})

    name = str(payload.get("name") or "").strip()
    if normalize_food_name(name) in PLACEHOLDER_NAMES:
        add("name", "请填写明确的食材名称，不能使用‘到/进/入/这个’等占位词")
    try:
        normalize_food_category(str(payload.get("category") or ""))
    except ValueError as exc:
        add("category", str(exc))
    if str(payload.get("nutrition_reference_state") or payload.get("preparation_state") or "as_sold") not in {"raw", "cooked", "as_sold"}:
        add("nutrition_reference_state", "营养参考状态只能是 raw、cooked 或 as_sold")
    nutrient_fields = ("calories_per_100g", "protein_per_100g", "fat_per_100g", "carbs_per_100g")
    values: dict[str, float] = {}
    for field in nutrient_fields:
        try:
            values[field] = float(payload[field])
            if values[field] < 0:
                add(field, "营养值不能为负数")
        except (KeyError, TypeError, ValueError):
            add(field, "该营养字段必填且必须是数字")
    basis_unit = str(payload.get("basis_unit") or "g")
    try:
        basis_amount = float(payload.get("basis_amount") or 100)
    except (TypeError, ValueError):
        basis_amount = 0
    if basis_unit not in {"g", "ml", "serving"}:
        add("basis_unit", "营养基准单位只能是 g、ml 或 serving")
    if basis_amount <= 0:
        add("basis_amount", "营养基准数量必须大于0")
    try:
        serving_weight = float(payload.get("serving_size_g") or 0)
    except (TypeError, ValueError):
        serving_weight = 0
    macro_limit = basis_amount if basis_unit == "g" else serving_weight or 5000 if basis_unit == "serving" else 5000
    for field in ("protein_per_100g", "fat_per_100g", "carbs_per_100g"):
        if values.get(field, 0) > macro_limit:
            add(field, f"当前基准下的宏量营养不能超过可食重量 {macro_limit:g}g")
    if basis_unit == "serving" and serving_weight <= 0:
        add("serving_size_g", "按份、盆、锅或碗记录时必须提供该份的实际或估算克重")
    calories = values.get("calories_per_100g", 0)
    macro_kcal = values.get("protein_per_100g", 0) * 4 + values.get("fat_per_100g", 0) * 9 + values.get("carbs_per_100g", 0) * 4
    if calories > 0 and macro_kcal > 0 and abs(calories - macro_kcal) / calories > 0.35:
        add("calories_per_100g", "热量与蛋白质、脂肪、碳水推算值差异过大")
    all_zero = calories == 0 and all(values.get(field, 0) == 0 for field in nutrient_fields[1:])
    zero_basis = str(payload.get("zero_calorie_basis") or "").strip()
    category = str(payload.get("category") or "")
    if all_zero and not zero_basis:
        add("calories_per_100g", "全零营养必须有明确的零热量依据")
    if category in {"肉禽", "蛋类", "水产海鲜", "奶及奶制品", "豆类及豆制品"} and (calories <= 0 or not any(values.get(field, 0) > 0 for field in nutrient_fields[1:])):
        add("calories_per_100g", "该类食材必须有热量且至少一项宏量营养大于0")
    try:
        min_kcal = float(payload.get("estimate_min_kcal"))
        max_kcal = float(payload.get("estimate_max_kcal"))
        if min_kcal > max_kcal:
            add("estimate_min_kcal", "热量误差下限不能高于上限")
        if not min_kcal <= calories <= max_kcal:
            add("estimate_min_kcal", "热量中心值必须位于误差区间内")
    except (TypeError, ValueError):
        add("estimate_min_kcal", "必须提供完整的热量误差区间")
    try:
        yield_rate = float(payload.get("yield_rate") or 1)
        yield_min = float(payload.get("yield_min") or yield_rate)
        yield_max = float(payload.get("yield_max") or yield_rate)
        if not 0.3 <= yield_rate <= 5.0:
            add("yield_rate", "出品率异常，合理范围为0.30-5.00")
        if not 0.3 <= yield_min <= yield_rate <= yield_max <= 5.0:
            add("yield_min", "出品率范围顺序或数值异常")
    except (TypeError, ValueError):
        add("yield_rate", "出品率必须是数字")
    return errors


def render_food_plan_answer(actions: list[dict[str, Any]]) -> str:
    if not actions:
        return "我还缺少可入库的完整营养数据，请补充每 100g 热量、蛋白质、脂肪和碳水，或在食材库手动填写。"
    lines = []
    for action in actions:
        payload = action["payload"]
        if payload.get("basis_unit") == "serving":
            label = str(payload.get("serving_label") or "份")
            weight = float(payload.get("serving_size_g") or 0)
            basis_label = f"每 1 {label}（系统按 1 份存储{f'，约 {weight:g}g' if weight else ''}）"
        else:
            basis_label = f"每 {float(payload.get('basis_amount') or 100):g}{payload.get('basis_unit') or 'g'}"
        energy_text = (
            f"{payload['calories_per_100g']:g} kcal"
            if payload.get("basis_unit") == "serving"
            else f"{payload['calories_per_100g']:g} kcal/{float(payload.get('basis_amount') or 100):g}{payload.get('basis_unit') or 'g'}"
        )
        lines.append(
            f"食材方案「{payload['name']}」按{basis_label}计算：{energy_text}，"
            f"蛋白质 {payload['protein_per_100g']:g}g、脂肪 {payload['fat_per_100g']:g}g、碳水 {payload['carbs_per_100g']:g}g。"
            f"同一基准的估算区间 {payload['estimate_min_kcal']:g}-{payload['estimate_max_kcal']:g} kcal；"
            f"计算：{payload.get('calculation_basis') or '未记录'}；"
            f"假设：{payload.get('cooking_assumptions') or '无额外假设'}。"
        )
    return "\n".join(lines) + "\n请在下方动作卡核对或编辑，确认一次后直接写入食材库。"


def plan_text_food_request(
    session: Session,
    text: str,
    history: list[dict[str, str]],
    *,
    session_id: int | None = None,
    profile_id: int | None = None,
    force_ai: bool = False,
) -> dict[str, Any] | None:
    normalized_text = normalize_food_intent_text(text)
    session_candidate = latest_session_action_candidate(session, profile_id=profile_id, session_id=session_id)
    session_plan = _plan_from_session_candidate(session_candidate)
    reference_followup = bool(re.search(r"(?:把)?(?:这个|那个|它).*(?:加|放|存|记录).*(?:进去|入库|保存|食材库)", normalized_text)) and bool(session_plan or _history_food_name(history))
    if not is_food_add_intent(normalized_text) and not reference_followup:
        return None
    name = extract_requested_food_name(normalized_text, history)
    if normalize_food_name(name) in PLACEHOLDER_NAMES and session_plan:
        name = str(session_plan.get("name") or "")
    if normalize_food_name(name) in PLACEHOLDER_NAMES:
        return {"actions": [], "answer": "你想加入食材库的是哪一种食材？请告诉我明确名称。", "mode": "clarification", "notice": "缺少可确定的上下文引用"}
    normalized = normalize_food_name(name)
    existing = next((food for food in session.exec(select(FoodItem).where(FoodItem.is_active == True)).all() if (food.normalized_name or normalize_food_name(food.name)) == normalized), None)  # noqa: E712
    existing_plan = None
    if existing is not None:
        try:
            existing_raw = json.loads(existing.raw_nutrition_json or "{}")
        except (TypeError, ValueError, json.JSONDecodeError):
            existing_raw = {}
        has_raw_basis = isinstance(existing_raw, dict) and bool(existing_raw)
        existing_plan = {
            "name": name, "category": existing.category, "preparation_state": existing.preparation_state,
            "cooking_method": existing.cooking_method, "yield_rate": (existing.yield_rate or 1.0) if has_raw_basis else 1.0,
            "yield_min": (existing.yield_min or existing.yield_rate or 1.0) if has_raw_basis else 1.0,
            "yield_max": (existing.yield_max or existing.yield_rate or 1.0) if has_raw_basis else 1.0,
            "fat_retention_rate": (existing.fat_retention_rate or 1.0) if has_raw_basis else 1.0, "ingredients_text": existing.ingredients_text,
            "assumptions": existing.cooking_assumptions or "复用已有人工确认食材数据。",
            "estimation_basis": f"已有食材 #{existing.id} 的已确认数据", "confidence": existing.confidence,
            "error_percent": existing.estimate_error_percent or 0.0, "zero_calorie_basis": "",
            "nutrition": existing_raw if has_raw_basis else {"calories": existing.calories_per_100g, "protein": existing.protein_per_100g, "fat": existing.fat_per_100g, "carbs": existing.carbs_per_100g, "fiber": existing.fiber_per_100g, "sugar": existing.sugar_per_100g, "sodium_mg": existing.sodium_mg_per_100g},
            "source_kind": "existing",
        }
    local_plan = local_complete_plan(normalized_text, name)
    referenced_plan = session_plan if session_plan and normalize_food_name(session_plan.get("name", "")) == normalize_food_name(name) else None
    plan = plan_food_with_ai(session, normalized_text, name, history, session_plan) if force_ai else (
        local_plan or referenced_plan or existing_plan or plan_food_with_ai(session, normalized_text, name, history, session_plan)
    )
    if plan is None:
        return {"actions": [], "answer": render_food_plan_answer([]), "mode": "local", "notice": "AI 不可用且未提供完整营养数据，未创建全零草稿"}
    plan["name"] = name
    actions = compile_food_actions(plan, normalized_text)
    return {"actions": actions, "answer": render_food_plan_answer(actions), "mode": "structured_food", "notice": ""}


def confirmed_estimate_metadata(payload: dict[str, Any]) -> dict[str, Any]:
    """Trusted estimate metadata; client-provided trust flags are ignored."""
    return {
        "estimated": True,
        "data_status": "confirmed_estimate",
        "confirmed_at": datetime.utcnow(),
        "confidence": min(1.0, max(0.0, float(payload.get("confidence") or 0.5))),
    }
