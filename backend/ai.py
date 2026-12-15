import base64
import json
import math
import re
import time
from datetime import date
from pathlib import Path
from typing import Any

from openai import OpenAI
from PIL import Image, ImageOps
from sqlmodel import Session, select

from .config import get_settings
from .models import AICallLog, AIProviderConfig, AppSetting
from .secret_store import get_api_key, get_config_api_key


NUTRITION_QUANTITY_CONTRACT = (
    "营养数量契约：必须把对象、数量、单位、营养基准和实际重量分开表达。"
    "‘每100g’只表示100g可食部分；‘一份/一碗/一盆/一锅/整盘’表示一个实际份量，不能继续标成每100g。"
    "复合菜先按每种配料的实际可食克重分别计算营养贡献，再求整批总营养；成品总重只用于把整批总营养换算成每100g，不能反过来平均篡改配料克重。"
    "如果用户说整批600g，则每100g营养=整批总营养÷600×100；如果用户说按一盆算，则一盆营养=整批总营养÷实际盆数。"
    "用户最新一条修正优先于历史描述和旧动作；修正单位或份数时，所有依赖的热量和营养必须一起重算，禁止只改标签。"
    "名称只能是食物名称，不能把‘改成一盆’等指令写进名称。没有明确事实时必须标注估算或要求补充，不能假装精确。"
)

PERSONAL_NUTRITION_REPORTING_CONTRACT = (
    "个人营养汇报契约：回答首页、食材营养、饮食日志或‘今天还应吃多少’时，不得只给百分比或供能占比。"
    "必须优先使用当前成员上下文中的具体数值，按‘已摄入 / 今日个人目标 / 还可摄入或已超出’表达，并带 kcal、g、mg 等单位。"
    "热量、蛋白质和膳食纤维的剩余量必须用目标减已摄入计算；结果为负时写明超出多少，不能显示成还可摄入。"
    "不同成员必须使用各自档案计算出的目标，不能复用其他人的值。"
    "上下文没有某营养素的个人目标时，只能报告实际摄入并明确‘尚未设置个人目标’，不得临时编造一个精确目标。"
)


FOOD_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "food_photo_result",
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "items": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "food_name": {"type": "string"},
                            "amount_estimate": {"type": "number"},
                            "amount_min": {"type": "number"},
                            "amount_max": {"type": "number"},
                            "amount_unit": {"type": "string", "enum": ["g", "ml"]},
                            "grams_estimate": {"type": "number"},
                            "grams_min": {"type": "number"},
                            "grams_max": {"type": "number"},
                            "confidence": {"type": "number"},
                            "estimation_basis": {"type": "string"},
                            "reference_detected": {"type": "boolean"},
                            "advice": {"type": "string"},
                            "category": {"type": "string"},
                            "ingredients_estimate": {"type": "string"},
                            "preparation_estimate": {"type": "string"},
                            "calories_estimate": {"type": "number"},
                            "calories_min": {"type": "number"},
                            "calories_max": {"type": "number"},
                            "protein_g": {"type": "number"},
                            "fat_g": {"type": "number"},
                            "carbs_g": {"type": "number"},
                            "fiber_g": {"type": "number"},
                            "sugar_g": {"type": "number"},
                            "sodium_mg": {"type": "number"},
                        },
                        "required": [
                            "food_name", "amount_estimate", "amount_min", "amount_max", "amount_unit",
                            "grams_estimate", "grams_min", "grams_max", "confidence", "estimation_basis",
                            "reference_detected", "advice", "category", "ingredients_estimate",
                            "preparation_estimate", "calories_estimate", "calories_min", "calories_max",
                            "protein_g", "fat_g", "carbs_g", "fiber_g", "sugar_g", "sodium_mg",
                        ],
                    },
                }
            },
            "required": ["items"],
        },
    },
}

MEAL_JSON_CONTRACT = (
    '只允许返回 JSON 对象，顶层只能是 {"items": [...]}。每个 item 必须使用这些英文键：'
    'food_name, amount_estimate, amount_min, amount_max, amount_unit, grams_estimate, grams_min, grams_max, '
    'confidence, estimation_basis, reference_detected, advice, category, ingredients_estimate, '
    'preparation_estimate, calories_estimate, calories_min, calories_max, protein_g, fat_g, carbs_g, '
    'fiber_g, sugar_g, sodium_mg。禁止改成中文键，禁止另造 foods、餐食、portion_estimate 等结构。'
    '字段名必须英文，但 food_name、category、ingredients_estimate、preparation_estimate、estimation_basis、advice 的值必须用中文。'
    'category 只能是：主食谷薯、肉禽、蛋类、水产海鲜、奶及奶制品、豆类及豆制品、蔬菜、水果、坚果种子、油脂与调味品、饮料、零食甜品、混合菜肴、营养补充品、待分类。'
)

SCALE_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "mi_scale_result",
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "log_date": {"type": ["string", "null"]},
                "weight_kg": {"type": ["number", "null"]},
                "bmi": {"type": ["number", "null"]},
                "body_fat_percent": {"type": ["number", "null"]},
                "muscle_kg": {"type": ["number", "null"]},
                "muscle_rate_percent": {"type": ["number", "null"]},
                "water_percent": {"type": ["number", "null"]},
                "basal_metabolism": {"type": ["number", "null"]},
                "visceral_fat": {"type": ["number", "null"]},
                "bone_mass_kg": {"type": ["number", "null"]},
                "protein_percent": {"type": ["number", "null"]},
                "body_age": {"type": ["number", "null"]},
                "confidence": {"type": "number"},
                "note": {"type": "string"},
                "extra": {"type": "object"},
            },
            "required": [
                "log_date",
                "weight_kg",
                "bmi",
                "body_fat_percent",
                "muscle_kg",
                "muscle_rate_percent",
                "water_percent",
                "basal_metabolism",
                "visceral_fat",
                "bone_mass_kg",
                "protein_percent",
                "body_age",
                "confidence",
                "note",
                "extra",
            ],
        },
    },
}

FOOD_LABEL_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "food_label_result",
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "name": {"type": "string"},
                "brand": {"type": "string"},
                "spec": {"type": "string"},
                "barcode": {"type": "string"},
                "category": {"type": "string"},
                "tags": {"type": "string"},
                "ingredients_text": {"type": "string"},
                "nutrition_text": {"type": "string"},
                "serving_size_g": {"type": ["number", "null"]},
                "calories_per_100g": {"type": "number"},
                "raw_energy_value": {"type": ["number", "null"]},
                "raw_energy_unit": {"type": "string"},
                "raw_energy_basis_amount": {"type": "number"},
                "raw_energy_basis_unit": {"type": "string"},
                "protein_per_100g": {"type": "number"},
                "fat_per_100g": {"type": "number"},
                "carbs_per_100g": {"type": "number"},
                "fiber_per_100g": {"type": "number"},
                "sugar_per_100g": {"type": "number"},
                "sodium_mg_per_100g": {"type": "number"},
                "potassium_mg_per_100g": {"type": "number"},
                "calcium_mg_per_100g": {"type": "number"},
                "iron_mg_per_100g": {"type": "number"},
                "vitamin_a_mcg_per_100g": {"type": "number"},
                "vitamin_c_mg_per_100g": {"type": "number"},
                "vitamin_d_mcg_per_100g": {"type": "number"},
                "vitamin_b12_mcg_per_100g": {"type": "number"},
                "confidence": {"type": "number"},
                "note": {"type": "string"},
            },
            "required": [
                "name",
                "brand",
                "spec",
                "barcode",
                "category",
                "tags",
                "ingredients_text",
                "nutrition_text",
                "serving_size_g",
                "calories_per_100g",
                "raw_energy_value",
                "raw_energy_unit",
                "raw_energy_basis_amount",
                "raw_energy_basis_unit",
                "protein_per_100g",
                "fat_per_100g",
                "carbs_per_100g",
                "fiber_per_100g",
                "sugar_per_100g",
                "sodium_mg_per_100g",
                "potassium_mg_per_100g",
                "calcium_mg_per_100g",
                "iron_mg_per_100g",
                "vitamin_a_mcg_per_100g",
                "vitamin_c_mg_per_100g",
                "vitamin_d_mcg_per_100g",
                "vitamin_b12_mcg_per_100g",
                "confidence",
                "note",
            ],
        },
    },
}

FOOD_LABEL_CORE_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "food_label_core_ocr",
        "schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "name": {"type": "string"},
                "brand": {"type": "string"},
                "spec": {"type": "string"},
                "barcode": {"type": "string"},
                "category": {"type": "string"},
                "tags": {"type": "string"},
                "ingredients_text": {"type": "string"},
                "nutrition_text": {"type": "string"},
                "basis_amount": {"type": "number"},
                "basis_unit": {"type": "string", "enum": ["g", "ml", "serving"]},
                "energy_value": {"type": ["number", "null"]},
                "energy_unit": {"type": "string", "enum": ["kJ", "kcal"]},
                "protein_g": {"type": ["number", "null"]},
                "fat_g": {"type": ["number", "null"]},
                "carbs_g": {"type": ["number", "null"]},
                "fiber_g": {"type": ["number", "null"]},
                "sugar_g": {"type": ["number", "null"]},
                "sodium_mg": {"type": ["number", "null"]},
                "calcium_mg": {"type": ["number", "null"]},
                "confidence": {"type": "number"},
                "note": {"type": "string"},
            },
            "required": [
                "name", "brand", "spec", "barcode", "category", "tags", "ingredients_text", "nutrition_text",
                "basis_amount", "basis_unit", "energy_value", "energy_unit", "protein_g", "fat_g", "carbs_g",
                "fiber_g", "sugar_g", "sodium_mg", "calcium_mg", "confidence", "note",
            ],
        },
    },
}

EXTENDED_LABEL_FIELDS = {
    "added_sugar_per_100g": "added_sugar_g",
    "water_ml_per_100g": "water_ml",
    "potassium_mg_per_100g": "potassium_mg",
    "iron_mg_per_100g": "iron_mg",
    "magnesium_mg_per_100g": "magnesium_mg",
    "zinc_mg_per_100g": "zinc_mg",
    "selenium_mcg_per_100g": "selenium_mcg",
    "iodine_mcg_per_100g": "iodine_mcg",
    "phosphorus_mg_per_100g": "phosphorus_mg",
    "vitamin_a_mcg_per_100g": "vitamin_a_mcg",
    "vitamin_b1_mg_per_100g": "vitamin_b1_mg",
    "vitamin_b2_mg_per_100g": "vitamin_b2_mg",
    "vitamin_b3_mg_per_100g": "vitamin_b3_mg",
    "vitamin_b5_mg_per_100g": "vitamin_b5_mg",
    "vitamin_b6_mg_per_100g": "vitamin_b6_mg",
    "biotin_mcg_per_100g": "biotin_mcg",
    "folate_mcg_per_100g": "folate_mcg",
    "vitamin_c_mg_per_100g": "vitamin_c_mg",
    "vitamin_d_mcg_per_100g": "vitamin_d_mcg",
    "vitamin_e_mg_per_100g": "vitamin_e_mg",
    "vitamin_k_mcg_per_100g": "vitamin_k_mcg",
    "vitamin_b12_mcg_per_100g": "vitamin_b12_mcg",
    "linoleic_acid_g_per_100g": "linoleic_acid_g",
    "alpha_linolenic_acid_g_per_100g": "alpha_linolenic_acid_g",
    "epa_dha_mg_per_100g": "epa_dha_mg",
}
for _input_key in EXTENDED_LABEL_FIELDS.values():
    FOOD_LABEL_CORE_SCHEMA["json_schema"]["schema"]["properties"][_input_key] = {"type": ["number", "null"]}
    FOOD_LABEL_CORE_SCHEMA["json_schema"]["schema"]["required"].append(_input_key)
for _output_key in EXTENDED_LABEL_FIELDS:
    if _output_key not in FOOD_LABEL_SCHEMA["json_schema"]["schema"]["properties"]:
        FOOD_LABEL_SCHEMA["json_schema"]["schema"]["properties"][_output_key] = {"type": "number"}
        FOOD_LABEL_SCHEMA["json_schema"]["schema"]["required"].append(_output_key)


def _required_object(properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
    }


_MEAL_ITEM_SCHEMA = FOOD_SCHEMA["json_schema"]["schema"]["properties"]["items"]["items"]
_BATCH_MEAL_ITEM_PROPERTIES = {
    **_MEAL_ITEM_SCHEMA["properties"],
    "calories_estimate": {"type": "number"},
    "protein_g": {"type": "number"},
    "fat_g": {"type": "number"},
    "carbs_g": {"type": "number"},
}
_LABEL_PROPERTIES = FOOD_LABEL_SCHEMA["json_schema"]["schema"]["properties"]
_SCALE_PROPERTIES = SCALE_SCHEMA["json_schema"]["schema"]["properties"]

IMAGE_BATCH_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "fat_loss_image_batch",
        "schema": _required_object({
            "evidence_types": {
                "type": "array",
                "items": {"type": "string", "enum": ["meal", "food_label", "scale", "exercise", "unknown"]},
            },
            "food_label": _required_object({"present": {"type": "boolean"}, **_LABEL_PROPERTIES}),
            "meal": _required_object({
                "present": {"type": "boolean"},
                "meal_type": {"type": "string", "enum": ["早餐", "午餐", "晚餐", "加餐", "夜宵"]},
                "items": {"type": "array", "items": _required_object(_BATCH_MEAL_ITEM_PROPERTIES)},
            }),
            "scale": _required_object({"present": {"type": "boolean"}, **_SCALE_PROPERTIES}),
            "workout": _required_object({
                "present": {"type": "boolean"},
                "log_date": {"type": ["string", "null"]},
                "workout_type": {"type": "string"},
                "duration_minutes": {"type": ["number", "null"]},
                "intensity": {"type": "string", "enum": ["低", "中等", "高", "未知"]},
                "confidence": {"type": "number"},
                "note": {"type": "string"},
            }),
            "confidence": {"type": "number"},
            "note": {"type": "string"},
        }),
    },
}

IMAGE_CLASSIFICATION_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "image_batch_classification",
        "schema": _required_object({
            "images": {
                "type": "array",
                "items": _required_object({
                    "index": {"type": "integer"},
                    "evidence_types": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["meal", "food_label", "scale", "exercise", "unknown"]},
                    },
                }),
            },
            "confidence": {"type": "number"},
            "note": {"type": "string"},
        }),
    },
}


def runtime_settings(session: Session):
    settings = get_settings()
    active = session.exec(select(AIProviderConfig).where(AIProviderConfig.is_active == True)).first()  # noqa: E712
    if active and active.id:
        return settings.model_copy(update={
            "openai_api_key": get_config_api_key(active.id),
            "openai_base_url": active.base_url,
            "ai_model_name": active.text_model,
            "ai_vision_model_name": active.vision_model,
            "ai_timeout_seconds": active.timeout_seconds,
        })
    rows = session.exec(select(AppSetting)).all()
    values = {row.key: row.value for row in rows}
    key = get_api_key() or settings.openai_api_key
    return settings.model_copy(update={
        "openai_api_key": key,
        "openai_base_url": values.get("ai_base_url", settings.openai_base_url),
        "ai_model_name": values.get("ai_text_model", settings.ai_model_name),
        "ai_vision_model_name": values.get("ai_vision_model", settings.ai_vision_model_name),
        "ai_timeout_seconds": int(values.get("ai_timeout_seconds", settings.ai_timeout_seconds)),
    })


VISION_TIMEOUT_FLOOR_SECONDS = 90
VISION_MAX_RETRIES = 0
VISION_GATEWAY_RETRIES = 2
VISION_BATCH_MAX_IMAGES = 3
VISION_BATCH_MAX_ENCODED_BYTES = 360 * 1024


def client(session: Session, *, timeout_seconds: int | None = None, max_retries: int = 0) -> OpenAI | None:
    settings = runtime_settings(session)
    if not settings.openai_api_key:
        return None
    return OpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        timeout=timeout_seconds or settings.ai_timeout_seconds,
        max_retries=max_retries,
    )


def vision_client(session: Session) -> OpenAI | None:
    """Use a larger budget for real photos without SDK retries that can double a slow proxy timeout."""
    settings = runtime_settings(session)
    return client(
        session,
        timeout_seconds=max(settings.ai_timeout_seconds, VISION_TIMEOUT_FLOOR_SECONDS),
        max_retries=VISION_MAX_RETRIES,
    )


def log_ai_call(session: Session, purpose: str, model: str, success: bool, error: str = "", details: dict[str, Any] | None = None) -> None:
    summary = error
    if details:
        detail_text = json.dumps(details, ensure_ascii=False, separators=(",", ":"))
        summary = f"{summary} | {detail_text}".strip(" |").strip()
    session.add(AICallLog(purpose=purpose, model=model, success=success, error_summary=summary[:300]))
    session.commit()


def _completion_content(response: Any) -> str | None:
    choices = getattr(response, "choices", None)
    if not choices:
        return None
    choice = choices[0]
    message_content = getattr(getattr(choice, "message", None), "content", None)
    if isinstance(message_content, str) and message_content.strip():
        return message_content
    delta_content = getattr(getattr(choice, "delta", None), "content", None)
    if isinstance(delta_content, str) and delta_content:
        return delta_content
    return None


def chat_completion_content(api: OpenAI, **kwargs: Any) -> str:
    chunks: list[str] = []
    stream = api.chat.completions.create(**kwargs, stream=True)
    for chunk in stream:
        part = _completion_content(chunk)
        if part:
            chunks.append(part)
    content = "".join(chunks)
    if content.strip():
        return content
    raise ValueError("流式接口未返回有效的 choices[0].delta.content；未自动发起第二次请求")


def _structured_output_unsupported(error: Exception) -> bool:
    text = str(error).lower()
    return any(marker in text for marker in [
        "response_format", "json_schema", "structured output", "unsupported parameter",
        "unknown parameter", "invalid parameter", "status code: 400", "error code: 400",
    ])


def structured_completion_content(api: OpenAI, *, response_format: dict[str, Any], **kwargs: Any) -> str:
    """Prefer strict schemas, but support OpenAI-compatible providers with only JSON mode."""
    try:
        return chat_completion_content(api, response_format=response_format, **kwargs)
    except Exception as exc:
        if not _structured_output_unsupported(exc):
            raise
        try:
            return chat_completion_content(api, response_format={"type": "json_object"}, **kwargs)
        except Exception as json_exc:
            if not _structured_output_unsupported(json_exc):
                raise
        messages = list(kwargs.get("messages") or [])
        messages.insert(0, {
            "role": "system",
            "content": "当前接口不支持 response_format。你必须只输出一个合法 JSON 对象，不要使用 Markdown 代码块。",
        })
        plain_kwargs = {**kwargs, "messages": messages}
        return chat_completion_content(api, **plain_kwargs)


def _retryable_gateway_error(error: Exception) -> bool:
    """Retry only short-lived upstream failures, never auth/schema/user errors."""
    text = str(error).lower()
    return any(marker in text for marker in [
        "error code: 502", "status code: 502", "status': 502", 'status": 502', "bad gateway",
        "error code: 503", "status code: 503", "status': 503", 'status": 503', "service unavailable",
        "error code: 504", "status code: 504", "status': 504", 'status": 504', "gateway timeout",
    ])


def parse_json_content(content: str) -> Any:
    """Parse JSON-mode responses that may still be wrapped in prose or Markdown fences."""
    text = (content or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, count=1, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text, count=1)
    starts = [index for index in (text.find("{"), text.find("[")) if index >= 0]
    if starts:
        start = min(starts)
        end = max(text.rfind("}"), text.rfind("]"))
        if end >= start:
            text = text[start:end + 1]
    if not text:
        raise ValueError("AI 返回了空的 JSON 内容")
    return json.loads(text)


def structured_json_completion(api: OpenAI, *, response_format: dict[str, Any], **kwargs: Any) -> Any:
    """Return parsed JSON and retry once only when the provider emitted malformed/empty JSON."""
    content = structured_completion_content(api, response_format=response_format, **kwargs)
    try:
        return parse_json_content(content)
    except (ValueError, json.JSONDecodeError):
        messages = list(kwargs.get("messages") or [])
        messages.insert(0, {"role": "system", "content": "上一次输出无法解析。只输出一个完整合法的 JSON 对象，不要 Markdown。"})
        retry_kwargs = {**kwargs, "messages": messages}
        retry_content = structured_completion_content(api, response_format={"type": "json_object"}, **retry_kwargs)
        return parse_json_content(retry_content)


def image_data_urls(
    image_path: str,
    max_height: int = 1800,
    overlap: int = 120,
    max_dimension: int = 1600,
) -> list[str]:
    path = Path(image_path)
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        width, height = image.size
        is_long_screenshot = height / max(1, width) > 3.2

        if not is_long_screenshot:
            image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            import io

            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=86, optimize=True)
            encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
            return [f"data:image/jpeg;base64,{encoded}"]

        if width > max_dimension:
            scale = max_dimension / width
            image = image.resize((max_dimension, max(1, round(height * scale))), Image.Resampling.LANCZOS)
            width, height = image.size

        step = max_height - overlap
        parts: list[str] = []
        for index in range(math.ceil(height / step)):
            top = index * step
            bottom = min(height, top + max_height)
            if top >= height:
                break
            crop = image.crop((0, top, width, bottom))
            import io

            buffer = io.BytesIO()
            crop.save(buffer, format="JPEG", quality=88, optimize=True)
            parts.append(f"data:image/jpeg;base64,{base64.b64encode(buffer.getvalue()).decode('utf-8')}")
        return parts


def image_content_parts(image_path: str, lead_text: str) -> list[dict[str, Any]]:
    parts: list[dict[str, Any]] = [{"type": "text", "text": lead_text}]
    urls = image_data_urls(image_path)
    if len(urls) > 1:
        parts.append({"type": "text", "text": f"这是一张长截图，已按从上到下切成 {len(urls)} 段；请合并同一份截图里的字段，不要重复计算。"})
    for index, url in enumerate(urls, start=1):
        label = f"长截图第 {index} 段" if len(urls) > 1 else "图片"
        parts.append({"type": "text", "text": label})
        parts.append({"type": "image_url", "image_url": {"url": url, "detail": "high"}})
    return parts


def image_url_batches(image_path: str) -> list[list[str]]:
    """Group normalized image chunks by both count and encoded payload size."""
    urls = image_data_urls(image_path)
    batches: list[list[str]] = []
    current: list[str] = []
    current_bytes = 0
    for url in urls:
        encoded_bytes = len(url.encode("ascii"))
        over_count = len(current) >= VISION_BATCH_MAX_IMAGES
        over_budget = bool(current) and current_bytes + encoded_bytes > VISION_BATCH_MAX_ENCODED_BYTES
        if over_count or over_budget:
            batches.append(current)
            current = []
            current_bytes = 0
        current.append(url)
        current_bytes += encoded_bytes
    if current:
        batches.append(current)
    return batches


def _number_midpoint(value: Any, default: float = 0) -> float:
    if isinstance(value, (list, tuple)) and value:
        numbers = [float(item) for item in value if isinstance(item, (int, float))]
        return sum(numbers) / len(numbers) if numbers else default
    if isinstance(value, dict):
        low = value.get("min")
        high = value.get("max")
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            return (float(low) + float(high)) / 2
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _number_bounds(value: Any, fallback: float) -> tuple[float, float]:
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return _number_midpoint(value[0], fallback), _number_midpoint(value[1], fallback)
    if isinstance(value, dict):
        return _number_midpoint(value.get("min"), fallback), _number_midpoint(value.get("max"), fallback)
    return fallback, fallback


def normalize_food_result(raw: Any) -> dict[str, Any]:
    """Accept both our canonical schema and useful richer JSON returned by compatible vision APIs."""
    def find_food_items(value: Any, depth: int = 0) -> list[Any] | None:
        if depth > 5:
            return None
        if isinstance(value, list):
            if any(isinstance(item, dict) and any(key in item for key in ("food_name", "name", "estimated_amount", "portion_estimate")) for item in value):
                return value
            for item in value:
                found = find_food_items(item, depth + 1)
                if found is not None:
                    return found
        elif isinstance(value, dict):
            if any(key in value for key in ("food_name", "name")) and any(key in value for key in ("amount_estimate", "estimated_amount", "portion_estimate", "nutrition_estimate", "nutrition_estimate_for_this_portion")):
                return [value]
            for key in ("items", "foods", "food_items", "meal_items", "dishes", "meal", "result", "data"):
                if key in value:
                    found = find_food_items(value[key], depth + 1)
                    if found is not None:
                        return found
            for nested in value.values():
                found = find_food_items(nested, depth + 1)
                if found is not None:
                    return found
        return None

    if isinstance(raw, list):
        raw = {"items": raw}
    if not isinstance(raw, dict):
        return fallback_food_result("AI 返回的餐食结果不是 JSON 对象")
    source_items = find_food_items(raw)
    if not isinstance(source_items, list):
        return fallback_food_result("AI 返回的餐食结果缺少 items/foods")

    normalized: list[dict[str, Any]] = []
    for source in source_items:
        if not isinstance(source, dict):
            continue
        amount_source = source.get("estimated_amount") if isinstance(source.get("estimated_amount"), dict) else source.get("portion_estimate") if isinstance(source.get("portion_estimate"), dict) else {}
        is_liquid = any(key in amount_source for key in ("volume_min", "volume_max", "volume_unit", "amount_ml_range"))
        unit = str(source.get("amount_unit") or amount_source.get("volume_unit") or amount_source.get("unit") or ("ml" if is_liquid else "g"))
        if unit not in {"g", "ml"}:
            unit = "ml" if is_liquid else "g"
        amount_range = amount_source.get("amount_ml_range") if is_liquid else amount_source.get("edible_amount_g_range") or amount_source.get("amount_g_range")
        range_low, range_high = _number_bounds(amount_range, 0)
        low = _number_midpoint(source.get("amount_min", amount_source.get("volume_min", amount_source.get("edible_min", amount_source.get("min", range_low)))), 0)
        high = _number_midpoint(source.get("amount_max", amount_source.get("volume_max", amount_source.get("edible_max", amount_source.get("max", range_high)))), low)
        estimate = _number_midpoint(source.get("amount_estimate"), (low + high) / 2 if high else low)
        weight_range = amount_source.get("estimated_weight_g_range") or amount_source.get("edible_amount_g_range") or amount_source.get("amount_g_range")
        weight_low, weight_high = _number_bounds(weight_range, 0)
        grams_low = _number_midpoint(
            source.get("grams_min", amount_source.get("nutrition_weight_min", amount_source.get("edible_min", amount_source.get("min", weight_low)))),
            low,
        )
        grams_high = _number_midpoint(
            source.get("grams_max", amount_source.get("nutrition_weight_max", amount_source.get("edible_max", amount_source.get("max", weight_high)))),
            high,
        )
        grams_estimate = _number_midpoint(source.get("grams_estimate"), (grams_low + grams_high) / 2 if grams_high else estimate)
        nutrition = source.get("nutrition_estimate") if isinstance(source.get("nutrition_estimate"), dict) else source.get("nutrition_estimate_for_this_portion") if isinstance(source.get("nutrition_estimate_for_this_portion"), dict) else {}
        calorie_range = nutrition.get("calories_kcal_range")
        calories = _number_midpoint(source.get("calories_estimate"), _number_midpoint(calorie_range))
        calories_min, calories_max = _number_bounds(
            [source.get("calories_min"), source.get("calories_max")]
            if source.get("calories_min") is not None and source.get("calories_max") is not None
            else calorie_range,
            calories,
        )
        macro_keys = {
            "protein_g": "protein_g_range",
            "fat_g": "fat_g_range",
            "carbs_g": "carbohydrates_g_range" if "carbohydrates_g_range" in nutrition else "carbs_g_range",
            "fiber_g": "fiber_g_range",
            "sugar_g": "sugar_g_range",
            "sodium_mg": "sodium_mg_range",
        }
        macros = {key: _number_midpoint(source.get(key), _number_midpoint(nutrition.get(range_key))) for key, range_key in macro_keys.items()}
        food_name = str(source.get("food_name") or source.get("name") or "待确认食物").strip()
        visible_state = str(source.get("visible_state") or amount_source.get("notes") or "").strip()
        raw_ingredients = source.get("ingredients_estimate") or source.get("visible_ingredients") or ""
        ingredients = "、".join(str(item).strip() for item in raw_ingredients if str(item).strip()) if isinstance(raw_ingredients, list) else str(raw_ingredients).strip()
        if not ingredients and food_name != "待确认食物":
            ingredients = "、".join(part for part in [food_name, visible_state] if part)
        normalized.append({
            "food_name": food_name,
            "amount_estimate": round(estimate, 1),
            "amount_min": round(low or estimate * 0.7, 1),
            "amount_max": round(high or estimate * 1.3, 1),
            "amount_unit": unit,
            "grams_estimate": round(grams_estimate or estimate, 1),
            "grams_min": round(grams_low or low or estimate * 0.7, 1),
            "grams_max": round(grams_high or high or estimate * 1.3, 1),
            "confidence": max(0, min(1, _number_midpoint(source.get("confidence", amount_source.get("confidence")), 0.35))),
            "estimation_basis": str(source.get("estimation_basis") or visible_state or "根据餐盒、容器和可见体积估算"),
            "reference_detected": bool(source.get("reference_detected", True)),
            "advice": str(source.get("advice") or "照片估算存在误差，请在确认前核对。"),
            "category": str(source.get("category") or "混合菜肴"),
            "ingredients_estimate": ingredients,
            "preparation_estimate": str(source.get("preparation_estimate") or source.get("cooking_method") or visible_state),
            "calories_estimate": round(calories, 1),
            "calories_min": round(calories_min, 1),
            "calories_max": round(calories_max, 1),
            **{key: round(value, 1) for key, value in macros.items()},
        })
    return {"items": normalized}


def analyze_food_photo(session: Session, image_path: str) -> dict[str, Any]:
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        log_ai_call(session, "photo_analysis", settings.ai_vision_model_name, False, "OPENAI_API_KEY missing")
        return fallback_food_result()

    try:
        result = structured_json_completion(
            api,
            model=settings.ai_vision_model_name,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是谨慎的私人减脂记餐助手。只识别图片中能看见的食物。"
                        "照片无法精确判断克重，所以必须给估算区间和置信度。"
                        "固体用 g，饮料、汤、粥和酱料优先用 ml；液体同时估算用于营养换算的克重。"
                        "结合碗盘杯尺寸、包装规格、手掌或餐具等可见参照物说明估算依据；没有参照物时降低置信度。"
                        "每个食物都要给本次份量的热量、蛋白质、脂肪、碳水、纤维、糖和钠估算。"
                        "还要填写食物类别、目测配料和烹饪方式；饮料需估算容量、营养换算克重及可见或合理推断的配料，"
                        "无法从照片确认的配料必须明确写成‘可能含有’，不要伪装成包装配料表。"
                        "不要编造看不见的食物，不确定就降低置信度，但仍要给有依据的估算区间。"
                        + MEAL_JSON_CONTRACT
                    ),
                },
                {
                    "role": "user",
                    "content": image_content_parts(image_path, "识别这张餐食照片，输出 JSON。"),
                },
            ],
            response_format=FOOD_SCHEMA,
        )
        result = normalize_food_result(result)
        log_ai_call(session, "photo_analysis", settings.ai_vision_model_name, True)
        return result
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "photo_analysis", settings.ai_vision_model_name, False, str(exc))
        return fallback_food_result(str(exc))


def analyze_food_photos(session: Session, image_paths: list[str]) -> dict[str, Any]:
    if len(image_paths) == 1:
        return analyze_food_photo(session, image_paths[0])
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        log_ai_call(session, "multi_photo_analysis", settings.ai_vision_model_name, False, "OPENAI_API_KEY missing")
        return fallback_food_result()
    try:
        content: list[dict[str, Any]] = [{
            "type": "text",
            "text": (
                "这些图片默认是同一份食材或同一餐的多个角度。合并证据后只输出一组去重食物，"
                "不要因为同一食物出现在多张图中就重复计数。照片不能精确确定克重或容量，必须给区间。"
                "固体用 g，液体用 ml，并说明使用了哪些容器、包装、手掌或餐具参照；没有参照时降低置信度。"
                "每项都必须估算本次份量的热量、蛋白质、脂肪、碳水、纤维、糖、钠、配料和烹饪方式；"
                "饮料要同时给容量与营养换算克重，推测配料必须标明‘可能含有’。"
            ),
        }]
        for index, path in enumerate(image_paths, start=1):
            content.extend(image_content_parts(path, f"同组第 {index} 张图片"))
        result = structured_json_completion(
            api,
            model=settings.ai_vision_model_name,
            messages=[
                {"role": "system", "content": "你是谨慎的多角度餐食识别助手，只输出可见食物并去重。" + MEAL_JSON_CONTRACT},
                {"role": "user", "content": content},
            ],
            response_format=FOOD_SCHEMA,
        )
        result = normalize_food_result(result)
        log_ai_call(session, "multi_photo_analysis", settings.ai_vision_model_name, True)
        return result
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "multi_photo_analysis", settings.ai_vision_model_name, False, str(exc))
        return fallback_food_result(str(exc))


def fallback_food_result(error: str = "") -> dict[str, Any]:
    safe_summary = summarize_ai_error(error)
    return {
        "items": [
            {
                "food_name": "待确认食物",
                "amount_estimate": 100,
                "amount_min": 50,
                "amount_max": 180,
                "amount_unit": "g",
                "grams_estimate": 100,
                "grams_min": 50,
                "grams_max": 180,
                "confidence": 0.2,
                "estimation_basis": "图片识别不可用，未使用视觉参照物",
                "reference_detected": False,
                "advice": f"AI 暂不可用或识别失败，请手动改成真实食物和克重后再保存。{(' ' + safe_summary) if safe_summary else ''}",
            }
        ]
    }


SCALE_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "weight_kg": ("weight_kg", "weight"),
    "bmi": ("bmi",),
    "body_fat_percent": ("body_fat_percent", "body_fat_percentage", "body_fat_rate"),
    "muscle_kg": ("muscle_kg", "muscle_mass_kg"),
    "muscle_rate_percent": ("muscle_rate_percent", "muscle_percentage", "muscle_percent", "muscle_rate"),
    "water_percent": ("water_percent", "body_water_percentage", "water_percentage"),
    "basal_metabolism": ("basal_metabolism", "basal_metabolic_rate_kcal", "bmr_kcal"),
    "visceral_fat": ("visceral_fat", "visceral_fat_level"),
    "bone_mass_kg": ("bone_mass_kg", "bone_salt_mass_kg"),
    "protein_percent": ("protein_percent", "protein_percentage"),
    "body_age": ("body_age", "body_age_years"),
}

SCALE_FIELD_RANGES: dict[str, tuple[float, float]] = {
    "weight_kg": (25, 300),
    "bmi": (5, 80),
    "body_fat_percent": (0, 80),
    "muscle_kg": (0, 200),
    "muscle_rate_percent": (0, 100),
    "water_percent": (0, 90),
    "basal_metabolism": (500, 5000),
    "visceral_fat": (0, 50),
    "bone_mass_kg": (0, 20),
    "protein_percent": (0, 50),
    "body_age": (1, 120),
}


def _scale_number(raw: dict[str, Any], canonical: str) -> tuple[float | None, str | None]:
    for key in SCALE_FIELD_ALIASES[canonical]:
        value = raw.get(key)
        if value is None or isinstance(value, bool):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"字段 {key} 不是有效数字") from exc
        minimum, maximum = SCALE_FIELD_RANGES[canonical]
        if not minimum <= number <= maximum:
            raise ValueError(f"字段 {key} 超出合理范围：{number}")
        return number, key
    return None, None


def _scale_log_date(raw: dict[str, Any]) -> str | None:
    value = raw.get("log_date") or raw.get("measurement_time") or raw.get("measured_at")
    if not value:
        return None
    match = re.search(r"(20\d{2})[/-](\d{1,2})[/-](\d{1,2})", str(value))
    if not match:
        raise ValueError(f"无法解析记录日期：{value}")
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
    except ValueError as exc:
        raise ValueError(f"记录日期无效：{value}") from exc


def normalize_scale_result(raw: Any, duration_ms: int = 0) -> dict[str, Any]:
    """Normalize provider-specific scale JSON into the app's canonical contract."""
    if not isinstance(raw, dict):
        raise ValueError("AI 返回内容不是 JSON 对象")

    result: dict[str, Any] = {"log_date": _scale_log_date(raw)}
    alias_fields: dict[str, str] = {}
    populated = 0
    for canonical in SCALE_FIELD_ALIASES:
        value, source_key = _scale_number(raw, canonical)
        result[canonical] = value
        if value is not None:
            populated += 1
        if source_key and source_key != canonical:
            alias_fields[canonical] = source_key

    if result["muscle_rate_percent"] is None and result["weight_kg"] and result["muscle_kg"] is not None:
        result["muscle_rate_percent"] = round(result["muscle_kg"] / result["weight_kg"] * 100, 1)
        populated += 1

    if result["weight_kg"] is None:
        raise ValueError("AI 响应缺少有效体重，不能生成体重草稿")

    explicit_confidence = raw.get("confidence")
    provider_confidence: float | None = None
    if explicit_confidence is not None and not isinstance(explicit_confidence, bool):
        try:
            provider_confidence = min(1.0, max(0.0, float(explicit_confidence)))
        except (TypeError, ValueError):
            provider_confidence = None

    completeness = round(populated / len(SCALE_FIELD_ALIASES), 2)
    warning = "供应商返回了非标准字段，已完成兼容转换。" if alias_fields else ""
    known_keys = {"log_date", "measurement_time", "measured_at", "confidence", "note", "extra"}
    for aliases in SCALE_FIELD_ALIASES.values():
        known_keys.update(aliases)
    result.update({
        "confidence": completeness,
        "note": str(raw.get("note") or ""),
        "extra": {
            **(raw.get("extra") if isinstance(raw.get("extra"), dict) else {}),
            "recognition_mode": "ai",
            "recognition_warning": warning,
            "recognition_duration_ms": duration_ms,
            "response_schema": "normalized" if alias_fields else "canonical",
            "alias_fields": alias_fields,
            "provider_confidence": provider_confidence,
            "field_completeness": completeness,
            "unmapped_fields": {key: value for key, value in raw.items() if key not in known_keys},
            "raw_response": raw,
        },
    })
    return result


def analyze_scale_screenshot(session: Session, image_path: str) -> dict[str, Any]:
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        log_ai_call(session, "scale_screenshot_analysis", settings.ai_vision_model_name, False, "OPENAI_API_KEY missing")
        return fallback_scale_result("OPENAI_API_KEY missing", image_path)

    started = time.perf_counter()
    batches = image_url_batches(image_path)
    merged: dict[str, Any] = {}
    failed_batches: list[int] = []
    errors: list[str] = []
    attempts_used = 0
    field_contract = ",".join(["log_date", *SCALE_FIELD_ALIASES, "confidence", "note", "extra"])

    for batch_index, urls in enumerate(batches, start=1):
        parts: list[dict[str, Any]] = [{
            "type": "text",
            "text": (
                f"这是同一张体重秤或健康 App 图片的第 {batch_index}/{len(batches)} 批。"
                "只提取本批清楚可见的数据，禁止猜测。只返回一个 JSON 对象，不要 Markdown。"
                f"顶层键仅限：{field_contract}。缺失字段填 null；额外清楚字段放 extra。"
                "单位统一：体重/肌肉/骨量 kg，体脂/水分/蛋白为百分比，基础代谢 kcal。"
            ),
        }]
        for image_index, url in enumerate(urls, start=1):
            parts.extend([
                {"type": "text", "text": f"本批第 {image_index} 段（按原图从上到下排列）"},
                {"type": "image_url", "image_url": {"url": url, "detail": "high"}},
            ])

        batch_result: dict[str, Any] | None = None
        last_error: Exception | None = None
        for attempt in range(VISION_GATEWAY_RETRIES + 1):
            attempts_used += 1
            try:
                content = chat_completion_content(
                    api,
                    model=settings.ai_vision_model_name,
                    messages=[
                        {"role": "system", "content": "你是谨慎的身体数据图片提取器。只读图，不诊断，不补全。"},
                        {"role": "user", "content": parts},
                    ],
                    max_tokens=1200,
                )
                parsed = parse_json_content(content)
                if isinstance(parsed, dict) and isinstance(parsed.get("scale"), dict):
                    parsed = parsed["scale"]
                if not isinstance(parsed, dict):
                    raise ValueError("AI 返回的体重秤结果不是 JSON 对象")
                batch_result = parsed
                break
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                retryable = _retryable_gateway_error(exc) or isinstance(exc, (ValueError, json.JSONDecodeError))
                if attempt >= VISION_GATEWAY_RETRIES or not retryable:
                    break
                time.sleep(0.6 * (attempt + 1))

        if batch_result is None:
            failed_batches.append(batch_index)
            errors.append(str(last_error or "AI 图片请求失败"))
            continue

        for key, value in batch_result.items():
            if value is None:
                continue
            if key == "extra" and isinstance(value, dict):
                merged.setdefault("extra", {}).update(value)
            elif key == "confidence":
                try:
                    numeric_confidence = float(value)
                except (TypeError, ValueError):
                    # Compatible gateways sometimes emit labels such as "high".
                    # Field completeness remains the authoritative app confidence.
                    continue
                try:
                    current_confidence = float(merged.get(key) or 0)
                except (TypeError, ValueError):
                    current_confidence = 0.0
                merged[key] = max(current_confidence, numeric_confidence)
            elif key not in merged or merged[key] in (None, "", {}):
                merged[key] = value

    duration_ms = round((time.perf_counter() - started) * 1000)
    try:
        result = normalize_scale_result(merged, duration_ms)
    except (ValueError, TypeError) as exc:
        error_text = errors[-1] if errors and not merged else str(exc)
        log_ai_call(session, "scale_screenshot_analysis", settings.ai_vision_model_name, False, error_text, {
            "duration_ms": duration_ms,
            "mode": "failed",
            "batches": len(batches),
            "failed_batches": failed_batches,
            "attempts": attempts_used,
        })
        return fallback_scale_result(error_text, duration_ms=duration_ms)

    extra = result.get("extra") or {}
    extra.update({
        "request_mode": "adaptive_lightweight_json",
        "image_batches": len(batches),
        "failed_batches": failed_batches,
    })
    if failed_batches:
        extra["recognition_warning"] = f"第 {','.join(map(str, failed_batches))} 批图片请求失败；已保留其余批次中可验证的数据。"
        result["confidence"] = min(float(result.get("confidence") or 0), 0.7)
    result["extra"] = extra
    log_ai_call(session, "scale_screenshot_analysis", settings.ai_vision_model_name, True, details={
        "duration_ms": duration_ms,
        "mode": extra.get("recognition_mode"),
        "request_mode": extra.get("request_mode"),
        "batches": len(batches),
        "failed_batches": failed_batches,
        "attempts": attempts_used,
    })
    return result


def fallback_scale_result(error: str = "", image_path: str | None = None, duration_ms: int = 0) -> dict[str, Any]:
    # Deliberately do not synthesize body data after an API failure. A blank,
    # explicit failure is safer than a plausible-looking but incorrect body log.
    failure_summary = summarize_ai_error(error) or "AI 图片请求失败，未取得可靠识别结果。"
    return {
        "log_date": None,
        "weight_kg": None,
        "bmi": None,
        "body_fat_percent": None,
        "muscle_kg": None,
        "muscle_rate_percent": None,
        "water_percent": None,
        "basal_metabolism": None,
        "visceral_fat": None,
        "bone_mass_kg": None,
        "protein_percent": None,
        "body_age": None,
        "confidence": 0.1,
        "note": failure_summary,
        "extra": {
            "recognition_mode": "failed",
            "recognition_duration_ms": duration_ms,
            "recognition_warning": failure_summary,
            "ai_failure_summary": failure_summary,
            "field_completeness": 0.0,
        },
    }


def summarize_ai_error(error: str) -> str:
    if "unsupported_country_region_territory" in error or "Country, region, or territory not supported" in error:
        return "当前 AI 服务因区域限制返回 403，已改用本地版式识别。"
    if "OPENAI_API_KEY missing" in error:
        return "未配置 AI API Key，已改用本地版式识别。"
    lowered = error.lower()
    if "timed out" in lowered or "timeout" in lowered:
        return "AI 图片分析超时；系统已压缩图片并自动重试，仍未在时限内返回。"
    if "429" in error or "rate limit" in lowered:
        return "AI 接口额度或频率受限（429），本次未取得可靠识别结果。"
    if "502" in error or "bad gateway" in lowered:
        return "上游 AI 服务返回 502（Bad Gateway）；已自动重试，仍未取得识别结果。"
    if "503" in error or "service unavailable" in lowered:
        return "上游 AI 服务返回 503（Service Unavailable）；已自动重试，仍未取得识别结果。"
    if "504" in error or "gateway timeout" in lowered:
        return "上游 AI 服务返回 504（Gateway Timeout）；已自动重试，仍未取得识别结果。"
    if "401" in error or "unauthorized" in lowered:
        return "AI API Key 无效或已失效（401）。"
    if "response_format" in lowered or "json_schema" in lowered:
        return "当前 API 不兼容结构化输出，兼容模式重试后仍失败。"
    if error:
        return "AI 图片请求失败，未取得可靠识别结果。"
    return ""


def fallback_image_batch(error: str = "") -> dict[str, Any]:
    label = fallback_food_label_result(error)
    meal = fallback_food_result(error)
    return {
        "evidence_types": ["unknown"],
        "food_label": {"present": False, **label},
        "meal": {"present": False, "meal_type": "加餐", "items": meal["items"]},
        "scale": {
            "present": False,
            "log_date": None,
            "weight_kg": None,
            "bmi": None,
            "body_fat_percent": None,
            "muscle_kg": None,
            "muscle_rate_percent": None,
            "water_percent": None,
            "basal_metabolism": None,
            "visceral_fat": None,
            "bone_mass_kg": None,
            "protein_percent": None,
            "body_age": None,
            "confidence": 0,
            "note": "未识别为体重秤截图",
            "extra": {},
        },
        "workout": {
            "present": False,
            "log_date": None,
            "workout_type": "",
            "duration_minutes": None,
            "intensity": "未知",
            "confidence": 0,
            "note": "未识别为运动记录",
        },
        "confidence": 0,
        "note": summarize_ai_error(error) or "无法可靠判断图片用途",
    }


def analyze_image_batch(session: Session, image_paths: list[str], prompt: str = "") -> dict[str, Any]:
    """Classify cheaply, then send each image only to the relevant specialist schema."""
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        log_ai_call(session, "assistant_image_batch", settings.ai_vision_model_name, False, "OPENAI_API_KEY missing")
        return fallback_image_batch("OPENAI_API_KEY missing")
    try:
        content: list[dict[str, Any]] = [{
            "type": "text",
            "text": (
                "把这一批图片视为用户本次新提交的独立任务，不得引用此前对话里的图片或食物。"
                "这里只做轻量分类，不提取营养或体成分字段。逐张返回图片序号和证据类型："
                "实际餐食 meal、食品包装/配料表/营养表 food_label、体重秤 scale、运动记录 exercise、无法判断 unknown。"
                "一张图片允许有多个类型。"
                f"用户说明：{prompt or '自动判断图片用途'}"
            ),
        }]
        for index, path in enumerate(image_paths, start=1):
            content.extend(image_content_parts(path, f"本批第 {index} 张图片"))
        raw = structured_completion_content(
            api,
            model=settings.ai_vision_model_name,
            messages=[
                {"role": "system", "content": "你是谨慎的减脂记录分类器。只输出本批图片的结构化 JSON，不把不同任务串台。"},
                {"role": "user", "content": content},
            ],
            response_format=IMAGE_CLASSIFICATION_SCHEMA,
        )
        classification = parse_json_content(raw)
        if isinstance(classification, list):
            classification = {"images": classification, "confidence": 0.5, "note": "兼容顶层数组分类结果"}
        if not isinstance(classification, dict):
            raise ValueError("图片分类结果必须是 JSON 对象或数组")
        grouped: dict[str, list[str]] = {key: [] for key in ["meal", "food_label", "scale", "exercise"]}
        for item in classification.get("images") or []:
            if not isinstance(item, dict):
                continue
            index = int(item.get("index") or 0) - 1
            if index < 0 or index >= len(image_paths):
                continue
            for evidence_type in item.get("evidence_types") or []:
                if evidence_type in grouped and image_paths[index] not in grouped[evidence_type]:
                    grouped[evidence_type].append(image_paths[index])

        result = fallback_image_batch("")
        result.update({
            "evidence_types": [],
            "confidence": 0,
            "note": str(classification.get("note") or "图片已完成分类"),
        })
        result["meal"] = {"present": False, "meal_type": "加餐", "items": []}
        result["food_label"] = {"present": False}

        if grouped["meal"]:
            meal_result = analyze_food_photos(session, grouped["meal"])
            items = meal_result.get("items") if isinstance(meal_result.get("items"), list) else []
            reliable = [item for item in items if isinstance(item, dict) and str(item.get("food_name") or "") not in {"", "待确认食物"} and float(item.get("confidence") or 0) > 0.2]
            result["meal"] = {"present": bool(reliable), "meal_type": "加餐", "items": reliable}
            if reliable:
                result["evidence_types"].append("meal")
                result["confidence"] = max(result["confidence"], max(float(item.get("confidence") or 0) for item in reliable))

        if grouped["food_label"]:
            label = analyze_food_label_photos(session, grouped["food_label"])
            label_ok = str(label.get("name") or "") not in {"", "待确认食材"} and float(label.get("confidence") or 0) > 0.2
            result["food_label"] = {"present": label_ok, **label}
            if label_ok:
                result["evidence_types"].append("food_label")
                result["confidence"] = max(result["confidence"], float(label.get("confidence") or 0))

        if grouped["scale"]:
            scale = analyze_scale_screenshot(session, grouped["scale"][0])
            scale_ok = scale.get("weight_kg") is not None
            result["scale"] = {"present": scale_ok, **scale}
            if scale_ok:
                result["evidence_types"].append("scale")
                result["confidence"] = max(result["confidence"], float(scale.get("confidence") or 0))

        if grouped["exercise"]:
            result["evidence_types"].append("exercise")

        if not result["evidence_types"]:
            result["evidence_types"] = ["unknown"]
        log_ai_call(session, "assistant_image_batch", settings.ai_vision_model_name, True, details={"images": len(image_paths), "types": result.get("evidence_types", [])})
        return result
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "assistant_image_batch", settings.ai_vision_model_name, False, str(exc))
        return fallback_image_batch(str(exc))


def analyze_chat_image_result(session: Session, image_path: str, prompt: str, context: str) -> tuple[str, str, str]:
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        return "暂时无法识别图片。请手动填写图片中清楚可见的数据。", "local", "AI 图片接口不可用"
    try:
        content = chat_completion_content(
            api,
            model=settings.ai_vision_model_name,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是私人减脂 App 的图片识别助手。可以识别餐食、体重秤截图、营养标签或训练截图。"
                        "只说明图片中能看清的内容；如果要保存饮食、体重或训练，只能建议生成草稿并提醒用户确认。"
                        "不要把不确定内容说成事实。"
                    ),
                },
                {"role": "system", "content": f"可用私人数据摘要:\n{context}"},
                {"role": "user", "content": image_content_parts(image_path, prompt or "请识别这张图片，并给出减脂相关建议。")},
            ],
        )
        log_ai_call(session, "chat_image", settings.ai_vision_model_name, True)
        return content or "图片已读取，但没有生成有效回答。", "ai", ""
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "chat_image", settings.ai_vision_model_name, False, str(exc))
        return "暂时无法识别图片。请手动填写图片中清楚可见的数据。", "local", summarize_ai_error(str(exc)) or "AI 图片接口不可用"


def analyze_chat_image(session: Session, image_path: str, prompt: str, context: str) -> str:
    return analyze_chat_image_result(session, image_path, prompt, context)[0]


def _nutrition_text_value(text: str, labels: tuple[str, ...], *, milligrams: bool = False) -> float | None:
    for label in labels:
        match = re.search(fr"(?:^|\n)\s*[-—]?{label}\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(毫克|mg|克|g)", text, re.IGNORECASE)
        if not match:
            continue
        value = float(match.group(1))
        unit = match.group(2).lower()
        if milligrams:
            return value * 1000 if unit in {"克", "g"} else value
        return value / 1000 if unit in {"毫克", "mg"} else value
    return None


def _nutrition_text_energy(text: str) -> tuple[float | None, str]:
    match = re.search(r"(?:^|\n)\s*能量\s*[:：]?\s*(\d+(?:\.\d+)?)\s*(千焦|kJ|千卡|kcal)", text, re.IGNORECASE)
    if not match:
        return None, "kcal"
    return float(match.group(1)), "kJ" if match.group(2).lower() in {"千焦", "kj"} else "kcal"


def normalize_food_label_core(raw: dict[str, Any]) -> dict[str, Any]:
    basis_amount = float(raw.get("basis_amount") or 100)
    basis_unit = str(raw.get("basis_unit") or "g")
    factor = 100 / basis_amount if basis_amount > 0 and basis_unit in {"g", "ml"} else 1.0
    nutrition_text = str(raw.get("nutrition_text") or "")
    extracted = {
        "protein_g": _nutrition_text_value(nutrition_text, ("蛋白质", "蛋白")),
        "fat_g": _nutrition_text_value(nutrition_text, ("脂肪",)),
        "carbs_g": _nutrition_text_value(nutrition_text, ("碳水化合物", "碳水")),
        "fiber_g": _nutrition_text_value(nutrition_text, ("膳食纤维", "纤维")),
        "sugar_g": _nutrition_text_value(nutrition_text, ("糖",)),
        "sodium_mg": _nutrition_text_value(nutrition_text, ("钠",), milligrams=True),
        "calcium_mg": _nutrition_text_value(nutrition_text, ("钙",), milligrams=True),
    }

    def scaled(key: str) -> float:
        value = raw.get(key) if raw.get(key) is not None else extracted.get(key)
        return round(float(value) * factor, 2) if value is not None else 0.0

    visible = {
        "protein_g": "蛋白质", "fat_g": "脂肪", "carbs_g": "碳水化合物",
        "fiber_g": "膳食纤维", "sugar_g": "糖", "sodium_mg": "钠", "calcium_mg": "钙",
    }
    missing = [label for key, label in visible.items() if raw.get(key) is None and extracted.get(key) is None]
    note_parts = [str(raw.get("note") or "").strip()]
    if missing:
        note_parts.append(f"标签未提供或图片中未看清：{'、'.join(missing)}；这些字段保留为空值 0，不能视为实际含量为 0。")
    parsed_energy, parsed_energy_unit = _nutrition_text_energy(nutrition_text)
    energy_from_schema = raw.get("energy_value")
    energy = energy_from_schema if energy_from_schema is not None else parsed_energy
    energy_unit = str(raw.get("energy_unit") or "kcal") if energy_from_schema is not None else parsed_energy_unit
    calories = float(energy or 0) / 4.184 if energy_unit.lower() == "kj" else float(energy or 0)
    calories *= factor
    return {
        "name": str(raw.get("name") or "待确认食材"),
        "brand": str(raw.get("brand") or ""),
        "spec": str(raw.get("spec") or ""),
        "barcode": str(raw.get("barcode") or ""),
        "category": str(raw.get("category") or "未分类"),
        "tags": str(raw.get("tags") or ""),
        "ingredients_text": str(raw.get("ingredients_text") or ""),
        "nutrition_text": nutrition_text,
        "serving_size_g": basis_amount if basis_unit == "serving" else None,
        "calories_per_100g": round(calories, 2),
        "raw_energy_value": float(energy) if energy is not None else None,
        "raw_energy_unit": energy_unit,
        "raw_energy_basis_amount": basis_amount,
        "raw_energy_basis_unit": basis_unit,
        "protein_per_100g": scaled("protein_g"),
        "fat_per_100g": scaled("fat_g"),
        "carbs_per_100g": scaled("carbs_g"),
        "fiber_per_100g": scaled("fiber_g"),
        "sugar_per_100g": scaled("sugar_g"),
        "sodium_mg_per_100g": scaled("sodium_mg"),
        "calcium_mg_per_100g": scaled("calcium_mg"),
        **{output_key: scaled(input_key) for output_key, input_key in EXTENDED_LABEL_FIELDS.items()},
        "confidence": float(raw.get("confidence") or 0.1),
        "note": " ".join(part for part in note_parts if part),
    }


def analyze_food_label_photos(session: Session, image_paths: list[str]) -> dict[str, Any]:
    settings = runtime_settings(session)
    api = vision_client(session)
    if api is None:
        log_ai_call(session, "food_label_analysis", settings.ai_vision_model_name, False, "OPENAI_API_KEY missing")
        return fallback_food_label_result("OPENAI_API_KEY missing")
    started = time.perf_counter()
    try:
        content: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    "从这些包装、配料表、营养成分表图片中提取同一个食品。"
                    "图片可能横置或旋转，先在视觉上转正后阅读。最重要的任务是逐行抄录完整营养成分表到 nutrition_text，不能只抄能量。"
                    "再分别填写能量、三大营养素、膳食纤维、总糖、添加糖、水、全部可见维生素与矿物质，以及标签列出的亚油酸、α-亚麻酸、EPA+DHA。"
                    "图片明确写 0 才填 0；标签没列出或看不清必须填 null，严禁把未提供当成 0。"
                    "保留营养表原始基准量和单位，不要自行换算；本地程序会统一换算。"
                ),
            }
        ]
        for index, path in enumerate(image_paths, start=1):
            content.extend(image_content_parts(path, f"第 {index} 张图片"))
        content_text = structured_completion_content(
            api,
            model=settings.ai_vision_model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是食品包装 OCR 助手。优先完整抄录可见文字，核心营养每一行都必须检查；不确定的字段填 null。只输出 JSON。",
                },
                {"role": "user", "content": content},
            ],
            response_format=FOOD_LABEL_CORE_SCHEMA,
        )
        result = normalize_food_label_core(parse_json_content(content_text))
        duration_ms = round((time.perf_counter() - started) * 1000)
        log_ai_call(session, "food_label_analysis", settings.ai_vision_model_name, True, details={"duration_ms": duration_ms, "images": len(image_paths)})
        return result
    except Exception as exc:  # noqa: BLE001
        duration_ms = round((time.perf_counter() - started) * 1000)
        log_ai_call(session, "food_label_analysis", settings.ai_vision_model_name, False, str(exc), {"duration_ms": duration_ms, "images": len(image_paths)})
        return fallback_food_label_result(str(exc))


def fallback_food_label_result(error: str = "") -> dict[str, Any]:
    safe_summary = summarize_ai_error(error)
    return {
        "name": "待确认食材",
        "brand": "",
        "spec": "",
        "barcode": "",
        "category": "未分类",
        "tags": "",
        "ingredients_text": "",
        "nutrition_text": "",
        "serving_size_g": None,
        "calories_per_100g": 0,
        "raw_energy_value": None,
        "raw_energy_unit": "kcal",
        "raw_energy_basis_amount": 100,
        "raw_energy_basis_unit": "g",
        "protein_per_100g": 0,
        "fat_per_100g": 0,
        "carbs_per_100g": 0,
        "fiber_per_100g": 0,
        "sugar_per_100g": 0,
        "sodium_mg_per_100g": 0,
        "potassium_mg_per_100g": 0,
        "calcium_mg_per_100g": 0,
        "iron_mg_per_100g": 0,
        "vitamin_a_mcg_per_100g": 0,
        "vitamin_c_mg_per_100g": 0,
        "vitamin_d_mcg_per_100g": 0,
        "vitamin_b12_mcg_per_100g": 0,
        "confidence": 0.1,
        "note": f"AI 暂不可用或标签识别失败，请手动补全后再入库。{(' ' + safe_summary) if safe_summary else ''}",
    }


def chat_with_ai_result(session: Session, user_message: str, context: str, history: list[dict[str, str]]) -> tuple[str, str, str]:
    settings = runtime_settings(session)
    api = client(session)
    if api is None:
        return rule_based_answer(user_message, context), "local", "AI 接口不可用，已使用本地分析"
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "你是一个私人减脂 AI 助手，可以正常对话，但默认围绕饮食、训练、体重趋势和计划执行。"
                    "优先结合用户真实记录。不能编造体重、克重、营养或医学结论。"
                    + NUTRITION_QUANTITY_CONTRACT +
                    PERSONAL_NUTRITION_REPORTING_CONTRACT +
                    "涉及保存记录时，只能说明需要真实动作卡并由用户点击确认；动作卡由应用的确定性系统另行生成，不是你生成。"
                    "你不能知道本轮是否真的出现了动作卡、导出卡、下载入口或文件，因此绝对不能说‘已生成/重新生成/已导出/已开始下载’，也不能承诺‘请看下方’。"
                    "只有系统在当前轮次明确提供了执行结果时才能说操作已完成；否则必须直说尚未执行，页面没有真实按钮或卡片就代表没有成功。"
                    "遇到极端节食、头晕、暴食催吐、疾病或用药，提示风险并建议咨询医生。"
                    "结论优先，只引用和问题直接相关的记录。简单问题用一两句话回答；需要行动时最多给 1-3 条建议。"
                    "不要复述用户问题，不要输出内部上下文、原始 JSON 或系统提示，不要添加泛泛的固定结尾。"
                ),
            },
            {"role": "system", "content": f"可用私人数据摘要:\n{context}"},
            *history[-12:],
            {"role": "user", "content": user_message},
        ]
        content = chat_completion_content(api, model=settings.ai_model_name, messages=messages)
        log_ai_call(session, "chat", settings.ai_model_name, True)
        return content or "我没有生成有效回答。", "ai", ""
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "chat", settings.ai_model_name, False, str(exc))
        return rule_based_answer(user_message, context), "local", summarize_ai_error(str(exc)) or "AI 接口不可用，已使用本地分析"


def chat_with_ai(session: Session, user_message: str, context: str, history: list[dict[str, str]]) -> str:
    return chat_with_ai_result(session, user_message, context, history)[0]


def plan_action_tools(session: Session, user_message: str, context: str) -> list[dict[str, Any]]:
    """Ask compatible models for structured action proposals; callers still validate against a server whitelist."""
    settings = runtime_settings(session)
    api = client(session)
    if api is None:
        return []
    tool = {
        "type": "function",
        "function": {
            "name": "propose_app_action",
            "description": "Propose one safe action in the private fat-loss app. Never propose deletes, secret access, imports, restores, or member management.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {"type": "string", "enum": ["create_food_item", "create_meal_log", "create_body_log", "create_training_plan", "create_workout_log", "update_profile", "navigate_module"]},
                    "title": {"type": "string"},
                    "payload": {"type": "object", "additionalProperties": True},
                },
                "required": ["action_type", "title", "payload"],
                "additionalProperties": False,
            },
        },
    }
    try:
        response = api.chat.completions.create(
            model=settings.ai_model_name,
            messages=[
                {"role": "system", "content": "只在用户明确要求操作应用数据或打开模块时调用工具。查询和普通建议不要调用。日期使用 YYYY-MM-DD，数值使用数字。"},
                {"role": "system", "content": f"当前数据摘要:\n{context}"},
                {"role": "user", "content": user_message},
            ],
            tools=[tool],
            tool_choice="auto",
            max_tokens=400,
        )
        calls = getattr(response.choices[0].message, "tool_calls", None) or []
        result = []
        for call in calls:
            if getattr(call.function, "name", "") != "propose_app_action":
                continue
            parsed = json.loads(call.function.arguments or "{}")
            if isinstance(parsed, dict):
                result.append(parsed)
        log_ai_call(session, "action_plan", settings.ai_model_name, True)
        return result
    except Exception as exc:  # noqa: BLE001
        log_ai_call(session, "action_plan", settings.ai_model_name, False, str(exc))
        return []


def rule_based_answer(user_message: str, context: str) -> str:
    normalized = user_message.strip().lower()
    if any(word in user_message for word in ["打开", "前往", "进入", "跳到", "查看"]):
        return "已在下方准备对应模块入口；点击“查看对应模块”即可前往。"
    if any(text in normalized for text in ["你是谁", "你能做什么", "介绍一下"]):
        return "我是你的减脂助手，可以结合饮食、体重和训练记录给出简洁建议；涉及保存的数据仍由你确认。"
    if "还能吃" in user_message or "吃什么" in user_message:
        return "可以继续安排食物，但先按实际克重记录。优先选择瘦肉、蛋、豆腐和蔬菜，并结合今天剩余热量控制份量。"
    if "体重" in user_message or "为什么" in user_message:
        return "先看 7 日均重，不要用单日变化判断脂肪增减。短期上涨常见于盐分、碳水、水分、睡眠和排便变化。"
    if "训练" in user_message or "运动" in user_message:
        return "优先安排可持续的力量训练和低冲击有氧；如果今天状态一般，先降低强度，不必完全取消。"
    return "请告诉我你想判断的是饮食、体重还是训练，我会只结合相关记录回答。"
