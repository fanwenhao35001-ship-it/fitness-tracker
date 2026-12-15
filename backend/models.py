from datetime import date, datetime
from enum import Enum
from uuid import uuid4

from sqlmodel import Field, SQLModel


class MealStatus(str, Enum):
    draft = "draft"
    confirmed = "confirmed"
    discarded = "discarded"


class Profile(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = "我"
    normalized_name: str = Field(default="", index=True)
    storage_key: str = Field(default_factory=lambda: uuid4().hex, index=True)
    sex: str = "unknown"
    age: int = 30
    height_cm: float = 170
    current_weight_kg: float = 75
    target_weight_kg: float = 68
    activity_level: str = "light"
    calorie_target: int = 1800
    protein_target_g: int = 120
    calorie_target_manual: bool = False
    protein_target_manual: bool = False
    deficit_level: str = "moderate"
    restrictions: str = ""
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class FoodItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    normalized_name: str = Field(default="", index=True)
    aliases: str = ""
    brand: str = ""
    spec: str = ""
    barcode: str = ""
    category: str = "未分类"
    tags: str = ""
    ingredients_text: str = ""
    nutrition_text: str = ""
    serving_size_g: float | None = None
    source_images_json: str = "[]"
    confidence: float = 1
    is_active: bool = True
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    calories_per_100g: float
    protein_per_100g: float
    fat_per_100g: float
    carbs_per_100g: float
    fiber_per_100g: float = 0
    sugar_per_100g: float = 0
    added_sugar_per_100g: float = 0
    water_ml_per_100g: float = 0
    sodium_mg_per_100g: float = 0
    potassium_mg_per_100g: float = 0
    calcium_mg_per_100g: float = 0
    iron_mg_per_100g: float = 0
    magnesium_mg_per_100g: float = 0
    zinc_mg_per_100g: float = 0
    selenium_mcg_per_100g: float = 0
    iodine_mcg_per_100g: float = 0
    phosphorus_mg_per_100g: float = 0
    vitamin_a_mcg_per_100g: float = 0
    vitamin_b1_mg_per_100g: float = 0
    vitamin_b2_mg_per_100g: float = 0
    vitamin_b3_mg_per_100g: float = 0
    vitamin_b5_mg_per_100g: float = 0
    vitamin_b6_mg_per_100g: float = 0
    biotin_mcg_per_100g: float = 0
    folate_mcg_per_100g: float = 0
    vitamin_c_mg_per_100g: float = 0
    vitamin_d_mcg_per_100g: float = 0
    vitamin_e_mg_per_100g: float = 0
    vitamin_k_mcg_per_100g: float = 0
    vitamin_b12_mcg_per_100g: float = 0
    linoleic_acid_g_per_100g: float = 0
    alpha_linolenic_acid_g_per_100g: float = 0
    epa_dha_mg_per_100g: float = 0
    source: str = "common_cn"
    estimated: bool = False
    data_status: str = "standard_reference"
    estimate_min_kcal: float | None = None
    estimate_max_kcal: float | None = None
    estimate_error_percent: float | None = None
    estimation_basis: str = ""
    confirmed_at: datetime | None = None
    raw_energy_value: float | None = None
    raw_energy_unit: str = "kcal"
    raw_energy_basis_amount: float = 100
    raw_energy_basis_unit: str = "g"
    preparation_state: str = "as_sold"
    cooking_method: str = ""
    cooking_assumptions: str = ""
    yield_rate: float | None = None
    yield_min: float | None = None
    yield_max: float | None = None
    fat_retention_rate: float | None = None
    calculation_basis: str = ""
    raw_nutrition_json: str = "{}"


class FoodNutritionBasis(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    food_id: int = Field(foreign_key="fooditem.id", index=True)
    basis_amount: float = 100
    basis_unit: str = "g"
    density_g_per_ml: float | None = None
    serving_weight_g: float | None = None
    serving_volume_ml: float | None = None
    calories: float = 0
    protein_g: float = 0
    fat_g: float = 0
    carbs_g: float = 0
    fiber_g: float = 0
    sugar_g: float = 0
    added_sugar_g: float = 0
    water_ml: float = 0
    sodium_mg: float = 0
    potassium_mg: float = 0
    calcium_mg: float = 0
    iron_mg: float = 0
    magnesium_mg: float = 0
    zinc_mg: float = 0
    selenium_mcg: float = 0
    iodine_mcg: float = 0
    phosphorus_mg: float = 0
    vitamin_a_mcg: float = 0
    vitamin_b1_mg: float = 0
    vitamin_b2_mg: float = 0
    vitamin_b3_mg: float = 0
    vitamin_b5_mg: float = 0
    vitamin_b6_mg: float = 0
    biotin_mcg: float = 0
    folate_mcg: float = 0
    vitamin_c_mg: float = 0
    vitamin_d_mcg: float = 0
    vitamin_e_mg: float = 0
    vitamin_k_mcg: float = 0
    vitamin_b12_mcg: float = 0
    linoleic_acid_g: float = 0
    alpha_linolenic_acid_g: float = 0
    epa_dha_mg: float = 0
    raw_text: str = ""
    source: str = "custom"
    estimated: bool = False
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MediaAsset(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    sha256: str = Field(index=True)
    stored_path: str
    original_name: str = ""
    mime_type: str = "application/octet-stream"
    size_bytes: int = 0
    kind: str = "photo"
    deleted_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FoodMedia(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    food_id: int = Field(foreign_key="fooditem.id", index=True)
    media_id: int = Field(foreign_key="mediaasset.id", index=True)
    is_primary: bool = False
    sort_order: int = 0


class UploadBatch(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    purpose: str = "meal"
    status: str = "queued"
    group_mode: str = "same_food"
    result_json: str = "{}"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UploadBatchItem(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    batch_id: int = Field(foreign_key="uploadbatch.id", index=True)
    media_id: int = Field(foreign_key="mediaasset.id", index=True)
    group_key: str = "group-1"
    sort_order: int = 0


class FoodLabelPhoto(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    file_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    ai_result_json: str = "{}"
    status: str = "uploaded"


class FoodDraft(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    photo_ids_json: str = "[]"
    media_ids_json: str = "[]"
    name: str = "待确认食材"
    aliases: str = ""
    brand: str = ""
    spec: str = ""
    barcode: str = ""
    category: str = "未分类"
    tags: str = ""
    ingredients_text: str = ""
    nutrition_text: str = ""
    serving_size_g: float | None = None
    calories_per_100g: float = 0
    protein_per_100g: float = 0
    fat_per_100g: float = 0
    carbs_per_100g: float = 0
    fiber_per_100g: float = 0
    sugar_per_100g: float = 0
    added_sugar_per_100g: float = 0
    water_ml_per_100g: float = 0
    sodium_mg_per_100g: float = 0
    potassium_mg_per_100g: float = 0
    calcium_mg_per_100g: float = 0
    iron_mg_per_100g: float = 0
    magnesium_mg_per_100g: float = 0
    zinc_mg_per_100g: float = 0
    selenium_mcg_per_100g: float = 0
    iodine_mcg_per_100g: float = 0
    phosphorus_mg_per_100g: float = 0
    vitamin_a_mcg_per_100g: float = 0
    vitamin_b1_mg_per_100g: float = 0
    vitamin_b2_mg_per_100g: float = 0
    vitamin_b3_mg_per_100g: float = 0
    vitamin_b5_mg_per_100g: float = 0
    vitamin_b6_mg_per_100g: float = 0
    biotin_mcg_per_100g: float = 0
    folate_mcg_per_100g: float = 0
    vitamin_c_mg_per_100g: float = 0
    vitamin_d_mcg_per_100g: float = 0
    vitamin_e_mg_per_100g: float = 0
    vitamin_k_mcg_per_100g: float = 0
    vitamin_b12_mcg_per_100g: float = 0
    linoleic_acid_g_per_100g: float = 0
    alpha_linolenic_acid_g_per_100g: float = 0
    epa_dha_mg_per_100g: float = 0
    confidence: float = 0.1
    note: str = ""
    status: MealStatus = Field(default=MealStatus.draft)
    data_status: str = "estimate_pending"
    estimate_min_kcal: float | None = None
    estimate_max_kcal: float | None = None
    estimate_error_percent: float | None = None
    estimation_basis: str = ""
    raw_energy_value: float | None = None
    raw_energy_unit: str = "kcal"
    raw_energy_basis_amount: float = 100
    raw_energy_basis_unit: str = "g"
    preparation_state: str = "as_sold"
    cooking_method: str = ""
    cooking_assumptions: str = ""
    yield_rate: float | None = None
    yield_min: float | None = None
    yield_max: float | None = None
    fat_retention_rate: float | None = None
    calculation_basis: str = ""
    raw_nutrition_json: str = "{}"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MealPhoto(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    file_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    ai_result_json: str = "{}"
    status: str = "uploaded"


class MealDraft(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    photo_id: int | None = Field(default=None, foreign_key="mealphoto.id")
    upload_batch_id: int | None = Field(default=None, foreign_key="uploadbatch.id", index=True)
    media_ids_json: str = "[]"
    meal_date: date = Field(default_factory=date.today, index=True)
    meal_type: str = "午餐"
    food_name: str
    matched_food_id: int | None = Field(default=None, foreign_key="fooditem.id")
    grams_estimate: float = 100
    grams_min: float = 70
    grams_max: float = 140
    amount_estimate: float = 100
    amount_min: float = 70
    amount_max: float = 140
    amount_unit: str = "g"
    estimation_basis: str = ""
    reference_detected: bool = False
    confidence: float = 0.5
    calories: float = 0
    protein_g: float = 0
    fat_g: float = 0
    carbs_g: float = 0
    fiber_g: float = 0
    sugar_g: float = 0
    added_sugar_g: float = 0
    water_ml: float = 0
    sodium_mg: float = 0
    potassium_mg: float = 0
    calcium_mg: float = 0
    iron_mg: float = 0
    magnesium_mg: float = 0
    zinc_mg: float = 0
    selenium_mcg: float = 0
    iodine_mcg: float = 0
    phosphorus_mg: float = 0
    vitamin_a_mcg: float = 0
    vitamin_b1_mg: float = 0
    vitamin_b2_mg: float = 0
    vitamin_b3_mg: float = 0
    vitamin_b5_mg: float = 0
    vitamin_b6_mg: float = 0
    biotin_mcg: float = 0
    folate_mcg: float = 0
    vitamin_c_mg: float = 0
    vitamin_d_mcg: float = 0
    vitamin_e_mg: float = 0
    vitamin_k_mcg: float = 0
    vitamin_b12_mcg: float = 0
    linoleic_acid_g: float = 0
    alpha_linolenic_acid_g: float = 0
    epa_dha_mg: float = 0
    advice: str = ""
    estimated: bool = True
    status: MealStatus = Field(default=MealStatus.draft)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MealLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    draft_id: int | None = Field(default=None, foreign_key="mealdraft.id")
    photo_id: int | None = Field(default=None, foreign_key="mealphoto.id")
    food_id: int | None = Field(default=None, foreign_key="fooditem.id", index=True)
    meal_date: date = Field(default_factory=date.today, index=True)
    meal_type: str = "午餐"
    food_name: str
    grams: float
    amount: float | None = None
    amount_unit: str = "g"
    actual_weight_g: float | None = None
    actual_volume_ml: float | None = None
    media_ids_json: str = "[]"
    calories: float
    protein_g: float
    fat_g: float
    carbs_g: float
    fiber_g: float = 0
    sugar_g: float = 0
    added_sugar_g: float = 0
    water_ml: float = 0
    sodium_mg: float = 0
    potassium_mg: float = 0
    calcium_mg: float = 0
    iron_mg: float = 0
    magnesium_mg: float = 0
    zinc_mg: float = 0
    selenium_mcg: float = 0
    iodine_mcg: float = 0
    phosphorus_mg: float = 0
    vitamin_a_mcg: float = 0
    vitamin_b1_mg: float = 0
    vitamin_b2_mg: float = 0
    vitamin_b3_mg: float = 0
    vitamin_b5_mg: float = 0
    vitamin_b6_mg: float = 0
    biotin_mcg: float = 0
    folate_mcg: float = 0
    vitamin_c_mg: float = 0
    vitamin_d_mcg: float = 0
    vitamin_e_mg: float = 0
    vitamin_k_mcg: float = 0
    vitamin_b12_mcg: float = 0
    linoleic_acid_g: float = 0
    alpha_linolenic_acid_g: float = 0
    epa_dha_mg: float = 0
    source: str = "confirmed"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class WaterLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    log_date: date = Field(default_factory=date.today, index=True)
    amount_ml: float = Field(gt=0)
    source: str = "manual"
    note: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class BodyLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    log_date: date = Field(default_factory=date.today, index=True)
    weight_kg: float
    waist_cm: float | None = None
    bmi: float | None = None
    body_fat_percent: float | None = None
    muscle_kg: float | None = None
    muscle_rate_percent: float | None = None
    water_percent: float | None = None
    basal_metabolism: float | None = None
    visceral_fat: float | None = None
    bone_mass_kg: float | None = None
    protein_percent: float | None = None
    body_age: float | None = None
    source: str = "manual"
    metrics_json: str = "{}"
    sleep_hours: float | None = None
    mood: str = ""
    note: str = ""
    is_daily_primary: bool = Field(default=False, index=True)
    is_duplicate: bool = Field(default=False, index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ScalePhoto(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    file_path: str
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)
    ai_result_json: str = "{}"
    status: str = "uploaded"


class ScaleDraft(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    photo_id: int | None = Field(default=None, foreign_key="scalephoto.id")
    log_date: date = Field(default_factory=date.today, index=True)
    weight_kg: float | None = None
    bmi: float | None = None
    body_fat_percent: float | None = None
    muscle_kg: float | None = None
    muscle_rate_percent: float | None = None
    water_percent: float | None = None
    basal_metabolism: float | None = None
    visceral_fat: float | None = None
    bone_mass_kg: float | None = None
    protein_percent: float | None = None
    body_age: float | None = None
    confidence: float = 0.5
    note: str = ""
    extra_json: str = "{}"
    status: MealStatus = Field(default=MealStatus.draft)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class WorkoutLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    plan_id: int | None = Field(default=None, foreign_key="trainingplan.id", index=True)
    log_date: date = Field(default_factory=date.today, index=True)
    workout_type: str
    duration_minutes: int = 30
    intensity: str = "中等"
    estimated_calories_kcal: float | None = None
    estimate_min_kcal: float | None = None
    estimate_max_kcal: float | None = None
    estimation_basis: str = ""
    completed: bool = True
    note: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TrainingPlan(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    name: str = "减脂周计划"
    weekday: str = "周一/周三/周五"
    goal: str = "力量训练 + 有氧"
    note: str = ""
    active: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class TrainingPlanExercise(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    plan_id: int = Field(foreign_key="trainingplan.id", index=True)
    name: str
    sets: int = 3
    reps: str = "8-12"
    intensity: str = "中等"
    note: str = ""
    sort_order: int = 0


class ChatSession(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    title: str = "减脂对话"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ChatMessage(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="chatsession.id", index=True)
    role: str
    content: str
    turn_id: str = Field(default="", index=True)
    attachments_json: str = "[]"
    mode: str = ""
    notice: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserMemory(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    session_id: int | None = Field(default=None, foreign_key="chatsession.id", index=True)
    memory_type: str = Field(index=True)
    content: str
    source: str = "chat"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ModuleDraft(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    module: str = Field(index=True)
    payload_json: str = "{}"
    version: int = 1
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AssistantActionGroup(SQLModel, table=True):
    id: str = Field(primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    session_id: int | None = Field(default=None, foreign_key="chatsession.id", index=True)
    user_message_id: int | None = Field(default=None, foreign_key="chatmessage.id", index=True)
    assistant_message_id: int | None = Field(default=None, foreign_key="chatmessage.id", index=True)
    turn_id: str = Field(default="", index=True)
    origin: str = "text"
    planner_mode: str = "local"
    status: str = Field(default="active", index=True)
    audit_only: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AssistantActionDraft(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, foreign_key="profile.id", index=True)
    module: str = "global"
    prompt: str = ""
    answer: str = ""
    actions_json: str = "[]"
    group_id: str = Field(default="", index=True)
    sequence: int = 0
    tool_name: str = ""
    operation: str = "create"
    payload_json: str = "{}"
    candidates_json: str = "[]"
    before_json: str = "{}"
    result_json: str = "{}"
    status: str = "draft"
    version: int = 1
    source_snapshot_json: str = "{}"
    validation_json: str = "{}"
    edited_by_user: bool = False
    confirmed_at: datetime | None = None
    cancelled_at: datetime | None = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    data_status: str = "estimate_pending"
    estimate_min_kcal: float | None = None
    estimate_max_kcal: float | None = None
    estimate_error_percent: float | None = None
    estimation_basis: str = ""
    raw_energy_value: float | None = None
    raw_energy_unit: str = "kcal"
    raw_energy_basis_amount: float = 100
    raw_energy_basis_unit: str = "g"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class RecycleEntry(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    profile_id: int | None = Field(default=None, index=True)
    entity_type: str = Field(index=True)
    entity_id: str = ""
    label: str = ""
    payload_json: str = "{}"
    status: str = "recycled"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    restored_at: datetime | None = None


class BackupSnapshot(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    kind: str = "data"
    reason: str = "manual"
    archive_path: str
    checksum: str = ""
    size_bytes: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AppSetting(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    key: str = Field(index=True)
    value: str = ""
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AIProviderConfig(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int = 45
    is_active: bool = Field(default=False, index=True)
    last_test_ok: bool | None = None
    last_test_message: str = ""
    last_test_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AICallLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    purpose: str
    model: str
    success: bool
    error_summary: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
