"""Canonical planning for text-driven meal records.

The model is called at most once to produce a typed meal plan.  The answer and
the executable action are rendered from that same plan; the import path never
asks a second model to reinterpret it.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from sqlmodel import Session

from .ai import NUTRITION_QUANTITY_CONTRACT, client, log_ai_call, runtime_settings, structured_json_completion
from .assistant_context import latest_session_action_candidate
from .models import FoodItem, Profile
from .services import estimate_food_from_name, nutrition_for_amount


MEAL_TYPES = ["早餐", "午餐", "晚餐", "加餐", "夜宵"]
MEAL_UNITS = ["g", "ml", "serving"]
MEAL_PLACEHOLDERS = {"", "这个", "那个", "它", "食物", "待确认食物", "一份", "这个东西"}
MEAL_PLAN_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "meal_record_plan",
        "strict": True,
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "meal": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "name": {"type": "string"},
                        "meal_type": {"type": "string", "enum": MEAL_TYPES},
                        "amount": {"type": "number"},
                        "amount_unit": {"type": "string", "enum": MEAL_UNITS},
                        "grams": {"type": "number"},
                        "serving_description": {"type": "string"},
                        "estimate_min_amount": {"type": "number"},
                        "estimate_max_amount": {"type": "number"},
                        "estimate_min_kcal": {"type": "number"},
                        "estimate_max_kcal": {"type": "number"},
                        "assumptions": {"type": "string"},
                        "estimation_basis": {"type": "string"},
                        "confidence": {"type": "number"},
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
                        "name", "meal_type", "amount", "amount_unit", "grams", "serving_description",
                        "estimate_min_amount", "estimate_max_amount", "estimate_min_kcal", "estimate_max_kcal",
                        "assumptions", "estimation_basis", "confidence", "nutrition",
                    ],
                },
            },
            "required": ["meal"],
        },
    },
}


def is_meal_record_intent(text: str) -> bool:
    value = (text or "").strip()
    if any(marker in value for marker in ("食材库", "素材库", "新增食材", "添加食材")):
        return False
    consumed = any(marker in value for marker in ("吃了", "喝了", "吃过", "刚吃", "刚喝"))
    explicit_log = any(marker in value for marker in (
        "记录饮食", "饮食记录", "饮食日志", "记到饮食", "记入饮食", "记一笔",
        "进行记录", "按一份记录", "按每份记录", "按照每一份", "记录一下",
    ))
    quantified = bool(re.search(r"\d+(?:\.\d+)?\s*(?:g|克|ml|毫升|份|个|只|片|碗|杯)", value, re.IGNORECASE))
    return explicit_log or (consumed and ("记录" in value or quantified))


def _meal_date(text: str) -> date:
    today = date.today()
    if "昨天" in text:
        return today - timedelta(days=1)
    if "明天" in text:
        return today + timedelta(days=1)
    full = re.search(r"(?<!\d)(20\d{2})[-年/.](\d{1,2})[-月/.](\d{1,2})日?", text)
    if full:
        try:
            return date(int(full.group(1)), int(full.group(2)), int(full.group(3)))
        except ValueError:
            return today
    month_day = re.search(r"(?<!\d)(\d{1,2})月(\d{1,2})[日号]?", text)
    if month_day:
        try:
            return date(today.year, int(month_day.group(1)), int(month_day.group(2)))
        except ValueError:
            return today
    return today


def _meal_type(text: str) -> str:
    return next((item for item in MEAL_TYPES if item in text), "加餐")


def _numeric(value: Any, default: float = 0.0) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return default


def _plan_from_existing_food(session: Session, text: str) -> dict[str, Any] | None:
    amount_match = re.search(r"(\d+(?:\.\d+)?)\s*(g|克|ml|毫升|份)", text, re.IGNORECASE)
    if not amount_match:
        return None
    amount = float(amount_match.group(1))
    raw_unit = amount_match.group(2).lower()
    unit = "ml" if raw_unit in {"ml", "毫升"} else "serving" if raw_unit == "份" else "g"
    name_text = re.sub(r".*?(?:吃了|喝了|记录|记一笔)", "", text, count=1)
    name_text = re.sub(r"\d+(?:\.\d+)?\s*(?:g|克|ml|毫升|份)", "", name_text, flags=re.IGNORECASE)
    name_text = re.sub(r"[，,。；;].*$", "", name_text).strip(" ：:，,。")
    food = estimate_food_from_name(session, name_text)
    if food is None or not food.is_active:
        return None
    nutrition, weight_g, _ = nutrition_for_amount(session, food, amount, unit, None)
    return {
        "name": food.name,
        "meal_type": _meal_type(text),
        "amount": amount,
        "amount_unit": unit,
        "grams": float(weight_g or amount),
        "serving_description": f"按食材库「{food.name}」换算",
        "estimate_min_amount": amount,
        "estimate_max_amount": amount,
        "estimate_min_kcal": float(nutrition["calories"]),
        "estimate_max_kcal": float(nutrition["calories"]),
        "assumptions": "使用食材库已确认数据。",
        "estimation_basis": f"食材库 #{food.id}",
        "confidence": 1.0,
        "food_id": food.id,
        "nutrition": {
            "calories": nutrition["calories"], "protein": nutrition["protein_g"],
            "fat": nutrition["fat_g"], "carbs": nutrition["carbs_g"],
            "fiber": nutrition["fiber_g"], "sugar": nutrition["sugar_g"],
            "sodium_mg": nutrition["sodium_mg"],
        },
    }


def _plan_from_session_candidate(candidate: dict[str, Any] | None, text: str) -> dict[str, Any] | None:
    if not candidate or candidate.get("action_type") != "create_food_item":
        return None
    payload = candidate.get("payload") if isinstance(candidate.get("payload"), dict) else {}
    name = str(payload.get("name") or "").strip()
    if not name:
        return None
    serving_g = _numeric(payload.get("serving_size_g"), 100.0) or 100.0
    is_serving_basis = payload.get("basis_unit") == "serving"
    basis_amount = _numeric(payload.get("basis_amount"), 1.0 if is_serving_basis else 100.0) or (1.0 if is_serving_basis else 100.0)
    factor = 1 / basis_amount if is_serving_basis else serving_g / basis_amount
    amount = 1.0 if is_serving_basis else serving_g
    amount_unit = "serving" if is_serving_basis else "g"
    return {
        "name": name, "meal_type": _meal_type(text), "amount": amount, "amount_unit": amount_unit, "grams": serving_g,
        "serving_description": f"当前聊天中的食材方案「{name}」；{('1' + str(payload.get('serving_label') or '份')) if is_serving_basis else f'{serving_g:g}g'}",
        "estimate_min_amount": amount, "estimate_max_amount": amount,
        "estimate_min_kcal": _numeric(payload.get("estimate_min_kcal")) * factor,
        "estimate_max_kcal": _numeric(payload.get("estimate_max_kcal")) * factor,
        "assumptions": str(payload.get("cooking_assumptions") or "按当前食材方案记录。"),
        "estimation_basis": f"当前聊天动作 #{candidate.get('action_id')}",
        "confidence": _numeric(payload.get("confidence"), 0.5),
        "food_id": payload.get("result_entity_id"),
        "nutrition": {
            "calories": _numeric(payload.get("calories_per_100g")) * factor,
            "protein": _numeric(payload.get("protein_per_100g")) * factor,
            "fat": _numeric(payload.get("fat_per_100g")) * factor,
            "carbs": _numeric(payload.get("carbs_per_100g")) * factor,
            "fiber": _numeric(payload.get("fiber_per_100g")) * factor,
            "sugar": _numeric(payload.get("sugar_per_100g")) * factor,
            "sodium_mg": _numeric(payload.get("sodium_mg_per_100g")) * factor,
        },
    }


def plan_meal_with_ai(
    session: Session,
    text: str,
    history: list[dict[str, str]],
    reference: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    api = client(session)
    if api is None:
        return None
    settings = runtime_settings(session)
    reference_text = ""
    if reference:
        reference_text = f"当前聊天内可引用的最近结构化对象：{reference}"
    try:
        parsed = structured_json_completion(
            api,
            model=settings.ai_model_name,
            response_format=MEAL_PLAN_SCHEMA,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是饮食记录结构化规划器。只提取用户本轮明确要记录的一份饮食。"
                        + NUTRITION_QUANTITY_CONTRACT +
                        "nutrition 是本次 amount 对应的总营养，不是每100g。复合餐按整份估算。"
                        "如果用户说一盆/一碗/一锅，amount 必须是1、amount_unit 必须是serving，grams 是这一整份的实际或估算可食重量。"
                        "如果用户给出复合菜配料克重，必须先逐项计算后相加；成品总重只用于密度换算，不能把每个配料按总重同比缩放。"
                        "必须给出克重、份量描述、误差范围和全部假设；不能把回答和动作使用不同数字。"
                        "不能确定对象时不要借用其他聊天或臆造旧餐食。普通食物不得输出全零营养。"
                    ),
                },
                {"role": "system", "content": reference_text or "当前聊天没有可引用的结构化对象。"},
                *history[-8:],
                {"role": "user", "content": text},
            ],
            max_tokens=900,
        )
        plan = parsed.get("meal") if isinstance(parsed, dict) else None
        if not isinstance(plan, dict):
            raise ValueError("结构化饮食方案缺失")
        log_ai_call(session, "meal_action_plan", settings.ai_model_name, True)
        return plan
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "meal_action_plan", settings.ai_model_name, False, type(exc).__name__)
        return None


def compile_meal_action(plan: dict[str, Any], text: str) -> dict[str, Any]:
    nutrition = plan.get("nutrition") if isinstance(plan.get("nutrition"), dict) else {}
    payload = {
        "meal_date": str(_meal_date(text)),
        "meal_type": str(plan.get("meal_type") or _meal_type(text)),
        "food_name": str(plan.get("name") or "").strip(),
        "amount": _numeric(plan.get("amount"), 1.0),
        "amount_unit": str(plan.get("amount_unit") or "serving"),
        "grams": _numeric(plan.get("grams")),
        "serving_description": str(plan.get("serving_description") or ""),
        "estimate_min": _numeric(plan.get("estimate_min_amount")),
        "estimate_max": _numeric(plan.get("estimate_max_amount")),
        "calories_estimate": _numeric(nutrition.get("calories")),
        "protein_g": _numeric(nutrition.get("protein")),
        "fat_g": _numeric(nutrition.get("fat")),
        "carbs_g": _numeric(nutrition.get("carbs")),
        "fiber_g": _numeric(nutrition.get("fiber")),
        "sugar_g": _numeric(nutrition.get("sugar")),
        "sodium_mg": _numeric(nutrition.get("sodium_mg")),
        "estimate_min_kcal": _numeric(plan.get("estimate_min_kcal")),
        "estimate_max_kcal": _numeric(plan.get("estimate_max_kcal")),
        "estimation_basis": str(plan.get("estimation_basis") or ""),
        "cooking_assumptions": str(plan.get("assumptions") or ""),
        "confidence": min(1.0, _numeric(plan.get("confidence"), 0.5)),
        "source_kind": "existing" if plan.get("food_id") else "ai",
    }
    if plan.get("food_id"):
        payload["food_id"] = int(plan["food_id"])
    amount_label = "1 份" if payload["amount_unit"] == "serving" and payload["amount"] == 1 else f"{payload['amount']:g} {payload['amount_unit']}"
    return {
        "module": "meals",
        "action_type": "create_meal_log",
        "title": f"记录 {amount_label}「{payload['food_name']}」",
        "payload": payload,
        "confidence": payload["confidence"],
    }


def render_meal_plan_answer(action: dict[str, Any]) -> str:
    payload = action["payload"]
    amount_label = "1 份" if payload["amount_unit"] == "serving" else f"{payload['amount']:g} {payload['amount_unit']}"
    return (
        f"已按{amount_label}整理「{payload['food_name']}」：约 {payload['calories_estimate']:g} kcal，"
        f"蛋白质 {payload['protein_g']:g}g、脂肪 {payload['fat_g']:g}g、碳水 {payload['carbs_g']:g}g。\n"
        f"估算范围 {payload['estimate_min_kcal']:g}-{payload['estimate_max_kcal']:g} kcal；"
        f"假设：{payload['cooking_assumptions'] or '无额外假设'}。\n"
        "回答和下方动作卡使用同一份数据，请核对后确认一次写入饮食日志。"
    )


def validate_meal_action_payload(session: Session, payload: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    def add(field: str, message: str) -> None:
        errors.append({"field": field, "message": message})

    name = str(payload.get("food_name") or "").strip()
    if name in MEAL_PLACEHOLDERS:
        add("food_name", "请填写明确的食物名称，不能使用‘这个’等占位词")
    try:
        date.fromisoformat(str(payload.get("meal_date") or ""))
    except ValueError:
        add("meal_date", "日期格式必须为 YYYY-MM-DD")
    if payload.get("meal_type") not in MEAL_TYPES:
        add("meal_type", "请选择有效餐次")
    if payload.get("amount_unit") not in MEAL_UNITS:
        add("amount_unit", "单位只能是 g、ml 或 serving")
    for field in ("amount", "grams"):
        try:
            if float(payload.get(field)) <= 0:
                raise ValueError
        except (TypeError, ValueError):
            add(field, "数量和估算克重必须大于0")
    food: FoodItem | None = None
    if payload.get("food_id"):
        food = session.get(FoodItem, int(payload["food_id"]))
    if food is None:
        values: dict[str, float] = {}
        for field in ("calories_estimate", "protein_g", "fat_g", "carbs_g"):
            try:
                values[field] = float(payload[field])
                if values[field] < 0:
                    add(field, "营养值不能为负数")
            except (KeyError, TypeError, ValueError):
                add(field, "缺少可执行的营养快照")
        calories = values.get("calories_estimate", 0)
        macro_kcal = values.get("protein_g", 0) * 4 + values.get("fat_g", 0) * 9 + values.get("carbs_g", 0) * 4
        if calories <= 0 or not any(values.get(field, 0) > 0 for field in ("protein_g", "fat_g", "carbs_g")):
            add("calories_estimate", "普通餐食必须有热量且至少一项宏量营养大于0")
        elif macro_kcal > 0 and abs(calories - macro_kcal) / calories > 0.35:
            add("calories_estimate", "热量与三大营养素推算值差异过大")
    try:
        minimum = float(payload.get("estimate_min_kcal"))
        maximum = float(payload.get("estimate_max_kcal"))
        calories = float(payload.get("calories_estimate") or 0)
        if minimum > maximum or not minimum <= calories <= maximum:
            add("estimate_min_kcal", "热量中心值必须位于正确排序的估算区间内")
    except (TypeError, ValueError):
        add("estimate_min_kcal", "必须提供完整的热量估算区间")
    return errors


def plan_text_meal_request(
    session: Session,
    profile: Profile,
    text: str,
    history: list[dict[str, str]],
    *,
    session_id: int | None = None,
    force_ai: bool = False,
) -> dict[str, Any] | None:
    if not is_meal_record_intent(text):
        return None
    reference = latest_session_action_candidate(session, profile_id=profile.id, session_id=session_id)
    local_plan = _plan_from_session_candidate(reference, text) or _plan_from_existing_food(session, text)
    plan = plan_meal_with_ai(session, text, history, reference) if force_ai else (
        local_plan or plan_meal_with_ai(session, text, history, reference)
    )
    if plan is None:
        return {
            "actions": [],
            "answer": "我能确认你想记录饮食，但还没有可执行的完整食物、份量和营养数据。请补充食物名称与克重，或稍后重试 AI 估算。",
            "mode": "clarification",
            "notice": "未生成残缺饮食动作",
        }
    action = compile_meal_action(plan, text)
    errors = validate_meal_action_payload(session, action["payload"])
    if errors:
        return {
            "actions": [],
            "answer": "这份饮食估算没有通过服务端一致性校验，请补充更明确的份量或营养信息后重试。",
            "mode": "clarification",
            "notice": "；".join(item["message"] for item in errors[:3]),
        }
    return {"actions": [action], "answer": render_meal_plan_answer(action), "mode": "structured_meal", "notice": ""}
