from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import mean
import unicodedata

from sqlmodel import Session, select

from .models import BodyLog, FoodItem, FoodNutritionBasis, MealLog, Profile, UserMemory, WaterLog, WorkoutLog

FOOD_CATEGORIES = [
    "主食谷薯", "肉禽", "蛋类", "水产海鲜", "奶及奶制品", "豆类及豆制品", "蔬菜", "水果",
    "坚果种子", "油脂与调味品", "饮料", "零食甜品", "混合菜肴", "营养补充品", "待分类",
]
STANDARD_FOOD_TAGS = ["早餐", "午餐", "晚餐", "加餐", "高蛋白", "高纤维", "低脂", "高脂", "高糖", "高钠", "生食", "熟食", "烘烤", "油炸", "包装食品"]
TAG_ALIASES = {"早饭": "早餐", "零食": "加餐", "蛋类": "蛋类", "鸡蛋类": "蛋类", "烤制": "烘烤", "高蛋白质": "高蛋白"}


def energy_to_kcal(value: float, unit: str) -> float:
    normalized = unit.strip().lower()
    if normalized == "kj":
        return value / 4.184
    if normalized == "kcal":
        return value
    raise ValueError("能量单位必须是 kJ 或 kcal")


def normalize_food_category(value: str) -> str:
    category = (value or "").strip()
    aliases = {"主食": "主食谷薯", "谷薯": "主食谷薯", "肉类": "肉禽", "蛋": "蛋类", "水产": "水产海鲜", "奶类": "奶及奶制品", "豆制品": "豆类及豆制品", "坚果": "坚果种子", "未分类": "待分类"}
    category = aliases.get(category, category)
    if category not in FOOD_CATEGORIES:
        raise ValueError(f"无效食材分类：{category}")
    return category


def normalize_food_tags(value: str) -> str:
    result: list[str] = []
    for raw in (value or "").replace("，", ",").split(","):
        tag = TAG_ALIASES.get(raw.strip(), raw.strip())
        if tag and tag not in result:
            result.append(tag)
    return ",".join(result)


def validate_food_nutrition(calories: float, protein: float, fat: float, carbs: float, basis_amount: float, basis_unit: str) -> None:
    if basis_unit == "g" and any(value > basis_amount for value in (protein, fat, carbs)):
        raise ValueError("蛋白质、脂肪或碳水不能超过营养基准重量")
    macro_kcal = protein * 4 + fat * 9 + carbs * 4
    if calories > 0 and macro_kcal > 0 and abs(calories - macro_kcal) / calories > 0.35:
        raise ValueError("热量与蛋白质、脂肪、碳水推算值差异过大，请核对单位或标签")


NUTRIENT_KEYS = [
    "fiber_g",
    "sugar_g",
    "added_sugar_g",
    "water_ml",
    "sodium_mg",
    "potassium_mg",
    "calcium_mg",
    "iron_mg",
    "magnesium_mg",
    "zinc_mg",
    "selenium_mcg",
    "iodine_mcg",
    "phosphorus_mg",
    "vitamin_a_mcg",
    "vitamin_b1_mg",
    "vitamin_b2_mg",
    "vitamin_b3_mg",
    "vitamin_b5_mg",
    "vitamin_b6_mg",
    "biotin_mcg",
    "folate_mcg",
    "vitamin_c_mg",
    "vitamin_d_mcg",
    "vitamin_e_mg",
    "vitamin_k_mcg",
    "vitamin_b12_mcg",
    "linoleic_acid_g",
    "alpha_linolenic_acid_g",
    "epa_dha_mg",
]

ACTIVITY_FACTORS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

DEFICITS = {
    "slow": 300,
    "moderate": 500,
    "aggressive": 700,
}


def nutrition_for(food: FoodItem, grams: float) -> dict[str, float]:
    factor = Decimal(str(grams)) / Decimal("100")

    def calc(value: float) -> float:
        return float((Decimal(str(value)) * factor).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))

    return {
        "calories": calc(food.calories_per_100g),
        "protein_g": calc(food.protein_per_100g),
        "fat_g": calc(food.fat_per_100g),
        "carbs_g": calc(food.carbs_per_100g),
        "fiber_g": calc(food.fiber_per_100g),
        "sugar_g": calc(food.sugar_per_100g),
        "added_sugar_g": calc(food.added_sugar_per_100g),
        "water_ml": calc(food.water_ml_per_100g),
        "sodium_mg": calc(food.sodium_mg_per_100g),
        "potassium_mg": calc(food.potassium_mg_per_100g),
        "calcium_mg": calc(food.calcium_mg_per_100g),
        "iron_mg": calc(food.iron_mg_per_100g),
        "magnesium_mg": calc(food.magnesium_mg_per_100g),
        "zinc_mg": calc(food.zinc_mg_per_100g),
        "selenium_mcg": calc(food.selenium_mcg_per_100g),
        "iodine_mcg": calc(food.iodine_mcg_per_100g),
        "phosphorus_mg": calc(food.phosphorus_mg_per_100g),
        "vitamin_a_mcg": calc(food.vitamin_a_mcg_per_100g),
        "vitamin_b1_mg": calc(food.vitamin_b1_mg_per_100g),
        "vitamin_b2_mg": calc(food.vitamin_b2_mg_per_100g),
        "vitamin_b3_mg": calc(food.vitamin_b3_mg_per_100g),
        "vitamin_b5_mg": calc(food.vitamin_b5_mg_per_100g),
        "vitamin_b6_mg": calc(food.vitamin_b6_mg_per_100g),
        "biotin_mcg": calc(food.biotin_mcg_per_100g),
        "folate_mcg": calc(food.folate_mcg_per_100g),
        "vitamin_c_mg": calc(food.vitamin_c_mg_per_100g),
        "vitamin_d_mcg": calc(food.vitamin_d_mcg_per_100g),
        "vitamin_e_mg": calc(food.vitamin_e_mg_per_100g),
        "vitamin_k_mcg": calc(food.vitamin_k_mcg_per_100g),
        "vitamin_b12_mcg": calc(food.vitamin_b12_mcg_per_100g),
        "linoleic_acid_g": calc(food.linoleic_acid_g_per_100g),
        "alpha_linolenic_acid_g": calc(food.alpha_linolenic_acid_g_per_100g),
        "epa_dha_mg": calc(food.epa_dha_mg_per_100g),
    }


def normalize_profile_name(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value or "").strip().casefold()
    return " ".join(normalized.split()) or "我"


def nutrition_for_amount(
    session: Session,
    food: FoodItem,
    amount: float,
    unit: str,
    actual_weight_g: float | None = None,
) -> tuple[dict[str, float], float | None, float | None]:
    basis = session.exec(
        select(FoodNutritionBasis)
        .where(FoodNutritionBasis.food_id == food.id, FoodNutritionBasis.active == True)  # noqa: E712
        .order_by(FoodNutritionBasis.id.desc())
    ).first()
    if basis is None:
        if unit == "g":
            return nutrition_for(food, amount), amount, None
        if actual_weight_g is not None:
            return nutrition_for(food, actual_weight_g), actual_weight_g, amount if unit == "ml" else None
        raise ValueError("该食材只有每100g数据，请填写实际克重")

    input_unit = unit if unit in {"g", "ml", "serving"} else "g"
    normalized_amount = float(amount)
    weight_g: float | None = actual_weight_g
    volume_ml: float | None = None

    if input_unit == "g":
        weight_g = normalized_amount
    elif input_unit == "ml":
        volume_ml = normalized_amount
        if basis.density_g_per_ml:
            weight_g = normalized_amount * basis.density_g_per_ml
    elif input_unit == "serving":
        if basis.serving_weight_g:
            weight_g = normalized_amount * basis.serving_weight_g
        if basis.serving_volume_ml:
            volume_ml = normalized_amount * basis.serving_volume_ml

    if basis.basis_unit == input_unit:
        ratio = normalized_amount / max(basis.basis_amount, 0.0001)
    elif basis.basis_unit == "g" and weight_g is not None:
        ratio = weight_g / max(basis.basis_amount, 0.0001)
    elif basis.basis_unit == "ml" and volume_ml is not None:
        ratio = volume_ml / max(basis.basis_amount, 0.0001)
    elif basis.basis_unit == "ml" and weight_g is not None and basis.density_g_per_ml:
        ratio = (weight_g / basis.density_g_per_ml) / max(basis.basis_amount, 0.0001)
        volume_ml = weight_g / basis.density_g_per_ml
    elif basis.basis_unit == "serving" and input_unit == "g" and basis.serving_weight_g:
        ratio = (normalized_amount / basis.serving_weight_g) / max(basis.basis_amount, 0.0001)
    elif basis.basis_unit == "serving" and input_unit == "ml" and basis.serving_volume_ml:
        ratio = (normalized_amount / basis.serving_volume_ml) / max(basis.basis_amount, 0.0001)
    else:
        raise ValueError("缺少克重、容量或密度换算，不能精确计算营养")

    keys = {
        "calories": "calories",
        "protein_g": "protein_g",
        "fat_g": "fat_g",
        "carbs_g": "carbs_g",
        "fiber_g": "fiber_g",
        "sugar_g": "sugar_g",
        "added_sugar_g": "added_sugar_g",
        "water_ml": "water_ml",
        "sodium_mg": "sodium_mg",
        "potassium_mg": "potassium_mg",
        "calcium_mg": "calcium_mg",
        "iron_mg": "iron_mg",
        "magnesium_mg": "magnesium_mg",
        "zinc_mg": "zinc_mg",
        "selenium_mcg": "selenium_mcg",
        "iodine_mcg": "iodine_mcg",
        "phosphorus_mg": "phosphorus_mg",
        "vitamin_a_mcg": "vitamin_a_mcg",
        "vitamin_b1_mg": "vitamin_b1_mg",
        "vitamin_b2_mg": "vitamin_b2_mg",
        "vitamin_b3_mg": "vitamin_b3_mg",
        "vitamin_b5_mg": "vitamin_b5_mg",
        "vitamin_b6_mg": "vitamin_b6_mg",
        "biotin_mcg": "biotin_mcg",
        "folate_mcg": "folate_mcg",
        "vitamin_c_mg": "vitamin_c_mg",
        "vitamin_d_mcg": "vitamin_d_mcg",
        "vitamin_e_mg": "vitamin_e_mg",
        "vitamin_k_mcg": "vitamin_k_mcg",
        "vitamin_b12_mcg": "vitamin_b12_mcg",
        "linoleic_acid_g": "linoleic_acid_g",
        "alpha_linolenic_acid_g": "alpha_linolenic_acid_g",
        "epa_dha_mg": "epa_dha_mg",
    }
    result = {
        output: float((Decimal(str(getattr(basis, source, 0))) * Decimal(str(ratio))).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        for output, source in keys.items()
    }
    return result, round(weight_g, 1) if weight_g is not None else None, round(volume_ml, 1) if volume_ml is not None else None


def match_food(session: Session, name: str) -> FoodItem | None:
    normalized = name.strip().lower()
    foods = session.exec(select(FoodItem)).all()
    for food in foods:
        names = [food.name.lower(), *[a.strip().lower() for a in food.aliases.split(",") if a.strip()]]
        if normalized in names or any(normalized in item or item in normalized for item in names):
            return food
    return None


def estimate_food_from_name(session: Session, name: str) -> FoodItem | None:
    matched = match_food(session, name)
    if matched:
        return matched
    normalized = name.strip().casefold()
    if normalized in {"鸡蛋", "水煮蛋", "煎蛋", "egg"}:
        food = FoodItem(name="鸡蛋", aliases="水煮蛋,煎蛋,egg", category="蛋类", calories_per_100g=143, protein_per_100g=12.6, fat_per_100g=9.5, carbs_per_100g=1.1, source="common_cn", data_status="standard_reference")
        session.add(food)
        session.commit()
        session.refresh(food)
        return food
    return None


def get_profile(session: Session, profile_id: int | None = None) -> Profile:
    profile = session.get(Profile, profile_id) if profile_id else session.exec(select(Profile).order_by(Profile.id)).first()
    if profile is None:
        profile = Profile()
        session.add(profile)
        session.commit()
        session.refresh(profile)
    return profile


def calculate_targets(profile: Profile) -> dict[str, int | float | str]:
    sex_offset = 5 if profile.sex == "male" else -161 if profile.sex == "female" else -78
    bmr = 10 * profile.current_weight_kg + 6.25 * profile.height_cm - 5 * profile.age + sex_offset
    activity_factor = ACTIVITY_FACTORS.get(profile.activity_level, ACTIVITY_FACTORS["light"])
    maintenance = round(bmr * activity_factor)
    deficit = DEFICITS.get(profile.deficit_level, DEFICITS["moderate"])
    calorie_target = max(1200 if profile.sex == "female" else 1500, maintenance - deficit)
    protein_base = min(profile.current_weight_kg, max(profile.target_weight_kg, profile.current_weight_kg * 0.85))
    protein_target = round(protein_base * 1.8)
    return {
        "bmr": round(bmr),
        "maintenance_calories": maintenance,
        "recommended_calories": round(calorie_target),
        "recommended_protein_g": protein_target,
        "activity_factor": activity_factor,
        "deficit": deficit,
        "formula": "Mifflin-St Jeor + activity factor - deficit; protein uses about 1.8g/kg reference body weight.",
    }


def apply_calculated_targets(profile: Profile) -> Profile:
    targets = calculate_targets(profile)
    if not profile.calorie_target_manual:
        profile.calorie_target = int(targets["recommended_calories"])
    if not profile.protein_target_manual:
        profile.protein_target_g = int(targets["recommended_protein_g"])
    return profile


def daily_totals(session: Session, target_date: date, profile_id: int | None = None) -> dict[str, float]:
    query = select(MealLog).where(MealLog.meal_date == target_date)
    if profile_id:
        query = query.where(MealLog.profile_id == profile_id)
    meals = session.exec(query).all()
    totals = {
        "calories": round(sum(item.calories for item in meals), 1),
        "protein_g": round(sum(item.protein_g for item in meals), 1),
        "fat_g": round(sum(item.fat_g for item in meals), 1),
        "carbs_g": round(sum(item.carbs_g for item in meals), 1),
    }
    for key in NUTRIENT_KEYS:
        totals[key] = round(sum(float(getattr(item, key, 0) or 0) for item in meals), 1)
    return totals


def fiber_target(profile: Profile) -> float:
    return 30 if profile.sex == "male" else 25


def daily_nutrient_targets(profile: Profile) -> dict[str, float]:
    """Concrete daily planning values for a generally healthy, non-pregnant adult.

    Energy and protein retain the app's existing weight-loss calculations. Macro
    gram goals are derived from the calorie target; micronutrients use Chinese
    adult DRIs, with sex-specific values where the profile contains enough data.
    """
    calories = float(profile.calorie_target)
    is_male = profile.sex == "male"
    is_female = profile.sex == "female"
    water_base = 1700 if is_male else 1500 if is_female else 1600
    activity_water = {
        "sedentary": 0,
        "light": 100,
        "moderate": 300,
        "active": 500,
        "very_active": 700,
    }.get(profile.activity_level, 100)
    return {
        "calories": round(calories),
        "protein_g": float(profile.protein_target_g),
        "carbs_g": round(calories * 0.50 / 4),
        "fat_g": round(calories * 0.25 / 9),
        "fiber_g": fiber_target(profile),
        "added_sugar_g": 25.0,
        "sodium_mg": 2000.0,
        "drinking_water_ml": float(water_base + activity_water),
        "potassium_mg": 2000.0,
        "calcium_mg": 800.0,
        "iron_mg": 12.0 if is_male else 20.0 if is_female else 15.0,
        "magnesium_mg": 330.0,
        "zinc_mg": 12.5 if is_male else 7.5 if is_female else 10.0,
        "selenium_mcg": 60.0,
        "iodine_mcg": 120.0,
        "phosphorus_mg": 720.0,
        "vitamin_a_mcg": 800.0 if is_male else 700.0,
        "vitamin_b1_mg": 1.4 if is_male else 1.2,
        "vitamin_b2_mg": 1.4 if is_male else 1.2,
        "vitamin_b3_mg": 14.0 if is_male else 11.0,
        "vitamin_b5_mg": 5.0,
        "vitamin_b6_mg": 1.4,
        "biotin_mcg": 40.0,
        "folate_mcg": 400.0,
        "vitamin_b12_mcg": 2.4,
        "vitamin_c_mg": 100.0,
        "vitamin_d_mcg": 10.0,
        "vitamin_e_mg": 14.0,
        "vitamin_k_mcg": 80.0,
        "linoleic_acid_g": round(calories * 0.04 / 9, 1),
        "alpha_linolenic_acid_g": round(calories * 0.005 / 9, 1),
        "epa_dha_mg": 250.0,
    }


def drinking_water_total(session: Session, target_date: date, profile_id: int | None = None) -> float:
    query = select(WaterLog).where(WaterLog.log_date == target_date)
    if profile_id:
        query = query.where(WaterLog.profile_id == profile_id)
    return round(sum(float(row.amount_ml) for row in session.exec(query).all()), 1)


def nutrition_advice(profile: Profile, totals: dict[str, float]) -> dict[str, float | str]:
    targets = daily_nutrient_targets(profile)
    target = targets["fiber_g"]
    fiber_gap = max(0, target - totals["fiber_g"])
    carbs_advice = f"碳水已摄入 {totals['carbs_g']}g，当前具体目标 {targets['carbs_g']}g；训练日前后可优先安排主食和水果。"
    gaps: list[str] = []
    if fiber_gap >= 5:
        gaps.append(f"膳食纤维还差约 {round(fiber_gap, 1)}g，可用蔬菜、豆类、燕麦补。")
    if totals["calcium_mg"] < targets["calcium_mg"] * 0.75:
        gaps.append("钙摄入偏少，可考虑牛奶、酸奶、豆腐或深绿叶菜。")
    if totals["potassium_mg"] < targets["potassium_mg"] * 0.75:
        gaps.append("钾摄入偏少，可考虑香蕉、土豆、菌菇和蔬菜。")
    if totals["iron_mg"] < targets["iron_mg"] * 0.75:
        gaps.append("铁摄入偏少，可考虑瘦肉、贝类、豆类或深绿叶菜。")
    if totals["vitamin_c_mg"] < targets["vitamin_c_mg"] * 0.75:
        gaps.append("维生素 C 偏少，可用水果、彩椒或绿叶菜补。")
    micronutrient_advice = " ".join(gaps) if gaps else "当日核心微量营养素没有明显短板；继续保持食物种类多样。"
    return {"fiber_target_g": target, "carbs_advice": carbs_advice, "micronutrient_advice": micronutrient_advice}


def seven_day_weight_avg(session: Session, target_date: date, profile_id: int | None = None) -> float | None:
    start = target_date - timedelta(days=6)
    query = select(BodyLog).where(BodyLog.log_date >= start, BodyLog.log_date <= target_date)
    if profile_id:
        query = query.where(BodyLog.profile_id == profile_id)
    logs = daily_primary_body_logs(session.exec(query.order_by(BodyLog.log_date, BodyLog.created_at)).all())
    if not logs:
        return None
    return round(mean(log.weight_kg for log in logs), 2)


BODY_METRIC_FIELDS = (
    "weight_kg", "waist_cm", "bmi", "body_fat_percent", "muscle_kg", "muscle_rate_percent", "water_percent",
    "basal_metabolism", "visceral_fat", "bone_mass_kg", "protein_percent", "body_age",
)


def body_completeness(row: BodyLog) -> int:
    return sum(getattr(row, field, None) is not None for field in BODY_METRIC_FIELDS)


def daily_primary_body_logs(rows: list[BodyLog]) -> list[BodyLog]:
    """Return the exact one-record-per-day series used by every trend calculation."""
    grouped: dict[date, list[BodyLog]] = {}
    for row in rows:
        grouped.setdefault(row.log_date, []).append(row)
    result: list[BodyLog] = []
    for day in sorted(grouped):
        group = grouped[day]
        explicit = [row for row in group if row.is_daily_primary]
        candidates = explicit or group
        result.append(max(candidates, key=lambda row: (body_completeness(row), row.created_at, row.id or 0)))
    return result


def trend_note(session: Session, target_date: date, profile_id: int | None = None) -> str:
    current = seven_day_weight_avg(session, target_date, profile_id)
    previous = seven_day_weight_avg(session, target_date - timedelta(days=7), profile_id)
    if current is None:
        return "还没有体重记录，先连续记录 7 天再判断趋势。"
    if previous is None:
        return f"当前 7 日均重约 {current} kg，样本还少，先不要被单日波动影响。"
    diff = round(current - previous, 2)
    if diff < -0.3:
        return f"7 日均重比上周下降 {abs(diff)} kg，方向有效；继续看体脂、肌肉率和训练完成率。"
    if diff > 0.3:
        return f"7 日均重比上周上升 {diff} kg，先检查近 3 天热量、盐分和睡眠，不要只看单日。"
    return "7 日均重基本持平，可能需要提高记录准确度或微调热量缺口。"


def trend_analysis(session: Session, profile: Profile, days: int = 30, target_date: date | None = None) -> dict:
    today = target_date or date.today()
    start = today - timedelta(days=days - 1)
    comparison_start = min(start, today - timedelta(days=13))
    all_bodies = session.exec(
        select(BodyLog)
        .where(BodyLog.profile_id == profile.id, BodyLog.log_date >= comparison_start, BodyLog.log_date <= today)
        .order_by(BodyLog.log_date, BodyLog.created_at)
    ).all()
    bodies = [row for row in all_bodies if row.log_date >= start]
    meals = session.exec(
        select(MealLog).where(MealLog.profile_id == profile.id, MealLog.meal_date >= start, MealLog.meal_date <= today)
    ).all()
    workouts = session.exec(
        select(WorkoutLog).where(WorkoutLog.profile_id == profile.id, WorkoutLog.log_date >= start, WorkoutLog.log_date <= today)
    ).all()

    comparison_rows = daily_primary_body_logs(all_bodies)
    body_rows = [row for row in comparison_rows if row.log_date >= start]
    unique_body_days = len(body_rows)
    data_status = "insufficient" if unique_body_days < 2 else "partial" if unique_body_days < 7 else "ready"

    current_rows = [row for row in comparison_rows if row.log_date >= today - timedelta(days=6)]
    previous_rows = [row for row in comparison_rows if today - timedelta(days=13) <= row.log_date <= today - timedelta(days=7)]
    current_avg = round(mean(row.weight_kg for row in current_rows), 2) if current_rows else None
    previous_avg = round(mean(row.weight_kg for row in previous_rows), 2) if previous_rows else None
    weekly_change = round(current_avg - previous_avg, 2) if len(current_rows) >= 4 and len(previous_rows) >= 4 and current_avg is not None and previous_avg is not None else None

    def latest_value(field: str) -> float | None:
        return next((float(getattr(row, field)) for row in reversed(body_rows) if getattr(row, field, None) is not None), None)

    def field_change(field: str) -> float | None:
        values = [float(getattr(row, field)) for row in body_rows if getattr(row, field, None) is not None]
        return round(values[-1] - values[0], 2) if len(values) >= 2 else None

    meal_days: dict[date, dict[str, float]] = {}
    for meal in meals:
        totals = meal_days.setdefault(meal.meal_date, {"calories": 0.0, "protein_g": 0.0})
        totals["calories"] += meal.calories
        totals["protein_g"] += meal.protein_g
    logged_days = len(meal_days)
    average_calories = round(mean(value["calories"] for value in meal_days.values()), 1) if meal_days else None
    average_protein = round(mean(value["protein_g"] for value in meal_days.values()), 1) if meal_days else None
    calorie_adherence = sum(1 for value in meal_days.values() if profile.calorie_target * 0.85 <= value["calories"] <= profile.calorie_target * 1.10)
    protein_adherence = sum(1 for value in meal_days.values() if value["protein_g"] >= profile.protein_target_g * 0.90)

    signals: list[dict[str, str]] = []
    actions: list[str] = []
    if unique_body_days < 2:
        summary = f"当前只有 {unique_body_days} 天身体记录，暂时不能判断趋势。"
        signals.append({"level": "info", "title": "样本不足", "detail": "至少记录 2 次才能画出变化，连续 7 天后再判断方向。"})
        actions.append("在相近时间和条件下继续记录体重，先累计至少 7 天。")
    elif weekly_change is None:
        summary = f"已记录 {unique_body_days} 天身体数据，但还没有两个较完整的 7 天窗口。"
        signals.append({"level": "info", "title": "趋势正在形成", "detail": "当前变化只作参考，不用根据单次波动调整计划。"})
        actions.append("保持记录频率，等两个 7 天窗口完整后再比较周均重。")
    elif weekly_change < -0.3:
        summary = f"7 日均重较前一周下降 {abs(weekly_change)} kg，当前方向有效。"
        signals.append({"level": "good", "title": "体重趋势下降", "detail": "继续观察体脂、肌肉率、训练表现和饥饿感，不必进一步加大缺口。"})
    elif weekly_change > 0.3:
        summary = f"7 日均重较前一周上升 {weekly_change} kg，需要结合记录完整度判断。"
        signals.append({"level": "watch", "title": "均重出现上升", "detail": "先排查盐分、碳水、睡眠和漏记，不把单周变化直接当作脂肪增加。"})
        actions.append("检查最近一周漏记、外食、盐分和睡眠，再决定是否调整热量。")
    else:
        summary = "两个 7 天窗口的均重基本持平。"
        signals.append({"level": "watch", "title": "均重基本持平", "detail": "先确认饮食记录准确度和执行天数，再考虑微调计划。"})

    if logged_days == 0:
        signals.append({"level": "watch", "title": "缺少饮食记录", "detail": "当前无法判断热量和蛋白执行情况。"})
        actions.append("至少连续记录 3 天饮食，优先保证克重准确。")
    else:
        signals.append({
            "level": "good" if protein_adherence >= max(1, round(logged_days * 0.6)) else "watch",
            "title": "饮食执行",
            "detail": f"{logged_days} 个记录日中，热量达标 {calorie_adherence} 天，蛋白达标 {protein_adherence} 天。",
        })
        if protein_adherence < max(1, round(logged_days * 0.6)):
            actions.append("下一阶段先提高蛋白达标天数，不用同时做多项激进调整。")
    if workouts:
        signals.append({"level": "good", "title": "训练记录", "detail": f"所选周期共记录 {len(workouts)} 次训练。"})

    daily_series = []
    raw_by_day: dict[date, list[BodyLog]] = {}
    for row in bodies:
        raw_by_day.setdefault(row.log_date, []).append(row)
    for row in body_rows:
        group = raw_by_day.get(row.log_date, [row])
        weights = [item.weight_kg for item in group]
        daily_series.append({
            "date": row.log_date.isoformat(), "primary_id": row.id, "record_count": len(group),
            "weight_min": min(weights), "weight_max": max(weights),
            **{field: getattr(row, field, None) for field in BODY_METRIC_FIELDS},
            "ranges": {
                field: {
                    "min": min(values), "max": max(values),
                }
                for field in BODY_METRIC_FIELDS
                if (values := [getattr(item, field) for item in group if getattr(item, field, None) is not None])
            },
        })

    return {
        "range_days": days,
        "sample_count": len(bodies),
        "unique_body_days": unique_body_days,
        "data_status": data_status,
        "latest_weight_kg": latest_value("weight_kg"),
        "target_weight_kg": profile.target_weight_kg,
        "weight_7d_avg": current_avg,
        "previous_7d_avg": previous_avg if len(previous_rows) >= 4 else None,
        "weekly_change_kg": weekly_change,
        "latest_body_fat_percent": latest_value("body_fat_percent"),
        "body_fat_change_pp": field_change("body_fat_percent"),
        "latest_muscle_rate_percent": latest_value("muscle_rate_percent"),
        "muscle_rate_change_pp": field_change("muscle_rate_percent"),
        "latest_waist_cm": latest_value("waist_cm"),
        "waist_change_cm": field_change("waist_cm"),
        "logged_days": logged_days,
        "average_calories": average_calories,
        "calorie_target": profile.calorie_target,
        "calorie_adherence_days": calorie_adherence,
        "average_protein_g": average_protein,
        "protein_target_g": profile.protein_target_g,
        "protein_adherence_days": protein_adherence,
        "workouts_count": len(workouts),
        "summary": summary,
        "signals": signals,
        "next_actions": actions[:3],
        "daily_series": daily_series,
    }


def context_snapshot(
    session: Session,
    target_date: date | None = None,
    profile_id: int | None = None,
    session_id: int | None = None,
) -> str:
    today = target_date or date.today()
    profile = get_profile(session, profile_id)
    totals = daily_totals(session, today, profile.id)
    advice = nutrition_advice(profile, totals)
    nutrient_targets = daily_nutrient_targets(profile)
    water_total = drinking_water_total(session, today, profile.id)
    calorie_remaining = round(profile.calorie_target - totals["calories"], 1)
    protein_remaining = round(profile.protein_target_g - totals["protein_g"], 1)
    fiber_remaining = round(float(advice["fiber_target_g"]) - totals["fiber_g"], 1)
    workouts_query = select(WorkoutLog).where(WorkoutLog.log_date == today)
    memories_query = select(UserMemory).where(UserMemory.session_id == session_id) if session_id else None
    if profile.id:
        workouts_query = workouts_query.where(WorkoutLog.profile_id == profile.id)
        if memories_query is not None:
            memories_query = memories_query.where(UserMemory.profile_id == profile.id)
    workouts = session.exec(workouts_query).all()
    memories = session.exec(memories_query.order_by(UserMemory.created_at.desc()).limit(20)).all() if memories_query is not None else []
    return "\n".join(
        [
            f"用户目标: 当前 {profile.current_weight_kg}kg, 目标 {profile.target_weight_kg}kg, 今日热量目标 {profile.calorie_target}kcal, 蛋白目标 {profile.protein_target_g}g。",
            f"今日具体差额: 热量目标 {profile.calorie_target}kcal，已摄入 {totals['calories']}kcal，差额 {calorie_remaining}kcal；蛋白目标 {profile.protein_target_g}g，已摄入 {totals['protein_g']}g，差额 {protein_remaining}g；膳食纤维目标 {advice['fiber_target_g']}g，已摄入 {totals['fiber_g']}g，差额 {fiber_remaining}g。差额为负表示已经超出。",
            "今日个体化具体目标（不是百分比）: " + ", ".join(f"{key} {value:g}" for key, value in nutrient_targets.items()) + "。",
            "今日实际营养快照（食材未录入的营养素会为0，不能据此断言真实摄入为0）: " + ", ".join(f"{key} {totals[key]:g}" for key in NUTRIENT_KEYS) + f"；单独饮水记录 drinking_water_ml {water_total:g}。",
            f"今日训练: {len(workouts)} 条记录。",
            f"体重趋势: {trend_note(session, today, profile.id)}",
            "本聊天已记录偏好: " + ("; ".join(memory.content for memory in memories) if memories else "暂无"),
        ]
    )


def detect_memory_candidates(message: str) -> list[str]:
    triggers = ["不爱吃", "不喜欢", "忌口", "过敏", "喜欢吃", "常吃", "不能吃", "训练偏好", "目标"]
    if any(trigger in message for trigger in triggers):
        return [message.strip()[:200]]
    return []
