from pathlib import Path
from uuid import uuid4
import hashlib
import json
import mimetypes

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine, select

from .config import get_settings
from .models import (
    AssistantActionDraft, AssistantActionGroup, BackupSnapshot, FoodDraft, FoodItem, FoodLabelPhoto, FoodMedia, FoodNutritionBasis,
    BodyLog, MealDraft, MealLog, MealPhoto, MediaAsset, Profile, ScalePhoto,
)
from .services import apply_calculated_targets, normalize_profile_name
from .food_actions import normalize_food_name
from .vault import DATA_DIR


settings = get_settings()
(DATA_DIR / "uploads").mkdir(parents=True, exist_ok=True)
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


SEED_FOODS = [
    ("米饭", "白米饭,米饭熟", 116, 2.6, 0.3, 25.9),
    ("馒头", "白馒头", 223, 7.0, 1.1, 47.0),
    ("面条", "煮面条,白面条", 110, 3.8, 0.4, 22.0),
    ("鸡胸肉", "鸡胸,鸡肉", 165, 31.0, 3.6, 0.0),
    ("鸡蛋", "水煮蛋,煎蛋,egg", 143, 12.6, 9.5, 1.1),
    ("牛肉", "瘦牛肉", 125, 20.0, 4.2, 0.0),
    ("猪里脊", "瘦猪肉", 155, 20.2, 7.9, 0.0),
    ("三文鱼", "鲑鱼", 208, 20.0, 13.0, 0.0),
    ("豆腐", "北豆腐", 81, 8.1, 3.7, 4.2),
    ("西兰花", "绿花菜", 34, 2.8, 0.4, 6.6),
    ("生菜", " lettuce", 15, 1.4, 0.2, 2.9),
    ("番茄", "西红柿", 18, 0.9, 0.2, 3.9),
    ("黄瓜", "青瓜", 16, 0.7, 0.1, 3.6),
    ("苹果", "红苹果", 52, 0.3, 0.2, 14.0),
    ("香蕉", "banana", 89, 1.1, 0.3, 22.8),
    ("牛奶", "纯牛奶", 54, 3.2, 3.2, 3.4),
    ("无糖酸奶", "希腊酸奶", 65, 5.5, 2.0, 6.0),
    ("花生", "花生米", 567, 25.8, 49.2, 16.1),
    ("薯片", "膨化食品", 536, 6.6, 34.6, 52.9),
    ("奶茶", "珍珠奶茶", 52, 0.8, 1.8, 8.5),
]

SEED_NUTRIENTS = {
    "米饭": dict(fiber_per_100g=0.3, sugar_per_100g=0.1, sodium_mg_per_100g=1, potassium_mg_per_100g=30, calcium_mg_per_100g=7, iron_mg_per_100g=0.2),
    "馒头": dict(fiber_per_100g=1.3, sugar_per_100g=1.4, sodium_mg_per_100g=165, potassium_mg_per_100g=138, calcium_mg_per_100g=18, iron_mg_per_100g=1.4),
    "面条": dict(fiber_per_100g=1.2, sugar_per_100g=0.4, sodium_mg_per_100g=1, potassium_mg_per_100g=38, calcium_mg_per_100g=4, iron_mg_per_100g=0.4),
    "鸡胸肉": dict(sodium_mg_per_100g=74, potassium_mg_per_100g=256, calcium_mg_per_100g=15, iron_mg_per_100g=1.0, vitamin_b12_mcg_per_100g=0.3),
    "鸡蛋": dict(sodium_mg_per_100g=142, potassium_mg_per_100g=138, calcium_mg_per_100g=56, iron_mg_per_100g=1.8, vitamin_a_mcg_per_100g=160, vitamin_d_mcg_per_100g=2.0, vitamin_b12_mcg_per_100g=0.9),
    "牛肉": dict(sodium_mg_per_100g=72, potassium_mg_per_100g=318, calcium_mg_per_100g=7, iron_mg_per_100g=2.6, vitamin_b12_mcg_per_100g=2.0),
    "猪里脊": dict(sodium_mg_per_100g=53, potassium_mg_per_100g=350, calcium_mg_per_100g=6, iron_mg_per_100g=1.0, vitamin_b12_mcg_per_100g=0.7),
    "三文鱼": dict(sodium_mg_per_100g=59, potassium_mg_per_100g=363, calcium_mg_per_100g=9, iron_mg_per_100g=0.3, vitamin_d_mcg_per_100g=10, vitamin_b12_mcg_per_100g=3.2),
    "豆腐": dict(fiber_per_100g=0.4, sodium_mg_per_100g=7, potassium_mg_per_100g=121, calcium_mg_per_100g=164, iron_mg_per_100g=1.9),
    "西兰花": dict(fiber_per_100g=2.6, sugar_per_100g=1.7, sodium_mg_per_100g=33, potassium_mg_per_100g=316, calcium_mg_per_100g=47, iron_mg_per_100g=0.7, vitamin_a_mcg_per_100g=31, vitamin_c_mg_per_100g=89),
    "生菜": dict(fiber_per_100g=1.3, sugar_per_100g=0.8, sodium_mg_per_100g=28, potassium_mg_per_100g=194, calcium_mg_per_100g=36, iron_mg_per_100g=0.9, vitamin_a_mcg_per_100g=370, vitamin_c_mg_per_100g=9),
    "番茄": dict(fiber_per_100g=1.2, sugar_per_100g=2.6, sodium_mg_per_100g=5, potassium_mg_per_100g=237, calcium_mg_per_100g=10, iron_mg_per_100g=0.3, vitamin_a_mcg_per_100g=42, vitamin_c_mg_per_100g=14),
    "黄瓜": dict(fiber_per_100g=0.5, sugar_per_100g=1.7, sodium_mg_per_100g=2, potassium_mg_per_100g=147, calcium_mg_per_100g=16, iron_mg_per_100g=0.3, vitamin_c_mg_per_100g=3),
    "苹果": dict(fiber_per_100g=2.4, sugar_per_100g=10.4, sodium_mg_per_100g=1, potassium_mg_per_100g=107, calcium_mg_per_100g=6, iron_mg_per_100g=0.1, vitamin_c_mg_per_100g=5),
    "香蕉": dict(fiber_per_100g=2.6, sugar_per_100g=12.2, sodium_mg_per_100g=1, potassium_mg_per_100g=358, calcium_mg_per_100g=5, iron_mg_per_100g=0.3, vitamin_c_mg_per_100g=9),
    "牛奶": dict(sugar_per_100g=5, sodium_mg_per_100g=44, potassium_mg_per_100g=150, calcium_mg_per_100g=120, iron_mg_per_100g=0.0, vitamin_d_mcg_per_100g=0.1, vitamin_b12_mcg_per_100g=0.4),
    "无糖酸奶": dict(sugar_per_100g=4, sodium_mg_per_100g=36, potassium_mg_per_100g=141, calcium_mg_per_100g=110, iron_mg_per_100g=0.1, vitamin_b12_mcg_per_100g=0.5),
    "花生": dict(fiber_per_100g=8.5, sugar_per_100g=4.7, sodium_mg_per_100g=18, potassium_mg_per_100g=705, calcium_mg_per_100g=92, iron_mg_per_100g=4.6),
    "薯片": dict(fiber_per_100g=4.8, sugar_per_100g=0.5, sodium_mg_per_100g=525, potassium_mg_per_100g=1275, calcium_mg_per_100g=24, iron_mg_per_100g=1.6, vitamin_c_mg_per_100g=31),
    "奶茶": dict(sugar_per_100g=7, sodium_mg_per_100g=25, potassium_mg_per_100g=45, calcium_mg_per_100g=35),
}


def init_db() -> None:
    SQLModel.metadata.create_all(engine)
    ensure_schema()
    default_profile_id: int | None = None
    with Session(engine) as session:
        profile = session.exec(select(Profile).order_by(Profile.id)).first()
        if not profile:
            session.add(Profile())
            session.commit()
            profile = session.exec(select(Profile).order_by(Profile.id)).first()
        default_profile_id = profile.id if profile else None
        existing = {food.name for food in session.exec(select(FoodItem)).all()}
        for name, aliases, calories, protein, fat, carbs in SEED_FOODS:
            if name not in existing:
                session.add(
                    FoodItem(
                        name=name,
                        normalized_name=normalize_food_name(name),
                        aliases=aliases,
                        calories_per_100g=calories,
                        protein_per_100g=protein,
                        fat_per_100g=fat,
                        carbs_per_100g=carbs,
                        **SEED_NUTRIENTS.get(name, {}),
                        source="common_cn",
                        category={"鸡蛋": "蛋类", "三文鱼": "水产海鲜", "牛奶": "奶及奶制品", "无糖酸奶": "奶及奶制品", "花生": "坚果种子", "奶茶": "饮料", "薯片": "零食甜品"}.get(name, "主食谷薯" if name in {"米饭", "馒头", "面条"} else "肉禽" if name in {"鸡胸肉", "牛肉", "猪里脊"} else "豆类及豆制品" if name == "豆腐" else "蔬菜" if name in {"西兰花", "生菜", "番茄", "黄瓜"} else "水果" if name in {"苹果", "香蕉"} else "待分类"),
                        data_status="standard_reference",
                    )
                )
        for food in session.exec(select(FoodItem)).all():
            if food.name == "鸡蛋" and "egg" not in food.aliases.lower().split(","):
                food.aliases = f"{food.aliases},egg".strip(",")
            nutrients = SEED_NUTRIENTS.get(food.name)
            if nutrients and food.source == "common_cn":
                for key, value in nutrients.items():
                    if not getattr(food, key, 0):
                        setattr(food, key, value)
                session.add(food)
        for item in session.exec(select(Profile)).all():
            item.normalized_name = normalize_profile_name(item.name)
            if not item.storage_key:
                item.storage_key = uuid4().hex
            session.add(apply_calculated_targets(item))
        session.commit()
        with engine.begin() as conn:
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ux_profile_normalized_name ON profile(normalized_name)"))
        merge_duplicate_profiles(session)
        for food in session.exec(select(FoodItem)).all():
            existing_basis = session.exec(select(FoodNutritionBasis).where(FoodNutritionBasis.food_id == food.id)).first()
            if not existing_basis:
                session.add(
                    FoodNutritionBasis(
                        food_id=food.id or 0,
                        basis_amount=100,
                        basis_unit="g",
                        serving_weight_g=food.serving_size_g,
                        calories=food.calories_per_100g,
                        protein_g=food.protein_per_100g,
                        fat_g=food.fat_per_100g,
                        carbs_g=food.carbs_per_100g,
                        fiber_g=food.fiber_per_100g,
                        sugar_g=food.sugar_per_100g,
                        added_sugar_g=food.added_sugar_per_100g,
                        water_ml=food.water_ml_per_100g,
                        sodium_mg=food.sodium_mg_per_100g,
                        potassium_mg=food.potassium_mg_per_100g,
                        calcium_mg=food.calcium_mg_per_100g,
                        iron_mg=food.iron_mg_per_100g,
                        magnesium_mg=food.magnesium_mg_per_100g,
                        zinc_mg=food.zinc_mg_per_100g,
                        selenium_mcg=food.selenium_mcg_per_100g,
                        iodine_mcg=food.iodine_mcg_per_100g,
                        phosphorus_mg=food.phosphorus_mg_per_100g,
                        vitamin_a_mcg=food.vitamin_a_mcg_per_100g,
                        vitamin_b1_mg=food.vitamin_b1_mg_per_100g,
                        vitamin_b2_mg=food.vitamin_b2_mg_per_100g,
                        vitamin_b3_mg=food.vitamin_b3_mg_per_100g,
                        vitamin_b5_mg=food.vitamin_b5_mg_per_100g,
                        vitamin_b6_mg=food.vitamin_b6_mg_per_100g,
                        biotin_mcg=food.biotin_mcg_per_100g,
                        folate_mcg=food.folate_mcg_per_100g,
                        vitamin_c_mg=food.vitamin_c_mg_per_100g,
                        vitamin_d_mcg=food.vitamin_d_mcg_per_100g,
                        vitamin_e_mg=food.vitamin_e_mg_per_100g,
                        vitamin_k_mcg=food.vitamin_k_mcg_per_100g,
                        vitamin_b12_mcg=food.vitamin_b12_mcg_per_100g,
                        linoleic_acid_g=food.linoleic_acid_g_per_100g,
                        alpha_linolenic_acid_g=food.alpha_linolenic_acid_g_per_100g,
                        epa_dha_mg=food.epa_dha_mg_per_100g,
                        raw_text=food.nutrition_text,
                        source=food.source,
                        estimated=food.estimated,
                    )
                )
        for log in session.exec(select(MealLog)).all():
            if log.amount is None:
                log.amount = log.grams
                log.amount_unit = "g"
                log.actual_weight_g = log.grams
                session.add(log)
        session.commit()
        migrate_legacy_media(session)
    if default_profile_id:
        backfill_profile_ids(default_profile_id)


def backfill_profile_ids(profile_id: int) -> None:
    tables = ["mealphoto", "mealdraft", "meallog", "waterlog", "bodylog", "scalephoto", "scaledraft", "workoutlog", "chatsession", "usermemory"]
    with engine.begin() as conn:
        for table in tables:
            conn.execute(text(f"UPDATE {table} SET profile_id = :profile_id WHERE profile_id IS NULL"), {"profile_id": profile_id})


def merge_duplicate_profiles(session: Session) -> None:
    profiles = session.exec(select(Profile).order_by(Profile.id)).all()
    canonical: dict[str, Profile] = {}
    profile_tables = [
        "mealphoto", "mealdraft", "meallog", "waterlog", "bodylog", "scalephoto", "scaledraft",
        "workoutlog", "trainingplan", "chatsession", "usermemory", "moduledraft",
        "assistantactiondraft", "mediaasset",
    ]
    for profile in profiles:
        key = normalize_profile_name(profile.name)
        profile.normalized_name = key
        if key not in canonical:
            canonical[key] = profile
            session.add(profile)
            continue
        keep = canonical[key]
        with engine.begin() as conn:
            for table in profile_tables:
                columns = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()}
                if "profile_id" in columns:
                    conn.execute(text(f"UPDATE {table} SET profile_id = :keep WHERE profile_id = :duplicate"), {"keep": keep.id, "duplicate": profile.id})
        session.delete(profile)
    session.commit()


def migrate_legacy_media(session: Session) -> None:
    from .vault import ROOT, store_stream

    label_map: dict[int, int] = {}
    meal_map: dict[int, int] = {}

    def migrate(path_value: str, profile_id: int | None, kind: str) -> MediaAsset | None:
        path = Path(path_value)
        if not path.is_absolute():
            path = ROOT / path
        if not path.exists() or not path.is_file():
            return None
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        existing = session.exec(select(MediaAsset).where(MediaAsset.sha256 == digest, MediaAsset.profile_id == profile_id, MediaAsset.kind == kind)).first()
        if existing:
            return existing
        with path.open("rb") as handle:
            return store_stream(session, handle, path.name, mimetypes.guess_type(path.name)[0] or "application/octet-stream", profile_id, kind)

    for photo in session.exec(select(FoodLabelPhoto)).all():
        asset = migrate(photo.file_path, None, "food-label-legacy")
        if asset and photo.id:
            label_map[photo.id] = asset.id or 0
    for photo in session.exec(select(MealPhoto)).all():
        asset = migrate(photo.file_path, photo.profile_id, "meal-legacy")
        if asset and photo.id:
            meal_map[photo.id] = asset.id or 0
    for photo in session.exec(select(ScalePhoto)).all():
        migrate(photo.file_path, photo.profile_id, "scale-legacy")

    for draft in session.exec(select(FoodDraft)).all():
        if draft.media_ids_json and draft.media_ids_json != "[]":
            continue
        try:
            ids = [label_map[item] for item in json.loads(draft.photo_ids_json or "[]") if item in label_map]
        except (TypeError, ValueError, json.JSONDecodeError):
            ids = []
        if ids:
            draft.media_ids_json = json.dumps(ids)
            session.add(draft)
    for draft in session.exec(select(MealDraft)).all():
        if (not draft.media_ids_json or draft.media_ids_json == "[]") and draft.photo_id in meal_map:
            draft.media_ids_json = json.dumps([meal_map[draft.photo_id]])
            session.add(draft)
    for log in session.exec(select(MealLog)).all():
        if (not log.media_ids_json or log.media_ids_json == "[]") and log.photo_id in meal_map:
            log.media_ids_json = json.dumps([meal_map[log.photo_id]])
            session.add(log)
    for food in session.exec(select(FoodItem)).all():
        try:
            legacy_ids = json.loads(food.source_images_json or "[]")
        except (TypeError, ValueError, json.JSONDecodeError):
            legacy_ids = []
        for index, legacy_id in enumerate(legacy_ids):
            media_id = label_map.get(legacy_id)
            if media_id and not session.exec(select(FoodMedia).where(FoodMedia.food_id == food.id, FoodMedia.media_id == media_id)).first():
                session.add(FoodMedia(food_id=food.id or 0, media_id=media_id, is_primary=index == 0, sort_order=index))
    session.commit()


def ensure_schema() -> None:
    nutrient_food_columns = {
        "fiber_per_100g": "FLOAT DEFAULT 0",
        "sugar_per_100g": "FLOAT DEFAULT 0",
        "added_sugar_per_100g": "FLOAT DEFAULT 0",
        "water_ml_per_100g": "FLOAT DEFAULT 0",
        "sodium_mg_per_100g": "FLOAT DEFAULT 0",
        "potassium_mg_per_100g": "FLOAT DEFAULT 0",
        "calcium_mg_per_100g": "FLOAT DEFAULT 0",
        "iron_mg_per_100g": "FLOAT DEFAULT 0",
        "magnesium_mg_per_100g": "FLOAT DEFAULT 0",
        "zinc_mg_per_100g": "FLOAT DEFAULT 0",
        "selenium_mcg_per_100g": "FLOAT DEFAULT 0",
        "iodine_mcg_per_100g": "FLOAT DEFAULT 0",
        "phosphorus_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_a_mcg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b1_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b2_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b3_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b5_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b6_mg_per_100g": "FLOAT DEFAULT 0",
        "biotin_mcg_per_100g": "FLOAT DEFAULT 0",
        "folate_mcg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_c_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_d_mcg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_e_mg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_k_mcg_per_100g": "FLOAT DEFAULT 0",
        "vitamin_b12_mcg_per_100g": "FLOAT DEFAULT 0",
        "linoleic_acid_g_per_100g": "FLOAT DEFAULT 0",
        "alpha_linolenic_acid_g_per_100g": "FLOAT DEFAULT 0",
        "epa_dha_mg_per_100g": "FLOAT DEFAULT 0",
    }
    nutrient_log_columns = {
        "fiber_g": "FLOAT DEFAULT 0",
        "sugar_g": "FLOAT DEFAULT 0",
        "added_sugar_g": "FLOAT DEFAULT 0",
        "water_ml": "FLOAT DEFAULT 0",
        "sodium_mg": "FLOAT DEFAULT 0",
        "potassium_mg": "FLOAT DEFAULT 0",
        "calcium_mg": "FLOAT DEFAULT 0",
        "iron_mg": "FLOAT DEFAULT 0",
        "magnesium_mg": "FLOAT DEFAULT 0",
        "zinc_mg": "FLOAT DEFAULT 0",
        "selenium_mcg": "FLOAT DEFAULT 0",
        "iodine_mcg": "FLOAT DEFAULT 0",
        "phosphorus_mg": "FLOAT DEFAULT 0",
        "vitamin_a_mcg": "FLOAT DEFAULT 0",
        "vitamin_b1_mg": "FLOAT DEFAULT 0",
        "vitamin_b2_mg": "FLOAT DEFAULT 0",
        "vitamin_b3_mg": "FLOAT DEFAULT 0",
        "vitamin_b5_mg": "FLOAT DEFAULT 0",
        "vitamin_b6_mg": "FLOAT DEFAULT 0",
        "biotin_mcg": "FLOAT DEFAULT 0",
        "folate_mcg": "FLOAT DEFAULT 0",
        "vitamin_c_mg": "FLOAT DEFAULT 0",
        "vitamin_d_mcg": "FLOAT DEFAULT 0",
        "vitamin_e_mg": "FLOAT DEFAULT 0",
        "vitamin_k_mcg": "FLOAT DEFAULT 0",
        "vitamin_b12_mcg": "FLOAT DEFAULT 0",
        "linoleic_acid_g": "FLOAT DEFAULT 0",
        "alpha_linolenic_acid_g": "FLOAT DEFAULT 0",
        "epa_dha_mg": "FLOAT DEFAULT 0",
    }
    table_columns = {
        "mealphoto": {"profile_id": "INTEGER"},
        "meallog": {
            "profile_id": "INTEGER",
            "food_id": "INTEGER",
            "amount": "FLOAT",
            "amount_unit": "VARCHAR DEFAULT 'g'",
            "actual_weight_g": "FLOAT",
            "actual_volume_ml": "FLOAT",
            "media_ids_json": "VARCHAR DEFAULT '[]'",
            **nutrient_log_columns,
        },
        "bodylog": {
            "profile_id": "INTEGER",
            "bmi": "FLOAT",
            "body_fat_percent": "FLOAT",
            "muscle_kg": "FLOAT",
            "muscle_rate_percent": "FLOAT",
            "water_percent": "FLOAT",
            "basal_metabolism": "FLOAT",
            "visceral_fat": "FLOAT",
            "bone_mass_kg": "FLOAT",
            "protein_percent": "FLOAT",
            "body_age": "FLOAT",
            "source": "VARCHAR DEFAULT 'manual'",
            "metrics_json": "VARCHAR DEFAULT '{}'",
            "is_daily_primary": "BOOLEAN DEFAULT 0",
            "is_duplicate": "BOOLEAN DEFAULT 0",
        },
        "workoutlog": {
            "profile_id": "INTEGER",
            "plan_id": "INTEGER",
            "estimated_calories_kcal": "FLOAT",
            "estimate_min_kcal": "FLOAT",
            "estimate_max_kcal": "FLOAT",
            "estimation_basis": "VARCHAR DEFAULT ''",
        },
        "scalephoto": {"profile_id": "INTEGER"},
        "scaledraft": {"profile_id": "INTEGER", "muscle_rate_percent": "FLOAT"},
        "chatsession": {"profile_id": "INTEGER"},
        "chatmessage": {"mode": "VARCHAR DEFAULT ''", "notice": "VARCHAR DEFAULT ''"},
        "usermemory": {"profile_id": "INTEGER"},
        "fooditem": {
            **nutrient_food_columns,
            "normalized_name": "VARCHAR DEFAULT ''",
            "data_status": "VARCHAR DEFAULT 'standard_reference'", "estimate_min_kcal": "FLOAT", "estimate_max_kcal": "FLOAT", "estimate_error_percent": "FLOAT", "estimation_basis": "VARCHAR DEFAULT ''", "confirmed_at": "DATETIME", "raw_energy_value": "FLOAT", "raw_energy_unit": "VARCHAR DEFAULT 'kcal'", "raw_energy_basis_amount": "FLOAT DEFAULT 100", "raw_energy_basis_unit": "VARCHAR DEFAULT 'g'",
            "brand": "VARCHAR DEFAULT ''",
            "spec": "VARCHAR DEFAULT ''",
            "barcode": "VARCHAR DEFAULT ''",
            "category": "VARCHAR DEFAULT '未分类'",
            "tags": "VARCHAR DEFAULT ''",
            "ingredients_text": "VARCHAR DEFAULT ''",
            "nutrition_text": "VARCHAR DEFAULT ''",
            "serving_size_g": "FLOAT",
            "source_images_json": "VARCHAR DEFAULT '[]'",
            "confidence": "FLOAT DEFAULT 1",
            "is_active": "BOOLEAN DEFAULT 1",
            "updated_at": "DATETIME",
            "preparation_state": "VARCHAR DEFAULT 'as_sold'", "cooking_method": "VARCHAR DEFAULT ''", "cooking_assumptions": "VARCHAR DEFAULT ''",
            "yield_rate": "FLOAT", "yield_min": "FLOAT", "yield_max": "FLOAT", "fat_retention_rate": "FLOAT", "calculation_basis": "VARCHAR DEFAULT ''", "raw_nutrition_json": "VARCHAR DEFAULT '{}'",
        },
        "foodnutritionbasis": {
            "added_sugar_g": "FLOAT DEFAULT 0", "water_ml": "FLOAT DEFAULT 0",
            "magnesium_mg": "FLOAT DEFAULT 0", "zinc_mg": "FLOAT DEFAULT 0", "selenium_mcg": "FLOAT DEFAULT 0",
            "iodine_mcg": "FLOAT DEFAULT 0", "phosphorus_mg": "FLOAT DEFAULT 0", "vitamin_b1_mg": "FLOAT DEFAULT 0",
            "vitamin_b2_mg": "FLOAT DEFAULT 0", "vitamin_b3_mg": "FLOAT DEFAULT 0", "vitamin_b5_mg": "FLOAT DEFAULT 0",
            "vitamin_b6_mg": "FLOAT DEFAULT 0", "biotin_mcg": "FLOAT DEFAULT 0", "folate_mcg": "FLOAT DEFAULT 0",
            "vitamin_e_mg": "FLOAT DEFAULT 0", "vitamin_k_mcg": "FLOAT DEFAULT 0", "linoleic_acid_g": "FLOAT DEFAULT 0",
            "alpha_linolenic_acid_g": "FLOAT DEFAULT 0", "epa_dha_mg": "FLOAT DEFAULT 0",
        },
        "fooddraft": {**nutrient_food_columns, "media_ids_json": "VARCHAR DEFAULT '[]'", "data_status": "VARCHAR DEFAULT 'estimate_pending'", "estimate_min_kcal": "FLOAT", "estimate_max_kcal": "FLOAT", "estimate_error_percent": "FLOAT", "estimation_basis": "VARCHAR DEFAULT ''", "raw_energy_value": "FLOAT", "raw_energy_unit": "VARCHAR DEFAULT 'kcal'", "raw_energy_basis_amount": "FLOAT DEFAULT 100", "raw_energy_basis_unit": "VARCHAR DEFAULT 'g'", "preparation_state": "VARCHAR DEFAULT 'as_sold'", "cooking_method": "VARCHAR DEFAULT ''", "cooking_assumptions": "VARCHAR DEFAULT ''", "yield_rate": "FLOAT", "yield_min": "FLOAT", "yield_max": "FLOAT", "fat_retention_rate": "FLOAT", "calculation_basis": "VARCHAR DEFAULT ''", "raw_nutrition_json": "VARCHAR DEFAULT '{}'"},
        "assistantactiondraft": {
            "data_status": "VARCHAR DEFAULT 'estimate_pending'", "estimate_min_kcal": "FLOAT", "estimate_max_kcal": "FLOAT", "estimate_error_percent": "FLOAT", "estimation_basis": "VARCHAR DEFAULT ''", "raw_energy_value": "FLOAT", "raw_energy_unit": "VARCHAR DEFAULT 'kcal'", "raw_energy_basis_amount": "FLOAT DEFAULT 100", "raw_energy_basis_unit": "VARCHAR DEFAULT 'g'",
            "group_id": "VARCHAR DEFAULT ''", "sequence": "INTEGER DEFAULT 0", "tool_name": "VARCHAR DEFAULT ''", "operation": "VARCHAR DEFAULT 'create'", "payload_json": "VARCHAR DEFAULT '{}'", "candidates_json": "VARCHAR DEFAULT '[]'", "before_json": "VARCHAR DEFAULT '{}'", "result_json": "VARCHAR DEFAULT '{}'",
            "version": "INTEGER DEFAULT 1", "source_snapshot_json": "VARCHAR DEFAULT '{}'", "validation_json": "VARCHAR DEFAULT '{}'", "edited_by_user": "BOOLEAN DEFAULT 0", "confirmed_at": "DATETIME", "cancelled_at": "DATETIME", "updated_at": "DATETIME",
        },
        "usermemory": {"session_id": "INTEGER"},
        "profile": {
            "normalized_name": "VARCHAR DEFAULT ''",
            "storage_key": "VARCHAR DEFAULT ''",
            "calorie_target_manual": "BOOLEAN DEFAULT 0",
            "protein_target_manual": "BOOLEAN DEFAULT 0",
            "deficit_level": "VARCHAR DEFAULT 'moderate'",
        },
        "mealdraft": {
            "profile_id": "INTEGER",
            "upload_batch_id": "INTEGER",
            "media_ids_json": "VARCHAR DEFAULT '[]'",
            "amount_estimate": "FLOAT DEFAULT 100",
            "amount_min": "FLOAT DEFAULT 70",
            "amount_max": "FLOAT DEFAULT 140",
            "amount_unit": "VARCHAR DEFAULT 'g'",
            "estimation_basis": "VARCHAR DEFAULT ''",
            "reference_detected": "BOOLEAN DEFAULT 0",
            **nutrient_log_columns,
        },
    }
    with engine.begin() as conn:
        for table, columns in table_columns.items():
            existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()}
            for column, ddl in columns.items():
                if column not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        conn.execute(text(
            "UPDATE mealdraft SET amount_estimate=grams_estimate, amount_min=grams_min, amount_max=grams_max "
            "WHERE amount_unit='g' AND estimation_basis='' AND reference_detected=0 "
            "AND amount_estimate=100 AND amount_min=70 AND amount_max=140"
        ))
        chat_columns = {row[1] for row in conn.execute(text("PRAGMA table_info(chatmessage)")).fetchall()}
        if "turn_id" not in chat_columns:
            conn.execute(text("ALTER TABLE chatmessage ADD COLUMN turn_id VARCHAR DEFAULT ''"))
        if "attachments_json" not in chat_columns:
            conn.execute(text("ALTER TABLE chatmessage ADD COLUMN attachments_json VARCHAR DEFAULT '[]'"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_fooditem_normalized_name ON fooditem (normalized_name)"))
    migrate_assistant_action_groups()
    backfill_food_normalized_names()
    expire_invalid_food_placeholders()
    backfill_muscle_rates()
    backfill_daily_primary_body_logs()


def _muscle_rate_from_json(raw_json: str | None) -> float | None:
    try:
        payload = json.loads(raw_json or "{}")
    except (TypeError, ValueError, json.JSONDecodeError):
        return None

    aliases = ("muscle_rate_percent", "muscle_percentage", "muscle_percent", "muscle_rate")

    def find(value) -> float | None:
        if isinstance(value, dict):
            for alias in aliases:
                candidate = value.get(alias)
                if candidate is not None and not isinstance(candidate, bool):
                    try:
                        number = float(candidate)
                    except (TypeError, ValueError):
                        continue
                    if 0 <= number <= 100:
                        return round(number, 1)
            for nested in value.values():
                found = find(nested)
                if found is not None:
                    return found
        elif isinstance(value, list):
            for nested in value:
                found = find(nested)
                if found is not None:
                    return found
        return None

    return find(payload)


def backfill_muscle_rates() -> None:
    """Restore historical muscle-rate values without overwriting explicit data."""
    with engine.begin() as conn:
        for table, json_column in (("bodylog", "metrics_json"), ("scaledraft", "extra_json")):
            rows = conn.execute(text(
                f"SELECT id, weight_kg, muscle_kg, {json_column} FROM {table} WHERE muscle_rate_percent IS NULL"
            )).fetchall()
            for row in rows:
                rate = _muscle_rate_from_json(row[3])
                if rate is None and row[1] and row[2] is not None:
                    rate = round(float(row[2]) / float(row[1]) * 100, 1)
                if rate is not None and 0 <= rate <= 100:
                    conn.execute(
                        text(f"UPDATE {table} SET muscle_rate_percent=:rate WHERE id=:id AND muscle_rate_percent IS NULL"),
                        {"rate": rate, "id": row[0]},
                    )


def backfill_daily_primary_body_logs() -> None:
    """Choose one deterministic primary per profile/day without deleting history."""
    metric_fields = (
        "weight_kg", "waist_cm", "bmi", "body_fat_percent", "muscle_kg", "muscle_rate_percent", "water_percent",
        "basal_metabolism", "visceral_fat", "bone_mass_kg", "protein_percent", "body_age",
    )
    with Session(engine) as session:
        rows = session.exec(select(BodyLog).order_by(BodyLog.profile_id, BodyLog.log_date, BodyLog.created_at, BodyLog.id)).all()
        groups: dict[tuple[int | None, object], list[BodyLog]] = {}
        for row in rows:
            groups.setdefault((row.profile_id, row.log_date), []).append(row)
        changed = False
        for group in groups.values():
            explicit = [row for row in group if row.is_daily_primary]
            chosen = explicit[0] if len(explicit) == 1 else max(group, key=lambda row: (sum(getattr(row, field, None) is not None for field in metric_fields), row.created_at, row.id or 0))
            signatures: dict[tuple, int] = {}
            for row in group:
                signature = tuple(getattr(row, field, None) for field in metric_fields)
                signatures[signature] = signatures.get(signature, 0) + 1
            for row in group:
                primary = row.id == chosen.id
                duplicate = signatures[tuple(getattr(row, field, None) for field in metric_fields)] > 1
                if row.is_daily_primary != primary or row.is_duplicate != duplicate:
                    row.is_daily_primary = primary
                    row.is_duplicate = duplicate
                    session.add(row)
                    changed = True
        if changed:
            session.commit()


def migrate_assistant_action_groups() -> None:
    """Keep legacy actions for audit without guessing a chat/session owner."""
    with Session(engine) as session:
        rows = session.exec(select(AssistantActionDraft)).all()
        for row in rows:
            had_group_id = bool(row.group_id)
            group_id = row.group_id or f"legacy-{row.id}"
            row.group_id = group_id
            group = session.get(AssistantActionGroup, group_id)
            legacy_or_orphaned = not had_group_id or group is None
            if group is None:
                group = AssistantActionGroup(
                    id=group_id,
                    profile_id=row.profile_id,
                    origin="legacy",
                    planner_mode="local",
                    status="completed" if row.status == "confirmed" else "cancelled" if row.status == "cancelled" else "expired",
                    audit_only=True,
                    created_at=row.created_at,
                    updated_at=row.updated_at or row.created_at,
                )
                session.add(group)
            if legacy_or_orphaned and row.status in {"draft", "ready", "needs_selection"}:
                row.status = "expired"
                row.result_json = json.dumps({"message": "旧动作缺少可靠会话归属，已过期；请在原对话重新规划。", "module": row.module}, ensure_ascii=False)
            row.updated_at = row.updated_at or row.created_at
            session.add(row)
        session.commit()


def backfill_food_normalized_names() -> None:
    with Session(engine) as session:
        changed = False
        for food in session.exec(select(FoodItem)).all():
            normalized = normalize_food_name(food.name)
            if food.normalized_name != normalized:
                food.normalized_name = normalized
                session.add(food)
                changed = True
        if changed:
            session.commit()


def expire_invalid_food_placeholders() -> None:
    """Expire known bad pending artifacts while preserving their audit rows."""
    invalid = {"到", "进", "入"}
    with Session(engine) as session:
        changed = False
        for row in session.exec(select(AssistantActionDraft)).all():
            if row.status not in {"draft", "ready", "needs_selection", "failed"}:
                continue
            try:
                payload = json.loads(row.payload_json or "{}")
                legacy = (json.loads(row.actions_json or "[]") or [{}])[0]
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            action_type = legacy.get("action_type") or row.tool_name
            nutrition = [float(payload.get(key) or 0) for key in ("calories_per_100g", "protein_per_100g", "fat_per_100g", "carbs_per_100g")]
            if action_type in {"create_food_draft", "create_food_item"} and str(payload.get("name") or "").strip() in invalid and not any(nutrition):
                row.status = "expired"
                row.result_json = json.dumps({"message": "无效占位食材已过期，请重新规划。", "module": "foods"}, ensure_ascii=False)
                session.add(row)
                changed = True
        for draft in session.exec(select(FoodDraft)).all():
            nutrition = (draft.calories_per_100g, draft.protein_per_100g, draft.fat_per_100g, draft.carbs_per_100g)
            if str(draft.name or "").strip() in invalid and not any(float(value or 0) for value in nutrition) and str(draft.status) in {"MealStatus.draft", "draft"}:
                draft.status = "discarded"
                draft.note = (draft.note + " 无效占位食材已自动丢弃。").strip()
                session.add(draft)
                changed = True
        if changed:
            session.commit()


def get_session():
    with Session(engine) as session:
        yield session
