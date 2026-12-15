import base64
import io
import json
import re
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from PIL import Image, ImageDraw
from sqlmodel import Session, select

from .ai import analyze_chat_image_result, analyze_food_label_photos, analyze_food_photo, analyze_food_photos, analyze_image_batch, analyze_scale_screenshot, chat_completion_content, chat_with_ai_result, client as ai_client, normalize_scale_result, plan_action_tools, runtime_settings
from .database import engine, get_session, init_db
from .models import (
    BodyLog,
    AssistantActionDraft,
    AssistantActionGroup,
    AICallLog,
    AIProviderConfig,
    AppSetting,
    BackupSnapshot,
    ChatMessage,
    ChatSession,
    FoodItem,
    FoodMedia,
    FoodNutritionBasis,
    FoodDraft,
    FoodLabelPhoto,
    MealDraft,
    MealLog,
    MealPhoto,
    MediaAsset,
    ModuleDraft,
    Profile,
    RecycleEntry,
    ScaleDraft,
    ScalePhoto,
    TrainingPlan,
    TrainingPlanExercise,
    UserMemory,
    UploadBatch,
    UploadBatchItem,
    WaterLog,
    WorkoutLog,
)
from .schemas import (
    BodyLogCreate,
    BodyLogUpdate,
    BodySaveOut,
    AIConfigOut,
    AIConfigTestOut,
    AIConfigTestRequest,
    AIConfigUpdate,
    AssistantActionConfirmOut,
    AssistantActionConfirmRequest,
    AssistantActionGroupOut,
    AssistantActionGroupConfirmRequest,
    AssistantActionOut,
    AssistantActionPatch,
    AssistantActionPreviewRequest,
    AssistantActionReplan,
    AssistantCandidateSelect,
    AIProviderConfigCreate,
    AIProviderConfigOut,
    AIProviderConfigUpdate,
    AssistantRequest,
    AssistantResponse,
    BackupOut,
    ChatMessageOut,
    ChatRequest,
    ChatResponse,
    ConfirmMealItem,
    DailySummary,
    FoodCreate,
    FoodDraftOut,
    FoodLabelUploadResponse,
    FoodOut,
    ManualMealItem,
    WaterLogCreate,
    MealLogUpdate,
    MealDraftOut,
    PhotoUploadResponse,
    ModuleDraftOut,
    ModuleDraftUpsert,
    RecycleOut,
    ProfileBulkDelete,
    ProfileCreate,
    ProfileUpdate,
    CalendarDay,
    FoodTaxonomyOut,
    ChatImageResponse,
    ChatTimelineOut,
    ScaleDraftConfirm,
    ScaleDraftOut,
    ScalePhotoUploadResponse,
    TrainingPlanCreate,
    TrainingPlanExerciseIn,
    TrainingPlanOut,
    TrendAIRequest,
    TrendAIResponse,
    TrendAnalysisOut,
    WorkoutLogCreate,
)
from .services import (
    apply_calculated_targets,
    calculate_targets,
    context_snapshot,
    daily_totals,
    daily_nutrient_targets,
    drinking_water_total,
    detect_memory_candidates,
    estimate_food_from_name,
    get_profile,
    nutrition_advice,
    nutrition_for,
    nutrition_for_amount,
    normalize_profile_name,
    BODY_METRIC_FIELDS,
    body_completeness,
    seven_day_weight_avg,
    trend_note,
    trend_analysis,
    FOOD_CATEGORIES,
    STANDARD_FOOD_TAGS,
    energy_to_kcal,
    normalize_food_category,
    normalize_food_tags,
    validate_food_nutrition,
    NUTRIENT_KEYS,
)
from .secret_store import get_api_key, get_config_api_key, set_api_key, set_config_api_key
from .assistant_context import latest_session_action_candidate
from .food_actions import (
    confirmed_estimate_metadata,
    find_food_conflict,
    normalize_food_name,
    plan_text_food_request,
    validate_food_action_payload,
)
from .meal_actions import plan_text_meal_request, validate_meal_action_payload
from .vault import (
    ROOT,
    DATA_DIR,
    asset_path,
    asset_url,
    create_data_archive,
    create_registered_snapshot,
    create_source_snapshot,
    daily_snapshot_if_needed,
    merge_staged_import,
    prune_old_snapshots,
    register_snapshot,
    stage_import,
    store_stream,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with Session(engine) as session:
        ensure_ai_provider_config(session)
        daily_snapshot_if_needed(session)
        prune_old_snapshots(session)
        latest_source = session.exec(select(BackupSnapshot).where(BackupSnapshot.kind == "source").order_by(BackupSnapshot.created_at.desc())).first()
        if latest_source is None or latest_source.created_at.date() != datetime.utcnow().date():
            source = create_source_snapshot()
            register_snapshot(session, source, "source", "daily")
    yield


app = FastAPI(title="私人减脂 App", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

(DATA_DIR / "uploads").mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=DATA_DIR / "uploads"), name="uploads")

@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/profile", response_model=Profile)
def read_profile(profile_id: int | None = None, session: Session = Depends(get_session)) -> Profile:
    return get_profile(session, profile_id)


@app.get("/api/profiles", response_model=list[Profile])
def list_profiles(session: Session = Depends(get_session)) -> list[Profile]:
    return session.exec(select(Profile).order_by(Profile.id)).all()


@app.post("/api/profiles", response_model=Profile)
def create_profile(payload: ProfileCreate, session: Session = Depends(get_session)) -> Profile:
    normalized = normalize_profile_name(payload.name)
    existing = session.exec(select(Profile).where(Profile.normalized_name == normalized)).first()
    if existing:
        return existing
    profile = Profile(**payload.model_dump(), normalized_name=normalized)
    profile = apply_calculated_targets(profile)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


def delete_profile_rows(session: Session, profile: Profile) -> None:
    chat_sessions = session.exec(select(ChatSession).where(ChatSession.profile_id == profile.id)).all()
    for chat_session in chat_sessions:
        for message in session.exec(select(ChatMessage).where(ChatMessage.session_id == chat_session.id)).all():
            session.delete(message)
        session.delete(chat_session)
    for plan in session.exec(select(TrainingPlan).where(TrainingPlan.profile_id == profile.id)).all():
        for exercise in session.exec(select(TrainingPlanExercise).where(TrainingPlanExercise.plan_id == plan.id)).all():
            session.delete(exercise)
        session.delete(plan)
    for model in [MealDraft, MealPhoto, MealLog, WaterLog, BodyLog, ScaleDraft, ScalePhoto, WorkoutLog, UserMemory]:
        for row in session.exec(select(model).where(model.profile_id == profile.id)).all():
            session.delete(row)
    session.delete(profile)


def profile_has_data(session: Session, profile: Profile) -> bool:
    if session.exec(select(ChatSession).where(ChatSession.profile_id == profile.id)).first():
        return True
    if session.exec(select(TrainingPlan).where(TrainingPlan.profile_id == profile.id)).first():
        return True
    for model in [MealDraft, MealPhoto, MealLog, WaterLog, BodyLog, ScaleDraft, ScalePhoto, WorkoutLog, UserMemory]:
        if session.exec(select(model).where(model.profile_id == profile.id)).first():
            return True
    return False


@app.delete("/api/profiles/{profile_id}")
def delete_profile(profile_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    profiles = session.exec(select(Profile)).all()
    if len(profiles) <= 1:
        raise HTTPException(status_code=400, detail="至少保留一个成员，不能删除最后一个成员")
    profile = session.get(Profile, profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="成员不存在")
    create_registered_snapshot(session, "before-profile-delete")
    session.add(RecycleEntry(profile_id=profile.id, entity_type="profile", entity_id=str(profile.id), label=profile.name, payload_json=json.dumps(profile.model_dump(mode="json"), ensure_ascii=False)))
    session.commit()
    delete_profile_rows(session, profile)
    session.commit()
    return {"status": "deleted"}


@app.post("/api/profiles/bulk-delete")
def bulk_delete_profiles(payload: ProfileBulkDelete, session: Session = Depends(get_session)) -> dict[str, int | str]:
    target_ids = set(payload.ids)
    if not target_ids:
        raise HTTPException(status_code=400, detail="请选择要删除的成员")
    profiles = session.exec(select(Profile)).all()
    targets = [profile for profile in profiles if profile.id in target_ids]
    if not targets:
        raise HTTPException(status_code=404, detail="成员不存在")
    if len(profiles) - len(targets) < 1:
        raise HTTPException(status_code=400, detail="至少保留一个成员，不能删除全部成员")
    create_registered_snapshot(session, "before-profile-bulk-delete")
    for profile in targets:
        session.add(RecycleEntry(profile_id=profile.id, entity_type="profile", entity_id=str(profile.id), label=profile.name, payload_json=json.dumps(profile.model_dump(mode="json"), ensure_ascii=False)))
        delete_profile_rows(session, profile)
    session.commit()
    return {"status": "deleted", "deleted": len(targets)}


@app.post("/api/profiles/cleanup-empty")
def cleanup_empty_profiles(keep_profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, int | str]:
    profiles = session.exec(select(Profile).order_by(Profile.id)).all()
    if len(profiles) <= 1:
        return {"status": "ok", "deleted": 0}
    keep_id = keep_profile_id or profiles[0].id
    targets = [profile for profile in profiles if profile.id != keep_id and not profile_has_data(session, profile)]
    if len(profiles) - len(targets) < 1:
        targets = targets[:-1]
    if targets:
        create_registered_snapshot(session, "before-empty-profile-cleanup")
    for profile in targets:
        session.add(RecycleEntry(profile_id=profile.id, entity_type="profile", entity_id=str(profile.id), label=profile.name, payload_json=json.dumps(profile.model_dump(mode="json"), ensure_ascii=False)))
        delete_profile_rows(session, profile)
    session.commit()
    return {"status": "deleted", "deleted": len(targets)}


@app.get("/api/profile/targets")
def profile_targets(profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, int | float | str]:
    return calculate_targets(get_profile(session, profile_id))


@app.put("/api/profile", response_model=Profile)
def update_profile(payload: ProfileUpdate, profile_id: int | None = None, session: Session = Depends(get_session)) -> Profile:
    profile = get_profile(session, profile_id)
    normalized = normalize_profile_name(payload.name)
    duplicate = session.exec(select(Profile).where(Profile.normalized_name == normalized, Profile.id != profile.id)).first()
    if duplicate:
        raise HTTPException(status_code=409, detail=f"同名成员已存在，请切换到「{duplicate.name}」")
    for key, value in payload.model_dump().items():
        setattr(profile, key, value)
    profile.normalized_name = normalized
    profile = apply_calculated_targets(profile)
    profile.updated_at = datetime.utcnow()
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


def food_to_out(session: Session, food: FoodItem) -> FoodOut:
    basis = session.exec(
        select(FoodNutritionBasis).where(FoodNutritionBasis.food_id == food.id, FoodNutritionBasis.active == True).order_by(FoodNutritionBasis.id.desc())  # noqa: E712
    ).first()
    links = session.exec(select(FoodMedia).where(FoodMedia.food_id == food.id).order_by(FoodMedia.is_primary.desc(), FoodMedia.sort_order)).all()
    media_urls = []
    for link in links:
        asset = session.get(MediaAsset, link.media_id)
        if asset and not asset.deleted_at:
            media_urls.append(asset_url(asset))
    data = food.model_dump()
    data.update({
        "basis_amount": basis.basis_amount if basis else 100,
        "basis_unit": basis.basis_unit if basis else "g",
        "density_g_per_ml": basis.density_g_per_ml if basis else None,
        "serving_volume_ml": basis.serving_volume_ml if basis else None,
        "media_ids": [link.media_id for link in links],
        "media_urls": media_urls,
    })
    return FoodOut(**data)


def food_model_data(payload: FoodCreate) -> dict:
    extras = {"basis_amount", "basis_unit", "density_g_per_ml", "serving_volume_ml", "media_ids"}
    data = {key: value for key, value in payload.model_dump().items() if key not in extras}
    try:
        data["name"] = payload.name.strip()
        if not data["name"]:
            raise ValueError("食材名称不能为空")
        if payload.basis_unit not in {"g", "ml", "serving"}:
            raise ValueError("营养基准单位必须是 g、ml 或 serving")
        if payload.basis_amount <= 0:
            raise ValueError("营养基准数量必须大于 0")
        if payload.raw_energy_basis_amount <= 0:
            raise ValueError("原始能量基准数量必须大于 0")
        data["category"] = normalize_food_category(payload.category)
        data["normalized_name"] = normalize_food_name(data["name"])
        data["tags"] = normalize_food_tags(payload.tags)
        if payload.raw_energy_value is not None:
            converted = energy_to_kcal(payload.raw_energy_value, payload.raw_energy_unit)
            if payload.raw_energy_basis_unit == payload.basis_unit:
                converted *= payload.basis_amount / payload.raw_energy_basis_amount
            if abs(converted - payload.calories_per_100g) / max(converted, 1) > 0.08:
                raise ValueError("原始能量与换算后的 kcal 相差超过 8%，请核对")
            data["calories_per_100g"] = round(converted, 1)
        validate_food_nutrition(data["calories_per_100g"], payload.protein_per_100g, payload.fat_per_100g, payload.carbs_per_100g, payload.basis_amount, payload.basis_unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if payload.estimated:
        if payload.confirmed_at is None:
            raise HTTPException(status_code=422, detail="估算数据必须经过人工二次确认")
        data["data_status"] = "confirmed_estimate" if payload.confirmed_at else "estimate_pending"
    return data


def empty_nutrition() -> dict[str, float]:
    return {key: 0.0 for key in ("calories", "protein_g", "fat_g", "carbs_g", *NUTRIENT_KEYS)}


@app.get("/api/food-taxonomy", response_model=FoodTaxonomyOut)
def food_taxonomy() -> FoodTaxonomyOut:
    return FoodTaxonomyOut(categories=FOOD_CATEGORIES, standard_tags=STANDARD_FOOD_TAGS)


def sync_food_basis(session: Session, food: FoodItem, payload: FoodCreate) -> None:
    for row in session.exec(select(FoodNutritionBasis).where(FoodNutritionBasis.food_id == food.id, FoodNutritionBasis.active == True)).all():  # noqa: E712
        row.active = False
        session.add(row)
    basis = FoodNutritionBasis(
        food_id=food.id or 0,
        basis_amount=payload.basis_amount,
        basis_unit=payload.basis_unit if payload.basis_unit in {"g", "ml", "serving"} else "g",
        density_g_per_ml=payload.density_g_per_ml,
        serving_weight_g=payload.serving_size_g,
        serving_volume_ml=payload.serving_volume_ml,
        calories=food.calories_per_100g,
        protein_g=payload.protein_per_100g,
        fat_g=payload.fat_per_100g,
        carbs_g=payload.carbs_per_100g,
        fiber_g=payload.fiber_per_100g,
        sugar_g=payload.sugar_per_100g,
        added_sugar_g=payload.added_sugar_per_100g,
        water_ml=payload.water_ml_per_100g,
        sodium_mg=payload.sodium_mg_per_100g,
        potassium_mg=payload.potassium_mg_per_100g,
        calcium_mg=payload.calcium_mg_per_100g,
        iron_mg=payload.iron_mg_per_100g,
        magnesium_mg=payload.magnesium_mg_per_100g,
        zinc_mg=payload.zinc_mg_per_100g,
        selenium_mcg=payload.selenium_mcg_per_100g,
        iodine_mcg=payload.iodine_mcg_per_100g,
        phosphorus_mg=payload.phosphorus_mg_per_100g,
        vitamin_a_mcg=payload.vitamin_a_mcg_per_100g,
        vitamin_b1_mg=payload.vitamin_b1_mg_per_100g,
        vitamin_b2_mg=payload.vitamin_b2_mg_per_100g,
        vitamin_b3_mg=payload.vitamin_b3_mg_per_100g,
        vitamin_b5_mg=payload.vitamin_b5_mg_per_100g,
        vitamin_b6_mg=payload.vitamin_b6_mg_per_100g,
        biotin_mcg=payload.biotin_mcg_per_100g,
        folate_mcg=payload.folate_mcg_per_100g,
        vitamin_c_mg=payload.vitamin_c_mg_per_100g,
        vitamin_d_mcg=payload.vitamin_d_mcg_per_100g,
        vitamin_e_mg=payload.vitamin_e_mg_per_100g,
        vitamin_k_mcg=payload.vitamin_k_mcg_per_100g,
        vitamin_b12_mcg=payload.vitamin_b12_mcg_per_100g,
        linoleic_acid_g=payload.linoleic_acid_g_per_100g,
        alpha_linolenic_acid_g=payload.alpha_linolenic_acid_g_per_100g,
        epa_dha_mg=payload.epa_dha_mg_per_100g,
        raw_text=payload.nutrition_text,
        source=payload.source,
        estimated=payload.estimated,
    )
    session.add(basis)
    existing_links = session.exec(select(FoodMedia).where(FoodMedia.food_id == food.id)).all()
    existing_ids = {link.media_id for link in existing_links}
    for index, media_id in enumerate(payload.media_ids):
        asset = session.get(MediaAsset, media_id)
        if asset and media_id not in existing_ids:
            session.add(FoodMedia(food_id=food.id or 0, media_id=media_id, is_primary=not existing_links and index == 0, sort_order=len(existing_links) + index))
    if payload.media_ids:
        food.source_images_json = json.dumps(payload.media_ids, ensure_ascii=False)
        session.add(food)


@app.get("/api/foods", response_model=list[FoodOut])
def list_foods(
    query: str = "",
    category: str = "",
    tag: str = "",
    include_inactive: bool = False,
    session: Session = Depends(get_session),
) -> list[FoodOut]:
    stmt = select(FoodItem)
    if not include_inactive:
        stmt = stmt.where(FoodItem.is_active == True)  # noqa: E712
    foods = session.exec(stmt.order_by(FoodItem.name)).all()
    if query:
        needle = query.strip().lower()
        foods = [food for food in foods if needle in food.name.lower() or needle in food.aliases.lower() or needle in food.brand.lower()]
    if category:
        foods = [food for food in foods if food.category == category]
    if tag:
        foods = [food for food in foods if tag in [item.strip() for item in food.tags.split(",")]]
    return [food_to_out(session, food) for food in foods]


@app.post("/api/foods", response_model=FoodOut)
def create_food(payload: FoodCreate, session: Session = Depends(get_session)) -> FoodOut:
    food = FoodItem(**food_model_data(payload))
    session.add(food)
    session.commit()
    session.refresh(food)
    sync_food_basis(session, food, payload)
    session.commit()
    return food_to_out(session, food)


@app.put("/api/foods/{food_id}", response_model=FoodOut)
def update_food(food_id: int, payload: FoodCreate, session: Session = Depends(get_session)) -> FoodOut:
    food = session.get(FoodItem, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="食材不存在")
    for key, value in food_model_data(payload).items():
        setattr(food, key, value)
    food.updated_at = datetime.utcnow()
    session.add(food)
    session.commit()
    session.refresh(food)
    sync_food_basis(session, food, payload)
    session.commit()
    return food_to_out(session, food)


@app.delete("/api/foods/{food_id}")
def delete_food(food_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    food = session.get(FoodItem, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="食材不存在")
    create_registered_snapshot(session, "before-food-delete")
    session.add(RecycleEntry(entity_type="food", entity_id=str(food.id), label=food.name, payload_json=json.dumps(food.model_dump(mode="json"), ensure_ascii=False)))
    food.is_active = False
    food.updated_at = datetime.utcnow()
    session.add(food)
    session.commit()
    return {"status": "inactive"}


@app.delete("/api/foods/{food_id}/permanent")
def permanently_delete_food(food_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    food = session.get(FoodItem, food_id)
    if food is None:
        raise HTTPException(status_code=404, detail="食材不存在")
    used = session.exec(select(MealLog).where(MealLog.food_id == food_id)).first()
    if used:
        raise HTTPException(status_code=409, detail="该食材已被饮食日志引用，不能永久删除；请使用停用删除，历史记录会保留营养快照")
    create_registered_snapshot(session, "before-food-permanent-delete")
    for row in session.exec(select(FoodNutritionBasis).where(FoodNutritionBasis.food_id == food_id)).all():
        session.delete(row)
    for row in session.exec(select(FoodMedia).where(FoodMedia.food_id == food_id)).all():
        session.delete(row)
    session.delete(food)
    session.commit()
    return {"status": "permanently_deleted"}


@app.get("/api/foods/{food_id}/nutrition")
def calculate_food_nutrition(
    food_id: int,
    amount: float,
    unit: str = "g",
    actual_weight_g: float | None = None,
    session: Session = Depends(get_session),
) -> dict:
    food = session.get(FoodItem, food_id)
    if food is None or not food.is_active:
        raise HTTPException(status_code=404, detail="食材不存在或已停用")
    try:
        nutrition, weight_g, volume_ml = nutrition_for_amount(session, food, amount, unit, actual_weight_g)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"food_id": food_id, "amount": amount, "unit": unit, "actual_weight_g": weight_g, "actual_volume_ml": volume_ml, **nutrition}


def draft_to_out(draft: MealDraft) -> MealDraftOut:
    return MealDraftOut(
        id=draft.id or 0,
        photo_id=draft.photo_id,
        matched_food_id=draft.matched_food_id,
        media_ids_json=draft.media_ids_json,
        meal_date=draft.meal_date,
        meal_type=draft.meal_type,
        food_name=draft.food_name,
        grams_estimate=draft.grams_estimate,
        grams_min=draft.grams_min,
        grams_max=draft.grams_max,
        amount_estimate=draft.amount_estimate,
        amount_min=draft.amount_min,
        amount_max=draft.amount_max,
        amount_unit=draft.amount_unit,
        estimation_basis=draft.estimation_basis,
        reference_detected=draft.reference_detected,
        confidence=draft.confidence,
        calories=draft.calories,
        protein_g=draft.protein_g,
        fat_g=draft.fat_g,
        carbs_g=draft.carbs_g,
        fiber_g=draft.fiber_g,
        sugar_g=draft.sugar_g,
        added_sugar_g=draft.added_sugar_g,
        water_ml=draft.water_ml,
        sodium_mg=draft.sodium_mg,
        potassium_mg=draft.potassium_mg,
        calcium_mg=draft.calcium_mg,
        iron_mg=draft.iron_mg,
        magnesium_mg=draft.magnesium_mg,
        zinc_mg=draft.zinc_mg,
        selenium_mcg=draft.selenium_mcg,
        iodine_mcg=draft.iodine_mcg,
        phosphorus_mg=draft.phosphorus_mg,
        vitamin_a_mcg=draft.vitamin_a_mcg,
        vitamin_b1_mg=draft.vitamin_b1_mg,
        vitamin_b2_mg=draft.vitamin_b2_mg,
        vitamin_b3_mg=draft.vitamin_b3_mg,
        vitamin_b5_mg=draft.vitamin_b5_mg,
        vitamin_b6_mg=draft.vitamin_b6_mg,
        biotin_mcg=draft.biotin_mcg,
        folate_mcg=draft.folate_mcg,
        vitamin_c_mg=draft.vitamin_c_mg,
        vitamin_d_mcg=draft.vitamin_d_mcg,
        vitamin_e_mg=draft.vitamin_e_mg,
        vitamin_k_mcg=draft.vitamin_k_mcg,
        vitamin_b12_mcg=draft.vitamin_b12_mcg,
        linoleic_acid_g=draft.linoleic_acid_g,
        alpha_linolenic_acid_g=draft.alpha_linolenic_acid_g,
        epa_dha_mg=draft.epa_dha_mg,
        advice=draft.advice,
        estimated=draft.estimated,
        status=str(draft.status.value if hasattr(draft.status, "value") else draft.status),
    )


def scale_draft_to_out(draft: ScaleDraft) -> ScaleDraftOut:
    try:
        extra = json.loads(draft.extra_json or "{}")
    except json.JSONDecodeError:
        extra = {}
    return ScaleDraftOut(
        id=draft.id or 0,
        photo_id=draft.photo_id,
        log_date=draft.log_date,
        weight_kg=draft.weight_kg,
        bmi=draft.bmi,
        body_fat_percent=draft.body_fat_percent,
        muscle_kg=draft.muscle_kg,
        muscle_rate_percent=draft.muscle_rate_percent,
        water_percent=draft.water_percent,
        basal_metabolism=draft.basal_metabolism,
        visceral_fat=draft.visceral_fat,
        bone_mass_kg=draft.bone_mass_kg,
        protein_percent=draft.protein_percent,
        body_age=draft.body_age,
        confidence=draft.confidence,
        note=draft.note,
        extra_json=draft.extra_json,
        status=str(draft.status.value if hasattr(draft.status, "value") else draft.status),
        recognition_mode=str(extra.get("recognition_mode") or "unknown"),
        recognition_warning=str(extra.get("recognition_warning") or extra.get("ai_failure_summary") or ""),
        recognition_duration_ms=int(extra.get("recognition_duration_ms") or 0),
    )


def food_draft_to_out(draft: FoodDraft) -> FoodDraftOut:
    return FoodDraftOut(
        id=draft.id or 0,
        photo_ids_json=draft.photo_ids_json,
        media_ids_json=draft.media_ids_json,
        name=draft.name,
        aliases=draft.aliases,
        brand=draft.brand,
        spec=draft.spec,
        barcode=draft.barcode,
        category=draft.category,
        tags=draft.tags,
        ingredients_text=draft.ingredients_text,
        nutrition_text=draft.nutrition_text,
        serving_size_g=draft.serving_size_g,
        calories_per_100g=draft.calories_per_100g,
        protein_per_100g=draft.protein_per_100g,
        fat_per_100g=draft.fat_per_100g,
        carbs_per_100g=draft.carbs_per_100g,
        fiber_per_100g=draft.fiber_per_100g,
        sugar_per_100g=draft.sugar_per_100g,
        added_sugar_per_100g=draft.added_sugar_per_100g,
        water_ml_per_100g=draft.water_ml_per_100g,
        sodium_mg_per_100g=draft.sodium_mg_per_100g,
        potassium_mg_per_100g=draft.potassium_mg_per_100g,
        calcium_mg_per_100g=draft.calcium_mg_per_100g,
        iron_mg_per_100g=draft.iron_mg_per_100g,
        magnesium_mg_per_100g=draft.magnesium_mg_per_100g,
        zinc_mg_per_100g=draft.zinc_mg_per_100g,
        selenium_mcg_per_100g=draft.selenium_mcg_per_100g,
        iodine_mcg_per_100g=draft.iodine_mcg_per_100g,
        phosphorus_mg_per_100g=draft.phosphorus_mg_per_100g,
        vitamin_a_mcg_per_100g=draft.vitamin_a_mcg_per_100g,
        vitamin_b1_mg_per_100g=draft.vitamin_b1_mg_per_100g,
        vitamin_b2_mg_per_100g=draft.vitamin_b2_mg_per_100g,
        vitamin_b3_mg_per_100g=draft.vitamin_b3_mg_per_100g,
        vitamin_b5_mg_per_100g=draft.vitamin_b5_mg_per_100g,
        vitamin_b6_mg_per_100g=draft.vitamin_b6_mg_per_100g,
        biotin_mcg_per_100g=draft.biotin_mcg_per_100g,
        folate_mcg_per_100g=draft.folate_mcg_per_100g,
        vitamin_c_mg_per_100g=draft.vitamin_c_mg_per_100g,
        vitamin_d_mcg_per_100g=draft.vitamin_d_mcg_per_100g,
        vitamin_e_mg_per_100g=draft.vitamin_e_mg_per_100g,
        vitamin_k_mcg_per_100g=draft.vitamin_k_mcg_per_100g,
        vitamin_b12_mcg_per_100g=draft.vitamin_b12_mcg_per_100g,
        linoleic_acid_g_per_100g=draft.linoleic_acid_g_per_100g,
        alpha_linolenic_acid_g_per_100g=draft.alpha_linolenic_acid_g_per_100g,
        epa_dha_mg_per_100g=draft.epa_dha_mg_per_100g,
        confidence=draft.confidence,
        note=draft.note,
        status=str(draft.status.value if hasattr(draft.status, "value") else draft.status),
        data_status=draft.data_status,
        estimate_min_kcal=draft.estimate_min_kcal,
        estimate_max_kcal=draft.estimate_max_kcal,
        estimate_error_percent=draft.estimate_error_percent,
        estimation_basis=draft.estimation_basis,
        raw_energy_value=draft.raw_energy_value,
        raw_energy_unit=draft.raw_energy_unit,
        raw_energy_basis_amount=draft.raw_energy_basis_amount,
        raw_energy_basis_unit=draft.raw_energy_basis_unit,
        preparation_state=draft.preparation_state,
        cooking_method=draft.cooking_method,
        cooking_assumptions=draft.cooking_assumptions,
        yield_rate=draft.yield_rate,
        yield_min=draft.yield_min,
        yield_max=draft.yield_max,
        fat_retention_rate=draft.fat_retention_rate,
        calculation_basis=draft.calculation_basis,
        raw_nutrition_json=draft.raw_nutrition_json,
    )


def draft_result_value(result: dict, key: str, default: float = 0) -> float:
    value = result.get(key, default)
    try:
        return float(value or default)
    except (TypeError, ValueError):
        return default


def first_number(text: str) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(match.group(1)) if match else None


def text_energy_kcal(text: str) -> float | None:
    normalized = text.replace("／", "/").replace("每", "/").replace(" ", "")
    match = re.search(r"能量[^0-9]{0,12}(\d+(?:\.\d+)?)\s*(kJ|千焦|kcal|千卡|大卡)", normalized, re.IGNORECASE)
    if not match:
        match = re.search(r"(\d+(?:\.\d+)?)\s*(kJ|千焦|kcal|千卡|大卡)\s*/?100", normalized, re.IGNORECASE)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    return energy_to_kcal(value, "kJ" if unit in {"kj", "千焦"} else "kcal")


def text_nutrient_per_100g(text: str, labels: tuple[str, ...]) -> float | None:
    normalized = text.replace("／", "/").replace("每", "/")
    for label in labels:
        match = re.search(fr"{label}[^0-9]{{0,12}}(\d+(?:\.\d+)?)\s*(g|克|mg|毫克)", normalized, re.IGNORECASE)
        if match:
            value = float(match.group(1))
            unit = match.group(2).lower()
            return value / 1000 if unit in {"mg", "毫克"} else value
    return None


def label_result_value(result: dict, key: str, default: float = 0) -> float:
    value = draft_result_value(result, key, default)
    if value:
        return value
    text = "\n".join(str(result.get(name) or "") for name in ("nutrition_text", "note"))
    if key == "calories_per_100g":
        return round(text_energy_kcal(text) or default, 1)
    label_map = {
        "protein_per_100g": ("蛋白质", "蛋白"),
        "fat_per_100g": ("脂肪",),
        "carbs_per_100g": ("碳水化合物", "碳水"),
        "fiber_per_100g": ("膳食纤维", "纤维"),
        "sugar_per_100g": ("糖",),
        "sodium_mg_per_100g": ("钠",),
    }
    parsed = text_nutrient_per_100g(text, label_map.get(key, ()))
    if parsed is None:
        return default
    return round(parsed * 1000, 1) if key.endswith("_mg_per_100g") else round(parsed, 1)


def food_create_from_draft(draft: FoodDraft, payload: FoodCreate) -> FoodItem:
    data = food_model_data(payload)
    if not data.get("source_images_json") or data["source_images_json"] == "[]":
        photo_ids = json.loads(draft.photo_ids_json or "[]")
        data["source_images_json"] = json.dumps(photo_ids, ensure_ascii=False)
    return FoodItem(**data)


def clean_scale_note(note: str) -> str:
    for marker in ["AI失败原因：", "失败原因：Error code:", "unsupported_country_region_territory"]:
        if marker in note:
            note = note.split(marker, 1)[0]
    return note.strip()


def plan_to_out(session: Session, plan: TrainingPlan) -> TrainingPlanOut:
    exercises = session.exec(
        select(TrainingPlanExercise).where(TrainingPlanExercise.plan_id == plan.id).order_by(TrainingPlanExercise.sort_order, TrainingPlanExercise.id)
    ).all()
    return TrainingPlanOut(
        id=plan.id or 0,
        profile_id=plan.profile_id,
        name=plan.name,
        weekday=plan.weekday,
        goal=plan.goal,
        note=plan.note,
        active=plan.active,
        exercises=[
            TrainingPlanExerciseIn(
                id=item.id,
                name=item.name,
                sets=item.sets,
                reps=item.reps,
                intensity=item.intensity,
                note=item.note,
                sort_order=item.sort_order,
            )
            for item in exercises
        ],
    )


def parse_date_or_today(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return date.today()


def apply_scale_result_to_draft(draft: ScaleDraft, result: dict) -> None:
    draft.log_date = parse_date_or_today(result.get("log_date"))
    draft.weight_kg = result.get("weight_kg")
    draft.bmi = result.get("bmi")
    draft.body_fat_percent = result.get("body_fat_percent")
    draft.muscle_kg = result.get("muscle_kg")
    draft.muscle_rate_percent = result.get("muscle_rate_percent")
    draft.water_percent = result.get("water_percent")
    draft.basal_metabolism = result.get("basal_metabolism")
    draft.visceral_fat = result.get("visceral_fat")
    draft.bone_mass_kg = result.get("bone_mass_kg")
    draft.protein_percent = result.get("protein_percent")
    draft.body_age = result.get("body_age")
    draft.confidence = float(result.get("confidence") or 0)
    draft.note = clean_scale_note(str(result.get("note") or ""))
    draft.extra_json = json.dumps(result.get("extra") or {}, ensure_ascii=False)


def food_draft_from_result(session: Session, result: dict, media_ids: list[int]) -> FoodDraft:
    raw_energy = draft_result_value(result, "raw_energy_value") or None
    raw_unit = str(result.get("raw_energy_unit") or "kcal")
    calories = energy_to_kcal(raw_energy, raw_unit) if raw_energy is not None else label_result_value(result, "calories_per_100g")
    raw_basis = draft_result_value(result, "raw_energy_basis_amount", 100) or 100
    if raw_energy is not None and raw_basis != 100 and str(result.get("raw_energy_basis_unit") or "g") == "g":
        calories *= 100 / raw_basis
    error_percent = max(0, round((1 - draft_result_value(result, "confidence", 0.1)) * 100, 1))
    draft = FoodDraft(
        media_ids_json=json.dumps(media_ids, ensure_ascii=False),
        name=str(result.get("name") or "待确认食材"),
        aliases=str(result.get("aliases") or ""),
        brand=str(result.get("brand") or ""),
        spec=str(result.get("spec") or ""),
        barcode=str(result.get("barcode") or ""),
        category=normalize_food_category(str(result.get("category") or "待分类")) if str(result.get("category") or "待分类") in FOOD_CATEGORIES else "待分类",
        tags=normalize_food_tags(",".join(result.get("tags") or []) if isinstance(result.get("tags"), list) else str(result.get("tags") or "")),
        ingredients_text=str(result.get("ingredients_text") or ""),
        nutrition_text=str(result.get("nutrition_text") or ""),
        serving_size_g=draft_result_value(result, "serving_size_g") or None,
        calories_per_100g=round(calories, 1),
        protein_per_100g=label_result_value(result, "protein_per_100g"),
        fat_per_100g=label_result_value(result, "fat_per_100g"),
        carbs_per_100g=label_result_value(result, "carbs_per_100g"),
        fiber_per_100g=label_result_value(result, "fiber_per_100g"),
        sugar_per_100g=label_result_value(result, "sugar_per_100g"),
        added_sugar_per_100g=draft_result_value(result, "added_sugar_per_100g"),
        water_ml_per_100g=draft_result_value(result, "water_ml_per_100g"),
        sodium_mg_per_100g=label_result_value(result, "sodium_mg_per_100g"),
        potassium_mg_per_100g=draft_result_value(result, "potassium_mg_per_100g"),
        calcium_mg_per_100g=draft_result_value(result, "calcium_mg_per_100g"),
        iron_mg_per_100g=draft_result_value(result, "iron_mg_per_100g"),
        magnesium_mg_per_100g=draft_result_value(result, "magnesium_mg_per_100g"),
        zinc_mg_per_100g=draft_result_value(result, "zinc_mg_per_100g"),
        selenium_mcg_per_100g=draft_result_value(result, "selenium_mcg_per_100g"),
        iodine_mcg_per_100g=draft_result_value(result, "iodine_mcg_per_100g"),
        phosphorus_mg_per_100g=draft_result_value(result, "phosphorus_mg_per_100g"),
        vitamin_a_mcg_per_100g=draft_result_value(result, "vitamin_a_mcg_per_100g"),
        vitamin_b1_mg_per_100g=draft_result_value(result, "vitamin_b1_mg_per_100g"),
        vitamin_b2_mg_per_100g=draft_result_value(result, "vitamin_b2_mg_per_100g"),
        vitamin_b3_mg_per_100g=draft_result_value(result, "vitamin_b3_mg_per_100g"),
        vitamin_b5_mg_per_100g=draft_result_value(result, "vitamin_b5_mg_per_100g"),
        vitamin_b6_mg_per_100g=draft_result_value(result, "vitamin_b6_mg_per_100g"),
        biotin_mcg_per_100g=draft_result_value(result, "biotin_mcg_per_100g"),
        folate_mcg_per_100g=draft_result_value(result, "folate_mcg_per_100g"),
        vitamin_c_mg_per_100g=draft_result_value(result, "vitamin_c_mg_per_100g"),
        vitamin_d_mcg_per_100g=draft_result_value(result, "vitamin_d_mcg_per_100g"),
        vitamin_e_mg_per_100g=draft_result_value(result, "vitamin_e_mg_per_100g"),
        vitamin_k_mcg_per_100g=draft_result_value(result, "vitamin_k_mcg_per_100g"),
        vitamin_b12_mcg_per_100g=draft_result_value(result, "vitamin_b12_mcg_per_100g"),
        linoleic_acid_g_per_100g=draft_result_value(result, "linoleic_acid_g_per_100g"),
        alpha_linolenic_acid_g_per_100g=draft_result_value(result, "alpha_linolenic_acid_g_per_100g"),
        epa_dha_mg_per_100g=draft_result_value(result, "epa_dha_mg_per_100g"),
        confidence=draft_result_value(result, "confidence", 0.1),
        note=str(result.get("note") or "请核对配料和营养值后再确认入库。"),
        data_status="estimate_pending",
        estimate_min_kcal=round(calories * (1 - error_percent / 100), 1),
        estimate_max_kcal=round(calories * (1 + error_percent / 100), 1),
        estimate_error_percent=error_percent,
        estimation_basis="包装营养成分表图片识别",
        raw_energy_value=raw_energy,
        raw_energy_unit=raw_unit,
        raw_energy_basis_amount=raw_basis,
        raw_energy_basis_unit=str(result.get("raw_energy_basis_unit") or "g"),
    )
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return draft


def reusable_food_draft_for_assets(session: Session, assets: list[MediaAsset]) -> FoodDraft | None:
    wanted_hashes = sorted(asset.sha256 for asset in assets)
    if not wanted_hashes:
        return None
    pending = session.exec(select(FoodDraft).where(FoodDraft.status == "draft").order_by(FoodDraft.id.desc())).all()
    for draft in pending:
        populated_core_fields = sum(
            float(getattr(draft, field, 0) or 0) > 0
            for field in ("protein_per_100g", "carbs_per_100g", "sodium_mg_per_100g")
        )
        if not draft.nutrition_text.strip() or populated_core_fields < 2:
            continue
        try:
            ids = [int(value) for value in json.loads(draft.media_ids_json or "[]")]
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        previous_assets = [session.get(MediaAsset, media_id) for media_id in ids]
        previous_hashes = sorted(asset.sha256 for asset in previous_assets if asset is not None and asset.deleted_at is None)
        if previous_hashes == wanted_hashes:
            return draft
    return None


@app.get("/api/media/{media_id}")
def get_media(media_id: int, session: Session = Depends(get_session)):
    asset = session.get(MediaAsset, media_id)
    if asset is None or asset.deleted_at is not None or not asset_path(asset).exists():
        raise HTTPException(status_code=404, detail="照片不存在或已进入回收站")
    return FileResponse(asset_path(asset), media_type=asset.mime_type, filename=asset.original_name)


@app.post("/api/uploads/analyze")
def analyze_upload_batch(
    files: list[UploadFile] = File(...),
    purpose: str = Form("meal"),
    profile_id: int | None = Form(None),
    group_keys: str = Form("[]"),
    force_reanalyze: bool = Form(False),
    session: Session = Depends(get_session),
) -> dict:
    if not files:
        raise HTTPException(status_code=400, detail="至少选择一张照片")
    if purpose not in {"meal", "label", "scale"}:
        raise HTTPException(status_code=400, detail="不支持的照片用途")
    profile = get_profile(session, profile_id) if purpose != "label" or profile_id else None
    batch = UploadBatch(profile_id=profile.id if profile else None, purpose=purpose, status="uploading")
    session.add(batch)
    session.commit()
    session.refresh(batch)
    try:
        parsed_groups = json.loads(group_keys or "[]")
    except json.JSONDecodeError:
        parsed_groups = []
    assets: list[MediaAsset] = []
    for index, file in enumerate(files):
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise HTTPException(status_code=400, detail="只支持 jpg、png、webp 图片")
        asset = store_stream(session, file.file, file.filename or f"photo-{index}.jpg", file.content_type or "image/jpeg", profile.id if profile else None, purpose)
        assets.append(asset)
        session.add(UploadBatchItem(
            batch_id=batch.id or 0,
            media_id=asset.id or 0,
            group_key=str(parsed_groups[index]) if index < len(parsed_groups) else "group-1",
            sort_order=index,
        ))
    session.commit()
    paths = [str(asset_path(asset)) for asset in assets]
    media_ids = [asset.id or 0 for asset in assets]
    response: dict = {"batch_id": batch.id, "purpose": purpose, "file_urls": [asset_url(asset) for asset in assets], "media_ids": media_ids}
    if purpose == "meal":
        drafts: list[MealDraft] = []
        groups: dict[str, list[int]] = {}
        for index in range(len(assets)):
            key = str(parsed_groups[index]) if index < len(parsed_groups) else "group-1"
            groups.setdefault(key, []).append(index)
        for indices in groups.values():
            group_paths = [paths[index] for index in indices]
            group_media_ids = [media_ids[index] for index in indices]
            result = analyze_food_photos(session, group_paths)
            photo = MealPhoto(profile_id=profile.id if profile else None, file_path=group_paths[0], ai_result_json=json.dumps(result, ensure_ascii=False), status="analyzed")
            session.add(photo)
            session.commit()
            session.refresh(photo)
            for item in result.get("items", []):
                food_name = str(item.get("food_name") or "待确认食物")
                grams = float(item.get("grams_estimate") or 100)
                amount_unit = str(item.get("amount_unit") or "g") if str(item.get("amount_unit") or "g") in {"g", "ml"} else "g"
                amount = float(item.get("amount_estimate") or grams)
                food = estimate_food_from_name(session, food_name)
                nutrition = nutrition_for(food, grams) if food else empty_nutrition()
                draft = MealDraft(
                    profile_id=profile.id if profile else None,
                    photo_id=photo.id,
                    upload_batch_id=batch.id,
                    media_ids_json=json.dumps(group_media_ids),
                    food_name=food_name,
                    matched_food_id=food.id if food else None,
                    grams_estimate=grams,
                    grams_min=float(item.get("grams_min") or max(1, grams * 0.6)),
                    grams_max=float(item.get("grams_max") or grams * 1.5),
                    amount_estimate=amount,
                    amount_min=float(item.get("amount_min") or max(1, amount * 0.6)),
                    amount_max=float(item.get("amount_max") or amount * 1.5),
                    amount_unit=amount_unit,
                    estimation_basis=str(item.get("estimation_basis") or "未识别到明确参照物"),
                    reference_detected=bool(item.get("reference_detected", False)),
                    confidence=float(item.get("confidence") or 0.4),
                    advice=str(item.get("advice") or "请确认真实克重后保存。"),
                    estimated=True if food is None else food.estimated,
                    **nutrition,
                )
                session.add(draft)
                drafts.append(draft)
        session.commit()
        for draft in drafts:
            session.refresh(draft)
        response["drafts"] = [draft_to_out(item).model_dump(mode="json") for item in drafts]
    elif purpose == "label":
        draft = reusable_food_draft_for_assets(session, assets) if not force_reanalyze else None
        if draft is None:
            result = analyze_food_label_photos(session, paths)
            draft = food_draft_from_result(session, result, media_ids)
        else:
            response["reused_draft"] = True
        response["draft"] = food_draft_to_out(draft).model_dump(mode="json")
    else:
        if not force_reanalyze and profile:
            existing_photo = session.exec(
                select(ScalePhoto)
                .where(ScalePhoto.profile_id == profile.id, ScalePhoto.file_path == paths[0])
                .order_by(ScalePhoto.id.desc())
            ).first()
            existing_draft = session.exec(
                select(ScaleDraft).where(
                    ScaleDraft.profile_id == profile.id,
                    ScaleDraft.photo_id == existing_photo.id if existing_photo else -1,
                    ScaleDraft.status == "draft",
                )
            ).first() if existing_photo else None
            if existing_draft:
                response["draft"] = scale_draft_to_out(existing_draft).model_dump(mode="json")
                response["reused_draft"] = True
                batch.status = "analyzed"
                batch.result_json = json.dumps(response, ensure_ascii=False, default=str)
                batch.updated_at = datetime.utcnow()
                session.add(batch)
                session.commit()
                return response
        result = analyze_scale_screenshot(session, paths[0])
        photo = ScalePhoto(profile_id=profile.id if profile else None, file_path=paths[0], ai_result_json=json.dumps(result, ensure_ascii=False), status="analyzed")
        session.add(photo)
        session.commit()
        session.refresh(photo)
        draft = ScaleDraft(profile_id=profile.id if profile else None, photo_id=photo.id)
        apply_scale_result_to_draft(draft, result)
        session.add(draft)
        session.commit()
        session.refresh(draft)
        response["draft"] = scale_draft_to_out(draft).model_dump(mode="json")
        response["reused_draft"] = False
    batch.status = "analyzed"
    batch.result_json = json.dumps(response, ensure_ascii=False, default=str)
    batch.updated_at = datetime.utcnow()
    session.add(batch)
    session.commit()
    return response


@app.post("/api/photos/analyze", response_model=PhotoUploadResponse)
def analyze_photo(
    file: UploadFile = File(...),
    meal_type: str = "午餐",
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> PhotoUploadResponse:
    profile = get_profile(session, profile_id)
    suffix = Path(file.filename or "").suffix.lower() or ".jpg"
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="只支持 jpg、png、webp 图片")
    filename = f"{uuid.uuid4().hex}{suffix}"
    path = DATA_DIR / "uploads" / filename
    with path.open("wb") as target:
        shutil.copyfileobj(file.file, target)

    result = analyze_food_photo(session, str(path))
    photo = MealPhoto(profile_id=profile.id, file_path=str(path), ai_result_json=json.dumps(result, ensure_ascii=False), status="analyzed")
    session.add(photo)
    session.commit()
    session.refresh(photo)

    drafts: list[MealDraft] = []
    for item in result.get("items", []):
        food_name = str(item.get("food_name") or "待确认食物")
        grams = float(item.get("grams_estimate") or 100)
        food = estimate_food_from_name(session, food_name)
        nutrition = nutrition_for(food, grams) if food else empty_nutrition()
        draft = MealDraft(
            profile_id=profile.id,
            photo_id=photo.id,
            meal_type=meal_type,
            food_name=food_name,
            matched_food_id=food.id if food else None,
            grams_estimate=grams,
            grams_min=float(item.get("grams_min") or max(1, grams * 0.6)),
            grams_max=float(item.get("grams_max") or grams * 1.5),
            confidence=float(item.get("confidence") or 0.4),
            advice=str(item.get("advice") or "请确认真实克重后保存。"),
            estimated=True if food is None else food.estimated,
            **nutrition,
        )
        session.add(draft)
        drafts.append(draft)
    session.commit()
    for draft in drafts:
        session.refresh(draft)
    return PhotoUploadResponse(photo_id=photo.id or 0, file_url=f"/uploads/{filename}", drafts=[draft_to_out(d) for d in drafts])


@app.get("/api/drafts", response_model=list[MealDraftOut])
def list_drafts(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[MealDraftOut]:
    profile = get_profile(session, profile_id)
    drafts = session.exec(
        select(MealDraft).where(MealDraft.status == "draft", MealDraft.profile_id == profile.id).order_by(MealDraft.created_at.desc())
    ).all()
    return [draft_to_out(item) for item in drafts]


@app.delete("/api/meal-drafts/{draft_id}")
def delete_meal_draft(draft_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, str]:
    profile = get_profile(session, profile_id)
    draft = session.get(MealDraft, draft_id)
    if draft is None or draft.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="餐食草稿不存在")
    if str(draft.status.value if hasattr(draft.status, "value") else draft.status) != "draft":
        raise HTTPException(status_code=409, detail="餐食草稿已处理，不能重复删除")
    draft.status = "discarded"
    session.add(draft)
    session.commit()
    return {"status": "deleted"}


@app.post("/api/scale-photos/analyze", response_model=ScalePhotoUploadResponse)
def analyze_scale_photo(
    file: UploadFile = File(...),
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> ScalePhotoUploadResponse:
    profile = get_profile(session, profile_id)
    suffix = Path(file.filename or "").suffix.lower() or ".jpg"
    if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise HTTPException(status_code=400, detail="只支持 jpg、png、webp 图片")
    filename = f"scale-{uuid.uuid4().hex}{suffix}"
    path = DATA_DIR / "uploads" / filename
    with path.open("wb") as target:
        shutil.copyfileobj(file.file, target)

    result = analyze_scale_screenshot(session, str(path))
    photo = ScalePhoto(profile_id=profile.id, file_path=str(path), ai_result_json=json.dumps(result, ensure_ascii=False), status="analyzed")
    session.add(photo)
    session.commit()
    session.refresh(photo)

    draft = ScaleDraft(
        profile_id=profile.id,
        photo_id=photo.id,
        log_date=parse_date_or_today(result.get("log_date")),
        weight_kg=result.get("weight_kg"),
        bmi=result.get("bmi"),
        body_fat_percent=result.get("body_fat_percent"),
        muscle_kg=result.get("muscle_kg"),
        muscle_rate_percent=result.get("muscle_rate_percent"),
        water_percent=result.get("water_percent"),
        basal_metabolism=result.get("basal_metabolism"),
        visceral_fat=result.get("visceral_fat"),
        bone_mass_kg=result.get("bone_mass_kg"),
        protein_percent=result.get("protein_percent"),
        body_age=result.get("body_age"),
        confidence=float(result.get("confidence") or 0.1),
        note=str(result.get("note") or "请确认截图识别结果后保存。"),
        extra_json=json.dumps(result.get("extra") or {}, ensure_ascii=False),
    )
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return ScalePhotoUploadResponse(photo_id=photo.id or 0, file_url=f"/uploads/{filename}", draft=scale_draft_to_out(draft))


@app.get("/api/scale-drafts", response_model=list[ScaleDraftOut])
def list_scale_drafts(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[ScaleDraftOut]:
    profile = get_profile(session, profile_id)
    drafts = session.exec(
        select(ScaleDraft).where(ScaleDraft.status == "draft", ScaleDraft.profile_id == profile.id).order_by(ScaleDraft.created_at.desc())
    ).all()
    changed = False
    for draft in drafts:
        try:
            extra = json.loads(draft.extra_json or "{}")
        except json.JSONDecodeError:
            extra = {}
        if draft.photo_id and not extra.get("recognition_mode"):
            photo = session.get(ScalePhoto, draft.photo_id)
            if photo:
                try:
                    stored_result = json.loads(photo.ai_result_json or "{}")
                    normalized = normalize_scale_result(stored_result)
                    apply_scale_result_to_draft(draft, normalized)
                    session.add(draft)
                    extra = normalized.get("extra") or {}
                    changed = True
                except (json.JSONDecodeError, ValueError, TypeError):
                    pass
        if extra.get("recognition_mode") == "local" or extra.get("local_parser"):
            # Older builds could turn an API failure into fabricated local values.
            # Invalidate those drafts once instead of continuing to present them as data.
            for field in [
                "weight_kg", "bmi", "body_fat_percent", "muscle_kg", "muscle_rate_percent",
                "water_percent", "basal_metabolism", "visceral_fat", "bone_mass_kg",
                "protein_percent", "body_age",
            ]:
                setattr(draft, field, None)
            draft.confidence = 0.0
            draft.note = "旧版本地兜底结果已作废；请点击重新识别，系统将只使用 AI 图片接口。"
            draft.extra_json = json.dumps({
                "recognition_mode": "failed",
                "recognition_warning": draft.note,
                "field_completeness": 0.0,
                "invalidated_local_result": True,
            }, ensure_ascii=False)
            session.add(draft)
            changed = True
    if changed:
        session.commit()
        drafts = session.exec(
            select(ScaleDraft).where(ScaleDraft.status == "draft", ScaleDraft.profile_id == profile.id).order_by(ScaleDraft.created_at.desc())
        ).all()
    return [scale_draft_to_out(item) for item in drafts]


@app.post("/api/scale-drafts/{draft_id}/reanalyze", response_model=ScaleDraftOut)
def reanalyze_scale_draft(draft_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> ScaleDraftOut:
    profile = get_profile(session, profile_id)
    draft = session.get(ScaleDraft, draft_id)
    if draft is None or draft.profile_id != profile.id or str(draft.status.value if hasattr(draft.status, "value") else draft.status) != "draft":
        raise HTTPException(status_code=404, detail="待确认体重秤草稿不存在")
    photo = session.get(ScalePhoto, draft.photo_id) if draft.photo_id else None
    if photo is None or not Path(photo.file_path).exists():
        raise HTTPException(status_code=404, detail="原始体重秤截图不存在")
    result = analyze_scale_screenshot(session, photo.file_path)
    photo.ai_result_json = json.dumps(result, ensure_ascii=False)
    photo.status = "analyzed"
    apply_scale_result_to_draft(draft, result)
    session.add(photo)
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return scale_draft_to_out(draft)


@app.delete("/api/scale-drafts/{draft_id}")
def delete_scale_draft(draft_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, str]:
    profile = get_profile(session, profile_id)
    draft = session.get(ScaleDraft, draft_id)
    if draft is None or draft.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="体重秤草稿不存在")
    draft.status = "discarded"
    session.add(draft)
    session.commit()
    return {"status": "deleted"}


@app.post("/api/food-label-photos/analyze", response_model=FoodLabelUploadResponse)
def analyze_food_label_photos_endpoint(
    files: list[UploadFile] = File(...),
    session: Session = Depends(get_session),
) -> FoodLabelUploadResponse:
    if not files:
        raise HTTPException(status_code=400, detail="至少上传一张配料表或营养成分表图片")
    paths: list[str] = []
    file_urls: list[str] = []
    photos: list[FoodLabelPhoto] = []
    for file in files:
        suffix = Path(file.filename or "").suffix.lower() or ".jpg"
        if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise HTTPException(status_code=400, detail="只支持 jpg、png、webp 图片")
        filename = f"food-label-{uuid.uuid4().hex}{suffix}"
        path = DATA_DIR / "uploads" / filename
        with path.open("wb") as target:
            shutil.copyfileobj(file.file, target)
        paths.append(str(path))
        file_urls.append(f"/uploads/{filename}")
        photo = FoodLabelPhoto(file_path=str(path), status="uploaded")
        session.add(photo)
        photos.append(photo)
    session.commit()
    for photo in photos:
        session.refresh(photo)

    result = analyze_food_label_photos(session, paths)
    for photo in photos:
        photo.ai_result_json = json.dumps(result, ensure_ascii=False)
        photo.status = "analyzed"
        session.add(photo)

    draft = food_draft_from_result(session, result, [])
    draft.photo_ids_json = json.dumps([photo.id for photo in photos if photo.id], ensure_ascii=False)
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return FoodLabelUploadResponse(file_urls=file_urls, draft=food_draft_to_out(draft))


@app.get("/api/food-drafts", response_model=list[FoodDraftOut])
def list_food_drafts(session: Session = Depends(get_session)) -> list[FoodDraftOut]:
    drafts = session.exec(select(FoodDraft).where(FoodDraft.status == "draft").order_by(FoodDraft.created_at.desc())).all()
    return [food_draft_to_out(item) for item in drafts]


@app.post("/api/food-drafts/{draft_id}/confirm", response_model=FoodOut)
def confirm_food_draft(draft_id: int, payload: FoodCreate, session: Session = Depends(get_session)) -> FoodOut:
    draft = session.get(FoodDraft, draft_id)
    if draft is None or str(draft.status.value if hasattr(draft.status, "value") else draft.status) != "draft":
        raise HTTPException(status_code=404, detail="食材草稿不存在")
    food = food_create_from_draft(draft, payload)
    draft.status = "confirmed"
    session.add(food)
    session.add(draft)
    session.commit()
    session.refresh(food)
    sync_food_basis(session, food, payload)
    session.commit()
    return food_to_out(session, food)


@app.delete("/api/food-drafts/{draft_id}")
def delete_food_draft(draft_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    draft = session.get(FoodDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="食材草稿不存在")
    draft.status = "discarded"
    session.add(draft)
    session.commit()
    return {"status": "deleted"}


@app.post("/api/scale-drafts/confirm", response_model=BodySaveOut)
def confirm_scale_draft(payload: ScaleDraftConfirm, session: Session = Depends(get_session)) -> dict:
    profile = get_profile(session, payload.profile_id)
    draft = session.get(ScaleDraft, payload.draft_id)
    if draft is None or draft.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="体重秤草稿不存在")
    body_payload = BodyLogCreate(
        profile_id=profile.id,
        log_date=payload.log_date,
        weight_kg=payload.weight_kg,
        bmi=payload.bmi,
        body_fat_percent=payload.body_fat_percent,
        muscle_kg=payload.muscle_kg,
        muscle_rate_percent=payload.muscle_rate_percent,
        water_percent=payload.water_percent,
        basal_metabolism=payload.basal_metabolism,
        visceral_fat=payload.visceral_fat,
        bone_mass_kg=payload.bone_mass_kg,
        protein_percent=payload.protein_percent,
        body_age=payload.body_age,
        source="mi_scale_screenshot",
        metrics_json=payload.extra_json,
        note=clean_scale_note(payload.note),
        resolution=payload.resolution,
    )
    result = save_body_payload(session, profile, body_payload)
    if result["status"] != "needs_resolution":
        draft.status = "confirmed"
        session.add(draft)
        session.commit()
    return result


@app.post("/api/meals/confirm", response_model=MealLog)
def confirm_meal(payload: ConfirmMealItem, session: Session = Depends(get_session)) -> MealLog:
    profile = get_profile(session, payload.profile_id)
    draft = session.get(MealDraft, payload.draft_id) if payload.draft_id else None
    food = session.get(FoodItem, draft.matched_food_id) if draft and draft.matched_food_id else estimate_food_from_name(session, payload.food_name)
    if food is None:
        raise HTTPException(status_code=422, detail="未匹配到可信食材。请先在食材库确认营养数据，再保存饮食记录")
    amount = payload.amount or payload.grams
    try:
        nutrition, weight_g, volume_ml = nutrition_for_amount(session, food, amount, payload.amount_unit, payload.actual_weight_g)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    log = MealLog(
        profile_id=profile.id,
        draft_id=draft.id if draft else None,
        photo_id=draft.photo_id if draft else None,
        food_id=food.id,
        meal_date=payload.meal_date,
        meal_type=payload.meal_type,
        food_name=payload.food_name,
        grams=weight_g or amount,
        amount=amount,
        amount_unit=payload.amount_unit,
        actual_weight_g=weight_g,
        actual_volume_ml=volume_ml,
        media_ids_json=draft.media_ids_json if draft else "[]",
        source="photo_confirmed" if draft else "manual",
        **nutrition,
    )
    if draft:
        draft.status = "confirmed"
        draft.grams_estimate = weight_g or amount
        draft.food_name = payload.food_name
        for key, value in nutrition.items():
            setattr(draft, key, value)
        session.add(draft)
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


@app.post("/api/meals/manual", response_model=MealLog)
def create_manual_meal(payload: ManualMealItem, session: Session = Depends(get_session)) -> MealLog:
    profile = get_profile(session, payload.profile_id)
    if payload.food_id:
        food = session.get(FoodItem, payload.food_id)
        if food is None or not food.is_active:
            raise HTTPException(status_code=404, detail="食材不存在或已停用")
        food_name = food.name
        source = "food_library"
    else:
        food = estimate_food_from_name(session, payload.food_name)
        if food is None:
            raise HTTPException(status_code=422, detail="自由输入无法保证营养准确，请选择食材库条目或先新增并确认食材")
        food_name = payload.food_name
        source = "manual"
    amount = payload.amount or payload.grams
    try:
        nutrition, weight_g, volume_ml = nutrition_for_amount(session, food, amount, payload.amount_unit, payload.actual_weight_g)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    log = MealLog(
        profile_id=profile.id,
        food_id=food.id,
        meal_date=payload.meal_date,
        meal_type=payload.meal_type,
        food_name=food_name,
        grams=weight_g or amount,
        amount=amount,
        amount_unit=payload.amount_unit,
        actual_weight_g=weight_g,
        actual_volume_ml=volume_ml,
        source=source,
        **nutrition,
    )
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


@app.get("/api/meals", response_model=list[MealLog])
def list_meals(
    target_date: date | None = None,
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[MealLog]:
    profile = get_profile(session, profile_id)
    query = select(MealLog).where(MealLog.profile_id == profile.id).order_by(MealLog.meal_date.desc(), MealLog.created_at.desc())
    if target_date:
        query = select(MealLog).where(MealLog.profile_id == profile.id, MealLog.meal_date == target_date).order_by(MealLog.created_at.desc())
    return session.exec(query).all()


@app.get("/api/water", response_model=list[WaterLog])
def list_water_logs(
    target_date: date | None = None,
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[WaterLog]:
    profile = get_profile(session, profile_id)
    query = select(WaterLog).where(WaterLog.profile_id == profile.id)
    if target_date:
        query = query.where(WaterLog.log_date == target_date)
    return session.exec(query.order_by(WaterLog.created_at.desc())).all()


@app.post("/api/water", response_model=WaterLog)
def create_water_log(payload: WaterLogCreate, session: Session = Depends(get_session)) -> WaterLog:
    profile = get_profile(session, payload.profile_id)
    row = WaterLog(profile_id=profile.id, log_date=payload.log_date, amount_ml=payload.amount_ml, note=payload.note)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@app.delete("/api/water/{water_id}")
def delete_water_log(water_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    row = session.get(WaterLog, water_id)
    if row is None:
        raise HTTPException(status_code=404, detail="饮水记录不存在")
    session.delete(row)
    session.commit()
    return {"status": "deleted"}


@app.put("/api/meals/{meal_id}", response_model=MealLog)
def update_meal(meal_id: int, payload: MealLogUpdate, session: Session = Depends(get_session)) -> MealLog:
    meal = session.get(MealLog, meal_id)
    if meal is None:
        raise HTTPException(status_code=404, detail="饮食记录不存在")
    profile = get_profile(session, meal.profile_id)
    if meal.profile_id != profile.id:
        raise HTTPException(status_code=403, detail="不能修改其他成员的饮食记录")
    food = session.get(FoodItem, payload.food_id) if payload.food_id else None
    if payload.food_id and (food is None or not food.is_active):
        raise HTTPException(status_code=404, detail="食材不存在或已停用")
    if food is None:
        if payload.food_name.strip() == meal.food_name and meal.food_id:
            food = session.get(FoodItem, meal.food_id)
        else:
            food = estimate_food_from_name(session, payload.food_name)
    if food is None:
        raise HTTPException(status_code=422, detail="未匹配到可信食材，请先确认食材库数据")
    try:
        nutrition, weight_g, volume_ml = nutrition_for_amount(
            session, food, payload.amount, payload.amount_unit, payload.actual_weight_g
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    meal.food_id = food.id
    meal.food_name = food.name if payload.food_id else payload.food_name.strip()
    meal.meal_date = payload.meal_date
    meal.meal_type = payload.meal_type.strip() or "加餐"
    meal.amount = payload.amount
    meal.amount_unit = payload.amount_unit
    meal.grams = weight_g or payload.amount
    meal.actual_weight_g = weight_g
    meal.actual_volume_ml = volume_ml
    for key, value in nutrition.items():
        setattr(meal, key, value)
    session.add(meal)
    session.commit()
    session.refresh(meal)
    return meal


@app.delete("/api/meals/{meal_id}")
def delete_meal(meal_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    meal = session.get(MealLog, meal_id)
    if meal is None:
        raise HTTPException(status_code=404, detail="饮食记录不存在")
    create_registered_snapshot(session, "before-meal-delete")
    session.add(RecycleEntry(
        profile_id=meal.profile_id,
        entity_type="meal",
        entity_id=str(meal.id),
        label=f"{meal.meal_date} {meal.food_name}",
        payload_json=json.dumps(meal.model_dump(mode="json"), ensure_ascii=False),
    ))
    session.delete(meal)
    session.commit()
    return {"status": "recycled"}


def body_signature(value: BodyLog | dict) -> tuple:
    getter = value.get if isinstance(value, dict) else lambda key: getattr(value, key, None)
    return tuple(getter(field) for field in BODY_METRIC_FIELDS)


def body_rows_for_day(session: Session, profile_id: int, target_date: date) -> list[BodyLog]:
    return session.exec(
        select(BodyLog).where(BodyLog.profile_id == profile_id, BodyLog.log_date == target_date)
        .order_by(BodyLog.created_at, BodyLog.id)
    ).all()


def choose_and_mark_daily_primary(session: Session, profile_id: int, target_date: date, preferred_id: int | None = None) -> BodyLog | None:
    rows = body_rows_for_day(session, profile_id, target_date)
    if not rows:
        return None
    chosen = next((row for row in rows if row.id == preferred_id), None)
    if chosen is None:
        chosen = max(rows, key=lambda row: (body_completeness(row), row.created_at, row.id or 0))
    signatures: dict[tuple, int] = {}
    for row in rows:
        signature = body_signature(row)
        signatures[signature] = signatures.get(signature, 0) + 1
    for row in rows:
        row.is_daily_primary = row.id == chosen.id
        row.is_duplicate = signatures[body_signature(row)] > 1
        session.add(row)
    return chosen


def refresh_profile_from_latest_body(session: Session, profile: Profile) -> None:
    rows = session.exec(
        select(BodyLog).where(BodyLog.profile_id == profile.id).order_by(BodyLog.log_date.desc(), BodyLog.created_at.desc())
    ).all()
    latest = next((row for row in rows if row.is_daily_primary), rows[0] if rows else None)
    if latest is not None:
        profile.current_weight_kg = latest.weight_kg
        apply_calculated_targets(profile)
        session.add(profile)


def save_body_payload(session: Session, profile: Profile, payload: BodyLogCreate, *, commit: bool = True) -> dict:
    data = payload.model_dump(exclude={"resolution"})
    data["profile_id"] = profile.id
    if data.get("muscle_rate_percent") is None and data.get("weight_kg") and data.get("muscle_kg") is not None:
        data["muscle_rate_percent"] = round(float(data["muscle_kg"]) / float(data["weight_kg"]) * 100, 1)
    rows = body_rows_for_day(session, profile.id, payload.log_date)
    exact = next((row for row in rows if body_signature(row) == body_signature(data)), None)
    if exact is not None:
        return {"status": "duplicate_skipped", "record": exact.model_dump(mode="json"), "conflicts": []}
    if rows and payload.resolution is None:
        return {"status": "needs_resolution", "record": None, "conflicts": [row.model_dump(mode="json") for row in rows]}
    if rows and payload.resolution == "replace_primary":
        primary = next((row for row in rows if row.is_daily_primary), None) or max(rows, key=body_completeness)
        create_registered_snapshot(session, "before-body-primary-replace", commit=commit)
        for key, value in data.items():
            if key != "profile_id":
                setattr(primary, key, value)
        primary.is_daily_primary = True
        session.add(primary)
        choose_and_mark_daily_primary(session, profile.id, payload.log_date, primary.id)
        refresh_profile_from_latest_body(session, profile)
        session.commit() if commit else session.flush()
        session.refresh(primary)
        return {"status": "replaced", "record": primary.model_dump(mode="json"), "conflicts": []}
    previous_primary_id = next((row.id for row in rows if row.is_daily_primary), None)
    log = BodyLog(**data, is_daily_primary=not rows)
    session.add(log)
    session.flush()
    choose_and_mark_daily_primary(session, profile.id, payload.log_date, log.id if not rows else previous_primary_id)
    refresh_profile_from_latest_body(session, profile)
    session.commit() if commit else session.flush()
    session.refresh(log)
    return {"status": "kept_separate" if rows else "created", "record": log.model_dump(mode="json"), "conflicts": []}


@app.post("/api/body", response_model=BodySaveOut)
def create_body_log(payload: BodyLogCreate, session: Session = Depends(get_session)) -> dict:
    return save_body_payload(session, get_profile(session, payload.profile_id), payload)


@app.get("/api/body", response_model=list[BodyLog])
def list_body_logs(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[BodyLog]:
    profile = get_profile(session, profile_id)
    return session.exec(select(BodyLog).where(BodyLog.profile_id == profile.id).order_by(BodyLog.log_date.desc(), BodyLog.created_at.desc())).all()


@app.put("/api/body/{body_id}", response_model=BodyLog)
def update_body_log(body_id: int, payload: BodyLogUpdate, session: Session = Depends(get_session)) -> BodyLog:
    row = session.get(BodyLog, body_id)
    if row is None:
        raise HTTPException(status_code=404, detail="身体记录不存在")
    old_date = row.log_date
    was_primary = row.is_daily_primary
    candidate = payload.model_dump(exclude_none=True)
    if "muscle_rate_percent" not in candidate:
        weight = candidate.get("weight_kg", row.weight_kg)
        muscle = candidate.get("muscle_kg", row.muscle_kg)
        if weight and muscle is not None:
            candidate["muscle_rate_percent"] = round(float(muscle) / float(weight) * 100, 1)
    duplicate = next((item for item in body_rows_for_day(session, row.profile_id or 0, payload.log_date) if item.id != row.id and body_signature(item) == body_signature(candidate)), None)
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="重复记录已跳过")
    create_registered_snapshot(session, "before-body-update")
    for key, value in candidate.items():
        setattr(row, key, value)
    session.add(row)
    session.flush()
    choose_and_mark_daily_primary(session, row.profile_id or 0, old_date)
    choose_and_mark_daily_primary(session, row.profile_id or 0, row.log_date, row.id if was_primary else None)
    refresh_profile_from_latest_body(session, get_profile(session, row.profile_id))
    session.commit()
    session.refresh(row)
    return row


@app.post("/api/body/{body_id}/set-primary", response_model=BodyLog)
def set_body_primary(body_id: int, session: Session = Depends(get_session)) -> BodyLog:
    row = session.get(BodyLog, body_id)
    if row is None:
        raise HTTPException(status_code=404, detail="身体记录不存在")
    choose_and_mark_daily_primary(session, row.profile_id or 0, row.log_date, row.id)
    refresh_profile_from_latest_body(session, get_profile(session, row.profile_id))
    session.commit()
    session.refresh(row)
    return row


@app.delete("/api/body/{body_id}")
def delete_body_log(body_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    row = session.get(BodyLog, body_id)
    if row is None:
        raise HTTPException(status_code=404, detail="身体记录不存在")
    profile_id, target_date = row.profile_id, row.log_date
    create_registered_snapshot(session, "before-body-delete")
    session.add(RecycleEntry(profile_id=profile_id, entity_type="body", entity_id=str(row.id), label=f"{row.log_date} {row.weight_kg}kg", payload_json=json.dumps(row.model_dump(mode="json"), ensure_ascii=False)))
    session.delete(row)
    session.flush()
    choose_and_mark_daily_primary(session, profile_id or 0, target_date)
    refresh_profile_from_latest_body(session, get_profile(session, profile_id))
    session.commit()
    return {"status": "recycled"}


@app.post("/api/workouts", response_model=WorkoutLog)
def create_workout(payload: WorkoutLogCreate, session: Session = Depends(get_session)) -> WorkoutLog:
    profile = get_profile(session, payload.profile_id)
    data = payload.model_dump()
    data["profile_id"] = profile.id
    if data.get("estimated_calories_kcal") is None:
        data.update(estimate_workout_energy(profile.current_weight_kg, payload.workout_type, payload.duration_minutes, payload.intensity))
    log = WorkoutLog(**data)
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


@app.get("/api/workouts", response_model=list[WorkoutLog])
def list_workouts(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[WorkoutLog]:
    profile = get_profile(session, profile_id)
    return session.exec(select(WorkoutLog).where(WorkoutLog.profile_id == profile.id).order_by(WorkoutLog.log_date.desc())).all()


@app.get("/api/training-plans", response_model=list[TrainingPlanOut])
def list_training_plans(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[TrainingPlanOut]:
    profile = get_profile(session, profile_id)
    plans = session.exec(select(TrainingPlan).where(TrainingPlan.profile_id == profile.id).order_by(TrainingPlan.created_at.desc())).all()
    return [plan_to_out(session, plan) for plan in plans]


@app.post("/api/training-plans", response_model=TrainingPlanOut)
def create_training_plan(payload: TrainingPlanCreate, session: Session = Depends(get_session)) -> TrainingPlanOut:
    profile = get_profile(session, payload.profile_id)
    plan = TrainingPlan(profile_id=profile.id, name=payload.name, weekday=payload.weekday, goal=payload.goal, note=payload.note, active=payload.active)
    session.add(plan)
    session.commit()
    session.refresh(plan)
    for index, exercise in enumerate(payload.exercises):
        session.add(
            TrainingPlanExercise(
                plan_id=plan.id or 0,
                name=exercise.name,
                sets=exercise.sets,
                reps=exercise.reps,
                intensity=exercise.intensity,
                note=exercise.note,
                sort_order=exercise.sort_order or index,
            )
        )
    session.commit()
    return plan_to_out(session, plan)


@app.put("/api/training-plans/{plan_id}", response_model=TrainingPlanOut)
def update_training_plan(plan_id: int, payload: TrainingPlanCreate, session: Session = Depends(get_session)) -> TrainingPlanOut:
    profile = get_profile(session, payload.profile_id)
    plan = session.get(TrainingPlan, plan_id)
    if plan is None or plan.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="训练计划不存在")
    plan.name = payload.name
    plan.weekday = payload.weekday
    plan.goal = payload.goal
    plan.note = payload.note
    plan.active = payload.active
    plan.updated_at = datetime.utcnow()
    for item in session.exec(select(TrainingPlanExercise).where(TrainingPlanExercise.plan_id == plan.id)).all():
        session.delete(item)
    session.add(plan)
    session.commit()
    for index, exercise in enumerate(payload.exercises):
        session.add(
            TrainingPlanExercise(
                plan_id=plan.id or 0,
                name=exercise.name,
                sets=exercise.sets,
                reps=exercise.reps,
                intensity=exercise.intensity,
                note=exercise.note,
                sort_order=exercise.sort_order or index,
            )
        )
    session.commit()
    return plan_to_out(session, plan)


@app.delete("/api/training-plans/{plan_id}")
def delete_training_plan(plan_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, str]:
    profile = get_profile(session, profile_id)
    plan = session.get(TrainingPlan, plan_id)
    if plan is None or plan.profile_id != profile.id:
        raise HTTPException(status_code=404, detail="训练计划不存在")
    for item in session.exec(select(TrainingPlanExercise).where(TrainingPlanExercise.plan_id == plan.id)).all():
        session.delete(item)
    session.delete(plan)
    session.commit()
    return {"status": "deleted"}


@app.get("/api/summary", response_model=DailySummary)
def summary(target_date: date | None = None, profile_id: int | None = None, session: Session = Depends(get_session)) -> DailySummary:
    day = target_date or date.today()
    profile = get_profile(session, profile_id)
    targets = calculate_targets(profile)
    totals = daily_totals(session, day, profile.id)
    advice = nutrition_advice(profile, totals)
    nutrient_targets = daily_nutrient_targets(profile)
    target_basis = "健康、非孕、非哺乳的 18–35 岁成年人参考值；热量按 Mifflin-St Jeor、活动量和减脂缺口计算，三大营养素与饮水按个人热量、性别和活动量换算。"
    if not 18 <= profile.age <= 35:
        target_basis += " 当前年龄不在 18–35 岁适用范围，微量营养目标仅作占位参考，请按对应年龄段调整。"
    if profile.sex not in {"male", "female"}:
        target_basis += " 当前未设置性别，铁、锌、维生素 A 与饮水采用中间参考值。"
    latest_body_rows = session.exec(
        select(BodyLog).where(BodyLog.profile_id == profile.id, BodyLog.log_date <= day).order_by(BodyLog.log_date.desc(), BodyLog.created_at.desc())
    ).all()
    latest_body = next((row for row in latest_body_rows if row.is_daily_primary), latest_body_rows[0] if latest_body_rows else None)
    return DailySummary(
        profile_id=profile.id or 0,
        profile_name=profile.name,
        date=day,
        calorie_target=profile.calorie_target,
        protein_target_g=profile.protein_target_g,
        maintenance_calories=int(targets["maintenance_calories"]),
        bmr=int(targets["bmr"]),
        **totals,
        drinking_water_ml=drinking_water_total(session, day, profile.id),
        nutrient_targets=nutrient_targets,
        target_basis=target_basis,
        **advice,
        remaining_calories=round(profile.calorie_target - totals["calories"], 1),
        protein_remaining_g=round(max(0, profile.protein_target_g - totals["protein_g"]), 1),
        weight_7d_avg=seven_day_weight_avg(session, day, profile.id),
        trend_note=trend_note(session, day, profile.id),
        latest_body=latest_body.model_dump() if latest_body else None,
    )


def get_or_create_chat_session(session: Session, profile: Profile, session_id: int | None, title_source: str) -> ChatSession:
    chat_session = session.get(ChatSession, session_id) if session_id else None
    if chat_session is not None and chat_session.profile_id != profile.id:
        raise HTTPException(status_code=403, detail="不能访问其他成员的 AI 会话")
    if chat_session is None:
        title = title_source.strip().replace("\n", " ")[:24] or "减脂对话"
        chat_session = ChatSession(profile_id=profile.id, title=title)
        session.add(chat_session)
        session.commit()
        session.refresh(chat_session)
    return chat_session


TOOL_REGISTRY = {
    "create_food_draft": {"tool_name": "foods.create_draft", "module": "foods", "operation": "create", "risk_level": "medium"},
    "create_food_item": {"tool_name": "foods.create_confirmed", "module": "foods", "operation": "create", "risk_level": "medium"},
    "update_food": {"tool_name": "foods.update", "module": "foods", "operation": "update", "risk_level": "medium"},
    "create_meal_log": {"tool_name": "meals.create", "module": "meals", "operation": "create", "risk_level": "low"},
    "update_meal_log": {"tool_name": "meals.update", "module": "meals", "operation": "update", "risk_level": "medium"},
    "create_body_log": {"tool_name": "trend.create_body", "module": "trend", "operation": "create", "risk_level": "low"},
    "update_body_log": {"tool_name": "trend.update_body", "module": "trend", "operation": "update", "risk_level": "medium"},
    "create_training_plan": {"tool_name": "training.create_plan", "module": "training", "operation": "create", "risk_level": "low"},
    "update_training_plan": {"tool_name": "training.update_plan", "module": "training", "operation": "update", "risk_level": "medium"},
    "create_workout_log": {"tool_name": "training.create_workout", "module": "training", "operation": "create", "risk_level": "low"},
    "update_workout_log": {"tool_name": "training.update_workout", "module": "training", "operation": "update", "risk_level": "medium"},
    "update_profile": {"tool_name": "settings.update_profile", "module": "settings", "operation": "update", "risk_level": "medium"},
    "navigate_module": {"tool_name": "ui.navigate", "module": "home", "operation": "navigate", "risk_level": "low", "requires_confirmation": False},
    "read_only_notice": {"tool_name": "system.read_only", "module": "data", "operation": "blocked", "risk_level": "high", "requires_confirmation": False},
}
TOOL_FIELDS = {
    "create_food_draft": {
        "name": {"type": "text", "label": "食材名称", "required": True}, "category": {"type": "select", "label": "分类", "options": FOOD_CATEGORIES},
        "calories_per_100g": {"type": "number", "label": "热量", "unit": "kcal/100g", "required": True, "min": 0, "max": 1000},
        "protein_per_100g": {"type": "number", "label": "蛋白质", "unit": "g/100g", "required": True, "min": 0, "max": 100},
        "fat_per_100g": {"type": "number", "label": "脂肪", "unit": "g/100g", "required": True, "min": 0, "max": 100},
        "carbs_per_100g": {"type": "number", "label": "碳水", "unit": "g/100g", "required": True, "min": 0, "max": 100},
    },
    "create_food_item": {
        "name": {"type": "text", "label": "食材名称", "required": True}, "category": {"type": "select", "label": "分类", "options": FOOD_CATEGORIES},
        "basis_amount": {"type": "number", "label": "营养基准数量", "required": True, "min": 0.1, "max": 5000},
        "basis_unit": {"type": "select", "label": "营养基准单位", "options": ["g", "ml", "serving"], "required": True},
        "serving_size_g": {"type": "number", "label": "每份实际/估算克重", "unit": "g", "min": 0.1, "max": 5000},
        "calories_per_100g": {"type": "number", "label": "当前基准热量", "unit": "kcal/当前基准", "required": True, "min": 0, "max": 10000},
        "protein_per_100g": {"type": "number", "label": "当前基准蛋白质", "unit": "g/当前基准", "required": True, "min": 0, "max": 5000},
        "fat_per_100g": {"type": "number", "label": "当前基准脂肪", "unit": "g/当前基准", "required": True, "min": 0, "max": 5000},
        "carbs_per_100g": {"type": "number", "label": "当前基准碳水", "unit": "g/当前基准", "required": True, "min": 0, "max": 5000},
        "fiber_per_100g": {"type": "number", "label": "当前基准膳食纤维", "unit": "g/当前基准", "min": 0, "max": 5000},
        "sugar_per_100g": {"type": "number", "label": "当前基准糖", "unit": "g/当前基准", "min": 0, "max": 5000},
        "sodium_mg_per_100g": {"type": "number", "label": "当前基准钠", "unit": "mg/当前基准", "min": 0, "max": 100000},
        "ingredients_text": {"type": "text", "label": "配料"},
        "nutrition_reference_state": {"type": "select", "label": "营养参考状态", "options": ["raw", "cooked", "as_sold"]},
        "cooking_method": {"type": "text", "label": "烹饪方式"},
        "cooking_assumptions": {"type": "textarea", "label": "烹饪假设"},
        "yield_rate": {"type": "number", "label": "出品率", "unit": "熟重/生重", "required": True, "min": 0.3, "max": 5.0},
        "yield_min": {"type": "number", "label": "出品率下限", "min": 0.3, "max": 5.0},
        "yield_max": {"type": "number", "label": "出品率上限", "min": 0.3, "max": 5.0},
        "fat_retention_rate": {"type": "number", "label": "脂肪保留率", "min": 0, "max": 1.5},
        "estimate_min_kcal": {"type": "number", "label": "热量下限", "unit": "kcal/100g", "required": True, "min": 0, "max": 1000},
        "estimate_max_kcal": {"type": "number", "label": "热量上限", "unit": "kcal/100g", "required": True, "min": 0, "max": 1000},
        "estimate_error_percent": {"type": "number", "label": "预计误差", "unit": "%", "min": 0, "max": 100},
        "estimation_basis": {"type": "textarea", "label": "估算依据"},
    },
    "create_meal_log": {
        "meal_date": {"type": "date", "label": "日期", "required": True}, "meal_type": {"type": "select", "label": "餐次", "options": ["早餐", "午餐", "晚餐", "加餐", "夜宵"], "required": True},
        "food_name": {"type": "text", "label": "食物", "required": True}, "amount": {"type": "number", "label": "数量", "required": True, "min": 0.1, "max": 5000},
        "amount_unit": {"type": "select", "label": "单位", "options": ["g", "ml", "serving"], "required": True},
        "grams": {"type": "number", "label": "估算克重", "unit": "g", "required": True, "min": 0.1, "max": 5000},
        "calories_estimate": {"type": "number", "label": "本份热量", "unit": "kcal", "required": True, "min": 0, "max": 5000},
        "protein_g": {"type": "number", "label": "本份蛋白质", "unit": "g", "required": True, "min": 0, "max": 500},
        "fat_g": {"type": "number", "label": "本份脂肪", "unit": "g", "required": True, "min": 0, "max": 500},
        "carbs_g": {"type": "number", "label": "本份碳水", "unit": "g", "required": True, "min": 0, "max": 1000},
        "estimate_min_kcal": {"type": "number", "label": "热量下限", "unit": "kcal", "required": True, "min": 0, "max": 5000},
        "estimate_max_kcal": {"type": "number", "label": "热量上限", "unit": "kcal", "required": True, "min": 0, "max": 5000},
        "serving_description": {"type": "textarea", "label": "份量说明"},
        "cooking_assumptions": {"type": "textarea", "label": "估算假设"},
        "estimation_basis": {"type": "textarea", "label": "估算依据"},
    },
    "create_body_log": {
        "log_date": {"type": "date", "label": "日期", "required": True}, "weight_kg": {"type": "number", "label": "体重", "unit": "kg", "required": True, "min": 20, "max": 400},
        "bmi": {"type": "number", "label": "BMI", "min": 5, "max": 80},
        "body_fat_percent": {"type": "number", "label": "体脂", "unit": "%", "min": 0, "max": 80}, "muscle_kg": {"type": "number", "label": "肌肉", "unit": "kg", "min": 0, "max": 200},
        "muscle_rate_percent": {"type": "number", "label": "肌肉率", "unit": "%", "min": 0, "max": 100},
        "water_percent": {"type": "number", "label": "水分", "unit": "%", "min": 0, "max": 90}, "visceral_fat": {"type": "number", "label": "内脏脂肪", "min": 0, "max": 50},
        "basal_metabolism": {"type": "number", "label": "基础代谢", "unit": "kcal", "min": 500, "max": 5000},
        "bone_mass_kg": {"type": "number", "label": "骨量", "unit": "kg", "min": 0, "max": 20},
        "protein_percent": {"type": "number", "label": "蛋白率", "unit": "%", "min": 0, "max": 50},
        "body_age": {"type": "number", "label": "身体年龄", "unit": "岁", "min": 1, "max": 120},
    },
    "create_workout_log": {
        "log_date": {"type": "date", "label": "日期", "required": True}, "workout_type": {"type": "text", "label": "训练类型", "required": True},
        "duration_minutes": {"type": "number", "label": "时长", "unit": "分钟", "required": True, "min": 1, "max": 600},
        "intensity": {"type": "select", "label": "强度", "options": ["低", "中等", "高"]},
        "estimated_calories_kcal": {"type": "number", "label": "估算消耗", "unit": "kcal", "min": 0, "max": 5000},
    },
    "update_profile": {
        "calorie_target": {"type": "number", "label": "热量目标", "unit": "kcal", "min": 800, "max": 5000},
        "protein_target_g": {"type": "number", "label": "蛋白目标", "unit": "g", "min": 20, "max": 400},
        "activity_level": {"type": "select", "label": "活动水平", "options": ["sedentary", "light", "moderate", "active"]},
        "deficit_level": {"type": "select", "label": "减脂速度", "options": ["slow", "moderate", "aggressive"]}, "restrictions": {"type": "text", "label": "饮食限制"},
    },
}
# Update tools share the safe editable fields of their create counterparts.
TOOL_FIELDS.update({
    "update_food": TOOL_FIELDS["create_food_draft"], "update_meal_log": TOOL_FIELDS["create_meal_log"],
    "update_body_log": TOOL_FIELDS["create_body_log"], "update_workout_log": TOOL_FIELDS["create_workout_log"],
    "create_training_plan": {"name": {"type": "text", "label": "计划名称", "required": True}, "weekday": {"type": "text", "label": "训练日", "required": True}, "goal": {"type": "text", "label": "目标", "required": True}, "note": {"type": "text", "label": "备注"}},
    "update_training_plan": {"name": {"type": "text", "label": "计划名称"}, "weekday": {"type": "text", "label": "训练日"}, "goal": {"type": "text", "label": "目标"}, "note": {"type": "text", "label": "备注"}},
})
ACTION_TYPES = set(TOOL_REGISTRY)
MODULE_ALIASES = {
    "首页": "home", "今日": "home", "照片": "photo", "拍照": "photo", "食材": "foods", "食材库": "foods",
    "饮食": "meals", "饮食日志": "meals", "AI": "chat", "对话": "chat", "训练": "training", "训练计划": "training",
    "趋势": "trend", "体重": "trend", "日历": "calendar", "保险库": "data", "数据": "data", "设置": "settings",
}


def clean_prompt_name(value: str) -> str:
    return re.sub(r"[，。,.；;！!？?].*$", "", value).strip(" ：:，,。 ")


def prompt_date(prompt: str) -> date:
    if "明天" in prompt:
        return date.today() + timedelta(days=1)
    if "昨天" in prompt:
        return date.today() - timedelta(days=1)
    today = date.today()
    full = re.search(r"(?<!\d)(20\d{2})[-年/.](\d{1,2})[-月/.](\d{1,2})日?", prompt)
    if full:
        try:
            return date(int(full.group(1)), int(full.group(2)), int(full.group(3)))
        except ValueError:
            return today
    month_day = re.search(r"(?<!\d)(\d{1,2})月(\d{1,2})[日号]?", prompt)
    if month_day:
        try:
            return date(today.year, int(month_day.group(1)), int(month_day.group(2)))
        except ValueError:
            return today
    day_only = re.search(r"(?<!\d)(\d{1,2})号", prompt)
    if day_only:
        day = int(day_only.group(1))
        if 1 <= day <= monthrange(today.year, today.month)[1]:
            return date(today.year, today.month, day)
    return date.today()


def meal_type_from_prompt(prompt: str) -> str:
    for text in ["早餐", "午餐", "晚餐", "加餐", "夜宵"]:
        if text in prompt:
            return text
    return "加餐"


def estimate_workout_energy(weight_kg: float, workout_type: str, duration_minutes: int, intensity: str = "中等") -> dict[str, float | str]:
    """Return a deliberately broad MET-based estimate; it never changes the food budget."""
    text = workout_type.lower()
    base_met = 4.5
    for keywords, met in [
        (("散步", "走路", "步行"), 3.3),
        (("快走",), 4.3),
        (("力量", "健身", "器械"), 5.0),
        (("骑行", "单车", "自行车"), 6.0),
        (("游泳",), 6.0),
        (("跑步", "慢跑"), 8.0),
        (("hiit", "间歇", "搏击"), 8.5),
        (("瑜伽", "拉伸"), 2.8),
    ]:
        if any(keyword in text for keyword in keywords):
            base_met = met
            break
    factor = {"低": 0.78, "轻": 0.78, "中等": 1.0, "高": 1.22}.get(intensity, 1.0)
    met = min(12.0, max(2.0, base_met * factor))
    estimate = met * 3.5 * max(25.0, weight_kg) / 200 * max(1, duration_minutes)
    return {
        "estimated_calories_kcal": round(estimate, 1),
        "estimate_min_kcal": round(estimate * 0.72, 1),
        "estimate_max_kcal": round(estimate * 1.28, 1),
        "estimation_basis": f"MET 约 {met:.1f} × 体重 {weight_kg:g}kg × {duration_minutes} 分钟；个体差异较大，仅作记录参考，不增加饮食额度。",
    }


def action_payload_summary(action: dict) -> str:
    payload = action.get("payload") or {}
    if action.get("action_type") in {"create_food_draft", "create_food_item"}:
        return f"准备新增食材草稿：{payload.get('name', '未命名食材')}。"
    if action.get("action_type") == "create_meal_log":
        return f"准备记录饮食：{payload.get('meal_date')} {payload.get('meal_type')}，{payload.get('food_name')} {payload.get('amount')} {payload.get('amount_unit', 'g')}。"
    if action.get("action_type") == "create_body_log":
        return f"准备记录身体数据：{payload.get('log_date')}，体重 {payload.get('weight_kg')} kg。"
    if action.get("action_type") == "create_training_plan":
        return f"准备新增训练计划：{payload.get('name')}。"
    if action.get("action_type") == "create_workout_log":
        return f"准备记录训练：{payload.get('log_date')}，{payload.get('workout_type')} {payload.get('duration_minutes')} 分钟。"
    return "准备执行一个需要确认的动作。"


def action_meta(action_type: str) -> dict:
    return TOOL_REGISTRY.get(action_type, {"tool_name": action_type, "module": "global", "operation": "create", "risk_level": "medium"})


def body_metrics_from_prompt(text: str) -> dict:
    patterns = {
        "weight_kg": r"(?:体重)?\s*(\d+(?:\.\d+)?)\s*(?:kg|公斤|千克)",
        "waist_cm": r"(?:腰围)\s*(\d+(?:\.\d+)?)\s*(?:cm|厘米)?",
        "body_fat_percent": r"(?:体脂(?:率)?)\s*(\d+(?:\.\d+)?)\s*%?",
        "muscle_kg": r"(?:肌肉(?:量)?)\s*(\d+(?:\.\d+)?)\s*(?:kg|公斤)?",
        "muscle_rate_percent": r"(?:肌肉率)\s*(\d+(?:\.\d+)?)\s*%?",
        "water_percent": r"(?:水分(?:率)?)\s*(\d+(?:\.\d+)?)\s*%?",
        "visceral_fat": r"(?:内脏脂肪)\s*(\d+(?:\.\d+)?)",
    }
    result = {}
    for field, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            result[field] = float(match.group(1))
    return result


def candidates_for_rows(rows: list, label) -> list[dict]:
    return [{"id": row.id, "label": label(row)} for row in rows if row.id]


def target_from_candidates(action: dict, rows: list, label) -> dict:
    candidates = candidates_for_rows(rows, label)
    if len(candidates) == 1:
        action["payload"]["target_id"] = candidates[0]["id"]
        action["target_summary"] = candidates[0]["label"]
        row = rows[0]
        action["before"] = row.model_dump(mode="json") if hasattr(row, "model_dump") else {}
    elif len(candidates) > 1:
        action["candidates"] = candidates
        action["status"] = "needs_selection"
        action["validation_warnings"].append("匹配到多条记录，请先选择要修改的对象。")
    else:
        action["status"] = "blocked"
        action["validation_warnings"].append("没有找到可修改的记录。")
    return action


def base_action(action_type: str, title: str, payload: dict, module: str | None = None, confidence: float = 0.78) -> dict:
    meta = action_meta(action_type)
    return {
        "module": module or meta["module"], "action_type": action_type, "tool_name": meta["tool_name"],
        "operation": meta["operation"], "title": title, "payload": payload, "before": {}, "candidates": [],
        "target_summary": "", "confidence": confidence, "risk_level": meta["risk_level"],
        "requires_confirmation": meta.get("requires_confirmation", True), "validation_warnings": [],
        "status": "draft" if meta.get("requires_confirmation", True) else "ready", "result_message": "", "result_module": meta["module"],
    }


def split_action_prompts(prompt: str) -> list[str]:
    # Commas are valid inside names and answers. Only explicit sequence markers split a compound command.
    parts = [item.strip(" ，,；;") for item in re.split(r"(?:[；;]|然后|并且|同时)", prompt) if item.strip(" ，,；;")]
    return parts or [prompt.strip()]


def build_assistant_action(session: Session, profile: Profile, module: str, prompt: str) -> dict | None:
    text = prompt.strip()
    interrogative = any(marker in text for marker in ["?", "？", "是不是", "是否", "能不能", "可以吗", "行不行", "怎么", "为什么"])
    explicit_command = any(word in text for word in ["帮我记录", "请记录", "记录今天", "新增一个", "添加一个", "帮我添加", "修改为", "改成", "设置为", "打开", "前往", "进入"])
    if interrogative and not explicit_command:
        return None
    update_requested = any(word in text for word in ["改成", "修改", "调整", "更新", "变成", "设置"])
    forbidden_requested = any(word in text for word in ["删除成员", "永久删除", "恢复备份", "导入备份", "导入数据", "修改密钥", "查看密钥", "API Key"])
    if forbidden_requested:
        action = base_action("read_only_notice", "该功能仅允许在原模块操作", {"request": text}, module=module, confidence=1)
        action["status"] = "blocked"
        action["validation_warnings"].append("成员、密钥、永久删除、导入和恢复属于高风险操作，AI 仅能读取状态。")
        return action
    if any(word in text for word in ["打开", "前往", "进入", "跳到", "查看"]):
        for alias, target_module in sorted(MODULE_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
            if alias in text:
                action = base_action("navigate_module", f"查看{alias}", {"target_module": target_module}, module=target_module, confidence=0.96)
                action["status"] = "ready"
                action["result_message"] = f"可以前往{alias}查看。"
                return action
    warnings: list[str] = []
    action_type = ""
    payload: dict = {"profile_id": profile.id}
    title = ""
    confidence = 0.72
    risk_level = "low"

    body_metrics = body_metrics_from_prompt(text)
    weight_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|公斤|千克)", text, re.IGNORECASE)
    if update_requested and ("体重" in text or module == "trend") and body_metrics:
        action = base_action("update_body_log", "修改身体数据", {"profile_id": profile.id, "log_date": str(prompt_date(text)), **body_metrics}, confidence=0.82)
        rows = session.exec(select(BodyLog).where(BodyLog.profile_id == profile.id, BodyLog.log_date == prompt_date(text))).all()
        return target_from_candidates(action, rows, lambda row: f"{row.log_date} · {row.weight_kg} kg")
    if ("体重" in text or module == "trend") and weight_match:
        action_type = "create_body_log"
        payload.update({"log_date": str(prompt_date(text)), **body_metrics, "weight_kg": body_metrics.get("weight_kg", float(weight_match.group(1))), "source": "ai_confirmed", "note": text})
        title = "记录身体数据"
        confidence = 0.86
    elif update_requested and any(word in text for word in ["热量目标", "蛋白目标", "活动水平", "减脂速度", "忌口", "限制"]):
        changes = {}
        calorie_match = re.search(r"热量目标[^\d]*(\d+)", text)
        protein_match = re.search(r"蛋白(?:质)?目标[^\d]*(\d+)", text)
        if calorie_match: changes.update({"calorie_target": int(calorie_match.group(1)), "calorie_target_manual": True})
        if protein_match: changes.update({"protein_target_g": int(protein_match.group(1)), "protein_target_manual": True})
        for keyword, value in {"久坐": "sedentary", "轻度活动": "light", "中等活动": "moderate", "高活动": "active"}.items():
            if keyword in text: changes["activity_level"] = value
        for keyword, value in {"稳妥": "slow", "标准": "moderate", "激进": "aggressive"}.items():
            if keyword in text: changes["deficit_level"] = value
        restriction_match = re.search(r"(?:忌口|限制)(?:改成|修改为|设置为|：|:)?(.+)$", text)
        if restriction_match: changes["restrictions"] = restriction_match.group(1).strip()
        if changes:
            action = base_action("update_profile", "调整个人目标设置", {"profile_id": profile.id, **changes}, confidence=0.9)
            action["target_summary"] = profile.name
            action["before"] = {key: getattr(profile, key, None) for key in changes}
            return action
    elif update_requested and any(word in text for word in ["饮食", "早餐", "午餐", "晚餐", "加餐", "吃了", "喝了"]):
        amount_match = re.search(r"(\d+(?:\.\d+)?)\s*(g|克|ml|毫升|份)", text, re.IGNORECASE)
        changes = {"meal_date": str(prompt_date(text))}
        if amount_match:
            changes["amount"] = float(amount_match.group(1))
            changes["amount_unit"] = "ml" if amount_match.group(2).lower() in {"ml", "毫升"} else "serving" if amount_match.group(2) == "份" else "g"
        meal_type = meal_type_from_prompt(text)
        rows = session.exec(select(MealLog).where(MealLog.profile_id == profile.id, MealLog.meal_date == prompt_date(text))).all()
        typed = [row for row in rows if meal_type == "加餐" or row.meal_type == meal_type]
        action = base_action("update_meal_log", "修改饮食记录", {"profile_id": profile.id, **changes}, confidence=0.76)
        return target_from_candidates(action, typed, lambda row: f"{row.meal_date} {row.meal_type} · {row.food_name} {row.amount or row.grams}{row.amount_unit}")
    elif update_requested and "食材" in text:
        name_match = re.search(r"(?:把|修改)?(.+?)(?:这个)?食材.*?(?:改成|修改|调整|更新)", text)
        name = clean_prompt_name(name_match.group(1)) if name_match else ""
        rows = session.exec(select(FoodItem).where(FoodItem.is_active == True)).all()  # noqa: E712
        if name: rows = [row for row in rows if name in row.name or name in row.aliases]
        changes = {}
        for field, label in [("calories_per_100g", "热量"), ("protein_per_100g", "蛋白"), ("fat_per_100g", "脂肪"), ("carbs_per_100g", "碳水")]:
            match = re.search(fr"{label}[^\d]*(\d+(?:\.\d+)?)", text)
            if match: changes[field] = float(match.group(1))
        action = base_action("update_food", "修改食材", changes, confidence=0.7)
        return target_from_candidates(action, rows, lambda row: f"{row.name} · {row.calories_per_100g} kcal/100g")
    elif update_requested and "训练计划" in text:
        rows = session.exec(select(TrainingPlan).where(TrainingPlan.profile_id == profile.id, TrainingPlan.active == True)).all()  # noqa: E712
        changes = {"note": text}
        weekday_match = re.search(r"(周[一二三四五六日天](?:[/、,，周一二三四五六日天]*)?)", text)
        if weekday_match: changes["weekday"] = weekday_match.group(1)
        action = base_action("update_training_plan", "修改训练计划", changes, confidence=0.72)
        return target_from_candidates(action, rows, lambda row: f"{row.name} · {row.weekday}")
    elif update_requested and any(word in text for word in ["训练记录", "跑步", "力量", "有氧"]):
        rows = session.exec(select(WorkoutLog).where(WorkoutLog.profile_id == profile.id, WorkoutLog.log_date == prompt_date(text))).all()
        changes = {"log_date": str(prompt_date(text)), "duration_minutes": int(first_number(text) or 30), "note": text}
        action = base_action("update_workout_log", "修改训练记录", changes, confidence=0.72)
        return target_from_candidates(action, rows, lambda row: f"{row.log_date} · {row.workout_type} {row.duration_minutes} 分钟")
    elif "训练计划" in text or ("计划" in text and "训练" in text):
        action_type = "create_training_plan"
        weekday_match = re.search(r"(周[一二三四五六日天](?:[/、,，周一二三四五六日天]*)?)", text)
        weekday = weekday_match.group(1) if weekday_match else "周一/周三/周五"
        payload.update({
            "name": clean_prompt_name(text.replace("给我", "").replace("加一个", "").replace("新增", ""))[:24] or "AI 训练计划",
            "weekday": weekday,
            "goal": "力量训练 + 有氧" if "有氧" in text else "力量训练",
            "note": text,
            "active": True,
            "exercises": [{"name": "待细化训练动作", "sets": 3, "reps": "8-12", "intensity": "中等", "note": "AI 草稿，请确认具体动作", "sort_order": 0}],
        })
        warnings.append("训练动作需要你确认后再执行。")
        title = "新增训练计划草稿"
        confidence = 0.68
    elif "训练" in text or "跑步" in text or "力量" in text or "有氧" in text:
        minutes = first_number(text) or 30
        workout = "跑步" if "跑步" in text else "力量训练" if "力量" in text else "训练"
        action_type = "create_workout_log"
        energy = estimate_workout_energy(profile.current_weight_kg, workout, int(minutes), "中等")
        payload.update({"log_date": str(prompt_date(text)), "workout_type": workout, "duration_minutes": int(minutes), "intensity": "中等", "completed": True, "note": text, **energy})
        title = "记录训练"
    elif "食材库" in text or "食材" in text:
        if any(word in text for word in ["加", "新增", "添加", "保存", "录入"]):
            # Text food creation is routed through the structured planner.
            return None
    elif any(word in text for word in ["吃了", "喝了", "记一笔", "记录"]) and re.search(r"(\d+(?:\.\d+)?)\s*(g|克|ml|毫升|份)", text, re.IGNORECASE):
        amount_match = re.search(r"(\d+(?:\.\d+)?)\s*(g|克|ml|毫升|份)", text, re.IGNORECASE)
        amount = float(amount_match.group(1)) if amount_match else 100
        unit_raw = amount_match.group(2).lower() if amount_match else "g"
        unit = "ml" if unit_raw in {"ml", "毫升"} else "serving" if unit_raw == "份" else "g"
        name = re.sub(r".*?(?:吃了|喝了|记录|记一笔)", "", text)
        name = re.sub(r"\d+(?:\.\d+)?\s*(?:g|克|ml|毫升|份)", "", name, flags=re.IGNORECASE)
        name = clean_prompt_name(name) or "待确认食物"
        food = estimate_food_from_name(session, name)
        if food is None:
            warnings.append("没有匹配到可信食材，确认前请先在食材库新增或选择正确食材。")
            confidence = 0.48
            risk_level = "medium"
        else:
            payload["food_id"] = food.id
            name = food.name
        action_type = "create_meal_log"
        payload.update({"food_name": name, "grams": amount, "amount": amount, "amount_unit": unit, "meal_date": str(prompt_date(text)), "meal_type": meal_type_from_prompt(text)})
        title = "记录饮食"

    if not action_type:
        return None
    action = base_action(action_type, title, payload, module=action_meta(action_type)["module"], confidence=confidence)
    action["risk_level"] = risk_level
    action["validation_warnings"] = warnings
    return action


def action_from_row(row: AssistantActionDraft) -> dict:
    payload = json.loads(row.payload_json or "{}")
    if not payload:
        legacy = json.loads(row.actions_json or "[]")
        if legacy:
            payload = legacy[0].get("payload") or {}
    legacy_action = (json.loads(row.actions_json or "[]") or [{}])[0]
    action_type = legacy_action.get("action_type") or row.tool_name
    if action_type not in ACTION_TYPES:
        raise HTTPException(status_code=422, detail="不支持的动作类型")
    return {
        **legacy_action, "action_type": action_type, "payload": payload,
        "before": json.loads(row.before_json or "{}"), "candidates": json.loads(row.candidates_json or "[]"),
    }


def action_field_schema(action: dict) -> dict:
    schema = {key: {**value} for key, value in TOOL_FIELDS.get(action["action_type"], {}).items()}
    if action["action_type"] != "create_food_item":
        return schema
    payload = action.get("payload") or {}
    basis_unit = str(payload.get("basis_unit") or "g")
    try:
        basis_amount = float(payload.get("basis_amount") or 100)
    except (TypeError, ValueError):
        basis_amount = 100
    serving_label = str(payload.get("serving_label") or "份")
    basis_text = f"1{serving_label}" if basis_unit == "serving" else f"{basis_amount:g}{basis_unit}"
    units = {
        "calories_per_100g": f"kcal/{basis_text}",
        "protein_per_100g": f"g/{basis_text}",
        "fat_per_100g": f"g/{basis_text}",
        "carbs_per_100g": f"g/{basis_text}",
        "fiber_per_100g": f"g/{basis_text}",
        "sugar_per_100g": f"g/{basis_text}",
        "sodium_mg_per_100g": f"mg/{basis_text}",
    }
    for key, unit in units.items():
        if key in schema:
            schema[key]["unit"] = unit
    if basis_unit == "serving" and "serving_size_g" in schema:
        schema["serving_size_g"]["required"] = True
    return schema


def action_out_from_row(row: AssistantActionDraft, session: Session | None = None) -> AssistantActionOut:
    action = action_from_row(row)
    result = json.loads(row.result_json or "{}")
    meta = action_meta(action["action_type"])
    group = session.get(AssistantActionGroup, row.group_id) if session is not None and row.group_id else None
    return AssistantActionOut(
        id=row.id or 0, version=row.version, group_id=row.group_id, sequence=row.sequence, module=action.get("module") or row.module,
        action_type=action["action_type"], tool_name=row.tool_name or action.get("tool_name") or meta["tool_name"],
        operation=row.operation or action.get("operation") or meta["operation"], title=action.get("title") or "待确认动作",
        payload=action.get("payload") or {}, before=action.get("before") or {}, candidates=action.get("candidates") or [],
        target_summary=action.get("target_summary") or "", confidence=float(action.get("confidence") or 0.5),
        risk_level=action.get("risk_level") or meta["risk_level"], requires_confirmation=bool(action.get("requires_confirmation", True)),
        validation_warnings=action.get("validation_warnings") or [], status=row.status,
        result_message=str(result.get("message") or action.get("result_message") or ""), result_module=str(result.get("module") or action.get("result_module") or meta["module"]),
        result_entity_type=str(result.get("entity_type") or ""), result_entity_id=int(result.get("entity_id") or 0),
        validation=json.loads(row.validation_json or "{}"), field_schema=action_field_schema(action),
        conflict=find_food_conflict(session, action.get("payload") or {}) if session is not None and action["action_type"] == "create_food_item" and row.status == "draft" else {}, edited_by_user=row.edited_by_user,
        plan_id=row.group_id, schema_version="assistant_action.v1",
        session_id=group.session_id if group else None, turn_id=group.turn_id if group else "",
        created_at=row.created_at, updated_at=row.updated_at,
    )


def action_group_out(session: Session, group: AssistantActionGroup) -> AssistantActionGroupOut:
    rows = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group.id).order_by(AssistantActionDraft.sequence)).all()
    return AssistantActionGroupOut(
        group_id=group.id, actions=[action_out_from_row(row, session) for row in rows], status=group.status,
        origin=group.origin, planner_mode=group.planner_mode, assistant_message_id=group.assistant_message_id,
        turn_id=group.turn_id,
    )


def repair_legacy_cooked_reference_action(row: AssistantActionDraft) -> bool:
    """Repair pending drafts from the old build that divided an already-cooked reference twice."""
    if row.status not in {"draft", "needs_selection"}:
        return False
    action = action_from_row(row)
    if action.get("action_type") != "create_food_item":
        return False
    payload = action.get("payload") if isinstance(action.get("payload"), dict) else {}
    basis_text = f"{payload.get('estimation_basis') or ''} {payload.get('calculation_basis') or ''}"
    if (
        payload.get("preparation_state") != "cooked"
        or payload.get("nutrition_reference_state")
        or payload.get("calculation_mode") not in {None, "", "per_100g_reference"}
        or "直接采用熟制状态参考值" not in basis_text
        or "出品率" not in str(payload.get("calculation_basis") or "")
    ):
        return False
    try:
        raw = json.loads(str(payload.get("raw_nutrition_json") or "{}"))
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    if not isinstance(raw, dict) or float(raw.get("calories") or 0) <= 0:
        return False
    mappings = {
        "calories_per_100g": "calories", "protein_per_100g": "protein", "fat_per_100g": "fat",
        "carbs_per_100g": "carbs", "fiber_per_100g": "fiber", "sugar_per_100g": "sugar",
        "sodium_mg_per_100g": "sodium_mg",
    }
    for output_key, raw_key in mappings.items():
        payload[output_key] = round(max(0.0, float(raw.get(raw_key) or 0)), 2)
    error = max(0.0, float(payload.get("estimate_error_percent") or 0))
    calories = float(payload["calories_per_100g"])
    payload["estimate_min_kcal"] = round(calories * (1 - error / 100), 2)
    payload["estimate_max_kcal"] = round(calories * (1 + error / 100), 2)
    payload["nutrition_reference_state"] = "cooked"
    payload["calculation_basis"] = "直接采用熟制状态每100g可食部分参考值，不再按出品率重复折算。"
    estimation_basis = re.split(r"[；;]原始每100g营养\s*÷", str(payload.get("estimation_basis") or ""), maxsplit=1)[0].rstrip("；; ")
    payload["estimation_basis"] = f"{estimation_basis}；{payload['calculation_basis']}" if estimation_basis else payload["calculation_basis"]
    row.payload_json = json.dumps(payload, ensure_ascii=False)
    row.version += 1
    row.updated_at = datetime.utcnow()
    return True


def validate_action_row(session: Session, row: AssistantActionDraft) -> dict:
    repair_legacy_cooked_reference_action(row)
    action = action_from_row(row)
    action_type = action["action_type"]
    payload = action.get("payload") or {}
    warnings: list[str] = []
    field_errors: list[dict[str, str]] = []
    fields = TOOL_FIELDS.get(action_type, {})
    for key, meta in fields.items():
        value = payload.get(key)
        if meta.get("required") and value in (None, "") and action_type.startswith("create_"):
            warnings.append(f"缺少必填字段：{meta['label']}")
            continue
        if value not in (None, "") and meta.get("type") == "number":
            try:
                number = float(value)
                if meta.get("min") is not None and number < float(meta["min"]): warnings.append(f"{meta['label']}低于允许范围")
                if meta.get("max") is not None and number > float(meta["max"]): warnings.append(f"{meta['label']}高于允许范围")
            except (TypeError, ValueError):
                warnings.append(f"{meta['label']}必须是数字")
    if action_type == "create_food_item":
        field_errors.extend(validate_food_action_payload(payload))
        conflict = find_food_conflict(session, payload)
        resolution = str(payload.get("conflict_resolution") or "")
        if conflict and resolution not in conflict.get("allowed_resolutions", []):
            field_errors.append({"field": "conflict_resolution", "message": "已有同名食材，请明确选择复用、更新或改名另存"})
        if conflict and resolution == "rename":
            field_errors.append({"field": "name", "message": "请先修改名称，再选择改名另存"})
        warnings.extend(error["message"] for error in field_errors)
    if action_type == "create_meal_log":
        field_errors.extend(validate_meal_action_payload(session, payload))
        warnings.extend(error["message"] for error in field_errors)
        food = session.get(FoodItem, int(payload["food_id"])) if payload.get("food_id") else estimate_food_from_name(session, str(payload.get("food_name") or ""))
        if food is None or not food.is_active:
            dependency_sequence = payload.get("food_action_sequence")
            dependency = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == row.group_id, AssistantActionDraft.sequence == int(dependency_sequence))).first() if dependency_sequence is not None else None
            dependency_action = action_from_row(dependency) if dependency else {}
            has_snapshot = float(payload.get("calories_estimate") or 0) > 0 and str(payload.get("food_name") or "") not in {"", "待确认食物"}
            if not has_snapshot and (not dependency or dependency_action.get("action_type") != "create_food_item" or dependency.status not in {"draft", "confirmed"}):
                warnings.append("未匹配到启用中的可信食材")
    group = session.get(AssistantActionGroup, row.group_id) if row.group_id else None
    if group is None:
        warnings.append("动作缺少有效的方案绑定")
    elif group.session_id:
        user_message = session.get(ChatMessage, group.user_message_id) if group.user_message_id else None
        assistant_message = session.get(ChatMessage, group.assistant_message_id) if group.assistant_message_id else None
        if (
            user_message is None or assistant_message is None
            or user_message.session_id != group.session_id or assistant_message.session_id != group.session_id
            or user_message.turn_id != group.turn_id or assistant_message.turn_id != group.turn_id
        ):
            warnings.append("动作与当前聊天轮次绑定不一致，禁止执行")
    target_id = int(payload.get("target_id") or 0)
    if action_type.startswith("update_") and action_type != "update_profile" and not target_id:
        warnings.append("尚未选择明确的修改目标")
    result = {"valid": not warnings and row.status not in {"blocked", "needs_selection", "expired"}, "warnings": warnings, "field_errors": field_errors, "checked_at": datetime.utcnow().isoformat()}
    row.validation_json = json.dumps(result, ensure_ascii=False)
    row.updated_at = datetime.utcnow()
    session.add(row)
    return result


def refresh_group_status(session: Session, group_id: str) -> None:
    group = session.get(AssistantActionGroup, group_id)
    if group is None:
        return
    statuses = [row.status for row in session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group_id)).all()]
    if statuses and all(status in {"confirmed", "cancelled"} for status in statuses):
        group.status = "completed" if all(status == "confirmed" for status in statuses) else "cancelled" if all(status == "cancelled" for status in statuses) else "partial"
    elif any(status == "failed" for status in statuses):
        group.status = "partial"
    else:
        group.status = "active"
    group.updated_at = datetime.utcnow()
    session.add(group)


def store_assistant_actions(
    session: Session, profile: Profile, module: str, prompt: str, answer: str = "", *,
    session_id: int | None = None, user_message_id: int | None = None,
    assistant_message_id: int | None = None, turn_id: str = "", origin: str = "text",
    structured_actions: list[dict] | None = None, allow_ai_fallback: bool = True,
) -> list[AssistantActionOut]:
    if structured_actions is None and any(marker in prompt for marker in ["?", "？", "是不是", "是否", "能不能", "可以吗", "行不行"]):
        explicit = any(word in prompt for word in ["帮我记录", "请记录", "记录今天", "新增一个", "添加一个", "帮我添加", "修改为", "改成", "设置为"])
        if not explicit:
            return []
    group_id = uuid.uuid4().hex
    planned: list[tuple[str, dict]] = [
        (str(action.get("_source_prompt") or prompt), action) for action in structured_actions or []
    ]
    planner_mode = "structured" if structured_actions is not None else "local"
    if structured_actions is None:
        for part in split_action_prompts(prompt):
            action = build_assistant_action(session, profile, module, part)
            if action:
                planned.append((part, action))
    if structured_actions is None and not planned and allow_ai_fallback:
        proposals = plan_action_tools(session, prompt, context_snapshot(session, profile_id=profile.id))
        for proposal in proposals:
            # Food and meal writes require a canonical domain plan.  The generic
            # tool model is never allowed to invent their module payloads.
            if proposal.get("action_type") not in {"create_body_log", "create_training_plan", "create_workout_log", "update_profile", "navigate_module"}:
                continue
            action_type = str(proposal["action_type"])
            model_payload = proposal.get("payload") if isinstance(proposal.get("payload"), dict) else {}
            model_payload["profile_id"] = profile.id
            if action_type == "navigate_module" and model_payload.get("target_module") not in set(MODULE_ALIASES.values()):
                continue
            action = base_action(action_type, str(proposal.get("title") or "AI 生成操作草稿"), model_payload, confidence=0.62)
            action["validation_warnings"].append("本地规则信息不足，此动作由模型结构化规划生成，请重点核对字段。")
            planned.append((prompt, action))
        planner_mode = "ai" if planned else "local"
    if not planned:
        return []
    group = AssistantActionGroup(
        id=group_id, profile_id=profile.id, session_id=session_id, user_message_id=user_message_id,
        assistant_message_id=assistant_message_id, turn_id=turn_id, origin=origin,
        planner_mode=planner_mode, status="active",
    )
    session.add(group)
    session.commit()
    actions: list[AssistantActionOut] = []
    for sequence, (part, action) in enumerate(planned):
        if action.get("action_type") == "create_food_item":
            food_payload = action.get("payload") if isinstance(action.get("payload"), dict) else {}
            calories = float(food_payload.get("calories_per_100g") or 0)
            error = max(0.0, float(food_payload.get("estimate_error_percent") or (1 - float(action.get("confidence") or 0.5)) * 100))
            food_payload.setdefault("preparation_state", "as_sold")
            food_payload.setdefault("cooking_method", "")
            food_payload.setdefault("cooking_assumptions", "按包装标签或图片中当前状态记录。")
            food_payload.setdefault("yield_rate", 1.0)
            food_payload.setdefault("yield_min", 1.0)
            food_payload.setdefault("yield_max", 1.0)
            food_payload.setdefault("fat_retention_rate", 1.0)
            food_payload.setdefault("basis_amount", 100.0)
            food_payload.setdefault("basis_unit", "g")
            food_payload.setdefault("estimate_error_percent", error)
            food_payload.setdefault("estimate_min_kcal", round(calories * (1 - error / 100), 2))
            food_payload.setdefault("estimate_max_kcal", round(calories * (1 + error / 100), 2))
            food_payload.setdefault("estimation_basis", "包装标签或图片结构化识别")
            food_payload.setdefault("source_kind", "ai")
            action["payload"] = food_payload
        status = action.get("status") or "draft"
        row = AssistantActionDraft(
            profile_id=profile.id, module=action.get("module") or module, prompt=part, answer=answer,
            actions_json=json.dumps([{key: value for key, value in action.items() if key not in {"payload", "before", "candidates"}}], ensure_ascii=False),
            group_id=group_id, sequence=sequence, tool_name=action.get("tool_name") or action_meta(action["action_type"])["tool_name"],
            operation=action.get("operation") or action_meta(action["action_type"])["operation"], payload_json=json.dumps(action.get("payload") or {}, ensure_ascii=False),
            candidates_json=json.dumps(action.get("candidates") or [], ensure_ascii=False), before_json=json.dumps(action.get("before") or {}, ensure_ascii=False), status=status,
            source_snapshot_json=json.dumps(action.get("before") or {}, ensure_ascii=False),
            validation_json=json.dumps({"valid": status not in {"blocked", "needs_selection"}, "warnings": action.get("validation_warnings") or []}, ensure_ascii=False),
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        validate_action_row(session, row)
        session.commit()
        session.refresh(row)
        actions.append(action_out_from_row(row, session))
    return actions


def plan_text_data_request(
    session: Session,
    profile: Profile,
    text: str,
    history: list[dict[str, str]],
    *,
    session_id: int | None = None,
    force_ai: bool = False,
) -> dict | None:
    """Route text writes to one domain planner without a second AI pass."""
    def domain_plan(part: str) -> dict | None:
        food_plan = plan_text_food_request(
            session, part, history, session_id=session_id, profile_id=profile.id, force_ai=force_ai,
        )
        if food_plan is not None:
            return food_plan
        return plan_text_meal_request(
            session, profile, part, history, session_id=session_id, force_ai=force_ai,
        )

    parts = split_action_prompts(text)
    if len(parts) > 1 and not force_ai:
        actions: list[dict] = []
        answers: list[str] = []
        found_domain_plan = False
        for part in parts:
            planned = domain_plan(part)
            if planned is not None:
                found_domain_plan = True
                if not planned.get("actions"):
                    return planned
                for action in planned["actions"]:
                    action["_source_prompt"] = part
                    actions.append(action)
                answers.append(str(planned.get("answer") or ""))
                continue
            local_action = build_assistant_action(session, profile, "chat", part)
            if local_action is not None:
                local_action["_source_prompt"] = part
                actions.append(local_action)
                answers.append(action_payload_summary(local_action))
        if found_domain_plan:
            if not actions:
                return None
            return {
                "actions": actions,
                "answer": "\n".join(item for item in answers if item),
                "mode": "structured_multi",
                "notice": "本轮多个动作共享同一批次，确认时完整预检并按事务执行。",
            }
    return domain_plan(text)


def is_pending_action_revision(text: str) -> bool:
    """Recognize a correction to the current draft, not a request for a new object."""
    value = (text or "").strip()
    if not value or any(marker in value for marker in ("新建", "新增", "再加一个", "另外一个")):
        return False
    explicit = any(marker in value for marker in (
        "改成", "改为", "修改为", "调整为", "换成", "重算", "重新算", "重新计算",
        "不要按", "别按", "应该按", "统一按", "以实际", "按实际", "按一盆", "按一锅", "按一碗", "按一份",
        "修改待确认", "修正待确认", "修正草稿", "修改草稿", "修正错误", "改正错误", "有错误的地方",
    ))
    short_basis_command = bool(re.match(r"^(?:请)?(?:按|用|以).{0,24}(?:100\s*(?:g|克)|份|盆|锅|碗|实际克重)(?:算|计算|记录)?[。！!]?$", value, re.IGNORECASE))
    return explicit or short_basis_command


def is_action_card_visibility_request(text: str) -> bool:
    value = re.sub(r"\s+", "", text or "")
    return any(marker in value for marker in (
        "没有动作卡", "没动作卡", "动作卡在哪里", "看不到动作卡", "未显示动作卡",
        "确认保存", "确认并入库", "确认入库",
    ))


def is_chat_export_request(text: str, history: list[dict[str, str]]) -> bool:
    value = re.sub(r"\s+", "", text or "").lower()
    direct = any(marker in value for marker in ("导出聊天", "导出对话", "导出会话", "导出这次聊天", "导出本次聊天"))
    markdown_followup = value in {"md文件", "markdown", "markdown文件", ".md"} and any(
        "导出" in str(item.get("content") or "") for item in history[-4:]
    )
    return direct or markdown_followup or ("导出卡" in value and "哪里" in value)


def rebind_action_group_to_turn(
    session: Session,
    row: AssistantActionDraft,
    user_message: ChatMessage,
    assistant_message: ChatMessage,
    turn_id: str,
) -> AssistantActionOut:
    group = session.get(AssistantActionGroup, row.group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="待确认动作组不存在")
    group.user_message_id = user_message.id
    group.assistant_message_id = assistant_message.id
    group.turn_id = turn_id
    group.updated_at = datetime.utcnow()
    session.add(group)
    validate_action_row(session, row)
    session.commit()
    session.refresh(row)
    return action_out_from_row(row, session)


def verified_assistant_answer(answer: str, actions: list[AssistantActionOut]) -> str:
    if actions:
        return answer
    unsupported_claims = (
        "请在下方动作卡", "下方修改动作卡", "已生成动作卡", "重新生成保存草稿",
        "已生成保存草稿", "导出入口", "导出卡", "开始下载", "已为本次聊天生成",
    )
    if any(marker in answer for marker in unsupported_claims):
        return "本轮没有生成可执行动作卡，也没有写入或导出任何内容。页面没有出现真实按钮或卡片，就表示操作没有成功。"
    return answer


def revision_acknowledgement(action: AssistantActionOut) -> str:
    payload = action.payload
    if action.action_type == "create_food_item":
        if payload.get("basis_unit") == "serving":
            label = str(payload.get("serving_label") or "份")
            weight = float(payload.get("serving_size_g") or 0)
            basis = f"1 {label}（按1份存储{f'，约{weight:g}g' if weight else ''}）"
        else:
            basis = f"{float(payload.get('basis_amount') or 100):g}{payload.get('basis_unit') or 'g'}"
        return (
            f"已覆盖当前待确认动作，并按 {basis} 重新计算。"
            f"当前为 {float(payload.get('calories_per_100g') or 0):g} kcal，"
            f"蛋白质 {float(payload.get('protein_per_100g') or 0):g}g、"
            f"脂肪 {float(payload.get('fat_per_100g') or 0):g}g、碳水 {float(payload.get('carbs_per_100g') or 0):g}g。"
            "没有新建重复动作，请核对原动作卡后确认。"
        )
    if action.action_type == "create_meal_log":
        unit = "份" if payload.get("amount_unit") == "serving" else str(payload.get("amount_unit") or "g")
        return (
            f"已覆盖当前待确认动作，并按 {float(payload.get('amount') or 0):g}{unit} 重新计算；"
            f"本次约 {float(payload.get('calories_estimate') or 0):g} kcal。没有新建重复动作，请核对原动作卡后确认。"
        )
    return "已按你的最新指令覆盖当前待确认动作。没有新建重复动作，请核对后确认。"


def store_assistant_action(session: Session, profile: Profile, module: str, prompt: str, answer: str = "") -> AssistantActionOut | None:
    actions = store_assistant_actions(session, profile, module, prompt, answer)
    return actions[0] if actions else None




def module_draft_summary(module: str, payload: dict) -> str:
    field_labels = {
        "name": "食物",
        "amount": "数量",
        "unit": "单位",
        "actualWeight": "实称克重",
        "type": "训练类型",
        "duration": "训练时长",
        "weight": "体重",
        "waist": "腰围",
    }
    parts = [f"当前模块: {module}"]
    for key, label in field_labels.items():
        value = payload.get(key)
        if value not in (None, "", [], {}):
            parts.append(f"{label}: {value}")
    return "；".join(parts)


@app.get("/api/calendar/day")
def calendar_day_detail(
    target_date: date,
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> dict:
    profile = get_profile(session, profile_id)
    meals = session.exec(select(MealLog).where(MealLog.profile_id == profile.id, MealLog.meal_date == target_date).order_by(MealLog.created_at.desc())).all()
    workouts = session.exec(select(WorkoutLog).where(WorkoutLog.profile_id == profile.id, WorkoutLog.log_date == target_date).order_by(WorkoutLog.created_at.desc())).all()
    bodies = session.exec(select(BodyLog).where(BodyLog.profile_id == profile.id, BodyLog.log_date == target_date).order_by(BodyLog.created_at.desc())).all()
    drafts = session.exec(select(MealDraft).where(MealDraft.profile_id == profile.id, MealDraft.meal_date == target_date, MealDraft.status == "draft")).all()
    return {"date": target_date, "meals": meals, "workouts": workouts, "body_logs": bodies, "meal_drafts": [draft_to_out(item) for item in drafts]}


@app.get("/api/calendar", response_model=list[CalendarDay])
def calendar_month(
    year: int,
    month: int,
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> list[CalendarDay]:
    if month < 1 or month > 12:
        raise HTTPException(status_code=400, detail="month 必须在 1-12 之间")
    profile = get_profile(session, profile_id)
    start = date(year, month, 1)
    days = monthrange(year, month)[1]
    end = date(year, month, days)
    meals = session.exec(select(MealLog).where(MealLog.profile_id == profile.id, MealLog.meal_date >= start, MealLog.meal_date <= end)).all()
    workouts = session.exec(select(WorkoutLog).where(WorkoutLog.profile_id == profile.id, WorkoutLog.log_date >= start, WorkoutLog.log_date <= end)).all()
    bodies = session.exec(select(BodyLog).where(BodyLog.profile_id == profile.id, BodyLog.log_date >= start, BodyLog.log_date <= end)).all()
    meal_drafts = session.exec(select(MealDraft).where(MealDraft.profile_id == profile.id, MealDraft.meal_date >= start, MealDraft.meal_date <= end, MealDraft.status == "draft")).all()
    scale_drafts = session.exec(select(ScaleDraft).where(ScaleDraft.profile_id == profile.id, ScaleDraft.log_date >= start, ScaleDraft.log_date <= end, ScaleDraft.status == "draft")).all()
    result: list[CalendarDay] = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        day_meals = [item for item in meals if item.meal_date == day]
        day_bodies = [item for item in bodies if item.log_date == day]
        latest_body = next((item for item in day_bodies if item.is_daily_primary), None)
        if latest_body is None and day_bodies:
            latest_body = max(day_bodies, key=lambda item: (body_completeness(item), item.created_at, item.id or 0))
        result.append(
            CalendarDay(
                date=day,
                calories=round(sum(item.calories for item in day_meals), 1),
                protein_g=round(sum(item.protein_g for item in day_meals), 1),
                calorie_target=profile.calorie_target,
                protein_target_g=profile.protein_target_g,
                meals_count=len(day_meals),
                workouts_count=len([item for item in workouts if item.log_date == day]),
                body_count=len(day_bodies),
                meal_drafts_count=len([item for item in meal_drafts if item.meal_date == day]),
                scale_drafts_count=len([item for item in scale_drafts if item.log_date == day]),
                weight_kg=latest_body.weight_kg if latest_body else None,
                body_fat_percent=latest_body.body_fat_percent if latest_body else None,
                has_photo=any(item.photo_id for item in day_meals) or bool([item for item in scale_drafts if item.log_date == day]),
            )
        )
    return result


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, session: Session = Depends(get_session)) -> ChatResponse:
    profile = get_profile(session, payload.profile_id)
    chat_session = get_or_create_chat_session(session, profile, payload.session_id, payload.message)

    history_rows = session.exec(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    ).all()
    history = [{"role": row.role, "content": row.content} for row in history_rows]
    turn_id = uuid.uuid4().hex
    revision_requested = is_pending_action_revision(payload.message)
    card_requested = is_action_card_visibility_request(payload.message)
    candidate = latest_session_action_candidate(
        session, profile_id=profile.id, session_id=chat_session.id,
    ) if revision_requested or card_requested else None
    candidate_row = session.get(AssistantActionDraft, int(candidate["action_id"])) if candidate and candidate.get("action_id") else None
    if card_requested:
        has_pending_card = candidate_row is not None and candidate_row.status in {"draft", "needs_selection"}
        answer = (
            "当前待确认动作已重新显示在这条回复下方。请核对真实动作卡，再点击卡片里的确认按钮；仅在聊天中说‘确认保存’不会绕过按钮直接写入。"
            if has_pending_card else
            "当前会话没有可确认的动作卡，因此没有保存任何数据。请重新明确要新增或修改的内容；页面出现真实动作卡后才能确认。"
        )
        notice = "已重新关联现有待确认动作。" if has_pending_card else "当前没有待确认动作。"
        user_msg = ChatMessage(session_id=chat_session.id or 0, role="user", content=payload.message, turn_id=turn_id)
        assistant_msg = ChatMessage(session_id=chat_session.id or 0, role="assistant", content=answer, mode="local", notice=notice, turn_id=turn_id)
        session.add(user_msg)
        session.add(assistant_msg)
        session.commit()
        session.refresh(user_msg)
        session.refresh(assistant_msg)
        response_actions: list[dict] = []
        if has_pending_card and candidate_row is not None:
            rebound = rebind_action_group_to_turn(session, candidate_row, user_msg, assistant_msg, turn_id)
            response_actions = [rebound.model_dump(mode="json")]
        return ChatResponse(
            session_id=chat_session.id or 0, turn_id=turn_id, answer=answer,
            saved_memories=[], mode="local", notice=notice, actions=response_actions,
        )
    if revision_requested and candidate_row is not None and candidate_row.status in {"draft", "needs_selection", "failed", "expired"}:
        try:
            revised = replan_assistant_action_row(candidate_row, payload.message, session)
            answer = revision_acknowledgement(revised)
            mode = "structured_revision"
            notice = "用户最新修正已覆盖当前动作；旧数值不再有效。"
            response_actions = [revised.model_dump(mode="json")]
        except HTTPException as exc:
            detail = str(exc.detail)
            answer = f"这次没有完成修改：{detail}。当前动作保持原样，没有写入数据。"
            mode = "clarification"
            notice = detail
            response_actions = []
        user_msg = ChatMessage(session_id=chat_session.id or 0, role="user", content=payload.message, turn_id=turn_id)
        assistant_msg = ChatMessage(session_id=chat_session.id or 0, role="assistant", content=answer, mode=mode, notice=notice, turn_id=turn_id)
        session.add(user_msg)
        session.add(assistant_msg)
        session.commit()
        session.refresh(user_msg)
        session.refresh(assistant_msg)
        if candidate_row.status in {"draft", "needs_selection", "failed", "expired"}:
            rebound = rebind_action_group_to_turn(session, candidate_row, user_msg, assistant_msg, turn_id)
            response_actions = [rebound.model_dump(mode="json")]
        return ChatResponse(
            session_id=chat_session.id or 0, turn_id=turn_id, answer=answer,
            saved_memories=[], mode=mode, notice=notice, actions=response_actions,
        )
    turn_plan = ({
        "actions": [],
        "answer": "当前会话可以真实导出为 Markdown。请点击对话页右上角的“导出 Markdown”；只有浏览器出现下载文件才算成功，本轮不会虚构导出卡或下载入口。",
        "mode": "local",
        "notice": "使用页面真实下载按钮导出当前会话。",
    } if is_chat_export_request(payload.message, history) else plan_text_data_request(
        session, profile, payload.message, history, session_id=chat_session.id,
    ))
    if turn_plan is None:
        answer, mode, notice = chat_with_ai_result(
            session, payload.message,
            context_snapshot(session, profile_id=profile.id, session_id=chat_session.id), history,
        )
    else:
        answer, mode, notice = turn_plan["answer"], turn_plan["mode"], turn_plan["notice"]
    user_msg = ChatMessage(session_id=chat_session.id or 0, role="user", content=payload.message, turn_id=turn_id)
    session.add(user_msg)
    assistant_msg = ChatMessage(session_id=chat_session.id or 0, role="assistant", content=answer, mode=mode, notice=notice, turn_id=turn_id)
    session.add(assistant_msg)

    saved_memories: list[str] = []
    for memory in detect_memory_candidates(payload.message):
        session.add(UserMemory(profile_id=profile.id, session_id=chat_session.id, memory_type="preference", content=memory, source="chat"))
        saved_memories.append(memory)
    session.commit()
    session.refresh(user_msg)
    session.refresh(assistant_msg)
    actions = store_assistant_actions(
        session, profile, "chat", payload.message, answer, session_id=chat_session.id,
        user_message_id=user_msg.id, assistant_message_id=assistant_msg.id, turn_id=turn_id, origin="text",
        structured_actions=turn_plan["actions"] if turn_plan is not None else None,
        allow_ai_fallback=False,
    )
    verified_answer = verified_assistant_answer(answer, actions)
    if verified_answer != answer:
        answer = verified_answer
        assistant_msg.content = answer
        assistant_msg.notice = "系统核验发现本轮没有真实动作，已移除未兑现的完成声明。"
        notice = assistant_msg.notice
        session.add(assistant_msg)
        session.commit()
    return ChatResponse(session_id=chat_session.id or 0, turn_id=turn_id, answer=answer, saved_memories=saved_memories, mode=mode, notice=notice, actions=[action.model_dump(mode="json") for action in actions])


def structured_image_actions(profile: Profile, result: dict, message: str, media_ids: list[int]) -> list[dict]:
    """Turn only this image batch's typed evidence into an ordered, reviewable transaction."""
    actions: list[dict] = []
    label = result.get("food_label") if isinstance(result.get("food_label"), dict) else {}
    meal = result.get("meal") if isinstance(result.get("meal"), dict) else {}
    scale = result.get("scale") if isinstance(result.get("scale"), dict) else {}
    workout = result.get("workout") if isinstance(result.get("workout"), dict) else {}
    food_sequence: int | None = None

    def normalized_batch_date(value: object) -> str:
        if value is None or str(value).strip() == "":
            return str(prompt_date(message))
        return str(parse_date_or_today(str(value)))

    def safe_meal_category(value: object, food_name: str) -> str:
        raw = str(value or "").strip()
        try:
            return normalize_food_category(raw)
        except ValueError:
            text = f"{raw} {food_name}".lower()
            for keywords, category in [
                (("rice", "noodle", "bread", "米饭", "面", "馒头", "主食", "grain", "staple"), "主食谷薯"),
                (("chicken", "duck", "pork", "beef", "meat", "鸡", "鸭", "猪", "牛", "肉"), "肉禽"),
                (("tofu", "soy", "bean", "豆腐", "豆制品"), "豆类及豆制品"),
                (("vegetable", "蔬菜", "青椒", "苦瓜"), "蔬菜"),
                (("sauce", "gravy", "酱", "卤汁", "调味"), "油脂与调味品"),
                (("drink", "beverage", "juice", "tea", "饮料", "奶茶", "果汁"), "饮料"),
            ]:
                if any(keyword in text for keyword in keywords):
                    return category
            return "混合菜肴"

    if label.get("present"):
        food_payload = {
            key: label.get(key)
            for key in [
                "name", "brand", "spec", "barcode", "category", "tags", "ingredients_text", "nutrition_text", "serving_size_g",
                "calories_per_100g", "protein_per_100g", "fat_per_100g", "carbs_per_100g", "fiber_per_100g", "sugar_per_100g",
                "sodium_mg_per_100g", "potassium_mg_per_100g", "calcium_mg_per_100g", "iron_mg_per_100g",
                "vitamin_a_mcg_per_100g", "vitamin_c_mg_per_100g", "vitamin_d_mcg_per_100g", "vitamin_b12_mcg_per_100g",
                "added_sugar_per_100g", "water_ml_per_100g", "magnesium_mg_per_100g", "zinc_mg_per_100g",
                "selenium_mcg_per_100g", "iodine_mcg_per_100g", "phosphorus_mg_per_100g", "vitamin_b1_mg_per_100g",
                "vitamin_b2_mg_per_100g", "vitamin_b3_mg_per_100g", "vitamin_b5_mg_per_100g", "vitamin_b6_mg_per_100g",
                "biotin_mcg_per_100g", "folate_mcg_per_100g", "vitamin_e_mg_per_100g", "vitamin_k_mcg_per_100g",
                "linoleic_acid_g_per_100g", "alpha_linolenic_acid_g_per_100g", "epa_dha_mg_per_100g",
                "raw_energy_value", "raw_energy_unit", "raw_energy_basis_amount", "raw_energy_basis_unit", "confidence", "note",
            ]
        }
        food_payload.update({"media_ids": media_ids, "source": "ai_confirmed", "estimated": True, "data_status": "confirmed_estimate"})
        action = base_action("create_food_item", "保存包装食材到食材库", food_payload, confidence=float(label.get("confidence") or 0.5))
        action["validation_warnings"] = ["营养值来自本批包装/营养表图片；确认后直接进入食材库。"]
        food_sequence = len(actions)
        actions.append(action)

    if meal.get("present"):
        items = meal.get("items") if isinstance(meal.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict):
                continue
            amount = float(item.get("amount_estimate") or item.get("grams_estimate") or 0)
            if amount <= 0:
                continue
            unit = str(item.get("amount_unit") or "g")
            food_name = str(item.get("food_name") or "待确认食物")
            if food_sequence is not None and len(items) == 1 and label.get("name"):
                food_name = str(label["name"])
            linked_food_sequence = food_sequence if food_sequence is not None and len(items) == 1 else None
            grams = float(item.get("grams_estimate") or amount)
            calories = float(item.get("calories_estimate") or 0)
            protein = float(item.get("protein_g") or 0)
            fat = float(item.get("fat_g") or 0)
            carbs = float(item.get("carbs_g") or 0)
            fiber = float(item.get("fiber_g") or 0)
            sugar = float(item.get("sugar_g") or 0)
            sodium = float(item.get("sodium_mg") or 0)

            # A normal meal photo is useful in two different ways: a reusable estimated
            # food reference and this person's dated consumption snapshot. Keep both.
            if linked_food_sequence is None and food_name not in {"", "待确认食物"} and grams > 0 and any(value > 0 for value in (calories, protein, fat, carbs)):
                factor = 100 / grams
                calories_min = float(item.get("calories_min") or calories * 0.75)
                calories_max = float(item.get("calories_max") or calories * 1.25)
                ingredients = str(item.get("ingredients_estimate") or food_name)
                preparation = str(item.get("preparation_estimate") or "")
                food_payload = {
                    "name": food_name,
                    "brand": "",
                    "spec": f"照片估算份量约 {amount:g}{unit}",
                    "category": safe_meal_category(item.get("category"), food_name),
                    "tags": "照片估算",
                    "ingredients_text": ingredients,
                    "nutrition_text": (
                        f"照片估算；本次约 {grams:g}g：热量 {calories:g} kcal，蛋白质 {protein:g}g，"
                        f"脂肪 {fat:g}g，碳水 {carbs:g}g，纤维 {fiber:g}g，糖 {sugar:g}g，钠 {sodium:g}mg。"
                        f"{(' 烹饪方式：' + preparation) if preparation else ''}"
                    ),
                    "serving_size_g": grams,
                    "serving_volume_ml": amount if unit == "ml" else None,
                    "calories_per_100g": round(calories * factor, 2),
                    "protein_per_100g": round(protein * factor, 2),
                    "fat_per_100g": round(fat * factor, 2),
                    "carbs_per_100g": round(carbs * factor, 2),
                    "fiber_per_100g": round(fiber * factor, 2),
                    "sugar_per_100g": round(sugar * factor, 2),
                    "sodium_mg_per_100g": round(sodium * factor, 2),
                    "potassium_mg_per_100g": 0,
                    "calcium_mg_per_100g": 0,
                    "iron_mg_per_100g": 0,
                    "vitamin_a_mcg_per_100g": 0,
                    "vitamin_c_mg_per_100g": 0,
                    "vitamin_d_mcg_per_100g": 0,
                    "vitamin_b12_mcg_per_100g": 0,
                    "confidence": float(item.get("confidence") or 0.35),
                    "estimated": True,
                    "data_status": "confirmed_estimate",
                    "estimate_min_kcal": round(calories_min * factor, 2),
                    "estimate_max_kcal": round(calories_max * factor, 2),
                    "estimate_error_percent": round(max(abs(calories - calories_min), abs(calories_max - calories)) / calories * 100, 1) if calories > 0 else None,
                    "estimation_basis": str(item.get("estimation_basis") or "本批餐食图片估算"),
                    "media_ids": media_ids,
                    "source": "ai_confirmed_estimate",
                }
                linked_food_sequence = len(actions)
                food_action = base_action("create_food_item", f"保存{food_name}估算到食材库", food_payload, confidence=float(item.get("confidence") or 0.35))
                food_action["validation_warnings"] = ["配料和营养来自餐食照片估算，不是包装标签实测值；确认后会永久标记为估算。"]
                actions.append(food_action)
            payload = {
                "profile_id": profile.id,
                "meal_date": str(prompt_date(message)),
                "meal_type": str(meal.get("meal_type") or meal_type_from_prompt(message)),
                "food_name": food_name,
                "amount": amount,
                "grams": grams,
                "amount_unit": unit,
                "estimate_min": float(item.get("amount_min") or item.get("grams_min") or amount * 0.7),
                "estimate_max": float(item.get("amount_max") or item.get("grams_max") or amount * 1.3),
                "calories_estimate": calories,
                "estimate_min_kcal": float(item.get("calories_min") or calories * 0.75),
                "estimate_max_kcal": float(item.get("calories_max") or calories * 1.25),
                "protein_g": protein,
                "fat_g": fat,
                "carbs_g": carbs,
                "fiber_g": fiber,
                "sugar_g": sugar,
                "sodium_mg": sodium,
                "ingredients_estimate": str(item.get("ingredients_estimate") or food_name),
                "serving_description": str(item.get("ingredients_estimate") or f"照片估算 {amount:g}{unit}"),
                "cooking_assumptions": str(item.get("preparation_estimate") or "按本批图片中可见状态估算"),
                "estimation_basis": str(item.get("estimation_basis") or "本批餐食图片估算"),
                "media_ids": media_ids,
                "source": "ai_confirmed_estimate",
            }
            if linked_food_sequence is not None:
                payload["food_action_sequence"] = linked_food_sequence
            action = base_action("create_meal_log", f"记录{food_name}到当天饮食", payload, confidence=float(item.get("confidence") or 0.45))
            action["validation_warnings"] = [f"份量估算区间约 {payload['estimate_min']:g}-{payload['estimate_max']:g}{unit}，请核对后一次保存。"]
            actions.append(action)

    if scale.get("present") and scale.get("weight_kg") is not None:
        payload = {"profile_id": profile.id, "log_date": normalized_batch_date(scale.get("log_date")), "source": "ai_confirmed", "note": str(scale.get("note") or "")}
        for key in ["weight_kg", "bmi", "body_fat_percent", "muscle_kg", "muscle_rate_percent", "water_percent", "basal_metabolism", "visceral_fat", "bone_mass_kg", "protein_percent", "body_age"]:
            if scale.get(key) is not None:
                payload[key] = scale[key]
        action = base_action("create_body_log", "保存体成分到趋势", payload, confidence=float(scale.get("confidence") or 0.5))
        action["validation_warnings"] = ["目标已锁定为趋势解释/身体数据，不会进入食材库。"]
        actions.append(action)

    if workout.get("present") and workout.get("duration_minutes"):
        duration = int(float(workout["duration_minutes"]))
        workout_type = str(workout.get("workout_type") or "训练")
        intensity = str(workout.get("intensity") or "中等")
        if intensity == "未知":
            intensity = "中等"
        energy = estimate_workout_energy(profile.current_weight_kg, workout_type, duration, intensity)
        payload = {
            "profile_id": profile.id,
            "log_date": normalized_batch_date(workout.get("log_date")),
            "workout_type": workout_type,
            "duration_minutes": duration,
            "intensity": intensity,
            "completed": True,
            "note": str(workout.get("note") or message),
            **energy,
        }
        action = base_action("create_workout_log", "记录运动与估算消耗", payload, confidence=float(workout.get("confidence") or 0.55))
        action["validation_warnings"] = ["运动热量只作为估算记录，不会增加当天可吃额度。"]
        actions.append(action)
    return actions


def empty_structured_image_result(note: str = "") -> dict:
    return {
        "evidence_types": [],
        "food_label": {"present": False},
        "meal": {"present": False, "meal_type": "加餐", "items": []},
        "scale": {"present": False},
        "workout": {"present": False},
        "confidence": 0,
        "note": note,
    }


@app.post("/api/chat/image", response_model=ChatImageResponse)
def chat_image(
    file: UploadFile | None = File(None),
    files: list[UploadFile] | None = File(None),
    message: str = Form("请识别这张图片，并给出减脂相关建议。"),
    intent: str = Form("auto"),
    profile_id: int | None = Form(None),
    session_id: int | None = Form(None),
    session: Session = Depends(get_session),
) -> ChatImageResponse:
    profile = get_profile(session, profile_id)
    uploads = [item for item in (files or []) if item is not None]
    if file is not None:
        uploads.insert(0, file)
    if not uploads:
        raise HTTPException(status_code=422, detail="至少选择一张图片")
    if len(uploads) > 8:
        raise HTTPException(status_code=422, detail="一次最多发送 8 张图片")
    paths: list[Path] = []
    attachments: list[dict] = []
    media_ids: list[int] = []
    for upload in uploads:
        suffix = Path(upload.filename or "").suffix.lower() or ".jpg"
        if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise HTTPException(status_code=400, detail=f"{upload.filename or '图片'}：只支持 jpg、png、webp")
        filename = f"chat-{uuid.uuid4().hex}{suffix}"
        path = DATA_DIR / "uploads" / filename
        with path.open("wb") as target:
            shutil.copyfileobj(upload.file, target)
        with path.open("rb") as source:
            asset = store_stream(session, source, upload.filename or filename, upload.content_type or "image/jpeg", profile.id, "assistant-image")
        paths.append(path)
        if asset.id:
            media_ids.append(asset.id)
        attachments.append({"name": upload.filename or filename, "url": f"/uploads/{filename}", "mime_type": upload.content_type or "image/jpeg", "media_id": asset.id})
    chat_session = get_or_create_chat_session(session, profile, session_id, message)
    turn_id = uuid.uuid4().hex
    user_msg = ChatMessage(session_id=chat_session.id or 0, role="user", content=message, turn_id=turn_id, attachments_json=json.dumps(attachments, ensure_ascii=False))
    session.add(user_msg)
    session.commit()
    explicit_write = intent != "advice"
    if not explicit_write:
        answer, mode, notice = analyze_chat_image_result(session, str(paths[0]), message, context_snapshot(session, profile_id=profile.id))
        structured_result: dict = {}
        planned_actions: list[dict] = []
    else:
        path_values = [str(path) for path in paths]
        force_scale = intent == "scale" or any(word in message for word in [
            "体重秤", "体脂秤", "米家秤", "身体数据", "体成分", "趋势解释", "BMI", "体脂率",
        ])
        force_label = intent == "label"
        label_hint = any(word in message for word in ["营养表", "配料表", "包装", "标签", "食材库"])
        meal_hint = any(word in message for word in ["吃了", "喝了", "餐食", "早餐", "午餐", "晚餐", "加餐", "估算份量", "估算重量"])
        # “食材库/配料” describes the requested destination/content; it does not turn
        # a single visible meal into a packaging-label photo. Meal wording wins for
        # one image, while multi-image meal+label batches still use evidence routing.
        force_meal = intent == "meal" or (intent == "auto" and meal_hint and not force_scale and (len(paths) == 1 or not label_hint))
        force_exercise = intent == "exercise"

        # Known tasks go directly to a smaller specialist schema. This avoids making every
        # ordinary meal photo wait for the much larger mixed-evidence batch schema.
        if force_scale:
            structured_result = empty_structured_image_result("体重秤图片专项识别")
            scale_result = analyze_scale_screenshot(session, str(paths[0]))
            structured_result["scale"] = {"present": scale_result.get("weight_kg") is not None, **scale_result}
            if structured_result["scale"]["present"]:
                structured_result["evidence_types"] = ["scale"]
                structured_result["confidence"] = float(scale_result.get("confidence") or 0)
        elif force_label:
            structured_result = empty_structured_image_result("食品标签图片专项识别")
            label_result = analyze_food_label_photos(session, path_values)
            label_ok = str(label_result.get("name") or "") not in {"", "待确认食材"} and float(label_result.get("confidence") or 0) > 0.2
            structured_result["food_label"] = {"present": label_ok, **label_result}
            if label_ok:
                structured_result["evidence_types"] = ["food_label"]
                structured_result["confidence"] = float(label_result.get("confidence") or 0)
        elif force_meal:
            structured_result = empty_structured_image_result("餐食图片专项识别")
            meal_result = analyze_food_photos(session, path_values)
            meal_items = meal_result.get("items") if isinstance(meal_result.get("items"), list) else []
            reliable_items = [item for item in meal_items if isinstance(item, dict) and str(item.get("food_name") or "") not in {"", "待确认食物"} and float(item.get("confidence") or 0) > 0.2]
            structured_result["meal"] = {"present": bool(reliable_items), "meal_type": meal_type_from_prompt(message), "items": reliable_items}
            if reliable_items:
                structured_result["evidence_types"] = ["meal"]
                structured_result["confidence"] = max(float(item.get("confidence") or 0) for item in reliable_items)
        else:
            structured_result = analyze_image_batch(session, path_values, message)

        evidence_types = set(structured_result.get("evidence_types") or [])
        if force_exercise and not structured_result.get("workout", {}).get("present"):
            duration = int(first_number(message) or 0)
            if duration > 0:
                workout_type = "跑步" if "跑" in message else "力量训练" if "力量" in message else "运动"
                structured_result["workout"] = {"present": True, "log_date": str(prompt_date(message)), "workout_type": workout_type, "duration_minutes": duration, "intensity": "中等", "confidence": 0.72, "note": "根据用户本次文字说明生成"}
                evidence_types.add("exercise")
        structured_result["evidence_types"] = list(evidence_types)
        planned_actions = structured_image_actions(profile, structured_result, message, media_ids)
        destinations = []
        if any(item.get("action_type") == "create_food_item" for item in planned_actions): destinations.append("食材库")
        if any(item.get("action_type") == "create_meal_log" for item in planned_actions): destinations.append("当天饮食")
        if any(item.get("action_type") == "create_body_log" for item in planned_actions): destinations.append("趋势解释/身体数据")
        if any(item.get("action_type") == "create_workout_log" for item in planned_actions): destinations.append("运动记录")
        if planned_actions:
            answer = f"本批 {len(paths)} 张图片已按证据分流，准备写入：{'、'.join(destinations)}。下方是一组待确认动作；核对一次后可按顺序批量保存。"
        else:
            answer = "未执行：这批图片没有识别出足够可靠、可保存的字段。图片仍保留在本次对话中，你可以补充说明用途或选择餐食、营养表、体重秤、运动后重试。"
        mode = "ai" if float(structured_result.get("confidence") or 0) > 0 else "failed"
        notice = str(structured_result.get("note") or ("已生成结构化动作" if planned_actions else "没有执行任何写入"))
    assistant_msg = ChatMessage(session_id=chat_session.id or 0, role="assistant", content=answer, mode=mode, notice=notice, turn_id=turn_id)
    session.add(assistant_msg)
    session.commit()
    session.refresh(user_msg)
    session.refresh(assistant_msg)
    # Only typed evidence from this new batch reaches the planner; chat history and answer text are excluded.
    actions = store_assistant_actions(
        session, profile, "photo", message, answer, session_id=chat_session.id,
        user_message_id=user_msg.id, assistant_message_id=assistant_msg.id, turn_id=turn_id, origin="image",
        structured_actions=planned_actions,
    ) if explicit_write and planned_actions else []
    return ChatImageResponse(session_id=chat_session.id or 0, turn_id=turn_id, answer=answer, file_url=str(attachments[0]["url"]), mode=mode, notice=notice, actions=[action.model_dump(mode="json") for action in actions])


def chat_message_dict(row: ChatMessage) -> dict:
    try:
        attachments = json.loads(row.attachments_json or "[]")
    except json.JSONDecodeError:
        attachments = []
    return {"id": row.id, "role": row.role, "content": row.content, "turn_id": row.turn_id, "attachments": attachments, "mode": row.mode, "notice": row.notice, "created_at": row.created_at}


@app.get("/api/chat/{session_id}/messages", response_model=list[ChatMessageOut])
def chat_messages(session_id: int, session: Session = Depends(get_session)) -> list[dict]:
    return [chat_message_dict(row) for row in session.exec(select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)).all()]


@app.get("/api/chat/{session_id}/timeline", response_model=ChatTimelineOut)
def chat_timeline(session_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> ChatTimelineOut:
    chat_session = session.get(ChatSession, session_id)
    if chat_session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if profile_id is not None and chat_session.profile_id != profile_id:
        raise HTTPException(status_code=403, detail="不能访问其他成员的 AI 会话")
    messages = session.exec(select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)).all()
    groups = session.exec(select(AssistantActionGroup).where(AssistantActionGroup.session_id == session_id, AssistantActionGroup.audit_only == False).order_by(AssistantActionGroup.created_at)).all()  # noqa: E712
    refreshed = False
    for group in groups:
        rows = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group.id)).all()
        for row in rows:
            if row.status in {"draft", "needs_selection"}:
                validate_action_row(session, row)
                refreshed = True
    if refreshed:
        session.commit()
    return ChatTimelineOut(session_id=session_id, messages=[chat_message_dict(row) for row in messages], action_groups=[action_group_out(session, group) for group in groups])


@app.get("/api/chat/{session_id}/export.md")
def export_chat_markdown(session_id: int, profile_id: int | None = None, session: Session = Depends(get_session)) -> Response:
    chat_session = session.get(ChatSession, session_id)
    if chat_session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    if profile_id is not None and chat_session.profile_id != profile_id:
        raise HTTPException(status_code=403, detail="不能导出其他成员的 AI 会话")
    profile = session.get(Profile, chat_session.profile_id) if chat_session.profile_id else None
    messages = session.exec(
        select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at, ChatMessage.id)
    ).all()
    lines = [
        f"# {chat_session.title or '减脂 AI 对话'}",
        "",
        f"- 成员：{profile.name if profile else '未关联'}",
        f"- 会话 ID：{session_id}",
        f"- 导出时间：{datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
    ]
    for row in messages:
        role = "用户" if row.role == "user" else "AI 助手"
        lines.extend([f"## {role} · {row.created_at.isoformat(timespec='seconds')}", "", row.content.strip() or "（空消息）", ""])
        try:
            attachments = json.loads(row.attachments_json or "[]")
        except (TypeError, json.JSONDecodeError):
            attachments = []
        if attachments:
            lines.append("附件：")
            for item in attachments:
                if isinstance(item, dict):
                    lines.append(f"- [{item.get('name') or '图片'}]({item.get('url') or ''})")
            lines.append("")
    content = "\n".join(lines).rstrip() + "\n"
    return Response(
        content=content.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="chat-{session_id}.md"'},
    )


@app.get("/api/memories", response_model=list[UserMemory])
def list_memories(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[UserMemory]:
    profile = get_profile(session, profile_id)
    return session.exec(select(UserMemory).where(UserMemory.profile_id == profile.id).order_by(UserMemory.created_at.desc())).all()


@app.get("/api/chat-sessions")
def list_chat_sessions(profile_id: int | None = None, session: Session = Depends(get_session)) -> list[dict]:
    profile = get_profile(session, profile_id)
    rows = session.exec(select(ChatSession).where(ChatSession.profile_id == profile.id).order_by(ChatSession.created_at.desc())).all()
    result = []
    for row in rows:
        messages = session.exec(select(ChatMessage).where(ChatMessage.session_id == row.id).order_by(ChatMessage.created_at)).all()
        result.append({
            "id": row.id,
            "title": row.title,
            "created_at": row.created_at,
            "updated_at": messages[-1].created_at if messages else row.created_at,
            "message_count": len(messages),
            "last_message": messages[-1].content[:80] if messages else "",
        })
    return sorted(result, key=lambda item: item["updated_at"], reverse=True)


@app.get("/api/module-drafts", response_model=list[ModuleDraftOut])
def list_module_drafts(profile_id: int | None = None, module: str = "", session: Session = Depends(get_session)) -> list[ModuleDraftOut]:
    profile = get_profile(session, profile_id)
    query = select(ModuleDraft).where(ModuleDraft.profile_id == profile.id)
    if module:
        query = query.where(ModuleDraft.module == module)
    rows = session.exec(query.order_by(ModuleDraft.updated_at.desc())).all()
    return [ModuleDraftOut(id=row.id or 0, profile_id=row.profile_id, module=row.module, payload=json.loads(row.payload_json or "{}"), version=row.version, updated_at=row.updated_at) for row in rows]


@app.put("/api/module-drafts/{module}", response_model=ModuleDraftOut)
def save_module_draft(module: str, payload: ModuleDraftUpsert, session: Session = Depends(get_session)) -> ModuleDraftOut:
    profile = get_profile(session, payload.profile_id)
    row = session.exec(select(ModuleDraft).where(ModuleDraft.profile_id == profile.id, ModuleDraft.module == module)).first()
    if row is None:
        row = ModuleDraft(profile_id=profile.id, module=module)
    row.payload_json = json.dumps(payload.payload, ensure_ascii=False)
    row.version = payload.version
    row.updated_at = datetime.utcnow()
    session.add(row)
    session.commit()
    session.refresh(row)
    return ModuleDraftOut(id=row.id or 0, profile_id=row.profile_id, module=row.module, payload=payload.payload, version=row.version, updated_at=row.updated_at)


@app.delete("/api/module-drafts/{module}")
def clear_module_draft(module: str, profile_id: int | None = None, session: Session = Depends(get_session)) -> dict[str, str]:
    profile = get_profile(session, profile_id)
    row = session.exec(select(ModuleDraft).where(ModuleDraft.profile_id == profile.id, ModuleDraft.module == module)).first()
    if row:
        session.delete(row)
        session.commit()
    return {"status": "cleared"}


def ensure_ai_provider_config(session: Session) -> AIProviderConfig:
    current = session.exec(select(AIProviderConfig).where(AIProviderConfig.is_active == True)).first()  # noqa: E712
    if current:
        return current
    first = session.exec(select(AIProviderConfig).order_by(AIProviderConfig.id)).first()
    if first:
        first.is_active = True
        first.updated_at = datetime.utcnow()
        session.add(first)
        session.commit()
        session.refresh(first)
        return first
    settings = runtime_settings(session)
    legacy_key = get_api_key() or settings.openai_api_key
    row = AIProviderConfig(
        name="原有配置",
        base_url=settings.openai_base_url.rstrip("/"),
        text_model=settings.ai_model_name,
        vision_model=settings.ai_vision_model_name,
        timeout_seconds=settings.ai_timeout_seconds,
        is_active=True,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    if row.id and legacy_key:
        set_config_api_key(row.id, legacy_key)
    return row


def provider_config_out(row: AIProviderConfig) -> AIProviderConfigOut:
    key = get_config_api_key(row.id or 0)
    return AIProviderConfigOut(
        id=row.id or 0,
        name=row.name,
        base_url=row.base_url,
        text_model=row.text_model,
        vision_model=row.vision_model,
        timeout_seconds=row.timeout_seconds,
        is_active=row.is_active,
        api_key_configured=bool(key),
        api_key_masked=f"••••••••{key[-4:]}" if key else "",
        last_test_ok=row.last_test_ok,
        last_test_message=row.last_test_message,
        last_test_at=row.last_test_at,
        updated_at=row.updated_at,
    )


def validate_provider_values(base_url: str, text_model: str, vision_model: str = "") -> None:
    if not base_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Base URL 必须以 http:// 或 https:// 开头")
    if not text_model.strip():
        raise HTTPException(status_code=400, detail="文本模型不能为空")
    if vision_model is not None and not vision_model.strip():
        raise HTTPException(status_code=400, detail="视觉模型不能为空")


def get_ai_config(session: Session) -> AIConfigOut:
    row = ensure_ai_provider_config(session)
    configured_key = get_config_api_key(row.id or 0)
    masked = f"••••••••{configured_key[-4:]}" if configured_key else ""
    last_failure = session.exec(
        select(AICallLog).where(AICallLog.success == False).order_by(AICallLog.created_at.desc())  # noqa: E712
    ).first()
    last_error = ""
    if last_failure:
        raw_error = last_failure.error_summary
        if "unsupported_country_region_territory" in raw_error:
            last_error = "OpenAI 拒绝了当前网络出口地区（403：地区不受支持）"
        elif "401" in raw_error:
            last_error = "API Key 无效或已失效（401）"
        elif "429" in raw_error:
            last_error = "请求额度、余额或频率受限（429）"
        elif "502" in raw_error:
            last_error = "上游 AI 服务暂时异常（502）"
        else:
            last_error = raw_error[:180]
    return AIConfigOut(
        id=row.id,
        name=row.name,
        base_url=row.base_url,
        text_model=row.text_model,
        vision_model=row.vision_model,
        timeout_seconds=row.timeout_seconds,
        api_key_configured=bool(configured_key),
        api_key_masked=masked,
        source="windows_credential" if configured_key else "none",
        last_error=last_error,
        last_error_at=last_failure.created_at if last_failure else None,
    )


def set_app_setting(session: Session, key: str, value: str) -> None:
    row = session.exec(select(AppSetting).where(AppSetting.key == key)).first()
    if row is None:
        row = AppSetting(key=key)
    row.value = value
    row.updated_at = datetime.utcnow()
    session.add(row)


@app.get("/api/ai-config", response_model=AIConfigOut)
def read_ai_config(session: Session = Depends(get_session)) -> AIConfigOut:
    return get_ai_config(session)


@app.put("/api/ai-config", response_model=AIConfigOut)
def update_ai_config(payload: AIConfigUpdate, session: Session = Depends(get_session)) -> AIConfigOut:
    validate_provider_values(payload.base_url, payload.text_model, payload.vision_model)
    row = ensure_ai_provider_config(session)
    row.base_url = payload.base_url.rstrip("/")
    row.text_model = payload.text_model.strip()
    row.vision_model = payload.vision_model.strip()
    row.timeout_seconds = payload.timeout_seconds
    row.updated_at = datetime.utcnow()
    session.add(row)
    session.commit()
    if payload.api_key is not None and payload.api_key.strip() and "•" not in payload.api_key and row.id:
        set_config_api_key(row.id, payload.api_key.strip())
    return get_ai_config(session)


@app.get("/api/ai-configs", response_model=list[AIProviderConfigOut])
def list_ai_configs(session: Session = Depends(get_session)) -> list[AIProviderConfigOut]:
    ensure_ai_provider_config(session)
    return [provider_config_out(row) for row in session.exec(select(AIProviderConfig).order_by(AIProviderConfig.created_at)).all()]


@app.post("/api/ai-configs", response_model=AIProviderConfigOut)
def create_ai_config(payload: AIProviderConfigCreate, session: Session = Depends(get_session)) -> AIProviderConfigOut:
    validate_provider_values(payload.base_url, payload.text_model, payload.vision_model)
    if not payload.api_key or not payload.api_key.strip():
        raise HTTPException(status_code=400, detail="请先输入 API Key")
    if session.exec(select(AIProviderConfig).where(AIProviderConfig.name == payload.name.strip())).first():
        raise HTTPException(status_code=400, detail="配置名称已存在")
    row = AIProviderConfig(name=payload.name.strip(), base_url=payload.base_url.rstrip("/"), text_model=payload.text_model.strip(), vision_model=payload.vision_model.strip(), timeout_seconds=payload.timeout_seconds)
    session.add(row)
    session.commit()
    session.refresh(row)
    if row.id:
        set_config_api_key(row.id, payload.api_key.strip())
    return provider_config_out(row)


@app.put("/api/ai-configs/{config_id}", response_model=AIProviderConfigOut)
def update_provider_config(config_id: int, payload: AIProviderConfigUpdate, session: Session = Depends(get_session)) -> AIProviderConfigOut:
    validate_provider_values(payload.base_url, payload.text_model, payload.vision_model)
    row = session.get(AIProviderConfig, config_id)
    if row is None:
        raise HTTPException(status_code=404, detail="API 配置不存在")
    duplicate = session.exec(select(AIProviderConfig).where(AIProviderConfig.name == payload.name.strip(), AIProviderConfig.id != config_id)).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="配置名称已存在")
    row.name = payload.name.strip()
    row.base_url = payload.base_url.rstrip("/")
    row.text_model = payload.text_model.strip()
    row.vision_model = payload.vision_model.strip()
    row.timeout_seconds = payload.timeout_seconds
    row.updated_at = datetime.utcnow()
    session.add(row)
    session.commit()
    if payload.api_key is not None and payload.api_key.strip() and "•" not in payload.api_key:
        set_config_api_key(config_id, payload.api_key.strip())
    session.refresh(row)
    return provider_config_out(row)


@app.post("/api/ai-configs/{config_id}/activate", response_model=AIProviderConfigOut)
def activate_ai_config(config_id: int, session: Session = Depends(get_session)) -> AIProviderConfigOut:
    selected = session.get(AIProviderConfig, config_id)
    if selected is None:
        raise HTTPException(status_code=404, detail="API 配置不存在")
    if not get_config_api_key(config_id):
        raise HTTPException(status_code=400, detail="该配置没有 API Key，不能设为当前配置")
    for row in session.exec(select(AIProviderConfig)).all():
        row.is_active = row.id == config_id
        row.updated_at = datetime.utcnow()
        session.add(row)
    session.commit()
    session.refresh(selected)
    return provider_config_out(selected)


@app.delete("/api/ai-configs/{config_id}")
def delete_ai_config(config_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    rows = session.exec(select(AIProviderConfig)).all()
    row = next((item for item in rows if item.id == config_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail="API 配置不存在")
    if len(rows) <= 1:
        raise HTTPException(status_code=400, detail="至少保留一套 API 配置")
    if row.is_active:
        raise HTTPException(status_code=400, detail="当前启用配置不能删除，请先启用其他配置")
    set_config_api_key(config_id, "")
    session.delete(row)
    session.commit()
    return {"status": "deleted"}


def safe_ai_test_error(exc: Exception, key: str) -> str:
    message = str(exc).replace(key, "[REDACTED]") if key else str(exc)
    return message.replace("Authorization", "认证信息")[:180]


@app.post("/api/ai-config/test", response_model=AIConfigTestOut)
def test_ai_config(payload: AIConfigTestRequest, session: Session = Depends(get_session)) -> AIConfigTestOut:
    vision_model = (payload.vision_model or payload.text_model).strip()
    validate_provider_values(payload.base_url, payload.text_model, vision_model)
    row = session.get(AIProviderConfig, payload.config_id) if payload.config_id else None
    if payload.config_id and row is None:
        raise HTTPException(status_code=404, detail="API 配置不存在")
    key = payload.api_key.strip() if payload.api_key and payload.api_key.strip() else get_config_api_key(row.id or 0) if row else None
    if not key:
        raise HTTPException(status_code=400, detail="请先输入 API Key")
    name = payload.name.strip() or (row.name if row else "未保存配置")
    started = time.perf_counter()
    api = OpenAI(api_key=key, base_url=payload.base_url.rstrip("/"), timeout=payload.timeout_seconds, max_retries=0)

    def test_result(ok: bool, message: str, text_ok: bool, vision_ok: bool) -> AIConfigTestOut:
        elapsed_ms = round((time.perf_counter() - started) * 1000)
        if row:
            row.last_test_ok = ok
            row.last_test_message = message
            row.last_test_at = datetime.utcnow()
            session.add(row)
            session.commit()
        return AIConfigTestOut(
            ok=ok,
            test_type="text_and_vision",
            config_name=name,
            base_url=payload.base_url.rstrip("/"),
            model=f"{payload.text_model.strip()} / {vision_model}",
            elapsed_ms=elapsed_ms,
            message=message,
            text_ok=text_ok,
            vision_ok=vision_ok,
        )

    try:
        content = chat_completion_content(
            api,
            model=payload.text_model.strip(),
            messages=[{"role": "user", "content": "只回复 OK"}],
            max_tokens=128,
        )
        if "OK" not in content.upper():
            raise ValueError("文本模型未按要求返回 OK")
    except Exception as exc:  # noqa: BLE001
        detail = f"文本生成实测失败：{safe_ai_test_error(exc, key)}"
        return test_result(False, detail, False, False)

    try:
        test_image = Image.new("RGB", (360, 140), "white")
        ImageDraw.Draw(test_image).text((35, 45), "VISION TEST 42", fill="black")
        image_buffer = io.BytesIO()
        test_image.save(image_buffer, format="PNG")
        image_url = f"data:image/png;base64,{base64.b64encode(image_buffer.getvalue()).decode('ascii')}"
        vision_content = chat_completion_content(
            api,
            model=vision_model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": "读取图片中的数字，只回复 42。"},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            }],
            max_tokens=128,
        )
        if "42" not in vision_content:
            raise ValueError("视觉模型未能读取无隐私测试图中的数字 42")
    except Exception as exc:  # noqa: BLE001
        detail = f"文本生成成功，但图片识别实测失败：{safe_ai_test_error(exc, key)}"
        return test_result(False, detail, True, False)

    return test_result(True, "文本生成和图片识别实测均成功；本次测试使用无隐私合成图并产生少量调用费用。", True, True)


@app.post("/api/assistant/actions/preview", response_model=AssistantActionOut)
def preview_assistant_action(payload: AssistantActionPreviewRequest, session: Session = Depends(get_session)) -> AssistantActionOut:
    profile = get_profile(session, payload.profile_id)
    turn_plan = plan_text_data_request(session, profile, payload.prompt, [])
    if turn_plan is not None and not turn_plan["actions"]:
        raise HTTPException(status_code=422, detail=turn_plan["answer"])
    actions = store_assistant_actions(
        session, profile, payload.module, payload.prompt, turn_plan["answer"] if turn_plan else "",
        structured_actions=turn_plan["actions"] if turn_plan else None, allow_ai_fallback=False,
    )
    action = actions[0] if actions else None
    if action is None:
        raise HTTPException(status_code=422, detail="没有识别到可执行动作，请补充要新增的对象、数量或日期")
    return action


@app.get("/api/assistant/tools")
def assistant_tools() -> dict:
    return {"tools": [{"action_type": action_type, **meta, "fields": TOOL_FIELDS.get(action_type, {})} for action_type, meta in TOOL_REGISTRY.items()]}


@app.post("/api/assistant/actions/plan", response_model=AssistantActionGroupOut)
def plan_assistant_actions(payload: AssistantActionPreviewRequest, session: Session = Depends(get_session)) -> AssistantActionGroupOut:
    profile = get_profile(session, payload.profile_id)
    turn_plan = plan_text_data_request(session, profile, payload.prompt, [])
    if turn_plan is not None and not turn_plan["actions"]:
        raise HTTPException(status_code=422, detail=turn_plan["answer"])
    actions = store_assistant_actions(
        session, profile, payload.module, payload.prompt, turn_plan["answer"] if turn_plan else "",
        structured_actions=turn_plan["actions"] if turn_plan else None, allow_ai_fallback=False,
    )
    if not actions:
        raise HTTPException(status_code=422, detail="没有识别到可执行动作，请补充对象、数量、日期或目标模块")
    group = session.get(AssistantActionGroup, actions[0].group_id)
    return action_group_out(session, group) if group else AssistantActionGroupOut(group_id=actions[0].group_id, actions=actions)


@app.get("/api/assistant/actions", response_model=list[AssistantActionOut])
def list_assistant_actions(profile_id: int | None = None, page: int = 1, page_size: int = 40, session: Session = Depends(get_session)) -> list[AssistantActionOut]:
    profile = get_profile(session, profile_id)
    rows = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.profile_id == profile.id).order_by(AssistantActionDraft.created_at.desc())).all()
    result = []
    start = max(0, page - 1) * min(max(page_size, 1), 100)
    for row in rows[start:start + min(max(page_size, 1), 100)]:
        try:
            result.append(action_out_from_row(row, session))
        except (HTTPException, json.JSONDecodeError):
            continue
    return sorted(result, key=lambda item: (item.created_at, -item.sequence))


@app.patch("/api/assistant/actions/{action_id}", response_model=AssistantActionOut)
def patch_assistant_action(action_id: int, payload: AssistantActionPatch, session: Session = Depends(get_session)) -> AssistantActionOut:
    row = session.get(AssistantActionDraft, action_id)
    if row is None or row.status not in {"draft", "needs_selection", "failed", "expired"}:
        raise HTTPException(status_code=404, detail="动作草稿不存在或已处理")
    if row.version != payload.version:
        raise HTTPException(status_code=409, detail="数据或草稿已变化，请重新预览")
    action = action_from_row(row)
    allowed = set(TOOL_FIELDS.get(action["action_type"], {})) | {"target_id", "food_id", "profile_id", "note", "source", "completed", "actual_weight_g", "exercises"}
    unknown = set(payload.payload) - allowed
    if unknown:
        raise HTTPException(status_code=422, detail=f"包含不可编辑字段：{', '.join(sorted(unknown))}")
    current = action.get("payload") or {}
    current.update(payload.payload)
    if payload.conflict_resolution is not None:
        current["conflict_resolution"] = payload.conflict_resolution
    row.payload_json = json.dumps(current, ensure_ascii=False)
    row.version += 1
    row.edited_by_user = True
    row.status = "draft"
    validation = validate_action_row(session, row)
    session.commit()
    session.refresh(row)
    return action_out_from_row(row, session)


def replan_assistant_action_row(row: AssistantActionDraft, instruction: str, session: Session) -> AssistantActionOut:
    profile = get_profile(session, row.profile_id)
    current_action = action_from_row(row)
    group = session.get(AssistantActionGroup, row.group_id)
    replacement_plan = None
    if current_action["action_type"] in {"create_food_item", "create_meal_log"}:
        if group is None or not group.session_id:
            raise HTTPException(status_code=409, detail="动作没有有效的聊天会话，不能重新规划")
        history_rows = session.exec(
            select(ChatMessage).where(ChatMessage.session_id == group.session_id).order_by(ChatMessage.created_at)
        ).all()
        history = [{"role": item.role, "content": item.content} for item in history_rows]
        replacement_plan = plan_text_data_request(
            session, profile, f"{row.prompt}；用户最新修正（必须覆盖旧口径）：{instruction}", history,
            session_id=group.session_id, force_ai=True,
        )
        replacement = replacement_plan["actions"][0] if replacement_plan and replacement_plan.get("actions") else None
        if replacement is not None and replacement.get("action_type") != current_action["action_type"]:
            replacement = None
    else:
        replacement = build_assistant_action(session, profile, row.module, f"{row.prompt}；用户最新修正：{instruction}")
    if replacement is None:
        raise HTTPException(status_code=422, detail="无法根据修正生成完整草稿，请直接编辑字段")
    row.actions_json = json.dumps([{key: value for key, value in replacement.items() if key not in {"payload", "before", "candidates"}}], ensure_ascii=False)
    row.payload_json = json.dumps(replacement.get("payload") or {}, ensure_ascii=False)
    row.before_json = json.dumps(replacement.get("before") or {}, ensure_ascii=False)
    if replacement.get("operation") == "update":
        row.source_snapshot_json = row.before_json
    if replacement_plan is not None:
        row.answer = str(replacement_plan.get("answer") or row.answer)
        if group and group.assistant_message_id:
            assistant_message = session.get(ChatMessage, group.assistant_message_id)
            if assistant_message is not None and assistant_message.session_id == group.session_id:
                assistant_message.content = row.answer
                assistant_message.mode = str(replacement_plan.get("mode") or assistant_message.mode)
                assistant_message.notice = str(replacement_plan.get("notice") or "")
                session.add(assistant_message)
    row.candidates_json = json.dumps(replacement.get("candidates") or [], ensure_ascii=False)
    row.version += 1
    row.edited_by_user = True
    row.status = replacement.get("status") or "draft"
    validate_action_row(session, row)
    session.commit()
    session.refresh(row)
    return action_out_from_row(row, session)


@app.post("/api/assistant/actions/{action_id}/replan", response_model=AssistantActionOut)
def replan_assistant_action(action_id: int, payload: AssistantActionReplan, session: Session = Depends(get_session)) -> AssistantActionOut:
    row = session.get(AssistantActionDraft, action_id)
    if row is None or row.status not in {"draft", "needs_selection", "failed", "expired"}:
        raise HTTPException(status_code=404, detail="动作草稿不存在或已处理")
    if row.version != payload.version:
        raise HTTPException(status_code=409, detail="数据或草稿已变化，请重新预览")
    return replan_assistant_action_row(row, payload.instruction, session)


@app.get("/api/assistant/actions/{action_id}/candidates")
def assistant_action_candidates(action_id: int, session: Session = Depends(get_session)) -> list[dict]:
    row = session.get(AssistantActionDraft, action_id)
    if row is None:
        raise HTTPException(status_code=404, detail="动作草稿不存在")
    return json.loads(row.candidates_json or "[]")


@app.post("/api/assistant/actions/{action_id}/select-candidate", response_model=AssistantActionOut)
def select_assistant_candidate(action_id: int, payload: AssistantCandidateSelect, session: Session = Depends(get_session)) -> AssistantActionOut:
    row = session.get(AssistantActionDraft, action_id)
    if row is None or row.status not in {"needs_selection", "draft"}:
        raise HTTPException(status_code=404, detail="动作草稿不存在或已处理")
    candidates = json.loads(row.candidates_json or "[]")
    selected = next((item for item in candidates if int(item.get("id") or 0) == payload.candidate_id), None)
    if selected is None:
        raise HTTPException(status_code=422, detail="候选记录不属于当前动作")
    action_payload = json.loads(row.payload_json or "{}")
    action_payload["target_id"] = payload.candidate_id
    row.payload_json = json.dumps(action_payload, ensure_ascii=False)
    action = action_from_row(row)
    model_map = {"update_food": FoodItem, "update_meal_log": MealLog, "update_body_log": BodyLog, "update_training_plan": TrainingPlan, "update_workout_log": WorkoutLog}
    target_model = model_map.get(action["action_type"])
    target = session.get(target_model, payload.candidate_id) if target_model else None
    row.before_json = json.dumps(target.model_dump(mode="json") if target else {}, ensure_ascii=False)
    row.source_snapshot_json = row.before_json
    row.status = "draft"
    row.version += 1
    row.updated_at = datetime.utcnow()
    validate_action_row(session, row)
    session.add(row)
    session.commit()
    session.refresh(row)
    return action_out_from_row(row, session)


@app.post("/api/assistant/actions/{action_id}/cancel", response_model=AssistantActionOut)
def cancel_assistant_action(action_id: int, session: Session = Depends(get_session)) -> AssistantActionOut:
    row = session.get(AssistantActionDraft, action_id)
    if row is None or row.status not in {"draft", "needs_selection", "ready", "blocked"}:
        raise HTTPException(status_code=404, detail="动作草稿不存在或已处理")
    row.status = "cancelled"
    row.cancelled_at = datetime.utcnow()
    row.updated_at = datetime.utcnow()
    session.add(row)
    refresh_group_status(session, row.group_id)
    session.commit()
    session.refresh(row)
    return action_out_from_row(row, session)


@app.post("/api/assistant/action-groups/{group_id}/cancel", response_model=AssistantActionGroupOut)
def cancel_assistant_action_group(group_id: str, session: Session = Depends(get_session)) -> AssistantActionGroupOut:
    group = session.get(AssistantActionGroup, group_id)
    if group is None or group.audit_only:
        raise HTTPException(status_code=404, detail="动作组不存在")
    rows = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group_id).order_by(AssistantActionDraft.sequence)).all()
    now = datetime.utcnow()
    for row in rows:
        if row.status in {"draft", "ready", "needs_selection", "failed", "expired"}:
            row.status = "cancelled"
            row.cancelled_at = now
            row.updated_at = now
            session.add(row)
    group.status = "cancelled"
    group.updated_at = now
    session.add(group)
    session.commit()
    session.refresh(group)
    return action_group_out(session, group)


@app.post("/api/assistant/actions/{action_id}/confirm", response_model=AssistantActionConfirmOut)
def confirm_assistant_action(
    action_id: int,
    request: AssistantActionConfirmRequest | None = None,
    session: Session = Depends(get_session),
    *,
    commit: bool = True,
) -> AssistantActionConfirmOut:
    def persist() -> None:
        session.commit() if commit else session.flush()

    row = session.get(AssistantActionDraft, action_id)
    if row is None:
        raise HTTPException(status_code=404, detail="动作草稿不存在")
    if row.status == "confirmed":
        result = json.loads(row.result_json or "{}")
        return AssistantActionConfirmOut(status="confirmed", action_type=action_from_row(row)["action_type"], created_entity_type=str(result.get("entity_type") or ""), created_entity_id=int(result.get("entity_id") or 0), message=str(result.get("message") or "该动作已执行，未重复写入"), module=str(result.get("module") or row.module), group_id=row.group_id)
    if row.status != "draft":
        raise HTTPException(status_code=404, detail="动作草稿不存在或已处理")
    if request and request.version is not None and request.version != row.version:
        raise HTTPException(status_code=409, detail="数据或草稿已变化，请重新预览")
    profile = get_profile(session, row.profile_id)
    group = session.get(AssistantActionGroup, row.group_id)
    if group is None or group.profile_id != profile.id:
        raise HTTPException(status_code=409, detail="会话与动作组关系无效，请重新规划")
    action = action_from_row(row)
    payload = action.get("payload") or {}
    action_type = action["action_type"]
    validation = validate_action_row(session, row)
    if not validation["valid"]:
        raise HTTPException(status_code=422, detail="；".join(validation["warnings"]))

    target_id_for_check = int(payload.get("target_id") or 0)
    if target_id_for_check:
        model_map = {"update_food": FoodItem, "update_meal_log": MealLog, "update_body_log": BodyLog, "update_training_plan": TrainingPlan, "update_workout_log": WorkoutLog}
        target_model = model_map.get(action_type)
        current_target = session.get(target_model, target_id_for_check) if target_model else None
        if current_target is None:
            raise HTTPException(status_code=409, detail="修改目标已不存在，请重新预览")
        if hasattr(current_target, "profile_id") and getattr(current_target, "profile_id") != profile.id:
            raise HTTPException(status_code=403, detail="修改目标不属于当前成员")
        snapshot = json.loads(row.source_snapshot_json or "{}")
        current_snapshot = current_target.model_dump(mode="json")
        if snapshot and any(current_snapshot.get(key) != value for key, value in snapshot.items() if key not in {"updated_at"}):
            row.status = "expired"
            row.result_json = json.dumps({"message": "目标记录在草稿生成后已变化，请重新预览", "module": row.module}, ensure_ascii=False)
            session.add(row)
            persist()
            raise HTTPException(status_code=409, detail="数据或草稿已变化，请重新预览")

    if payload.get("weight_kg") is not None and not 20 <= float(payload["weight_kg"]) <= 400:
        raise HTTPException(status_code=422, detail="体重必须在 20-400 kg 之间")
    if payload.get("amount") is not None and not 0 < float(payload["amount"]) <= 5000:
        raise HTTPException(status_code=422, detail="饮食数量必须在 0-5000 之间")
    if payload.get("duration_minutes") is not None and not 1 <= int(payload["duration_minutes"]) <= 600:
        raise HTTPException(status_code=422, detail="训练时长必须在 1-600 分钟之间")
    if payload.get("calorie_target") is not None and not 800 <= int(payload["calorie_target"]) <= 5000:
        raise HTTPException(status_code=422, detail="热量目标必须在 800-5000 kcal 之间")
    if payload.get("protein_target_g") is not None and not 20 <= int(payload["protein_target_g"]) <= 400:
        raise HTTPException(status_code=422, detail="蛋白目标必须在 20-400 g 之间")

    def finish(entity_type: str, entity_id: int, message: str, result_module: str) -> AssistantActionConfirmOut:
        row.status = "confirmed"
        row.confirmed_at = datetime.utcnow()
        row.updated_at = datetime.utcnow()
        row.result_json = json.dumps({"message": message, "module": result_module, "entity_type": entity_type, "entity_id": entity_id}, ensure_ascii=False)
        session.add(row)
        refresh_group_status(session, row.group_id)
        persist()
        return AssistantActionConfirmOut(status="confirmed", action_type=action_type, created_entity_type=entity_type, created_entity_id=entity_id, message=message, module=result_module, group_id=row.group_id)

    if action_type == "create_food_draft":
        draft = FoodDraft(
            name=str(payload.get("name") or "待确认食材"),
            category=str(payload.get("category") or "待分类"),
            calories_per_100g=float(payload.get("calories_per_100g") or 0),
            protein_per_100g=float(payload.get("protein_per_100g") or 0),
            fat_per_100g=float(payload.get("fat_per_100g") or 0),
            carbs_per_100g=float(payload.get("carbs_per_100g") or 0),
            confidence=float(payload.get("confidence") or 0.45),
            note=str(payload.get("note") or "AI 动作生成，请核对后入库。"),
            data_status=str(payload.get("data_status") or "estimate_pending"),
            estimate_min_kcal=float(payload["estimate_min_kcal"]) if payload.get("estimate_min_kcal") is not None else None,
            estimate_max_kcal=float(payload["estimate_max_kcal"]) if payload.get("estimate_max_kcal") is not None else None,
            estimate_error_percent=float(payload["estimate_error_percent"]) if payload.get("estimate_error_percent") is not None else None,
            estimation_basis=str(payload.get("estimation_basis") or ""),
            raw_energy_value=float(payload["raw_energy_value"]) if payload.get("raw_energy_value") is not None else None,
            raw_energy_unit=str(payload.get("raw_energy_unit") or "kcal"),
            raw_energy_basis_amount=float(payload.get("raw_energy_basis_amount") or 100),
            raw_energy_basis_unit=str(payload.get("raw_energy_basis_unit") or "g"),
        )
        session.add(draft)
        persist()
        session.refresh(draft)
        return finish("food_draft", draft.id or 0, "已生成食材草稿，请在食材库核对营养后确认入库", "foods")

    if action_type == "create_food_item":
        name = str(payload.get("name") or "").strip()
        conflict = find_food_conflict(session, payload)
        resolution = str(payload.get("conflict_resolution") or "")
        existing = session.get(FoodItem, int(conflict.get("existing_food_id") or 0)) if conflict else None
        if existing is not None and resolution == "reuse":
            return finish("food_item", existing.id or 0, f"已复用食材库中的「{existing.name}」，没有覆盖原数据", "foods")
        if existing is not None and resolution not in {"update"}:
            raise HTTPException(status_code=409, detail="已有同名食材，请先选择复用、更新或修改名称后另存")
        allowed = set(FoodCreate.model_fields)
        food_values = {key: value for key, value in payload.items() if key in allowed and value is not None}
        source_kind = str(payload.get("source_kind") or "ai")
        trust_metadata = confirmed_estimate_metadata(payload) if source_kind == "ai" else {
            "estimated": False, "data_status": "manual_verified", "confirmed_at": datetime.utcnow(), "confidence": 1.0,
        }
        food_values.update({
            "name": name, "category": str(payload.get("category") or "待分类"),
            "source": "ai_confirmed_estimate" if source_kind == "ai" else "user_confirmed",
            **trust_metadata,
            "basis_amount": float(payload.get("basis_amount") or 100),
            "basis_unit": str(payload.get("basis_unit") or "g"),
            "media_ids": [int(item) for item in payload.get("media_ids") or []],
        })
        try:
            food_input = FoodCreate(**food_values)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"食材字段校验失败：{exc}") from exc
        if existing is not None and resolution == "update":
            for key, value in food_model_data(food_input).items():
                setattr(existing, key, value)
            existing.updated_at = datetime.utcnow()
            food = existing
        else:
            food = FoodItem(**food_model_data(food_input))
        session.add(food)
        persist()
        session.refresh(food)
        sync_food_basis(session, food, food_input)
        persist()
        message = f"已更新食材库中的「{food.name}」；历史饮食日志保留原营养快照" if existing is not None else f"已保存「{food.name}」到食材库"
        return finish("food_item", food.id or 0, message, "foods")

    if action_type == "create_meal_log":
        food = session.get(FoodItem, int(payload["food_id"])) if payload.get("food_id") else estimate_food_from_name(session, str(payload.get("food_name") or ""))
        dependency_sequence = payload.get("food_action_sequence")
        if (food is None or not food.is_active) and dependency_sequence is not None:
            dependency = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == row.group_id, AssistantActionDraft.sequence == int(dependency_sequence))).first()
            dependency_result = json.loads(dependency.result_json or "{}") if dependency and dependency.status == "confirmed" else {}
            if dependency_result.get("entity_type") == "food_item":
                food = session.get(FoodItem, int(dependency_result.get("entity_id") or 0))
        amount = float(payload.get("amount") or payload.get("grams") or 100)
        unit = str(payload.get("amount_unit") or "g")
        actual_weight_g = payload.get("actual_weight_g")
        if food is not None and food.is_active:
            nutrition, weight_g, volume_ml = nutrition_for_amount(session, food, amount, unit, float(actual_weight_g) if actual_weight_g else None)
            food_name = food.name
            food_id = food.id
        elif float(payload.get("calories_estimate") or 0) > 0:
            nutrition = empty_nutrition()
            nutrition.update({
                "calories": float(payload.get("calories_estimate") or 0),
                "protein_g": float(payload.get("protein_g") or 0),
                "fat_g": float(payload.get("fat_g") or 0),
                "carbs_g": float(payload.get("carbs_g") or 0),
                "fiber_g": float(payload.get("fiber_g") or 0),
                "sugar_g": float(payload.get("sugar_g") or 0),
                "sodium_mg": float(payload.get("sodium_mg") or 0),
                "potassium_mg": float(payload.get("potassium_mg") or 0),
                "calcium_mg": float(payload.get("calcium_mg") or 0),
                "iron_mg": float(payload.get("iron_mg") or 0),
                "vitamin_a_mcg": float(payload.get("vitamin_a_mcg") or 0),
                "vitamin_c_mg": float(payload.get("vitamin_c_mg") or 0),
                "vitamin_d_mcg": float(payload.get("vitamin_d_mcg") or 0),
                "vitamin_b12_mcg": float(payload.get("vitamin_b12_mcg") or 0),
            })
            weight_g = float(payload.get("grams") or amount) if unit != "ml" else float(payload.get("grams") or 0) or None
            volume_ml = amount if unit == "ml" else None
            food_name = str(payload.get("food_name") or "待确认食物")
            food_id = None
        else:
            raise HTTPException(status_code=422, detail="未匹配到可信食材，也没有可用的营养估算；尚未执行")
        log = MealLog(
            profile_id=profile.id,
            food_id=food_id,
            meal_date=date.fromisoformat(str(payload.get("meal_date") or date.today())),
            meal_type=str(payload.get("meal_type") or "加餐"),
            food_name=food_name,
            grams=weight_g or amount,
            amount=amount,
            amount_unit=unit,
            actual_weight_g=weight_g,
            actual_volume_ml=volume_ml,
            media_ids_json=json.dumps(payload.get("media_ids") or [], ensure_ascii=False),
            source=str(payload.get("source") or "ai_confirmed"),
            **nutrition,
        )
        session.add(log)
        persist()
        session.refresh(log)
        return finish("meal_log", log.id or 0, "已写入饮食日志", "meals")

    if action_type == "create_body_log":
        body_payload = BodyLogCreate(
            profile_id=profile.id,
            log_date=date.fromisoformat(str(payload.get("log_date") or date.today())),
            weight_kg=float(payload["weight_kg"]),
            waist_cm=float(payload["waist_cm"]) if payload.get("waist_cm") is not None else None,
            bmi=float(payload["bmi"]) if payload.get("bmi") is not None else None,
            body_fat_percent=float(payload["body_fat_percent"]) if payload.get("body_fat_percent") is not None else None,
            muscle_kg=float(payload["muscle_kg"]) if payload.get("muscle_kg") is not None else None,
            muscle_rate_percent=float(payload["muscle_rate_percent"]) if payload.get("muscle_rate_percent") is not None else None,
            water_percent=float(payload["water_percent"]) if payload.get("water_percent") is not None else None,
            basal_metabolism=float(payload["basal_metabolism"]) if payload.get("basal_metabolism") is not None else None,
            visceral_fat=float(payload["visceral_fat"]) if payload.get("visceral_fat") is not None else None,
            bone_mass_kg=float(payload["bone_mass_kg"]) if payload.get("bone_mass_kg") is not None else None,
            protein_percent=float(payload["protein_percent"]) if payload.get("protein_percent") is not None else None,
            body_age=float(payload["body_age"]) if payload.get("body_age") is not None else None,
            source="ai_confirmed",
            note=str(payload.get("note") or ""),
            resolution=payload.get("resolution"),
        )
        saved = save_body_payload(session, profile, body_payload, commit=commit)
        if saved["status"] == "needs_resolution":
            raise HTTPException(status_code=409, detail="同日已有不同身体数据，请先选择替换主记录或保留为另一条")
        record = saved.get("record") or {}
        message = "重复记录已跳过" if saved["status"] == "duplicate_skipped" else "已写入身体数据"
        return finish("body_log", int(record.get("id") or 0), message, "trend")

    if action_type == "create_training_plan":
        plan = TrainingPlan(
            profile_id=profile.id,
            name=str(payload.get("name") or "AI 训练计划"),
            weekday=str(payload.get("weekday") or "周一/周三/周五"),
            goal=str(payload.get("goal") or "力量训练"),
            note=str(payload.get("note") or ""),
            active=bool(payload.get("active", True)),
        )
        session.add(plan)
        persist()
        session.refresh(plan)
        for index, exercise in enumerate(payload.get("exercises") or []):
            session.add(TrainingPlanExercise(plan_id=plan.id or 0, name=str(exercise.get("name") or "待细化训练动作"), sets=int(exercise.get("sets") or 3), reps=str(exercise.get("reps") or "8-12"), intensity=str(exercise.get("intensity") or "中等"), note=str(exercise.get("note") or ""), sort_order=int(exercise.get("sort_order") or index)))
        persist()
        return finish("training_plan", plan.id or 0, "已新增训练计划", "training")

    if action_type == "create_workout_log":
        energy = estimate_workout_energy(
            profile.current_weight_kg,
            str(payload.get("workout_type") or "训练"),
            int(payload.get("duration_minutes") or 30),
            str(payload.get("intensity") or "中等"),
        )
        log = WorkoutLog(
            profile_id=profile.id,
            log_date=date.fromisoformat(str(payload.get("log_date") or date.today())),
            workout_type=str(payload.get("workout_type") or "训练"),
            duration_minutes=int(payload.get("duration_minutes") or 30),
            intensity=str(payload.get("intensity") or "中等"),
            estimated_calories_kcal=float(payload.get("estimated_calories_kcal") or energy["estimated_calories_kcal"]),
            estimate_min_kcal=float(payload.get("estimate_min_kcal") or energy["estimate_min_kcal"]),
            estimate_max_kcal=float(payload.get("estimate_max_kcal") or energy["estimate_max_kcal"]),
            estimation_basis=str(payload.get("estimation_basis") or energy["estimation_basis"]),
            completed=bool(payload.get("completed", True)),
            note=str(payload.get("note") or ""),
        )
        session.add(log)
        persist()
        session.refresh(log)
        return finish("workout_log", log.id or 0, f"已写入训练记录，估算消耗约 {log.estimated_calories_kcal:g} kcal（不增加饮食额度）", "training")

    target_id = int(payload.get("target_id") or 0)
    if action_type.startswith("update_") and not target_id and action_type != "update_profile":
        raise HTTPException(status_code=422, detail="修改动作缺少明确目标，请先选择候选记录")

    if action_type == "update_food":
        food = session.get(FoodItem, target_id)
        if food is None or not food.is_active:
            raise HTTPException(status_code=409, detail="目标食材已不存在或已停用，请重新生成动作")
        allowed = {"name", "category", "calories_per_100g", "protein_per_100g", "fat_per_100g", "carbs_per_100g", "fiber_per_100g"}
        for key in allowed:
            if key in payload:
                setattr(food, key, payload[key])
        food.updated_at = datetime.utcnow()
        session.add(food)
        persist()
        return finish("food_item", food.id or 0, f"已更新食材 {food.name}", "foods")

    if action_type == "update_meal_log":
        log = session.get(MealLog, target_id)
        if log is None or log.profile_id != profile.id:
            raise HTTPException(status_code=409, detail="目标饮食记录已变化，请重新生成动作")
        amount = float(payload.get("amount") or log.amount or log.grams)
        unit = str(payload.get("amount_unit") or log.amount_unit or "g")
        food = session.get(FoodItem, log.food_id) if log.food_id else estimate_food_from_name(session, log.food_name)
        if food is None:
            raise HTTPException(status_code=422, detail="原饮食记录没有可重新计算的食材")
        nutrition, weight_g, volume_ml = nutrition_for_amount(session, food, amount, unit, None)
        log.amount, log.amount_unit, log.grams = amount, unit, weight_g or amount
        log.actual_weight_g, log.actual_volume_ml = weight_g, volume_ml
        for key, value in nutrition.items():
            setattr(log, key, value)
        if payload.get("meal_date"): log.meal_date = date.fromisoformat(str(payload["meal_date"]))
        if payload.get("meal_type"): log.meal_type = str(payload["meal_type"])
        session.add(log)
        persist()
        return finish("meal_log", log.id or 0, "已更新饮食记录", "meals")

    if action_type == "update_body_log":
        log = session.get(BodyLog, target_id)
        if log is None or log.profile_id != profile.id:
            raise HTTPException(status_code=409, detail="目标身体记录已变化，请重新生成动作")
        old_date = log.log_date
        was_primary = log.is_daily_primary
        for key in [*BODY_METRIC_FIELDS, "sleep_hours", "mood", "note"]:
            if key in payload: setattr(log, key, payload[key])
        if payload.get("log_date"): log.log_date = date.fromisoformat(str(payload["log_date"]))
        session.add(log)
        session.flush()
        choose_and_mark_daily_primary(session, profile.id or 0, old_date)
        choose_and_mark_daily_primary(session, profile.id or 0, log.log_date, log.id if was_primary else None)
        refresh_profile_from_latest_body(session, profile)
        persist()
        return finish("body_log", log.id or 0, "已更新身体数据", "trend")

    if action_type == "update_training_plan":
        plan = session.get(TrainingPlan, target_id)
        if plan is None or plan.profile_id != profile.id:
            raise HTTPException(status_code=409, detail="目标训练计划已变化，请重新生成动作")
        for key in ["name", "weekday", "goal", "note", "active"]:
            if key in payload: setattr(plan, key, payload[key])
        plan.updated_at = datetime.utcnow()
        session.add(plan)
        persist()
        return finish("training_plan", plan.id or 0, "已更新训练计划", "training")

    if action_type == "update_workout_log":
        log = session.get(WorkoutLog, target_id)
        if log is None or log.profile_id != profile.id:
            raise HTTPException(status_code=409, detail="目标训练记录已变化，请重新生成动作")
        for key in ["workout_type", "duration_minutes", "intensity", "completed", "note"]:
            if key in payload: setattr(log, key, payload[key])
        if payload.get("log_date"): log.log_date = date.fromisoformat(str(payload["log_date"]))
        session.add(log)
        persist()
        return finish("workout_log", log.id or 0, "已更新训练记录", "training")

    if action_type == "update_profile":
        allowed = {"calorie_target", "protein_target_g", "calorie_target_manual", "protein_target_manual", "activity_level", "deficit_level", "restrictions"}
        for key in allowed:
            if key in payload: setattr(profile, key, payload[key])
        profile.updated_at = datetime.utcnow()
        session.add(profile)
        persist()
        return finish("profile", profile.id or 0, "已更新个人目标设置", "settings")

    raise HTTPException(status_code=422, detail="不支持的动作类型")


@app.post("/api/assistant/action-groups/{group_id}/confirm", response_model=AssistantActionGroupOut)
def confirm_assistant_action_group(group_id: str, request: AssistantActionGroupConfirmRequest | None = None, session: Session = Depends(get_session)) -> AssistantActionGroupOut:
    group = session.get(AssistantActionGroup, group_id)
    if group is None or group.audit_only:
        raise HTTPException(status_code=404, detail="动作组不存在或仅供审计")
    rows = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group_id).order_by(AssistantActionDraft.sequence)).all()
    if not rows:
        raise HTTPException(status_code=404, detail="动作组不存在")
    draft_rows = [row for row in rows if row.status == "draft"]
    for row in draft_rows:
        expected = request.versions.get(str(row.id)) if request else None
        if expected is not None and expected != row.version:
            raise HTTPException(status_code=409, detail=f"动作 {row.sequence + 1} 版本已变化；整批尚未保存")
        validation = validate_action_row(session, row)
        if not validation["valid"]:
            raise HTTPException(status_code=422, detail=f"动作 {row.sequence + 1} 校验失败：{'；'.join(validation['warnings'])}；整批尚未保存")

    # Preflight body conflicts before executing any action.
    proposed_by_day: dict[date, list[tuple]] = {}
    for row in draft_rows:
        action = action_from_row(row)
        if action.get("action_type") != "create_body_log":
            continue
        payload = action.get("payload") or {}
        target_date = date.fromisoformat(str(payload.get("log_date") or date.today()))
        values = {field: (float(payload[field]) if payload.get(field) is not None else None) for field in BODY_METRIC_FIELDS}
        signature = body_signature(values)
        existing = body_rows_for_day(session, group.profile_id or 0, target_date)
        differs = existing and all(body_signature(item) != signature for item in existing)
        prior_differs = proposed_by_day.get(target_date) and signature not in proposed_by_day[target_date]
        if (differs or prior_differs) and payload.get("resolution") not in {"replace_primary", "keep_separate"}:
            raise HTTPException(status_code=409, detail=f"{target_date} 已有不同身体数据；整批尚未保存，请先选择替换主记录或保留为另一条")
        proposed_by_day.setdefault(target_date, []).append(signature)
    try:
        for row in draft_rows:
            expected = request.versions.get(str(row.id)) if request else None
            confirm_assistant_action(row.id or 0, AssistantActionConfirmRequest(version=expected), session, commit=False)
        refresh_group_status(session, group_id)
        session.commit()
    except HTTPException as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail=f"{exc.detail}；整批已回滚，未保留任何部分结果") from exc
    except Exception as exc:  # noqa: BLE001
        session.rollback()
        raise HTTPException(status_code=500, detail="批量保存失败；整批已回滚") from exc
    refreshed = session.exec(select(AssistantActionDraft).where(AssistantActionDraft.group_id == group_id).order_by(AssistantActionDraft.sequence)).all()
    session.refresh(group)
    return AssistantActionGroupOut(group_id=group_id, actions=[action_out_from_row(row, session) for row in refreshed], confirmed=len(draft_rows), failed=0, status=group.status, origin=group.origin, planner_mode=group.planner_mode, assistant_message_id=group.assistant_message_id, turn_id=group.turn_id)


@app.post("/api/assistant", response_model=AssistantResponse)
def global_assistant(payload: AssistantRequest, session: Session = Depends(get_session)) -> AssistantResponse:
    profile = get_profile(session, payload.profile_id)
    chat_session = get_or_create_chat_session(session, profile, payload.session_id, payload.prompt)
    saved_draft = session.exec(select(ModuleDraft).where(ModuleDraft.profile_id == profile.id, ModuleDraft.module == payload.module)).first()
    saved_payload = json.loads(saved_draft.payload_json or "{}") if saved_draft else {}
    draft_text = module_draft_summary(payload.module, saved_payload)
    history_rows = session.exec(
        select(ChatMessage).where(ChatMessage.session_id == chat_session.id).order_by(ChatMessage.created_at)
    ).all()
    history = [{"role": row.role, "content": row.content} for row in history_rows]
    turn_plan = plan_text_data_request(
        session, profile, payload.prompt, history, session_id=chat_session.id,
    )
    if turn_plan is None:
        answer, mode, notice = chat_with_ai_result(
            session,
            payload.prompt,
            context_snapshot(session, profile_id=profile.id, session_id=chat_session.id) + f"\n{draft_text}",
            history,
        )
    else:
        answer, mode, notice = turn_plan["answer"], turn_plan["mode"], turn_plan["notice"]
    turn_id = uuid.uuid4().hex
    user_msg = ChatMessage(session_id=chat_session.id or 0, role="user", content=payload.prompt, turn_id=turn_id)
    assistant_msg = ChatMessage(session_id=chat_session.id or 0, role="assistant", content=answer, mode=mode, notice=notice, turn_id=turn_id)
    session.add(user_msg)
    session.add(assistant_msg)
    session.commit()
    session.refresh(user_msg)
    session.refresh(assistant_msg)
    planned_actions = store_assistant_actions(
        session, profile, payload.module, payload.prompt, answer, session_id=chat_session.id,
        user_message_id=user_msg.id, assistant_message_id=assistant_msg.id, turn_id=turn_id, origin="global",
        structured_actions=turn_plan["actions"] if turn_plan is not None else None,
        allow_ai_fallback=False,
    )
    actions = [action.model_dump(mode="json") for action in planned_actions]
    return AssistantResponse(id=planned_actions[0].id if planned_actions else 0, session_id=chat_session.id or 0, answer=answer, actions=actions, mode=mode, notice=notice)


@app.get("/api/trends/analysis", response_model=TrendAnalysisOut)
def read_trend_analysis(
    days: int = 30,
    profile_id: int | None = None,
    session: Session = Depends(get_session),
) -> TrendAnalysisOut:
    if days not in {7, 30, 90}:
        raise HTTPException(status_code=400, detail="days 只支持 7、30 或 90")
    profile = get_profile(session, profile_id)
    return TrendAnalysisOut(**trend_analysis(session, profile, days))


@app.post("/api/trends/analysis/ai", response_model=TrendAIResponse)
def ai_trend_analysis(payload: TrendAIRequest, session: Session = Depends(get_session)) -> TrendAIResponse:
    if payload.days not in {7, 30, 90}:
        raise HTTPException(status_code=400, detail="days 只支持 7、30 或 90")
    profile = get_profile(session, payload.profile_id)
    analysis = trend_analysis(session, profile, payload.days)
    answer, mode, notice = chat_with_ai_result(
        session,
        "用一句结论和最多三条建议解读这份趋势分析；不要复述全部数据，也不要给医学诊断。",
        json.dumps(analysis, ensure_ascii=False),
        [],
    )
    return TrendAIResponse(answer=answer, mode=mode, notice=notice)


@app.post("/api/training/suggest")
def suggest_training(profile_id: int | None = None, session: Session = Depends(get_session)) -> dict:
    profile = get_profile(session, profile_id)
    restrictions = profile.restrictions.strip()
    exercises = [
        {"name": "深蹲或腿举", "sets": 3, "reps": "8-12", "intensity": "中等", "note": "保留2次余力", "sort_order": 0},
        {"name": "俯卧撑或卧推", "sets": 3, "reps": "8-12", "intensity": "中等", "note": "动作稳定优先", "sort_order": 1},
        {"name": "划船", "sets": 3, "reps": "10-12", "intensity": "中等", "note": "肩胛控制", "sort_order": 2},
        {"name": "快走", "sets": 1, "reps": "30-45分钟", "intensity": "轻中等", "note": "能说话但微喘", "sort_order": 3},
    ]
    note = "根据当前目标、近期记录生成；保存前请调整训练日和动作。"
    if restrictions:
        note += f" 已读取限制：{restrictions}，疼痛动作应替换并咨询专业人士。"
    return {"name": "AI 减脂训练建议", "weekday": "周一/周三/周五", "goal": "力量优先 + 低冲击有氧", "note": note, "exercises": exercises, "estimated": True}


@app.get("/api/recycle", response_model=list[RecycleOut])
def list_recycle(session: Session = Depends(get_session)) -> list[RecycleEntry]:
    return session.exec(select(RecycleEntry).where(RecycleEntry.status == "recycled").order_by(RecycleEntry.created_at.desc())).all()


@app.post("/api/recycle/{entry_id}/restore")
def restore_recycle(entry_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    entry = session.get(RecycleEntry, entry_id)
    if entry is None or entry.status != "recycled":
        raise HTTPException(status_code=404, detail="回收项不存在")
    payload = json.loads(entry.payload_json or "{}")
    if entry.entity_type == "food":
        food = session.get(FoodItem, int(entry.entity_id))
        if food:
            food.is_active = True
            food.updated_at = datetime.utcnow()
            session.add(food)
        else:
            data = {key: value for key, value in payload.items() if key in FoodItem.model_fields and key not in {"id", "updated_at"}}
            session.add(FoodItem(**data))
    elif entry.entity_type == "media":
        asset = session.get(MediaAsset, int(entry.entity_id))
        if asset:
            asset.deleted_at = None
            session.add(asset)
    elif entry.entity_type == "meal":
        if session.get(MealLog, int(entry.entity_id)):
            raise HTTPException(status_code=409, detail="该饮食记录已存在")
        session.add(MealLog.model_validate(payload))
    elif entry.entity_type == "body":
        if session.get(BodyLog, int(entry.entity_id)):
            raise HTTPException(status_code=409, detail="该身体记录已存在")
        row = BodyLog.model_validate(payload)
        row.is_daily_primary = False
        session.add(row)
        session.flush()
        choose_and_mark_daily_primary(session, row.profile_id or 0, row.log_date, row.id if payload.get("is_daily_primary") else None)
        refresh_profile_from_latest_body(session, get_profile(session, row.profile_id))
    else:
        raise HTTPException(status_code=400, detail="成员删除请从删除前快照恢复，避免只恢复半套关联数据")
    entry.status = "restored"
    entry.restored_at = datetime.utcnow()
    session.add(entry)
    session.commit()
    return {"status": "restored"}


@app.delete("/api/media/{media_id}")
def recycle_media(media_id: int, session: Session = Depends(get_session)) -> dict[str, str]:
    asset = session.get(MediaAsset, media_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="照片不存在")
    create_registered_snapshot(session, "before-media-delete")
    session.add(RecycleEntry(profile_id=asset.profile_id, entity_type="media", entity_id=str(asset.id), label=asset.original_name, payload_json=json.dumps(asset.model_dump(mode="json"), ensure_ascii=False)))
    asset.deleted_at = datetime.utcnow()
    session.add(asset)
    session.commit()
    return {"status": "recycled"}


@app.get("/api/backups", response_model=list[BackupOut])
def list_backups(session: Session = Depends(get_session)) -> list[BackupSnapshot]:
    return session.exec(select(BackupSnapshot).order_by(BackupSnapshot.created_at.desc())).all()


@app.post("/api/backups")
def create_backup(kind: str = "data", session: Session = Depends(get_session)) -> dict:
    if kind == "source":
        row = register_snapshot(session, create_source_snapshot(), "source", "manual")
    else:
        row = create_registered_snapshot(session, "manual")
    return {"id": row.id, "kind": row.kind, "size_bytes": row.size_bytes, "download_url": f"/api/backups/{row.id}/download"}


@app.get("/api/backups/{backup_id}/download")
def download_backup(backup_id: int, session: Session = Depends(get_session)):
    row = session.get(BackupSnapshot, backup_id)
    if row is None or not (ROOT / row.archive_path).exists():
        raise HTTPException(status_code=404, detail="备份不存在")
    return FileResponse(ROOT / row.archive_path, media_type="application/zip", filename=Path(row.archive_path).name)


@app.post("/api/export")
def export_data(session: Session = Depends(get_session)) -> dict:
    archive = create_data_archive("export")
    row = register_snapshot(session, archive, "export", "manual")
    return {"id": row.id, "download_url": f"/api/backups/{row.id}/download", "checksum": row.checksum, "size_bytes": row.size_bytes}


@app.post("/api/import")
def import_data(file: UploadFile = File(...), session: Session = Depends(get_session)) -> dict:
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="请选择减脂 App 导出的 ZIP 数据包")
    incoming = DATA_DIR / "vault" / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    path = incoming / f"{uuid.uuid4().hex}.zip"
    with path.open("wb") as target:
        shutil.copyfileobj(file.file, target)
    try:
        create_registered_snapshot(session, "before-import")
        staged = stage_import(path)
        imported = merge_staged_import(staged)
    except (ValueError, OSError) as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    session.expire_all()
    return {"status": "merged", "message": f"数据包已校验并按同名成员合并，共导入 {sum(imported.values())} 条记录；导入前快照已保留。", "recovered_path": str(staged.relative_to(ROOT)).replace("\\", "/"), "counts": imported}


# The portable release ships a prebuilt Vite frontend. Keep this mount last so
# that API and upload routes above always take precedence.
FRONTEND_DIST = ROOT / "dist"
if (FRONTEND_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
