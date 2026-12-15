from datetime import date, datetime

from pydantic import BaseModel, Field


class ProfileUpdate(BaseModel):
    name: str = "我"
    sex: str = "unknown"
    age: int = Field(ge=12, le=100)
    height_cm: float = Field(gt=80, lt=230)
    current_weight_kg: float = Field(gt=25, lt=300)
    target_weight_kg: float = Field(gt=25, lt=300)
    activity_level: str = "light"
    calorie_target: int = Field(ge=1000, le=5000)
    protein_target_g: int = Field(ge=30, le=300)
    calorie_target_manual: bool = False
    protein_target_manual: bool = False
    deficit_level: str = "moderate"
    restrictions: str = ""


class ProfileCreate(BaseModel):
    name: str = "新成员"
    sex: str = "unknown"
    age: int = Field(default=30, ge=12, le=100)
    height_cm: float = Field(default=170, gt=80, lt=230)
    current_weight_kg: float = Field(default=75, gt=25, lt=300)
    target_weight_kg: float = Field(default=68, gt=25, lt=300)
    activity_level: str = "light"
    deficit_level: str = "moderate"
    restrictions: str = ""


class ProfileBulkDelete(BaseModel):
    ids: list[int] = Field(default_factory=list)


class FoodCreate(BaseModel):
    name: str
    aliases: str = ""
    brand: str = ""
    spec: str = ""
    barcode: str = ""
    category: str = "待分类"
    tags: str = ""
    ingredients_text: str = ""
    nutrition_text: str = ""
    serving_size_g: float | None = Field(default=None, ge=0)
    calories_per_100g: float = Field(ge=0)
    protein_per_100g: float = Field(ge=0)
    fat_per_100g: float = Field(ge=0)
    carbs_per_100g: float = Field(ge=0)
    fiber_per_100g: float = Field(default=0, ge=0)
    sugar_per_100g: float = Field(default=0, ge=0)
    added_sugar_per_100g: float = Field(default=0, ge=0)
    water_ml_per_100g: float = Field(default=0, ge=0)
    sodium_mg_per_100g: float = Field(default=0, ge=0)
    potassium_mg_per_100g: float = Field(default=0, ge=0)
    calcium_mg_per_100g: float = Field(default=0, ge=0)
    iron_mg_per_100g: float = Field(default=0, ge=0)
    magnesium_mg_per_100g: float = Field(default=0, ge=0)
    zinc_mg_per_100g: float = Field(default=0, ge=0)
    selenium_mcg_per_100g: float = Field(default=0, ge=0)
    iodine_mcg_per_100g: float = Field(default=0, ge=0)
    phosphorus_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_a_mcg_per_100g: float = Field(default=0, ge=0)
    vitamin_b1_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_b2_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_b3_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_b5_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_b6_mg_per_100g: float = Field(default=0, ge=0)
    biotin_mcg_per_100g: float = Field(default=0, ge=0)
    folate_mcg_per_100g: float = Field(default=0, ge=0)
    vitamin_c_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_d_mcg_per_100g: float = Field(default=0, ge=0)
    vitamin_e_mg_per_100g: float = Field(default=0, ge=0)
    vitamin_k_mcg_per_100g: float = Field(default=0, ge=0)
    vitamin_b12_mcg_per_100g: float = Field(default=0, ge=0)
    linoleic_acid_g_per_100g: float = Field(default=0, ge=0)
    alpha_linolenic_acid_g_per_100g: float = Field(default=0, ge=0)
    epa_dha_mg_per_100g: float = Field(default=0, ge=0)
    source_images_json: str = "[]"
    confidence: float = Field(default=1, ge=0, le=1)
    is_active: bool = True
    source: str = "custom"
    estimated: bool = False
    data_status: str = "manual_verified"
    estimate_min_kcal: float | None = Field(default=None, ge=0)
    estimate_max_kcal: float | None = Field(default=None, ge=0)
    estimate_error_percent: float | None = Field(default=None, ge=0)
    estimation_basis: str = ""
    confirmed_at: datetime | None = None
    raw_energy_value: float | None = Field(default=None, ge=0)
    raw_energy_unit: str = "kcal"
    raw_energy_basis_amount: float = Field(default=100, gt=0)
    raw_energy_basis_unit: str = "g"
    preparation_state: str = Field(default="as_sold", pattern="^(raw|cooked|as_sold)$")
    cooking_method: str = ""
    cooking_assumptions: str = ""
    yield_rate: float | None = Field(default=None, ge=0.3, le=1.5)
    yield_min: float | None = Field(default=None, ge=0.3, le=1.5)
    yield_max: float | None = Field(default=None, ge=0.3, le=1.5)
    fat_retention_rate: float | None = Field(default=None, ge=0, le=1.5)
    calculation_basis: str = ""
    raw_nutrition_json: str = "{}"
    basis_amount: float = Field(default=100, gt=0)
    basis_unit: str = "g"
    density_g_per_ml: float | None = Field(default=None, gt=0)
    serving_volume_ml: float | None = Field(default=None, gt=0)
    media_ids: list[int] = Field(default_factory=list)


class BodyLogCreate(BaseModel):
    profile_id: int | None = None
    log_date: date
    weight_kg: float = Field(gt=25, lt=300)
    waist_cm: float | None = Field(default=None, gt=30, lt=250)
    bmi: float | None = Field(default=None, gt=5, lt=80)
    body_fat_percent: float | None = Field(default=None, ge=0, le=80)
    muscle_kg: float | None = Field(default=None, ge=0, le=200)
    muscle_rate_percent: float | None = Field(default=None, ge=0, le=100)
    water_percent: float | None = Field(default=None, ge=0, le=90)
    basal_metabolism: float | None = Field(default=None, ge=500, le=5000)
    visceral_fat: float | None = Field(default=None, ge=0, le=50)
    bone_mass_kg: float | None = Field(default=None, ge=0, le=20)
    protein_percent: float | None = Field(default=None, ge=0, le=50)
    body_age: float | None = Field(default=None, ge=1, le=120)
    source: str = "manual"
    metrics_json: str = "{}"
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    mood: str = ""
    note: str = ""
    resolution: str | None = Field(default=None, pattern="^(replace_primary|keep_separate)$")


class BodyLogUpdate(BaseModel):
    log_date: date
    weight_kg: float = Field(gt=25, lt=300)
    waist_cm: float | None = Field(default=None, gt=30, lt=250)
    bmi: float | None = Field(default=None, gt=5, lt=80)
    body_fat_percent: float | None = Field(default=None, ge=0, le=80)
    muscle_kg: float | None = Field(default=None, ge=0, le=200)
    muscle_rate_percent: float | None = Field(default=None, ge=0, le=100)
    water_percent: float | None = Field(default=None, ge=0, le=90)
    basal_metabolism: float | None = Field(default=None, ge=500, le=5000)
    visceral_fat: float | None = Field(default=None, ge=0, le=50)
    bone_mass_kg: float | None = Field(default=None, ge=0, le=20)
    protein_percent: float | None = Field(default=None, ge=0, le=50)
    body_age: float | None = Field(default=None, ge=1, le=150)
    source: str | None = None
    metrics_json: str = "{}"
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    mood: str = ""
    note: str = ""


class BodySaveOut(BaseModel):
    status: str
    record: dict | None = None
    conflicts: list[dict] = Field(default_factory=list)


class WorkoutLogCreate(BaseModel):
    profile_id: int | None = None
    plan_id: int | None = None
    log_date: date
    workout_type: str
    duration_minutes: int = Field(ge=1, le=600)
    intensity: str = "中等"
    estimated_calories_kcal: float | None = Field(default=None, ge=0)
    estimate_min_kcal: float | None = Field(default=None, ge=0)
    estimate_max_kcal: float | None = Field(default=None, ge=0)
    estimation_basis: str = ""
    completed: bool = True
    note: str = ""


class ConfirmMealItem(BaseModel):
    profile_id: int | None = None
    draft_id: int | None = None
    food_name: str
    grams: float = Field(gt=0, le=3000)
    amount: float | None = Field(default=None, gt=0, le=10000)
    amount_unit: str = "g"
    actual_weight_g: float | None = Field(default=None, gt=0, le=3000)
    meal_date: date
    meal_type: str


class ManualMealItem(BaseModel):
    profile_id: int | None = None
    food_id: int | None = None
    food_name: str
    grams: float = Field(gt=0, le=3000)
    amount: float | None = Field(default=None, gt=0, le=10000)
    amount_unit: str = "g"
    actual_weight_g: float | None = Field(default=None, gt=0, le=3000)
    meal_date: date
    meal_type: str = "加餐"


class WaterLogCreate(BaseModel):
    profile_id: int | None = None
    log_date: date
    amount_ml: float = Field(gt=0, le=5000)
    note: str = ""


class MealLogUpdate(BaseModel):
    food_id: int | None = None
    food_name: str
    amount: float = Field(gt=0, le=10000)
    amount_unit: str = "g"
    actual_weight_g: float | None = Field(default=None, gt=0, le=3000)
    meal_date: date
    meal_type: str


class ChatRequest(BaseModel):
    profile_id: int | None = None
    session_id: int | None = None
    message: str


class ChatResponse(BaseModel):
    session_id: int
    turn_id: str = ""
    answer: str
    saved_memories: list[str] = []
    mode: str = "ai"
    notice: str = ""
    actions: list[dict] = Field(default_factory=list)


class FoodOut(FoodCreate):
    id: int
    updated_at: datetime | None = None
    media_urls: list[str] = []


class FoodDraftOut(BaseModel):
    id: int
    photo_ids_json: str
    media_ids_json: str = "[]"
    name: str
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
    status: str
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


class FoodLabelUploadResponse(BaseModel):
    file_urls: list[str]
    draft: FoodDraftOut


class DailySummary(BaseModel):
    profile_id: int
    profile_name: str
    date: date
    maintenance_calories: int
    bmr: int
    calorie_target: int
    protein_target_g: int
    calories: float
    protein_g: float
    fat_g: float
    carbs_g: float
    fiber_g: float
    sugar_g: float
    added_sugar_g: float
    water_ml: float
    sodium_mg: float
    potassium_mg: float
    calcium_mg: float
    iron_mg: float
    magnesium_mg: float
    zinc_mg: float
    selenium_mcg: float
    iodine_mcg: float
    phosphorus_mg: float
    vitamin_a_mcg: float
    vitamin_b1_mg: float
    vitamin_b2_mg: float
    vitamin_b3_mg: float
    vitamin_b5_mg: float
    vitamin_b6_mg: float
    biotin_mcg: float
    folate_mcg: float
    vitamin_c_mg: float
    vitamin_d_mcg: float
    vitamin_e_mg: float
    vitamin_k_mcg: float
    vitamin_b12_mcg: float
    linoleic_acid_g: float
    alpha_linolenic_acid_g: float
    epa_dha_mg: float
    drinking_water_ml: float
    nutrient_targets: dict[str, float]
    target_basis: str
    fiber_target_g: float
    carbs_advice: str
    micronutrient_advice: str
    remaining_calories: float
    protein_remaining_g: float
    weight_7d_avg: float | None = None
    trend_note: str
    latest_body: dict | None = None


class MealDraftOut(BaseModel):
    id: int
    photo_id: int | None
    matched_food_id: int | None = None
    media_ids_json: str = "[]"
    meal_date: date
    meal_type: str
    food_name: str
    grams_estimate: float
    grams_min: float
    grams_max: float
    amount_estimate: float = 100
    amount_min: float = 70
    amount_max: float = 140
    amount_unit: str = "g"
    estimation_basis: str = ""
    reference_detected: bool = False
    confidence: float
    calories: float
    protein_g: float
    fat_g: float
    carbs_g: float
    fiber_g: float
    sugar_g: float
    added_sugar_g: float = 0
    water_ml: float = 0
    sodium_mg: float
    potassium_mg: float
    calcium_mg: float
    iron_mg: float
    magnesium_mg: float = 0
    zinc_mg: float = 0
    selenium_mcg: float = 0
    iodine_mcg: float = 0
    phosphorus_mg: float = 0
    vitamin_a_mcg: float
    vitamin_b1_mg: float = 0
    vitamin_b2_mg: float = 0
    vitamin_b3_mg: float = 0
    vitamin_b5_mg: float = 0
    vitamin_b6_mg: float = 0
    biotin_mcg: float = 0
    folate_mcg: float = 0
    vitamin_c_mg: float
    vitamin_d_mcg: float
    vitamin_e_mg: float = 0
    vitamin_k_mcg: float = 0
    vitamin_b12_mcg: float
    linoleic_acid_g: float = 0
    alpha_linolenic_acid_g: float = 0
    epa_dha_mg: float = 0
    advice: str
    estimated: bool
    status: str


class PhotoUploadResponse(BaseModel):
    photo_id: int
    file_url: str
    drafts: list[MealDraftOut]


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    turn_id: str = ""
    attachments: list[dict] = Field(default_factory=list)
    mode: str = ""
    notice: str = ""
    created_at: datetime


class ChatImageResponse(BaseModel):
    session_id: int
    answer: str
    file_url: str
    mode: str = "ai"
    notice: str = ""
    actions: list[dict] = Field(default_factory=list)
    turn_id: str = ""


class TrainingPlanExerciseIn(BaseModel):
    id: int | None = None
    name: str
    sets: int = Field(default=3, ge=1, le=20)
    reps: str = "8-12"
    intensity: str = "中等"
    note: str = ""
    sort_order: int = 0


class TrainingPlanCreate(BaseModel):
    profile_id: int | None = None
    name: str = "减脂周计划"
    weekday: str = "周一/周三/周五"
    goal: str = "力量训练 + 有氧"
    note: str = ""
    active: bool = True
    exercises: list[TrainingPlanExerciseIn] = []


class TrainingPlanOut(BaseModel):
    id: int
    profile_id: int | None
    name: str
    weekday: str
    goal: str
    note: str
    active: bool
    exercises: list[TrainingPlanExerciseIn]


class ScaleDraftOut(BaseModel):
    id: int
    photo_id: int | None
    log_date: date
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
    confidence: float
    note: str = ""
    extra_json: str = "{}"
    status: str
    recognition_mode: str = "unknown"
    recognition_warning: str = ""
    recognition_duration_ms: int = 0


class ScalePhotoUploadResponse(BaseModel):
    photo_id: int
    file_url: str
    draft: ScaleDraftOut


class ScaleDraftConfirm(BaseModel):
    profile_id: int | None = None
    draft_id: int
    log_date: date
    weight_kg: float = Field(gt=25, lt=300)
    bmi: float | None = Field(default=None, gt=5, lt=80)
    body_fat_percent: float | None = Field(default=None, ge=0, le=80)
    muscle_kg: float | None = Field(default=None, ge=0, le=200)
    muscle_rate_percent: float | None = Field(default=None, ge=0, le=100)
    water_percent: float | None = Field(default=None, ge=0, le=90)
    basal_metabolism: float | None = Field(default=None, ge=500, le=5000)
    visceral_fat: float | None = Field(default=None, ge=0, le=50)
    bone_mass_kg: float | None = Field(default=None, ge=0, le=20)
    protein_percent: float | None = Field(default=None, ge=0, le=50)
    body_age: float | None = Field(default=None, ge=1, le=120)
    note: str = ""
    extra_json: str = "{}"
    resolution: str | None = Field(default=None, pattern="^(replace_primary|keep_separate)$")


class CalendarDay(BaseModel):
    date: date
    calories: float = 0
    protein_g: float = 0
    calorie_target: int
    protein_target_g: int
    meals_count: int = 0
    workouts_count: int = 0
    body_count: int = 0
    meal_drafts_count: int = 0
    scale_drafts_count: int = 0
    weight_kg: float | None = None
    body_fat_percent: float | None = None
    has_photo: bool = False


class FoodTaxonomyOut(BaseModel):
    categories: list[str]
    standard_tags: list[str]


class ModuleDraftUpsert(BaseModel):
    profile_id: int | None = None
    module: str
    payload: dict = Field(default_factory=dict)
    version: int = 1


class ModuleDraftOut(ModuleDraftUpsert):
    id: int
    updated_at: datetime


class AssistantRequest(BaseModel):
    profile_id: int | None = None
    session_id: int | None = None
    module: str = "global"
    prompt: str
    draft_context: dict = Field(default_factory=dict)


class AssistantResponse(BaseModel):
    id: int
    session_id: int
    answer: str
    actions: list[dict] = Field(default_factory=list)
    mode: str = "ai"
    notice: str = ""


class AssistantActionPreviewRequest(BaseModel):
    profile_id: int | None = None
    module: str = "global"
    prompt: str
    draft_context: dict = Field(default_factory=dict)


class AssistantActionOut(BaseModel):
    id: int
    version: int = 1
    group_id: str = ""
    sequence: int = 0
    module: str
    action_type: str
    tool_name: str = ""
    operation: str = "create"
    title: str
    payload: dict = Field(default_factory=dict)
    before: dict = Field(default_factory=dict)
    candidates: list[dict] = Field(default_factory=list)
    target_summary: str = ""
    confidence: float = Field(ge=0, le=1)
    risk_level: str = "low"
    requires_confirmation: bool = True
    validation_warnings: list[str] = Field(default_factory=list)
    status: str = "draft"
    result_message: str = ""
    result_module: str = ""
    result_entity_type: str = ""
    result_entity_id: int = 0
    validation: dict = Field(default_factory=dict)
    field_schema: dict = Field(default_factory=dict)
    conflict: dict = Field(default_factory=dict)
    edited_by_user: bool = False
    plan_id: str = ""
    schema_version: str = "assistant_action.v1"
    session_id: int | None = None
    turn_id: str = ""
    updated_at: datetime | None = None
    created_at: datetime


class AssistantActionConfirmOut(BaseModel):
    status: str
    action_type: str
    created_entity_type: str
    created_entity_id: int
    message: str
    module: str = ""
    group_id: str = ""


class AssistantActionGroupOut(BaseModel):
    group_id: str
    actions: list[AssistantActionOut] = Field(default_factory=list)
    confirmed: int = 0
    failed: int = 0
    status: str = "active"
    origin: str = "text"
    planner_mode: str = "local"
    assistant_message_id: int | None = None
    turn_id: str = ""


class AssistantCandidateSelect(BaseModel):
    candidate_id: int


class AssistantActionPatch(BaseModel):
    version: int
    payload: dict = Field(default_factory=dict)
    conflict_resolution: str | None = Field(default=None, pattern="^(reuse|update|rename)$")


class AssistantActionReplan(BaseModel):
    version: int
    instruction: str


class AssistantActionConfirmRequest(BaseModel):
    version: int | None = None


class AssistantActionGroupConfirmRequest(BaseModel):
    versions: dict[str, int] = Field(default_factory=dict)


class ChatTimelineOut(BaseModel):
    session_id: int
    messages: list[dict] = Field(default_factory=list)
    action_groups: list[AssistantActionGroupOut] = Field(default_factory=list)


class TrendSignal(BaseModel):
    level: str
    title: str
    detail: str


class TrendAnalysisOut(BaseModel):
    range_days: int
    sample_count: int
    unique_body_days: int
    data_status: str
    latest_weight_kg: float | None = None
    target_weight_kg: float
    weight_7d_avg: float | None = None
    previous_7d_avg: float | None = None
    weekly_change_kg: float | None = None
    latest_body_fat_percent: float | None = None
    body_fat_change_pp: float | None = None
    latest_muscle_rate_percent: float | None = None
    muscle_rate_change_pp: float | None = None
    latest_waist_cm: float | None = None
    waist_change_cm: float | None = None
    logged_days: int
    average_calories: float | None = None
    calorie_target: int
    calorie_adherence_days: int
    average_protein_g: float | None = None
    protein_target_g: int
    protein_adherence_days: int
    workouts_count: int
    summary: str
    signals: list[TrendSignal] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    daily_series: list[dict] = Field(default_factory=list)


class TrendAIRequest(BaseModel):
    profile_id: int | None = None
    days: int = Field(default=30)


class TrendAIResponse(BaseModel):
    answer: str
    mode: str
    notice: str = ""


class AIConfigUpdate(BaseModel):
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int = Field(default=45, ge=5, le=300)
    api_key: str | None = None


class AIConfigOut(BaseModel):
    id: int | None = None
    name: str = "原有配置"
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int
    api_key_configured: bool
    api_key_masked: str
    source: str
    last_error: str = ""
    last_error_at: datetime | None = None


class AIProviderConfigCreate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int = Field(default=45, ge=5, le=300)
    api_key: str | None = None


class AIProviderConfigUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int = Field(default=45, ge=5, le=300)
    api_key: str | None = None


class AIProviderConfigOut(BaseModel):
    id: int
    name: str
    base_url: str
    text_model: str
    vision_model: str
    timeout_seconds: int
    is_active: bool
    api_key_configured: bool
    api_key_masked: str
    source: str = "windows_credential"
    last_test_ok: bool | None = None
    last_test_message: str = ""
    last_test_at: datetime | None = None
    updated_at: datetime


class AIConfigTestRequest(BaseModel):
    config_id: int | None = None
    name: str = Field(default="未保存配置", max_length=60)
    base_url: str
    text_model: str
    vision_model: str | None = None
    timeout_seconds: int = Field(default=45, ge=5, le=300)
    api_key: str | None = None


class AIConfigTestOut(BaseModel):
    ok: bool
    test_type: str = "text_generation"
    config_name: str
    base_url: str
    model: str
    elapsed_ms: int
    message: str
    text_ok: bool = False
    vision_ok: bool = False


class RecycleOut(BaseModel):
    id: int
    profile_id: int | None
    entity_type: str
    entity_id: str
    label: str
    status: str
    created_at: datetime


class BackupOut(BaseModel):
    id: int
    kind: str
    reason: str
    size_bytes: int
    checksum: str
    created_at: datetime
