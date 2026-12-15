import React, { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import FoodActionCard, { type AssistantAction } from './FoodActionCard';
import {
  Activity,
  Archive,
  BookOpen,
  Bot,
  CalendarDays,
  Camera,
  Check,
  Flame,
  Dumbbell,
  Download,
  FolderOpen,
  HeartPulse,
  Home,
  Info,
  LineChart,
  Menu,
  MessageSquareText,
  Plus,
  Package,
  Pencil,
  Save,
  Search,
  ShieldCheck,
  Sparkles,
  Settings,
  Settings2,
  Target,
  TrendingDown,
  Trash2,
  Upload,
  Utensils,
  X
} from 'lucide-react';

const MarkdownContent = lazy(() => import('./MarkdownContent'));
const TrendChart = lazy(() => import('./TrendChart'));

type Summary = {
  profile_id: number;
  profile_name: string;
  date: string;
  maintenance_calories: number;
  bmr: number;
  calorie_target: number;
  protein_target_g: number;
  calories: number;
  protein_g: number;
  fat_g: number;
  carbs_g: number;
  fiber_g: number;
  sugar_g: number;
  added_sugar_g: number;
  water_ml: number;
  sodium_mg: number;
  potassium_mg: number;
  calcium_mg: number;
  iron_mg: number;
  magnesium_mg: number;
  zinc_mg: number;
  selenium_mcg: number;
  iodine_mcg: number;
  phosphorus_mg: number;
  vitamin_a_mcg: number;
  vitamin_b1_mg: number;
  vitamin_b2_mg: number;
  vitamin_b3_mg: number;
  vitamin_b5_mg: number;
  vitamin_b6_mg: number;
  biotin_mcg: number;
  folate_mcg: number;
  vitamin_c_mg: number;
  vitamin_d_mcg: number;
  vitamin_e_mg: number;
  vitamin_k_mcg: number;
  vitamin_b12_mcg: number;
  linoleic_acid_g: number;
  alpha_linolenic_acid_g: number;
  epa_dha_mg: number;
  drinking_water_ml: number;
  nutrient_targets: Record<string, number>;
  target_basis: string;
  fiber_target_g: number;
  carbs_advice: string;
  micronutrient_advice: string;
  remaining_calories: number;
  protein_remaining_g: number;
  weight_7d_avg: number | null;
  trend_note: string;
  latest_body: BodyLog | null;
};

type Profile = {
  id: number;
  name: string;
  normalized_name?: string;
  storage_key?: string;
  sex: string;
  age: number;
  height_cm: number;
  current_weight_kg: number;
  target_weight_kg: number;
  activity_level: string;
  calorie_target: number;
  protein_target_g: number;
  calorie_target_manual: boolean;
  protein_target_manual: boolean;
  deficit_level: string;
  restrictions: string;
};

type MealDraft = {
  id: number;
  photo_id: number | null;
  matched_food_id?: number | null;
  media_ids_json?: string;
  meal_date: string;
  meal_type: string;
  food_name: string;
  grams_estimate: number;
  grams_min: number;
  grams_max: number;
  amount_estimate?: number;
  amount_min?: number;
  amount_max?: number;
  amount_unit?: 'g' | 'ml';
  estimation_basis?: string;
  reference_detected?: boolean;
  confidence: number;
  calories: number;
  protein_g: number;
  fat_g: number;
  carbs_g: number;
  fiber_g: number;
  sugar_g: number;
  added_sugar_g: number;
  water_ml: number;
  sodium_mg: number;
  potassium_mg: number;
  calcium_mg: number;
  iron_mg: number;
  magnesium_mg: number;
  zinc_mg: number;
  selenium_mcg: number;
  iodine_mcg: number;
  phosphorus_mg: number;
  vitamin_a_mcg: number;
  vitamin_b1_mg: number;
  vitamin_b2_mg: number;
  vitamin_b3_mg: number;
  vitamin_b5_mg: number;
  vitamin_b6_mg: number;
  biotin_mcg: number;
  folate_mcg: number;
  vitamin_c_mg: number;
  vitamin_d_mcg: number;
  vitamin_e_mg: number;
  vitamin_k_mcg: number;
  vitamin_b12_mcg: number;
  linoleic_acid_g: number;
  alpha_linolenic_acid_g: number;
  epa_dha_mg: number;
  advice: string;
  estimated: boolean;
  status: string;
};

type MealLog = {
  id: number;
  meal_date: string;
  meal_type: string;
  food_name: string;
  grams: number;
  amount?: number | null;
  amount_unit?: 'g' | 'ml' | 'serving';
  actual_weight_g?: number | null;
  actual_volume_ml?: number | null;
  media_ids_json?: string;
  calories: number;
  protein_g: number;
  fat_g: number;
  carbs_g: number;
  fiber_g: number;
  sugar_g: number;
  added_sugar_g: number;
  water_ml: number;
  sodium_mg: number;
  potassium_mg: number;
  calcium_mg: number;
  iron_mg: number;
  magnesium_mg: number;
  zinc_mg: number;
  selenium_mcg: number;
  iodine_mcg: number;
  phosphorus_mg: number;
  vitamin_a_mcg: number;
  vitamin_b1_mg: number;
  vitamin_b2_mg: number;
  vitamin_b3_mg: number;
  vitamin_b5_mg: number;
  vitamin_b6_mg: number;
  biotin_mcg: number;
  folate_mcg: number;
  vitamin_c_mg: number;
  vitamin_d_mcg: number;
  vitamin_e_mg: number;
  vitamin_k_mcg: number;
  vitamin_b12_mcg: number;
  linoleic_acid_g: number;
  alpha_linolenic_acid_g: number;
  epa_dha_mg: number;
  source: string;
};

type WorkoutLog = {
  id: number;
  profile_id: number | null;
  plan_id: number | null;
  log_date: string;
  workout_type: string;
  duration_minutes: number;
  intensity: string;
  estimated_calories_kcal: number | null;
  estimate_min_kcal: number | null;
  estimate_max_kcal: number | null;
  estimation_basis: string;
  completed: boolean;
  note: string;
};

type TrainingPlanExercise = {
  id?: number | null;
  name: string;
  sets: number;
  reps: string;
  intensity: string;
  note: string;
  sort_order: number;
};

type TrainingPlan = {
  id: number;
  profile_id: number | null;
  name: string;
  weekday: string;
  goal: string;
  note: string;
  active: boolean;
  exercises: TrainingPlanExercise[];
};

type BodyLog = {
  id: number;
  log_date: string;
  weight_kg: number;
  waist_cm?: number;
  bmi?: number;
  body_fat_percent?: number;
  muscle_kg?: number;
  muscle_rate_percent?: number;
  water_percent?: number;
  basal_metabolism?: number;
  visceral_fat?: number;
  bone_mass_kg?: number;
  protein_percent?: number;
  body_age?: number;
  source?: string;
  note?: string;
  is_daily_primary?: boolean;
  is_duplicate?: boolean;
};

type ScaleDraft = {
  id: number;
  photo_id: number | null;
  log_date: string;
  weight_kg: number | null;
  bmi: number | null;
  body_fat_percent: number | null;
  muscle_kg: number | null;
  muscle_rate_percent: number | null;
  water_percent: number | null;
  basal_metabolism: number | null;
  visceral_fat: number | null;
  bone_mass_kg: number | null;
  protein_percent: number | null;
  body_age: number | null;
  confidence: number;
  note: string;
  extra_json: string;
  status: string;
  recognition_mode: 'ai' | 'local' | 'failed' | 'unknown';
  recognition_warning: string;
  recognition_duration_ms: number;
};

type CalendarDay = {
  date: string;
  calories: number;
  protein_g: number;
  calorie_target: number;
  protein_target_g: number;
  meals_count: number;
  workouts_count: number;
  body_count: number;
  meal_drafts_count: number;
  scale_drafts_count: number;
  weight_kg: number | null;
  body_fat_percent: number | null;
  has_photo: boolean;
};

type ChatMessage = {
  id?: number;
  role: 'user' | 'assistant';
  content: string;
  turn_id?: string;
  attachments?: Array<{ name: string; url: string; mime_type: string }>;
  mode?: 'ai' | 'local';
  notice?: string;
};

type FoodItem = {
  id: number;
  name: string;
  aliases: string;
  brand: string;
  spec: string;
  barcode: string;
  category: string;
  tags: string;
  ingredients_text: string;
  nutrition_text: string;
  serving_size_g: number | null;
  calories_per_100g: number;
  protein_per_100g: number;
  fat_per_100g: number;
  carbs_per_100g: number;
  fiber_per_100g: number;
  sugar_per_100g: number;
  added_sugar_per_100g: number;
  water_ml_per_100g: number;
  sodium_mg_per_100g: number;
  potassium_mg_per_100g: number;
  calcium_mg_per_100g: number;
  iron_mg_per_100g: number;
  magnesium_mg_per_100g: number;
  zinc_mg_per_100g: number;
  selenium_mcg_per_100g: number;
  iodine_mcg_per_100g: number;
  phosphorus_mg_per_100g: number;
  vitamin_a_mcg_per_100g: number;
  vitamin_b1_mg_per_100g: number;
  vitamin_b2_mg_per_100g: number;
  vitamin_b3_mg_per_100g: number;
  vitamin_b5_mg_per_100g: number;
  vitamin_b6_mg_per_100g: number;
  biotin_mcg_per_100g: number;
  folate_mcg_per_100g: number;
  vitamin_c_mg_per_100g: number;
  vitamin_d_mcg_per_100g: number;
  vitamin_e_mg_per_100g: number;
  vitamin_k_mcg_per_100g: number;
  vitamin_b12_mcg_per_100g: number;
  linoleic_acid_g_per_100g: number;
  alpha_linolenic_acid_g_per_100g: number;
  epa_dha_mg_per_100g: number;
  source_images_json: string;
  confidence: number;
  is_active: boolean;
  source: string;
  estimated: boolean;
  data_status: string;
  estimate_min_kcal: number | null;
  estimate_max_kcal: number | null;
  estimate_error_percent: number | null;
  estimation_basis: string;
  confirmed_at: string | null;
  raw_energy_value: number | null;
  raw_energy_unit: string;
  raw_energy_basis_amount: number;
  raw_energy_basis_unit: string;
  preparation_state: 'raw' | 'cooked' | 'as_sold';
  cooking_method: string;
  cooking_assumptions: string;
  yield_rate: number | null;
  yield_min: number | null;
  yield_max: number | null;
  fat_retention_rate: number | null;
  calculation_basis: string;
  raw_nutrition_json: string;
  updated_at?: string | null;
  basis_amount: number;
  basis_unit: 'g' | 'ml' | 'serving';
  density_g_per_ml: number | null;
  serving_volume_ml: number | null;
  media_ids: number[];
  media_urls: string[];
};

type FoodDraft = Omit<FoodItem, 'id' | 'source_images_json' | 'is_active' | 'source' | 'estimated' | 'updated_at'> & {
  id: number;
  photo_ids_json: string;
  media_ids_json?: string;
  note: string;
  status: string;
};

type FoodForm = Omit<FoodItem, 'id' | 'updated_at'>;

const emptyFoodForm: FoodForm = {
  name: '',
  aliases: '',
  brand: '',
  spec: '',
  barcode: '',
  category: '待分类',
  tags: '',
  ingredients_text: '',
  nutrition_text: '',
  serving_size_g: null,
  calories_per_100g: 0,
  protein_per_100g: 0,
  fat_per_100g: 0,
  carbs_per_100g: 0,
  fiber_per_100g: 0,
  sugar_per_100g: 0,
  added_sugar_per_100g: 0,
  water_ml_per_100g: 0,
  sodium_mg_per_100g: 0,
  potassium_mg_per_100g: 0,
  calcium_mg_per_100g: 0,
  iron_mg_per_100g: 0,
  magnesium_mg_per_100g: 0,
  zinc_mg_per_100g: 0,
  selenium_mcg_per_100g: 0,
  iodine_mcg_per_100g: 0,
  phosphorus_mg_per_100g: 0,
  vitamin_a_mcg_per_100g: 0,
  vitamin_b1_mg_per_100g: 0,
  vitamin_b2_mg_per_100g: 0,
  vitamin_b3_mg_per_100g: 0,
  vitamin_b5_mg_per_100g: 0,
  vitamin_b6_mg_per_100g: 0,
  biotin_mcg_per_100g: 0,
  folate_mcg_per_100g: 0,
  vitamin_c_mg_per_100g: 0,
  vitamin_d_mcg_per_100g: 0,
  vitamin_e_mg_per_100g: 0,
  vitamin_k_mcg_per_100g: 0,
  vitamin_b12_mcg_per_100g: 0,
  linoleic_acid_g_per_100g: 0,
  alpha_linolenic_acid_g_per_100g: 0,
  epa_dha_mg_per_100g: 0,
  source_images_json: '[]',
  confidence: 1,
  is_active: true,
  source: 'custom',
  estimated: false
  ,basis_amount: 100
  ,basis_unit: 'g'
  ,density_g_per_ml: null
  ,serving_volume_ml: null
  ,media_ids: []
  ,media_urls: []
  ,data_status: 'manual_verified'
  ,estimate_min_kcal: null
  ,estimate_max_kcal: null
  ,estimate_error_percent: null
  ,estimation_basis: ''
  ,confirmed_at: null
  ,raw_energy_value: null
  ,raw_energy_unit: 'kcal'
  ,raw_energy_basis_amount: 100
  ,raw_energy_basis_unit: 'g'
  ,preparation_state: 'as_sold'
  ,cooking_method: ''
  ,cooking_assumptions: ''
  ,yield_rate: null
  ,yield_min: null
  ,yield_max: null
  ,fat_retention_rate: null
  ,calculation_basis: ''
  ,raw_nutrition_json: '{}'
};

function localDateString(date = new Date()): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function shiftLocalDate(value: string, days: number): string {
  const date = new Date(`${value}T12:00:00`);
  date.setDate(date.getDate() + days);
  return localDateString(date);
}

const today = localDateString();

type NutrientSpec = {
  key: keyof Summary;
  foodKey: keyof FoodItem;
  label: string;
  unit: string;
  limit?: boolean;
};

const NUTRIENT_GROUPS: { title: string; items: NutrientSpec[] }[] = [
  { title: '核心与限量', items: [
    { key: 'fiber_g', foodKey: 'fiber_per_100g', label: '膳食纤维', unit: 'g' },
    { key: 'sugar_g', foodKey: 'sugar_per_100g', label: '总糖', unit: 'g' },
    { key: 'added_sugar_g', foodKey: 'added_sugar_per_100g', label: '添加糖', unit: 'g', limit: true },
    { key: 'water_ml', foodKey: 'water_ml_per_100g', label: '食物含水', unit: 'ml' },
    { key: 'sodium_mg', foodKey: 'sodium_mg_per_100g', label: '钠', unit: 'mg', limit: true },
  ] },
  { title: '矿物质', items: [
    { key: 'potassium_mg', foodKey: 'potassium_mg_per_100g', label: '钾', unit: 'mg' },
    { key: 'calcium_mg', foodKey: 'calcium_mg_per_100g', label: '钙', unit: 'mg' },
    { key: 'iron_mg', foodKey: 'iron_mg_per_100g', label: '铁', unit: 'mg' },
    { key: 'magnesium_mg', foodKey: 'magnesium_mg_per_100g', label: '镁', unit: 'mg' },
    { key: 'zinc_mg', foodKey: 'zinc_mg_per_100g', label: '锌', unit: 'mg' },
    { key: 'selenium_mcg', foodKey: 'selenium_mcg_per_100g', label: '硒', unit: 'μg' },
    { key: 'iodine_mcg', foodKey: 'iodine_mcg_per_100g', label: '碘', unit: 'μg' },
    { key: 'phosphorus_mg', foodKey: 'phosphorus_mg_per_100g', label: '磷', unit: 'mg' },
  ] },
  { title: '维生素', items: [
    { key: 'vitamin_a_mcg', foodKey: 'vitamin_a_mcg_per_100g', label: '维生素 A', unit: 'μg RAE' },
    { key: 'vitamin_b1_mg', foodKey: 'vitamin_b1_mg_per_100g', label: '维生素 B1', unit: 'mg' },
    { key: 'vitamin_b2_mg', foodKey: 'vitamin_b2_mg_per_100g', label: '维生素 B2', unit: 'mg' },
    { key: 'vitamin_b3_mg', foodKey: 'vitamin_b3_mg_per_100g', label: '烟酸 B3', unit: 'mg NE' },
    { key: 'vitamin_b5_mg', foodKey: 'vitamin_b5_mg_per_100g', label: '泛酸 B5', unit: 'mg' },
    { key: 'vitamin_b6_mg', foodKey: 'vitamin_b6_mg_per_100g', label: '维生素 B6', unit: 'mg' },
    { key: 'biotin_mcg', foodKey: 'biotin_mcg_per_100g', label: '生物素 B7', unit: 'μg' },
    { key: 'folate_mcg', foodKey: 'folate_mcg_per_100g', label: '叶酸 B9', unit: 'μg DFE' },
    { key: 'vitamin_b12_mcg', foodKey: 'vitamin_b12_mcg_per_100g', label: '维生素 B12', unit: 'μg' },
    { key: 'vitamin_c_mg', foodKey: 'vitamin_c_mg_per_100g', label: '维生素 C', unit: 'mg' },
    { key: 'vitamin_d_mcg', foodKey: 'vitamin_d_mcg_per_100g', label: '维生素 D', unit: 'μg' },
    { key: 'vitamin_e_mg', foodKey: 'vitamin_e_mg_per_100g', label: '维生素 E', unit: 'mg α-TE' },
    { key: 'vitamin_k_mcg', foodKey: 'vitamin_k_mcg_per_100g', label: '维生素 K', unit: 'μg' },
  ] },
  { title: '必需脂肪酸', items: [
    { key: 'linoleic_acid_g', foodKey: 'linoleic_acid_g_per_100g', label: '亚油酸', unit: 'g' },
    { key: 'alpha_linolenic_acid_g', foodKey: 'alpha_linolenic_acid_g_per_100g', label: 'α-亚麻酸', unit: 'g' },
    { key: 'epa_dha_mg', foodKey: 'epa_dha_mg_per_100g', label: 'EPA + DHA', unit: 'mg' },
  ] },
];

function numericValue(record: object, key: string): number {
  const value = (record as Record<string, unknown>)[key];
  return typeof value === 'number' && Number.isFinite(value) ? value : 0;
}

function nutrientAmount(value: number, unit: string): string {
  if (value <= 0) return '未录入';
  const digits = value < 10 ? 2 : value < 100 ? 1 : 0;
  return `${Number(value.toFixed(digits))} ${unit}`;
}

const TERM_EXPLAINS: Record<string, string> = {
  BMR: '基础代谢：身体静息状态维持生命活动大约消耗的热量。',
  TDEE: '维持热量：基础代谢乘以活动系数后，维持当前体重大约需要的每日热量。',
  BMI: 'BMI：体重 kg / 身高 m 的平方，只是粗略体型指标，不能单独判断体脂。',
  体脂率: '体脂率：体脂重量占体重比例，家用秤是估算值，更适合看长期趋势。',
  肌肉量: '肌肉量：家用秤估算的肌肉重量，受水分影响明显，建议看趋势。',
  基础代谢: '基础代谢：身体静息状态每天大约消耗的热量。',
  内脏脂肪: '内脏脂肪：家用秤给出的风险等级或估算值，主要看长期下降趋势。',
  蛋白率: '蛋白率：体成分估算指标，不等于当天蛋白摄入。',
  膳食纤维: '膳食纤维：主要来自蔬菜、水果、豆类和全谷物，有助于饱腹和肠道规律。',
  钠: '钠：盐分相关指标，过高可能带来水肿和体重短期波动。',
  钾: '钾：常见于蔬菜、水果、土豆和豆类，和水分平衡相关。',
  钙: '钙：常见于奶制品、豆腐和深绿叶菜。',
  铁: '铁：常见于红肉、贝类、豆类和绿叶菜。',
  维生素: '维生素：这里是减脂饮食参考，不用于诊断；缺口提示优先靠多样食物补。'
};

function Explain({ term }: { term: string }) {
  return (
    <span className="term-help" title={TERM_EXPLAINS[term] ?? term}>
      <Info size={13} />
    </span>
  );
}

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: options?.body instanceof FormData ? undefined : { 'Content-Type': 'application/json' },
    ...options
  });
  if (!response.ok) {
    const text = await response.text();
    let message = text || response.statusText;
    try {
      const data = JSON.parse(text);
      const detail = data?.detail;
      message = Array.isArray(detail) ? detail.map((item) => `${item.loc?.slice(-1)?.[0] ?? '字段'}：${item.msg}`).join('；') : typeof detail === 'string' ? detail : message;
    } catch {
      // Keep the raw server text when it is not JSON.
    }
    throw new Error(message);
  }
  return response.json();
}

type OperationKind = 'running' | 'success' | 'error' | 'noop';
type OperationTask = { kind: OperationKind; label: string; detail: string; progress: number; startedAt: number; elapsedSeconds: number };

function notifyOperation(kind: Exclude<OperationKind, 'running'>, label: string, detail = '') {
  window.dispatchEvent(new CustomEvent('operation-notice', { detail: { kind, label, detail } }));
}

function useOperationTask() {
  const [task, setTask] = useState<OperationTask | null>(null);
  useEffect(() => {
    if (task?.kind !== 'running') return;
    const timer = window.setInterval(() => {
      setTask((current) => current?.kind === 'running' ? {
        ...current,
        progress: Math.min(92, current.progress + Math.max(0.7, (92 - current.progress) * 0.045)),
        elapsedSeconds: Math.max(0, Math.round((Date.now() - current.startedAt) / 1000))
      } : current);
    }, 500);
    return () => window.clearInterval(timer);
  }, [task?.kind, task?.startedAt]);
  const start = (label: string, detail: string) => setTask({ kind: 'running', label, detail, progress: 8, startedAt: Date.now(), elapsedSeconds: 0 });
  const phase = (detail: string, progress: number) => setTask((current) => current ? { ...current, detail, progress: Math.max(current.progress, progress) } : current);
  const finish = (kind: Exclude<OperationKind, 'running'>, label: string, detail = '') => {
    setTask((current) => ({ kind, label, detail, progress: 100, startedAt: current?.startedAt ?? Date.now(), elapsedSeconds: current ? Math.max(0, Math.round((Date.now() - current.startedAt) / 1000)) : 0 }));
    notifyOperation(kind, label, detail);
  };
  return { task, start, phase, finish, clear: () => setTask(null) };
}

function OperationProgress({ task, compact = false }: { task: OperationTask | null; compact?: boolean }) {
  if (!task) return null;
  return <div className={`operation-progress ${task.kind} ${compact ? 'compact' : ''}`} role="status" aria-live="polite">
    <div className="operation-progress-head"><strong>{task.label}</strong><span>{task.kind === 'running' ? `${task.elapsedSeconds} 秒` : task.kind === 'success' ? '已完成' : task.kind === 'noop' ? '未执行' : '失败'}</span></div>
    <div className="operation-progress-track"><i style={{ width: `${task.progress}%` }} /></div>
    <p>{task.detail}</p>
  </div>;
}

function OperationNoticeHub() {
  const [notices, setNotices] = useState<Array<{ id: string; kind: Exclude<OperationKind, 'running'>; label: string; detail: string }>>([]);
  useEffect(() => {
    const onNotice = (event: Event) => {
      const detail = (event as CustomEvent<{ kind: Exclude<OperationKind, 'running'>; label: string; detail: string }>).detail;
      const id = crypto.randomUUID();
      setNotices((items) => [...items.slice(-2), { id, ...detail }]);
      window.setTimeout(() => setNotices((items) => items.filter((item) => item.id !== id)), detail.kind === 'error' ? 9000 : 5200);
    };
    window.addEventListener('operation-notice', onNotice);
    return () => window.removeEventListener('operation-notice', onNotice);
  }, []);
  return <div className="operation-notice-hub" aria-live="polite">{notices.map((notice) => <div className={`operation-notice ${notice.kind}`} key={notice.id}><strong>{notice.label}</strong>{notice.detail && <span>{notice.detail}</span>}<button aria-label="关闭提示" onClick={() => setNotices((items) => items.filter((item) => item.id !== notice.id))}><X size={14} /></button></div>)}</div>;
}

function safeAiNote(value: string): string {
  return value.replace(/\s*失败原因：[\s\S]*$/u, '').trim();
}

type ModuleDraftEnvelope<T> = { id: number; payload: T; updated_at: string };

function useModuleDraft<T>(profileId: number | null, module: string, initial: T) {
  const [value, setValue] = useState<T>(initial);
  const [ready, setReady] = useState(false);
  const [hasSavedDraft, setHasSavedDraft] = useState(false);
  const initialRef = useRef(initial);
  const dirtyRef = useRef(false);
  useEffect(() => {
    if (!profileId) return;
    setReady(false);
    api<ModuleDraftEnvelope<T>[]>(`/api/module-drafts?profile_id=${profileId}&module=${encodeURIComponent(module)}`)
      .then((rows) => {
        if (rows[0]) {
          setValue(rows[0].payload);
          setHasSavedDraft(true);
        } else {
          setValue(initialRef.current);
          setHasSavedDraft(false);
        }
        dirtyRef.current = false;
        setReady(true);
      })
      .catch(() => setReady(true));
  }, [profileId, module]);
  useEffect(() => {
    if (!profileId || !ready || !dirtyRef.current) return;
    const timer = window.setTimeout(() => {
      api(`/api/module-drafts/${encodeURIComponent(module)}`, {
        method: 'PUT',
        body: JSON.stringify({ profile_id: profileId, module, payload: value, version: 1 })
      }).then(() => {
        dirtyRef.current = false;
        setHasSavedDraft(true);
      }).catch(console.error);
    }, 500);
    return () => window.clearTimeout(timer);
  }, [profileId, module, value, ready]);
  const clear = async () => {
    if (profileId) await api(`/api/module-drafts/${encodeURIComponent(module)}?profile_id=${profileId}`, { method: 'DELETE' });
    setValue(initialRef.current);
    dirtyRef.current = false;
    setHasSavedDraft(false);
  };
  const updateValue: React.Dispatch<React.SetStateAction<T>> = (next) => {
    dirtyRef.current = true;
    setValue(next);
  };
  return { value, setValue: updateValue, ready, hasSavedDraft, clear };
}

export function App() {
  const [active, setActiveState] = useState(() => localStorage.getItem('fatLossActiveModule') || 'home');
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [entryDate, setEntryDate] = useState(today);
  const setActive = (key: string) => {
    setActiveState(key);
    localStorage.setItem('fatLossActiveModule', key);
  };
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<number | null>(() => {
    const saved = localStorage.getItem('fatLossProfileId');
    return saved ? Number(saved) : null;
  });
  const [summary, setSummary] = useState<Summary | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [meals, setMeals] = useState<MealLog[]>([]);
  const [homeMeals, setHomeMeals] = useState<MealLog[]>([]);
  const [bodyLogs, setBodyLogs] = useState<BodyLog[]>([]);
  const [drafts, setDrafts] = useState<MealDraft[]>([]);
  const [scaleDrafts, setScaleDrafts] = useState<ScaleDraft[]>([]);
  const [photoUrl, setPhotoUrl] = useState('');
  const [busy, setBusy] = useState(false);
  const [profileActionBusy, setProfileActionBusy] = useState(false);
  const [profileDeleteIds, setProfileDeleteIds] = useState<number[]>([]);
  const [newProfileName, setNewProfileName] = useState('');
  const aiSession = useModuleDraft(selectedProfileId, 'ai-session', { sessionId: null as number | null });
  const aiSessionId = aiSession.value.sessionId;
  const setAiSessionId = (sessionId: number | null) => aiSession.setValue({ sessionId });
  const homeRequestRef = useRef(0);

  const refreshHome = async (profileId = selectedProfileId) => {
    if (!profileId) return;
    const requestId = ++homeRequestRef.current;
    const params = new URLSearchParams({ profile_id: String(profileId), target_date: entryDate });
    const [summaryData, mealData] = await Promise.all([
      api<Summary>(`/api/summary?${params}`),
      api<MealLog[]>(`/api/meals?${params}`)
    ]);
    if (requestId !== homeRequestRef.current) return;
    setSummary(summaryData);
    setHomeMeals(mealData);
  };

  const refresh = async (reloadProfiles = false) => {
    const profileList = reloadProfiles || profiles.length === 0 ? await api<Profile[]>('/api/profiles') : profiles;
    const effectiveProfileId = selectedProfileId ?? profileList[0]?.id ?? null;
    if (effectiveProfileId && effectiveProfileId !== selectedProfileId) {
      setSelectedProfileId(effectiveProfileId);
      setProfiles(profileList);
      localStorage.setItem('fatLossProfileId', String(effectiveProfileId));
      return;
    }
    const suffix = effectiveProfileId ? `?profile_id=${effectiveProfileId}` : '';
    const [profileData, mealData, bodyData, draftData, scaleDraftData] = await Promise.all([
      api<Profile>(`/api/profile${suffix}`),
      api<MealLog[]>(`/api/meals${suffix}`),
      api<BodyLog[]>(`/api/body${suffix}`),
      api<MealDraft[]>(`/api/drafts${suffix}`),
      api<ScaleDraft[]>(`/api/scale-drafts${suffix}`)
    ]);
    setProfiles(profileList);
    setProfile(profileData);
    setMeals(mealData);
    setBodyLogs(bodyData);
    setDrafts(draftData);
    setScaleDrafts(scaleDraftData);
    await refreshHome(effectiveProfileId);
  };

  useEffect(() => {
    refresh().catch(console.error);
  }, [selectedProfileId]);

  useEffect(() => {
    refreshHome().catch(console.error);
  }, [selectedProfileId, entryDate]);

  useEffect(() => {
    setProfileDeleteIds((ids) => ids.filter((id) => profiles.some((item) => item.id === id)));
  }, [profiles]);

  const createProfile = async () => {
    if (profileActionBusy) return;
    setProfileActionBusy(true);
    const name = newProfileName.trim() || `成员 ${profiles.length + 1}`;
    try {
      const profile = await api<Profile>('/api/profiles', {
        method: 'POST',
        body: JSON.stringify({ name, sex: 'unknown', age: 30, height_cm: 170, current_weight_kg: 75, target_weight_kg: 68, activity_level: 'light', deficit_level: 'moderate' })
      });
      setSelectedProfileId(profile.id);
      setProfiles((items) => [...items.filter((item) => item.id !== profile.id), profile]);
      localStorage.setItem('fatLossProfileId', String(profile.id));
      setNewProfileName('');
    } finally {
      setProfileActionBusy(false);
    }
  };

  const deleteProfile = async () => {
    if (!selectedProfileId || profiles.length <= 1 || profileActionBusy) return;
    const current = profiles.find((item) => item.id === selectedProfileId);
    const ok = window.confirm(`确定删除成员「${current?.name ?? selectedProfileId}」吗？这会删除该成员的饮食、体重、训练、草稿、聊天和记忆数据，且不能恢复。`);
    if (!ok) return;
    setProfileActionBusy(true);
    try {
      await api(`/api/profiles/${selectedProfileId}`, { method: 'DELETE' });
      const remaining = profiles.filter((item) => item.id !== selectedProfileId);
      setProfiles(remaining);
      const nextId = remaining[0]?.id ?? null;
      setSelectedProfileId(nextId);
      if (nextId) localStorage.setItem('fatLossProfileId', String(nextId));
    } finally {
      setProfileActionBusy(false);
    }
  };

  const toggleProfileDelete = (id: number) => {
    setProfileDeleteIds((ids) => ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
  };

  const bulkDeleteProfiles = async () => {
    if (profileDeleteIds.length === 0 || profileActionBusy) return;
    if (profiles.length - profileDeleteIds.length < 1) {
      window.alert('至少保留一个成员，不能删除全部成员。');
      return;
    }
    const ok = window.confirm(`确定批量删除 ${profileDeleteIds.length} 个成员吗？这会删除所选成员的饮食、体重、训练、草稿、聊天和记忆数据，且不能恢复。`);
    if (!ok) return;
    setProfileActionBusy(true);
    try {
      await api('/api/profiles/bulk-delete', {
        method: 'POST',
        body: JSON.stringify({ ids: profileDeleteIds })
      });
      const remaining = profiles.filter((item) => !profileDeleteIds.includes(item.id));
      setProfiles(remaining);
      const nextId = remaining.find((item) => item.id === selectedProfileId)?.id ?? remaining[0]?.id ?? null;
      setProfileDeleteIds([]);
      setSelectedProfileId(nextId);
      if (nextId) localStorage.setItem('fatLossProfileId', String(nextId));
    } finally {
      setProfileActionBusy(false);
    }
  };

  const cleanupEmptyProfiles = async () => {
    if (!selectedProfileId || profiles.length <= 1 || profileActionBusy) return;
    const ok = window.confirm('确定清理空成员吗？系统会保留当前成员，只删除没有饮食、体重、训练、草稿、聊天和记忆数据的空成员。');
    if (!ok) return;
    setProfileActionBusy(true);
    try {
      await api(`/api/profiles/cleanup-empty?keep_profile_id=${selectedProfileId}`, { method: 'POST' });
      setProfileDeleteIds([]);
      await refresh(true);
    } finally {
      setProfileActionBusy(false);
    }
  };

  const changeProfile = (value: number) => {
    setSelectedProfileId(value);
    localStorage.setItem('fatLossProfileId', String(value));
  };

  const nav = [
    ['home', Home, '今日首页'],
    ['photo', Camera, '发送照片'],
    ['foods', BookOpen, '食材库'],
    ['chat', Bot, 'AI 对话'],
    ['meals', Utensils, '饮食日志'],
    ['training', Dumbbell, '训练计划'],
    ['trend', LineChart, '趋势解释'],
    ['calendar', CalendarDays, '日历'],
    ['data', Archive, '数据保险库'],
    ['settings', Settings, '设置']
  ] as const;

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileNavOpen ? 'mobile-open' : ''}`}>
        <div className="brand">
          <HeartPulse size={26} />
          <div>
            <strong>私人减脂控制台</strong>
            <span>本地数据 · AI 辅助</span>
          </div>
          <button className="mobile-nav-toggle" aria-label={mobileNavOpen ? '收起导航' : '展开导航'} onClick={() => setMobileNavOpen((value) => !value)}><Menu size={20} /></button>
        </div>
        <div className="profile-switcher">
          <label>
            当前成员 <span className="profile-count">共 {profiles.length} 个</span>
            <select value={selectedProfileId ?? ''} onChange={(event) => changeProfile(Number(event.target.value))}>
              {profiles.map((item) => (
                <option value={item.id} key={item.id}>{item.name}</option>
              ))}
            </select>
          </label>
          <div className="profile-list" aria-label="成员管理列表">
            {profiles.map((item) => (
              <label className={item.id === selectedProfileId ? 'profile-row selected' : 'profile-row'} key={item.id}>
                <input
                  type="checkbox"
                  checked={profileDeleteIds.includes(item.id)}
                  onChange={() => toggleProfileDelete(item.id)}
                  disabled={profiles.length <= 1}
                />
                <button type="button" onClick={() => changeProfile(item.id)}>{item.name}</button>
              </label>
            ))}
          </div>
          <div className="profile-actions">
            <input className="profile-name-input" value={newProfileName} onChange={(event) => setNewProfileName(event.target.value)} placeholder="输入成员名；同名直接打开" />
            <button onClick={createProfile} disabled={profileActionBusy}><Plus size={16} />新增</button>
            <button className="danger-ghost" onClick={deleteProfile} disabled={profiles.length <= 1 || profileActionBusy}><Trash2 size={16} />删除当前</button>
            <button className="danger-ghost wide-action" onClick={bulkDeleteProfiles} disabled={profileDeleteIds.length === 0 || profiles.length - profileDeleteIds.length < 1 || profileActionBusy}>
              <Trash2 size={16} />批量删除 {profileDeleteIds.length || ''}
            </button>
            <button className="wide-action" onClick={cleanupEmptyProfiles} disabled={profiles.length <= 1 || profileActionBusy}>
              <Trash2 size={16} />清理空成员
            </button>
          </div>
        </div>
        <nav>
          {nav.map(([key, Icon, label]) => (
            <button className={active === key ? 'active' : ''} key={key} onClick={() => { setActive(key); setMobileNavOpen(false); }}>
              <Icon size={18} />
              {label}
            </button>
          ))}
        </nav>
        <div className="privacy-note">照片和数据库默认保存在本机。食材库是所有成员共用；AI 识别结果确认后才入账或入库。</div>
      </aside>

      <main className="workspace">
        {active === 'home' && <HomePage summary={summary} profile={profile} meals={homeMeals} entryDate={entryDate} setEntryDate={setEntryDate} setActive={setActive} onChanged={() => refreshHome()} />}
        {active === 'photo' && (
          <PhotoPage
            profileId={selectedProfileId}
            drafts={drafts}
            scaleDrafts={scaleDrafts}
            photoUrl={photoUrl}
            busy={busy}
            setBusy={setBusy}
            setDrafts={setDrafts}
            setPhotoUrl={setPhotoUrl}
            refresh={refresh}
            entryDate={entryDate}
          />
        )}
        {active === 'foods' && <FoodLibraryPage profileId={selectedProfileId} />}
        {active === 'chat' && <ChatPage profileId={selectedProfileId} sessionId={aiSessionId} setSessionId={setAiSessionId} onDataChanged={refresh} onNavigate={setActive} />}
        {active === 'meals' && <MealsPage profileId={selectedProfileId} meals={meals} refresh={refresh} entryDate={entryDate} setEntryDate={setEntryDate} setActive={setActive} />}
        {active === 'training' && <TrainingPage profileId={selectedProfileId} refresh={refresh} />}
        {active === 'trend' && <TrendPage profileId={selectedProfileId} summary={summary} bodyLogs={bodyLogs} refresh={refresh} />}
        {active === 'calendar' && <CalendarPage profileId={selectedProfileId} setActive={setActive} setEntryDate={setEntryDate} refresh={refresh} />}
        {active === 'data' && <DataCenterPage />}
        {active === 'settings' && profile && <SettingsPage profile={profile} refresh={refresh} />}
      </main>
      <button className="ai-fab" onClick={() => setAssistantOpen((value) => !value)} aria-label="打开全局 AI 助手">
        <Sparkles size={20} />
        <span>随时问 AI</span>
      </button>
      {assistantOpen && <GlobalAssistant profileId={selectedProfileId} module={active} sessionId={aiSessionId} setSessionId={setAiSessionId} onClose={() => setAssistantOpen(false)} onDataChanged={refresh} onNavigate={setActive} />}
      <OperationNoticeHub />
    </div>
  );
}

function HomePage({
  summary,
  profile,
  meals,
  entryDate,
  setEntryDate,
  setActive,
  onChanged
}: {
  summary: Summary | null;
  profile: Profile | null;
  meals: MealLog[];
  entryDate: string;
  setEntryDate: (value: string) => void;
  setActive: (key: string) => void;
  onChanged: () => Promise<void>;
}) {
  const [waterBusy, setWaterBusy] = useState(false);
  const [waterMessage, setWaterMessage] = useState('');
  if (!profile) return <Loading />;
  const isToday = entryDate === today;
  const selectedDateLabel = new Date(`${entryDate}T12:00:00`).toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'short' });
  const chooseDate = (value: string) => { if (value) setEntryDate(value > today ? today : value); };
  const hero = <div className="hero-panel home-hero">
    <div className="home-hero-copy">
      <span className="section-kicker">{profile.name} · {isToday ? '今日计划' : `${selectedDateLabel}记录`}</span>
      <h1>{isToday ? '今天先把记录做准' : `查看 ${selectedDateLabel} 的完整情况`}</h1>
      <p>{summary?.date === entryDate ? summary.trend_note : '正在汇总这一天的饮食与身体数据…'}</p>
    </div>
    <div className="home-hero-actions">
      <div className="home-date-control" aria-label="选择首页查看日期">
        <button type="button" onClick={() => chooseDate(shiftLocalDate(entryDate, -1))} aria-label="查看前一天">← 前一天</button>
        <label><CalendarDays size={16} /><input type="date" value={entryDate} max={today} onChange={(event) => chooseDate(event.target.value)} aria-label="首页日期" /></label>
        <button type="button" onClick={() => chooseDate(shiftLocalDate(entryDate, 1))} disabled={isToday} aria-label="查看后一天">后一天 →</button>
        {!isToday && <button type="button" className="today-shortcut" onClick={() => chooseDate(today)}>回到今天</button>}
      </div>
      <button className="primary" onClick={() => setActive('photo')}>
        <Camera size={18} />
        {isToday ? '上传餐食照片' : '为这天补录餐食'}
      </button>
    </div>
  </div>;
  if (!summary || summary.date !== entryDate) return <section className="page-grid">{hero}<div className="panel wide home-loading"><span />正在加载 {selectedDateLabel} 的数据…</div></section>;
  const nutrientTargets = summary.nutrient_targets ?? {
    calories: summary.calorie_target,
    protein_g: summary.protein_target_g,
    carbs_g: Math.round(summary.calorie_target * 0.5 / 4),
    fat_g: Math.round(summary.calorie_target * 0.25 / 9),
    fiber_g: summary.fiber_target_g,
    added_sugar_g: 25,
    sodium_mg: 2000,
    drinking_water_ml: profile.sex === 'male' ? 1700 : 1500,
  };
  const addWater = async (amountMl: number) => {
    if (waterBusy) return;
    setWaterBusy(true);
    setWaterMessage('');
    try {
      await api('/api/water', { method: 'POST', body: JSON.stringify({ profile_id: profile.id, log_date: entryDate, amount_ml: amountMl }) });
      await onChanged();
      setWaterMessage(`已记录 ${amountMl} ml`);
    } catch (exc) {
      setWaterMessage(exc instanceof Error ? exc.message : '饮水记录失败');
    } finally {
      setWaterBusy(false);
    }
  };
  const macroRows = [
    { label: '蛋白质', actual: summary.protein_g, target: nutrientTargets.protein_g, unit: 'g' },
    { label: '碳水化合物', actual: summary.carbs_g, target: nutrientTargets.carbs_g, unit: 'g' },
    { label: '脂肪', actual: summary.fat_g, target: nutrientTargets.fat_g, unit: 'g' },
    { label: '膳食纤维', actual: summary.fiber_g, target: nutrientTargets.fiber_g, unit: 'g' },
  ];
  return (
    <section className="page-grid">
      {hero}
      <Metric title={isToday ? '今日热量' : '当日热量'} value={`${summary.calories} / ${summary.calorie_target}`} unit="kcal" rate={summary.calorie_target > 0 ? summary.calories / summary.calorie_target * 100 : 0} />
      <Metric title="蛋白质" value={`${summary.protein_g} / ${nutrientTargets.protein_g}`} unit="g" rate={nutrientTargets.protein_g > 0 ? summary.protein_g / nutrientTargets.protein_g * 100 : 0} />
      <Metric title="碳水化合物" value={`${summary.carbs_g} / ${nutrientTargets.carbs_g}`} unit="g" rate={nutrientTargets.carbs_g > 0 ? summary.carbs_g / nutrientTargets.carbs_g * 100 : 0} />
      <Metric title="脂肪" value={`${summary.fat_g} / ${nutrientTargets.fat_g}`} unit="g" rate={nutrientTargets.fat_g > 0 ? summary.fat_g / nutrientTargets.fat_g * 100 : 0} />
      <div className="panel plan-card">
        <div className="mini-title"><Flame size={18} />实际计算</div>
        <strong>{summary.calorie_target} kcal</strong>
        <p>基础代谢 {summary.bmr} kcal，维持热量约 {summary.maintenance_calories} kcal。当前计划约制造 {Math.max(0, summary.maintenance_calories - summary.calorie_target)} kcal 缺口。</p>
      </div>
      <div className="panel plan-card">
        <div className="mini-title"><Target size={18} />今日具体目标 <Explain term="膳食纤维" /></div>
        <div className="macro-amounts">
          {macroRows.map((item) => <div key={item.label}><span>{item.label}</span><strong>{item.actual} / {item.target} {item.unit}</strong></div>)}
        </div>
      </div>
      <div className="panel plan-card hydration-card">
        <div className="mini-title"><Activity size={18} />饮水记录</div>
        <strong>{numericValue(summary, 'drinking_water_ml')} / {nutrientTargets.drinking_water_ml} ml</strong>
        <p>按性别与活动量计算的饮水目标；出汗多、炎热环境需额外补充。</p>
        <div className="hydration-actions"><button disabled={waterBusy} onClick={() => addWater(250)}>+250 ml</button><button disabled={waterBusy} onClick={() => addWater(500)}>+500 ml</button></div>
        {waterMessage && <small>{waterMessage}</small>}
      </div>
      <div className="panel plan-card">
        <div className="mini-title"><Utensils size={18} />碳水和微量营养</div>
        <p>{summary.carbs_advice}</p>
        <p>{summary.micronutrient_advice}</p>
      </div>
      <div className="panel wide nutrient-ledger">
        <div className="panel-header"><div><span className="eyebrow">实际摄入 / 每日参考量</span><h2>维生素、矿物质与必需脂肪酸</h2></div></div>
        <p className="plain nutrient-caveat">只显示具体数值，不显示百分比。某项为“未录入”表示食材库缺少该项数据，不等于真实摄入为 0；钠与添加糖的目标是每日上限。</p>
        <div className="nutrient-groups">
          {NUTRIENT_GROUPS.map((group) => <section key={group.title}><h3>{group.title}</h3><div className="nutrient-value-grid">
            {group.items.map((item) => {
              const actual = numericValue(summary, item.key);
              const target = numericValue(nutrientTargets, String(item.key));
              return <div key={String(item.key)}><span>{item.label}{item.limit ? '（上限）' : ''}</span><strong>{nutrientAmount(actual, item.unit)}</strong><small>参考 {target > 0 ? nutrientAmount(target, item.unit) : '不单列'}</small></div>;
            })}
          </div></section>)}
        </div>
        <small className="target-basis">{summary.target_basis || '健康青年成年人参考值；重启应用后会按当前成员资料加载完整个体目标。'}</small>
      </div>
      <div className="panel plan-card">
        <div className="mini-title"><Activity size={18} />下一步</div>
        <p>{summary.protein_remaining_g > 20 ? `先补 ${summary.protein_remaining_g}g 左右蛋白。` : '蛋白接近达标，下一餐控制热量密度。'} {summary.remaining_calories < 350 ? '今天剩余热量偏低，优先蔬菜和低脂蛋白。' : '可以安排一顿正常正餐，但先称重记录。'}</p>
      </div>
      <div className="panel wide body-summary-card">
        <div className="panel-header">
          <h2>{isToday ? '最近米家秤记录' : `截至 ${selectedDateLabel} 的最近秤记录`}</h2>
          <button onClick={() => setActive('trend')}>查看趋势</button>
        </div>
        {summary.latest_body ? (
          <div className="body-summary-grid">
            <MetricMini label="体重" value={`${summary.latest_body.weight_kg} kg`} />
            <MetricMini label={<span>体脂 <Explain term="体脂率" /></span>} value={summary.latest_body.body_fat_percent ? `${summary.latest_body.body_fat_percent}%` : '--'} />
            <MetricMini label={<span>BMI <Explain term="BMI" /></span>} value={summary.latest_body.bmi ? String(summary.latest_body.bmi) : '--'} />
            <MetricMini label={<span>肌肉量 <Explain term="肌肉量" /></span>} value={summary.latest_body.muscle_kg ? `${summary.latest_body.muscle_kg} kg` : '--'} />
          </div>
        ) : <Empty text="还没有米家秤记录，可以在发送照片里上传截图。" />}
      </div>
      <div className="panel wide">
        <div className="panel-header">
          <h2>{isToday ? '今日已记录' : `${selectedDateLabel}已记录`}</h2>
          <button onClick={() => setActive('meals')}>查看全部</button>
        </div>
        <div className="meal-list">
          {meals.slice(0, 6).map((meal) => (
            <div className="meal-row" key={meal.id}>
              <div>
                <strong>{meal.food_name}</strong>
                <span>{meal.meal_type} · {meal.grams}g</span>
              </div>
              <b>{meal.calories} kcal</b>
            </div>
          ))}
          {meals.length === 0 && <Empty text={isToday ? '今天还没有饮食记录，先上传一张餐食照片。' : '当天还没有饮食记录，可以补录餐食或上传照片。'} />}
        </div>
      </div>
      <div className="panel">
        <h2>AI {isToday ? '今日' : '当日'}建议</h2>
        <p className="plain">
          优先补足蛋白，剩余热量不足时选择瘦肉、鸡蛋、豆腐、蔬菜。照片估算不要直接入账，克重确认后再保存。
        </p>
      </div>
    </section>
  );
}

function Metric({ title, value, unit, rate }: { title: string; value: string; unit: string; rate: number }) {
  const safeRate = Math.max(0, Math.min(100, Number.isFinite(rate) ? rate : 0));
  return (
    <div className="metric panel">
      <span>{title}</span>
      <strong>{value}</strong>
      <small>{unit}</small>
      <div className="bar" role="progressbar" aria-label={`${title}进度`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(safeRate)}><i style={{ width: `${safeRate}%` }} /></div>
    </div>
  );
}

function MetricMini({ label, value }: { label: React.ReactNode; value: string }) {
  return <div className="metric-mini"><span>{label}</span><strong>{value}</strong></div>;
}

type UploadQueueItem = { id: string; file: File; preview: string; group: string };
const uploadQueueCache = new Map<number, UploadQueueItem[]>();

function PhotoPage({
  profileId,
  drafts,
  scaleDrafts,
  photoUrl,
  busy,
  setBusy,
  setDrafts,
  setPhotoUrl,
  refresh,
  entryDate
}: {
  profileId: number | null;
  drafts: MealDraft[];
  scaleDrafts: ScaleDraft[];
  photoUrl: string;
  busy: boolean;
  setBusy: (value: boolean) => void;
  setDrafts: (value: MealDraft[]) => void;
  setPhotoUrl: (value: string) => void;
  refresh: () => Promise<void>;
  entryDate: string;
}) {
  const persisted = useModuleDraft(profileId, 'photo', { mode: 'meal' as 'meal' | 'scale' | 'label' });
  const mode = persisted.value.mode;
  const setMode = (next: 'meal' | 'scale' | 'label') => persisted.setValue({ mode: next });
  const [error, setError] = useState('');
  const [labelMessage, setLabelMessage] = useState('');
  const operation = useOperationTask();
  const [foodDrafts, setFoodDrafts] = useState<FoodDraft[]>([]);
  const [activeFoodDraftId, setActiveFoodDraftId] = useState<number | null>(null);
  const [queue, setQueueState] = useState<UploadQueueItem[]>(() => profileId ? uploadQueueCache.get(profileId) ?? [] : []);
  const setQueue = (items: UploadQueueItem[]) => {
    setQueueState(items);
    if (profileId) uploadQueueCache.set(profileId, items);
  };
  useEffect(() => {
    setQueueState(profileId ? uploadQueueCache.get(profileId) ?? [] : []);
  }, [profileId]);
  const loadFoodDrafts = async () => {
    const rows = await api<FoodDraft[]>('/api/food-drafts');
    setFoodDrafts(rows);
    setActiveFoodDraftId((current) => current && rows.some((row) => row.id === current) ? current : rows[0]?.id ?? null);
  };
  useEffect(() => { loadFoodDrafts().catch(console.error); }, []);
  const addFiles = (files: File[]) => {
    const imageFiles = files.filter((file) => file.type.startsWith('image/'));
    if (imageFiles.length === 0) return;
    const accepted = mode === 'scale' ? imageFiles.slice(0, 1) : imageFiles;
    setQueue([
      ...queue,
      ...accepted.map((file) => ({ id: `${file.name}-${file.lastModified}-${crypto.randomUUID()}`, file, preview: URL.createObjectURL(file), group: 'group-1' }))
    ]);
  };
  const analyzeQueue = async () => {
    if (queue.length === 0) return;
    setError('');
    setLabelMessage('');
    setBusy(true);
    operation.start('正在处理照片', `准备上传 ${queue.length} 张图片`);
    try {
      const form = new FormData();
      queue.forEach((item) => form.append('files', item.file));
      form.append('purpose', mode);
      form.append('group_keys', JSON.stringify(queue.map((item) => item.group)));
      if (profileId) form.append('profile_id', String(profileId));
      const result = await api<{ file_urls: string[]; drafts?: MealDraft[]; draft?: FoodDraft | ScaleDraft; batch_id: number; reused_draft?: boolean }>('/api/uploads/analyze', { method: 'POST', body: form });
      operation.phase('识别完成，正在生成待确认草稿', 94);
      setPhotoUrl(result.file_urls[0] ?? '');
      if (mode === 'meal') {
        setDrafts(result.drafts ?? []);
      } else if (mode === 'label') {
        setLabelMessage(result.reused_draft
          ? `检测到相同照片，已复用待确认草稿「${result.draft?.name ?? '待确认食材'}」，没有重复调用 AI。`
          : `多图已合并为食材草稿「${result.draft?.name ?? '待确认食材'}」，照片会随食材一起保存。`);
        if (result.draft) {
          setFoodDrafts((rows) => [result.draft!, ...rows.filter((row) => row.id !== result.draft!.id)]);
          setActiveFoodDraftId(result.draft.id);
        }
      } else {
        setLabelMessage(result.reused_draft ? '这张截图已有待确认草稿，已直接复用，没有重复调用 AI。' : '体重秤草稿已生成，请在右侧核对。');
      }
      queue.forEach((item) => URL.revokeObjectURL(item.preview));
      setQueue([]);
      persisted.setValue({ mode });
      await refresh();
      operation.finish('success', '照片处理完成', mode === 'scale' ? '体重秤草稿已生成，保存目标为趋势/身体数据。' : mode === 'label' ? '食材草稿已生成，核对后进入食材库。' : '餐食草稿已生成，核对后进入当天饮食。');
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : '上传或识别失败';
      setError(message);
      operation.finish('error', '照片处理失败', message);
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => {
    const onPaste = (event: ClipboardEvent) => {
      const files = [...(event.clipboardData?.files ?? [])].filter((item) => item.type.startsWith('image/'));
      if (files.length) addFiles(files);
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  }, [mode, profileId]);

  const onDrop = (event: React.DragEvent) => {
    event.preventDefault();
    const files = [...(event.dataTransfer.files ?? [])].filter((item) => item.type.startsWith('image/'));
    addFiles(files);
  };
  const modeCopy = {
    meal: 'AI 只生成餐食草稿。你确认或修改克重后，才会进入正式饮食日志。',
    scale: '上传米家 App 或体重秤截图。AI 不可用时使用本地米家版式识别，请核对后保存。',
    label: '上传包装正面、配料表、营养成分表。识别结果先进入食材草稿，确认后进入所有成员共用的食材库。'
  };

  return (
    <section className="two-column">
      <div className="panel upload-panel">
        <div className="panel-header"><h1>统一照片工作台</h1>{persisted.hasSavedDraft && <span className="draft-resume">已续接上次模式</span>}</div>
        <div className="segmented">
          <button className={mode === 'meal' ? 'selected' : ''} onClick={() => setMode('meal')}>餐食照片</button>
          <button className={mode === 'scale' ? 'selected' : ''} onClick={() => setMode('scale')}>米家秤截图</button>
          <button className={mode === 'label' ? 'selected' : ''} onClick={() => setMode('label')}>配料/营养表入库</button>
        </div>
        <p>{modeCopy[mode]}</p>
        {mode === 'meal' && <div className="estimation-guide"><strong>拍得越有参照，估算越靠谱</strong><span>尽量拍到完整碗盘或杯子；可把筷子、勺子、银行卡大小物品放在旁边；汤、饮料最好补一张容器侧面图。</span></div>}
        <label className="drop-zone" onDragOver={(event) => event.preventDefault()} onDrop={onDrop}>
          <Upload size={34} />
          <FolderOpen size={34} />
          <span>{busy ? '联合识别中...' : '打开文件夹选择照片（可多选）'}</span>
          <small>多张默认属于同一食材或同一餐，可预览、排序、删除或拆成不同组。</small>
          <input type="file" accept="image/png,image/jpeg,image/webp" multiple={mode !== 'scale'} onChange={(event) => { addFiles([...(event.target.files ?? [])]); event.currentTarget.value = ''; }} />
        </label>
        {queue.length > 0 && (
          <div className="upload-queue">
            <div className="queue-head"><strong>待识别 · {queue.length} 张</strong><button onClick={() => { queue.forEach((item) => URL.revokeObjectURL(item.preview)); setQueue([]); }}>清空</button></div>
            <div className="queue-grid">
              {queue.map((item, index) => (
                <div className="queue-card" key={item.id}>
                  <img src={item.preview} alt={item.file.name} />
                  <small>{item.file.name}</small>
                  <label>分组<input value={item.group} onChange={(event) => setQueue(queue.map((row) => row.id === item.id ? { ...row, group: event.target.value || 'group-1' } : row))} /></label>
                  <div><button disabled={index === 0} onClick={() => { const next = [...queue]; [next[index - 1], next[index]] = [next[index], next[index - 1]]; setQueue(next); }}>←</button><button onClick={() => setQueue(queue.map((row) => row.id === item.id ? { ...row, group: `group-${index + 1}` } : row))}>单独成组</button><button className="queue-delete" title="删除这张待上传图片" aria-label={`删除待上传图片${item.file.name}`} onClick={() => { URL.revokeObjectURL(item.preview); setQueue(queue.filter((row) => row.id !== item.id)); }}><Trash2 size={14} />删除</button></div>
                </div>
              ))}
            </div>
            <button className="primary full-action" onClick={analyzeQueue} disabled={busy}><Sparkles size={16} />按分组联合识别</button>
          </div>
        )}
        {error && <div className="error-box">{error}</div>}
        <OperationProgress task={operation.task} />
        {labelMessage && <div className="success-box">{labelMessage}</div>}
        {photoUrl && <div className="uploaded-photo-preview"><div><strong>最近上传预览</strong><button onClick={() => setPhotoUrl('')}><X size={14} />移除预览</button></div><img className="meal-photo" src={photoUrl} alt="餐食照片" /></div>}
      </div>
      <div className="panel">
        <h2>{mode === 'meal' ? '待确认餐食草稿' : mode === 'scale' ? '待确认体重秤草稿' : '待确认食材草稿'}</h2>
        {mode === 'meal' ? (
          <>
            {drafts.length === 0 && <Empty text="上传餐食照片后会在这里生成草稿。" />}
            {drafts.map((draft) => <DraftEditor key={draft.id} profileId={profileId} draft={draft} refresh={refresh} entryDate={entryDate} onDiscarded={(id) => { const remaining = drafts.filter((item) => item.id !== id); setDrafts(remaining); if (remaining.length === 0) setPhotoUrl(''); }} />)}
          </>
        ) : mode === 'scale' ? (
          <>
            {scaleDrafts.length === 0 && <Empty text="上传米家秤截图后会在这里生成体成分草稿。" />}
            {scaleDrafts.map((draft) => <ScaleDraftEditor key={draft.id} profileId={profileId} draft={draft} refresh={refresh} />)}
          </>
        ) : (
          <>
            {foodDrafts.length > 1 && <div className="pending-draft-tabs">{foodDrafts.map((draft) => <button className={draft.id === activeFoodDraftId ? 'selected' : ''} onClick={() => setActiveFoodDraftId(draft.id)} key={draft.id}>{draft.name || '未命名食材'}</button>)}</div>}
            {foodDrafts.find((draft) => draft.id === activeFoodDraftId) ? (
              <FoodDraftConfirmForm
                draft={foodDrafts.find((draft) => draft.id === activeFoodDraftId)!}
                compact
                onSaved={(food) => {
                  const remaining = foodDrafts.filter((draft) => draft.id !== activeFoodDraftId);
                  setFoodDrafts(remaining);
                  setActiveFoodDraftId(remaining[0]?.id ?? null);
                  setLabelMessage(`「${food.name}」已确认并保存到食材库。`);
                }}
                onDiscarded={(id) => {
                  const remaining = foodDrafts.filter((draft) => draft.id !== id);
                  setFoodDrafts(remaining);
                  setActiveFoodDraftId(remaining[0]?.id ?? null);
                }}
              />
            ) : <Empty text="上传配料表或营养成分表后，会在这里直接核对并保存。" />}
          </>
        )}
      </div>
    </section>
  );
}

function DraftEditor({ profileId, draft, refresh, entryDate, onDiscarded }: { profileId: number | null; draft: MealDraft; refresh: () => Promise<void>; entryDate: string; onDiscarded: (id: number) => void }) {
  const [name, setName] = useState(draft.food_name);
  const [grams, setGrams] = useState(draft.amount_estimate ?? draft.grams_estimate);
  const [unit, setUnit] = useState<'g' | 'ml' | 'serving'>(draft.amount_unit ?? 'g');
  const [actualWeight, setActualWeight] = useState<number | ''>((draft.amount_unit ?? 'g') === 'ml' ? draft.grams_estimate : '');
  const [nutrition, setNutrition] = useState({ calories: draft.calories, protein_g: draft.protein_g, fat_g: draft.fat_g, carbs_g: draft.carbs_g, fiber_g: draft.fiber_g, sodium_mg: draft.sodium_mg, calcium_mg: draft.calcium_mg, iron_mg: draft.iron_mg });
  const [nutritionError, setNutritionError] = useState('');
  const [deleting, setDeleting] = useState(false);
  const safeAdvice = draft.advice.replace(/\s*失败原因：[\s\S]*$/u, '').trim();
  useEffect(() => {
    if (!draft.matched_food_id || grams <= 0) return;
    const params = new URLSearchParams({ amount: String(grams), unit });
    if (actualWeight !== '') params.set('actual_weight_g', String(actualWeight));
    const timer = window.setTimeout(() => {
      api<typeof nutrition>(`/api/foods/${draft.matched_food_id}/nutrition?${params}`)
        .then((result) => { setNutrition(result); setNutritionError(''); })
        .catch((exc) => setNutritionError(exc instanceof Error ? exc.message : '无法换算'));
    }, 250);
    return () => window.clearTimeout(timer);
  }, [draft.matched_food_id, grams, unit, actualWeight]);
  const confirm = async () => {
    if (nutritionError) return;
    await api('/api/meals/confirm', {
      method: 'POST',
      body: JSON.stringify({ profile_id: profileId, draft_id: draft.id, food_name: name, grams, amount: grams, amount_unit: unit, actual_weight_g: actualWeight === '' ? null : actualWeight, meal_date: entryDate, meal_type: draft.meal_type })
    });
    await refresh();
  };
  const discard = async () => {
    if (deleting || !window.confirm(`删除待确认餐食草稿「${draft.food_name}」？这不会写入饮食日志。`)) return;
    setDeleting(true);
    try {
      await api(`/api/meal-drafts/${draft.id}${profileId ? `?profile_id=${profileId}` : ''}`, { method: 'DELETE' });
      onDiscarded(draft.id);
      await refresh();
    } finally {
      setDeleting(false);
    }
  };
  return (
    <div className="draft-card">
      <div className="draft-top">
        <input value={name} onChange={(event) => setName(event.target.value)} />
        <span>{Math.round(draft.confidence * 100)}%</span>
      </div>
      <div className="inline-fields">
        <label>确认数量<input type="number" value={grams} onChange={(event) => setGrams(Number(event.target.value))} /></label>
        <label>单位<select value={unit} onChange={(event) => { const next = event.target.value as 'g' | 'ml' | 'serving'; setUnit(next); if (next === 'g') setActualWeight(''); }}><option value="g">克 g</option><option value="ml">毫升 ml</option><option value="serving">份</option></select></label>
        {unit !== 'g' && <label>换算克重（AI估算，可修改）<input type="number" value={actualWeight} onChange={(event) => setActualWeight(event.target.value ? Number(event.target.value) : '')} /></label>}
        <label>视觉估算区间<input readOnly value={`${draft.amount_min ?? draft.grams_min}-${draft.amount_max ?? draft.grams_max}${draft.amount_unit ?? 'g'}`} /></label>
      </div>
      <div className={`estimation-evidence ${draft.reference_detected ? 'has-reference' : ''}`}><div><strong>{draft.reference_detected ? '已识别参照物' : '缺少明确参照物'}</strong><span>{draft.estimation_basis || '根据食物外观和常见容器粗略估算'}</span></div><b>{Math.round(draft.confidence * 100)}% 置信度</b></div>
      {nutritionError && <div className="error-box">{nutritionError}</div>}
      <p>{safeAdvice}</p>
      <div className="nutrition-line">
        <span>{nutrition.calories} kcal</span>
        <span>蛋白 {nutrition.protein_g}g</span>
        <span>脂肪 {nutrition.fat_g}g</span>
        <span>碳水 {nutrition.carbs_g}g</span>
        <span>纤维 {nutrition.fiber_g}g</span>
        <span>钠 {nutrition.sodium_mg}mg</span>
        <span>钙 {nutrition.calcium_mg}mg</span>
        <span>铁 {nutrition.iron_mg}mg</span>
      </div>
      <div className="button-row"><button className="primary" onClick={confirm} disabled={Boolean(nutritionError)}><Check size={16} />确认保存</button><button className="danger-ghost" onClick={discard} disabled={deleting}><Trash2 size={16} />{deleting ? '删除中…' : '删除草稿'}</button></div>
    </div>
  );
}

function ScaleDraftEditor({ profileId, draft, refresh }: { profileId: number | null; draft: ScaleDraft; refresh: () => Promise<void> }) {
  const parsedExtra = (() => {
    try {
      return JSON.parse(draft.extra_json || '{}') as Record<string, unknown>;
    } catch {
      return {};
    }
  })();
  const cleanSystemNote = (note: string) => note
    .replace(/\s*AI失败原因：[\s\S]*$/u, '')
    .replace(/\s*失败原因：[\s\S]*$/u, '')
    .trim();
  const aiFailureSummary = typeof parsedExtra.ai_failure_summary === 'string'
    ? parsedExtra.ai_failure_summary
    : draft.note.includes('unsupported_country_region_territory') || draft.note.includes('Country, region, or territory not supported')
      ? '当前 AI 服务因区域限制返回 403，已使用本地米家版式识别。'
      : '';
  const [form, setForm] = useState({
    log_date: draft.log_date || today,
    weight_kg: draft.weight_kg ?? '',
    bmi: draft.bmi ?? '',
    body_fat_percent: draft.body_fat_percent ?? '',
    muscle_kg: draft.muscle_kg ?? '',
    muscle_rate_percent: draft.muscle_rate_percent ?? '',
    water_percent: draft.water_percent ?? '',
    basal_metabolism: draft.basal_metabolism ?? '',
    visceral_fat: draft.visceral_fat ?? '',
    bone_mass_kg: draft.bone_mass_kg ?? '',
    protein_percent: draft.protein_percent ?? '',
    body_age: draft.body_age ?? '',
    note: cleanSystemNote(draft.note),
    extra_json: draft.extra_json || '{}'
  });
  const [retrying, setRetrying] = useState(false);
  const [retryError, setRetryError] = useState('');
  const [saving, setSaving] = useState(false);
  const [needsResolution, setNeedsResolution] = useState(false);
  const operation = useOperationTask();
  const update = (key: string, value: string | number) => setForm({ ...form, [key]: value });
  const numeric = (value: string | number) => value === '' ? null : Number(value);
  const canConfirm = numeric(form.weight_kg) !== null;
  const discard = async () => {
    await api(`/api/scale-drafts/${draft.id}${profileId ? `?profile_id=${profileId}` : ''}`, { method: 'DELETE' });
    await refresh();
  };
  const confirm = async (resolution?: 'replace_primary' | 'keep_separate') => {
    if (!canConfirm || saving) {
      if (!canConfirm) operation.finish('noop', '尚未执行', '缺少体重，不能保存到趋势。');
      return;
    }
    setSaving(true);
    operation.start('正在保存体成分', '目标：趋势解释 / 身体数据');
    try {
      const result = await api<BodySaveResult>('/api/scale-drafts/confirm', {
        method: 'POST',
        body: JSON.stringify({
          profile_id: profileId,
          draft_id: draft.id,
          log_date: form.log_date,
          weight_kg: Number(form.weight_kg),
          bmi: numeric(form.bmi),
          body_fat_percent: numeric(form.body_fat_percent),
          muscle_kg: numeric(form.muscle_kg),
          muscle_rate_percent: numeric(form.muscle_rate_percent),
          water_percent: numeric(form.water_percent),
          basal_metabolism: numeric(form.basal_metabolism),
          visceral_fat: numeric(form.visceral_fat),
          bone_mass_kg: numeric(form.bone_mass_kg),
          protein_percent: numeric(form.protein_percent),
          body_age: numeric(form.body_age),
          note: form.note,
          extra_json: form.extra_json,
          resolution
        })
      });
      if (result.status === 'needs_resolution') {
        setNeedsResolution(true);
        operation.finish('noop', '同日已有不同数据', '请选择替换当天主记录，或保留为另一条记录。');
        return;
      }
      setNeedsResolution(false);
      operation.finish('success', '体成分已保存', '已写入趋势解释 / 身体数据，没有进入食材库。');
      await refresh();
    } catch (exc) {
      operation.finish('error', '体成分保存失败', exc instanceof Error ? exc.message : '请稍后重试');
    } finally {
      setSaving(false);
    }
  };
  const reanalyze = async () => {
    setRetrying(true);
    setRetryError('');
    try {
      await api(`/api/scale-drafts/${draft.id}/reanalyze${profileId ? `?profile_id=${profileId}` : ''}`, { method: 'POST' });
      await refresh();
    } catch (exc) {
      setRetryError(exc instanceof Error ? exc.message : '重新识别失败');
    } finally {
      setRetrying(false);
    }
  };
  const fields = [
    ['weight_kg', '体重 kg'],
    ['bmi', 'BMI'],
    ['body_fat_percent', '体脂率 %'],
    ['muscle_kg', '肌肉量 kg'],
    ['muscle_rate_percent', '肌肉率 %'],
    ['water_percent', '水分率 %'],
    ['basal_metabolism', '基础代谢 kcal'],
    ['visceral_fat', '内脏脂肪'],
    ['bone_mass_kg', '骨量 kg'],
    ['protein_percent', '蛋白率 %'],
    ['body_age', '身体年龄']
  ];
  return (
    <div className={`draft-card scale-draft ${draft.recognition_mode === 'failed' || draft.confidence < 0.5 ? 'low-confidence' : ''}`}>
      <div className="draft-top">
        <strong>米家秤截图草稿</strong>
        <span>解析完整度 {Math.round(draft.confidence * 100)}%</span>
      </div>
      <div className={`recognition-state ${draft.recognition_mode}`}>
        <strong>{draft.recognition_mode === 'ai' ? (parsedExtra.response_schema === 'normalized' ? 'AI 已识别 · 已兼容转换' : 'AI 已识别') : draft.recognition_mode === 'local' ? '本地版式兜底' : draft.recognition_mode === 'failed' ? '识别失败' : '历史识别结果'}</strong>
        {draft.recognition_duration_ms > 0 && <span>耗时 {(draft.recognition_duration_ms / 1000).toFixed(1)} 秒</span>}
      </div>
      {draft.confidence < 0.5 && <div className="error-box">可用字段较少，请手动核对；未填写体重前不能保存到趋势。</div>}
      {(draft.recognition_warning || aiFailureSummary) && <div className="info-box">{draft.recognition_warning || aiFailureSummary}</div>}
      {retryError && <div className="error-box">{retryError}</div>}
      <OperationProgress task={operation.task} compact />
      <label>记录日期<input type="date" value={form.log_date} onChange={(event) => update('log_date', event.target.value)} /></label>
      <div className="inline-fields">
        {fields.map(([key, label]) => (
          <label key={key}>{label}<input type="number" value={String(form[key as keyof typeof form])} onChange={(event) => update(key, event.target.value)} /></label>
        ))}
      </div>
      <label>备注<textarea value={form.note} onChange={(event) => update('note', event.target.value)} /></label>
      <div className="button-row">
        {!needsResolution && <button className="primary" onClick={() => confirm()} disabled={!canConfirm || saving}><Check size={16} />{saving ? '保存中…' : '确认保存到趋势'}</button>}
        {needsResolution && <><button className="primary" onClick={() => confirm('replace_primary')}>替换主记录</button><button onClick={() => confirm('keep_separate')}>保留为另一条</button></>}
        <button onClick={reanalyze} disabled={retrying}>{retrying ? '重新识别中…' : '重新识别'}</button>
        <button className="danger-ghost" onClick={discard}><Trash2 size={16} />删除草稿</button>
      </div>
    </div>
  );
}

function foodFormFromItem(item: FoodItem): FoodForm {
  const { id, updated_at, ...form } = item;
  void id;
  void updated_at;
  return form;
}

function foodFormFromDraft(draft: FoodDraft): FoodForm {
  const mediaIds = (() => { try { return JSON.parse(draft.media_ids_json || '[]') as number[]; } catch { return []; } })();
  return {
    ...emptyFoodForm,
    name: draft.name,
    aliases: draft.aliases,
    brand: draft.brand,
    spec: draft.spec,
    barcode: draft.barcode,
    category: draft.category,
    tags: draft.tags,
    ingredients_text: draft.ingredients_text,
    nutrition_text: draft.nutrition_text,
    serving_size_g: draft.serving_size_g,
    calories_per_100g: draft.calories_per_100g,
    protein_per_100g: draft.protein_per_100g,
    fat_per_100g: draft.fat_per_100g,
    carbs_per_100g: draft.carbs_per_100g,
    fiber_per_100g: draft.fiber_per_100g,
    sugar_per_100g: draft.sugar_per_100g,
    added_sugar_per_100g: draft.added_sugar_per_100g,
    water_ml_per_100g: draft.water_ml_per_100g,
    sodium_mg_per_100g: draft.sodium_mg_per_100g,
    potassium_mg_per_100g: draft.potassium_mg_per_100g,
    calcium_mg_per_100g: draft.calcium_mg_per_100g,
    iron_mg_per_100g: draft.iron_mg_per_100g,
    magnesium_mg_per_100g: draft.magnesium_mg_per_100g,
    zinc_mg_per_100g: draft.zinc_mg_per_100g,
    selenium_mcg_per_100g: draft.selenium_mcg_per_100g,
    iodine_mcg_per_100g: draft.iodine_mcg_per_100g,
    phosphorus_mg_per_100g: draft.phosphorus_mg_per_100g,
    vitamin_a_mcg_per_100g: draft.vitamin_a_mcg_per_100g,
    vitamin_b1_mg_per_100g: draft.vitamin_b1_mg_per_100g,
    vitamin_b2_mg_per_100g: draft.vitamin_b2_mg_per_100g,
    vitamin_b3_mg_per_100g: draft.vitamin_b3_mg_per_100g,
    vitamin_b5_mg_per_100g: draft.vitamin_b5_mg_per_100g,
    vitamin_b6_mg_per_100g: draft.vitamin_b6_mg_per_100g,
    biotin_mcg_per_100g: draft.biotin_mcg_per_100g,
    folate_mcg_per_100g: draft.folate_mcg_per_100g,
    vitamin_c_mg_per_100g: draft.vitamin_c_mg_per_100g,
    vitamin_d_mcg_per_100g: draft.vitamin_d_mcg_per_100g,
    vitamin_e_mg_per_100g: draft.vitamin_e_mg_per_100g,
    vitamin_k_mcg_per_100g: draft.vitamin_k_mcg_per_100g,
    vitamin_b12_mcg_per_100g: draft.vitamin_b12_mcg_per_100g,
    linoleic_acid_g_per_100g: draft.linoleic_acid_g_per_100g,
    alpha_linolenic_acid_g_per_100g: draft.alpha_linolenic_acid_g_per_100g,
    epa_dha_mg_per_100g: draft.epa_dha_mg_per_100g,
    source_images_json: draft.photo_ids_json,
    confidence: draft.confidence,
    source: 'label_confirmed',
    estimated: (draft.estimate_error_percent ?? (1 - draft.confidence) * 100) > 8,
    data_status: 'estimate_pending',
    estimate_min_kcal: draft.estimate_min_kcal,
    estimate_max_kcal: draft.estimate_max_kcal,
    estimate_error_percent: draft.estimate_error_percent ?? Number(((1 - draft.confidence) * 100).toFixed(1)),
    estimation_basis: draft.estimation_basis || '包装营养成分表图片识别',
    confirmed_at: null,
    raw_energy_value: draft.raw_energy_value,
    raw_energy_unit: draft.raw_energy_unit,
    raw_energy_basis_amount: draft.raw_energy_basis_amount,
    raw_energy_basis_unit: draft.raw_energy_basis_unit,
    basis_amount: 100,
    basis_unit: 'g',
    density_g_per_ml: null,
    serving_volume_ml: null,
    media_ids: mediaIds,
    media_urls: mediaIds.map((id) => `/api/media/${id}`)
  };
}

function FoodNutrientFields({ form, onChange }: { form: FoodForm; onChange: (key: keyof FoodForm, value: number) => void }) {
  return <div className="food-nutrient-editor">
    {NUTRIENT_GROUPS.map((group) => <section key={group.title}>
      <h4>{group.title}</h4>
      <div className="settings-grid compact-grid nutrition-editor-grid">
        {group.items.map((item) => <label key={String(item.foodKey)}>{item.label} {item.unit}/基准
          <input type="number" min="0" step="any" value={numericValue(form, String(item.foodKey))} onChange={(event) => onChange(item.foodKey, Number(event.target.value))} />
        </label>)}
      </div>
    </section>)}
  </div>;
}

function NutrientReadout({ record, source }: { record: object; source: 'food' | 'meal' }) {
  return <div className="nutrient-readout">
    {NUTRIENT_GROUPS.map((group) => <section key={group.title}><strong>{group.title}</strong><div>
      {group.items.map((item) => {
        const key = source === 'food' ? String(item.foodKey) : String(item.key);
        return <span key={key}><b>{item.label}</b>{nutrientAmount(numericValue(record, key), item.unit)}</span>;
      })}
    </div></section>)}
  </div>;
}

function FoodDraftConfirmForm({
  draft,
  onSaved,
  onDiscarded,
  compact = false
}: {
  draft: FoodDraft;
  onSaved: (food: FoodItem) => void;
  onDiscarded?: (id: number) => void;
  compact?: boolean;
}) {
  const [form, setForm] = useState<FoodForm>(() => foodFormFromDraft(draft));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { setForm(foodFormFromDraft(draft)); setError(''); }, [draft.id]);
  const setText = (key: keyof FoodForm, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const setNumber = (key: keyof FoodForm, value: number | null) => setForm((current) => ({ ...current, [key]: value }));
  const invalid = !form.name.trim() || form.basis_amount <= 0 || [form.calories_per_100g, form.protein_per_100g, form.fat_per_100g, form.carbs_per_100g].some((value) => value < 0);
  const save = async () => {
    if (invalid || busy) return;
    if (form.estimated && !window.confirm(`该数据预计误差 ${form.estimate_error_percent ?? '>8'}%，可能超过 8% 目标。确认后会永久标记为“人工确认估算”，仍要保存吗？`)) return;
    setBusy(true);
    setError('');
    try {
        const food = await api<FoodItem>(`/api/food-drafts/${draft.id}/confirm`, { method: 'POST', body: JSON.stringify({ ...form, name: form.name.trim(), confirmed_at: form.estimated ? new Date().toISOString() : null }) });
      onSaved(food);
    } catch (exc) { setError(exc instanceof Error ? exc.message : '食材保存失败'); }
    finally { setBusy(false); }
  };
  const discard = async () => {
    if (!window.confirm(`确定删除「${form.name || '未命名食材'}」这份待确认草稿吗？`)) return;
    await api(`/api/food-drafts/${draft.id}`, { method: 'DELETE' });
    onDiscarded?.(draft.id);
  };
  return <div className={`food-draft-confirm ${compact ? 'compact' : ''} ${draft.confidence < 0.6 ? 'needs-review' : ''}`}>
    <div className="draft-confirm-head">
      <div><span className="eyebrow">识别完成 · 等待确认</span><h3>{form.brand ? `${form.brand} · ` : ''}{form.name || '未命名食材'}</h3></div>
      <span className={`confidence-chip ${draft.confidence < 0.6 ? 'low' : ''}`}>置信度 {Math.round(draft.confidence * 100)}%</span>
    </div>
    {safeAiNote(draft.note) && <p className="draft-note">{safeAiNote(draft.note)}</p>}
    {form.media_urls.length > 0 && <div className="food-gallery">{form.media_urls.map((url, index) => <img src={url} alt={`识别来源${index + 1}`} key={url} />)}</div>}
    <div className="draft-form-section">
      <strong>基本信息</strong>
      <div className="settings-grid compact-grid">
        <label className={!form.name.trim() ? 'field-warning' : ''}>名称 *<input value={form.name} onChange={(event) => setText('name', event.target.value)} /></label>
        <label>品牌<input value={form.brand} onChange={(event) => setText('brand', event.target.value)} /></label>
        <label>分类<input value={form.category} onChange={(event) => setText('category', event.target.value)} /></label>
        <label>规格<input value={form.spec} onChange={(event) => setText('spec', event.target.value)} /></label>
      </div>
    </div>
    <div className="draft-form-section">
      <strong>营养基准</strong>
      <div className="settings-grid compact-grid nutrition-editor-grid">
        <label>基准数量 *<input type="number" min="0.1" value={form.basis_amount} onChange={(event) => setNumber('basis_amount', Number(event.target.value))} /></label>
        <label>基准单位<select value={form.basis_unit} onChange={(event) => setText('basis_unit', event.target.value)}><option value="g">克 g</option><option value="ml">毫升 ml</option><option value="serving">份</option></select></label>
        <label>热量 kcal<input type="number" min="0" value={form.calories_per_100g} onChange={(event) => setNumber('calories_per_100g', Number(event.target.value))} /></label>
        <label>蛋白 g<input type="number" min="0" value={form.protein_per_100g} onChange={(event) => setNumber('protein_per_100g', Number(event.target.value))} /></label>
        <label>脂肪 g<input type="number" min="0" value={form.fat_per_100g} onChange={(event) => setNumber('fat_per_100g', Number(event.target.value))} /></label>
        <label>碳水 g<input type="number" min="0" value={form.carbs_per_100g} onChange={(event) => setNumber('carbs_per_100g', Number(event.target.value))} /></label>
      </div>
    </div>
    <details className="draft-source-details">
      <summary>配料原文与更多字段</summary>
      <div className="settings-grid compact-grid">
        <label className="wide-field">配料表原文<textarea value={form.ingredients_text} onChange={(event) => setText('ingredients_text', event.target.value)} /></label>
        <label className="wide-field">营养成分表原文<textarea value={form.nutrition_text} onChange={(event) => setText('nutrition_text', event.target.value)} /></label>
        <label>每份克重<input type="number" value={form.serving_size_g ?? ''} onChange={(event) => setNumber('serving_size_g', event.target.value ? Number(event.target.value) : null)} /></label>
        <label>密度 g/ml<input type="number" step="0.01" value={form.density_g_per_ml ?? ''} onChange={(event) => setNumber('density_g_per_ml', event.target.value ? Number(event.target.value) : null)} /></label>
      </div>
      <FoodNutrientFields form={form} onChange={(key, value) => setNumber(key, value)} />
    </details>
    {error && <div className="error-box">{error}</div>}
    <div className="button-row draft-confirm-actions">
      <button className="primary" onClick={save} disabled={invalid || busy}><Check size={16} />{busy ? '保存中...' : '确认并保存到食材库'}</button>
      {onDiscarded && <button className="danger-ghost" onClick={discard}><Trash2 size={16} />删除草稿</button>}
    </div>
  </div>;
}

function FoodLibraryPage({ profileId }: { profileId: number | null }) {
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [drafts, setDrafts] = useState<FoodDraft[]>([]);
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [tag, setTag] = useState('');
  const [taxonomy, setTaxonomy] = useState({ categories: [] as string[], standard_tags: [] as string[] });
  const persisted = useModuleDraft(profileId, 'foods', { editingId: null as number | null, editingDraftId: null as number | null, form: { ...emptyFoodForm } });
  const { editingId, editingDraftId, form } = persisted.value;
  const setForm = (form: FoodForm) => persisted.setValue((current) => ({ ...current, form }));
  const [message, setMessage] = useState('');
  const [foodError, setFoodError] = useState('');
  const [foodSaveBusy, setFoodSaveBusy] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [expandedFoodIds, setExpandedFoodIds] = useState<Set<number>>(() => new Set());
  const [highlightedFoodId, setHighlightedFoodId] = useState<number | null>(() => {
    const saved = localStorage.getItem('fatLossHighlightFoodId');
    return saved ? Number(saved) : null;
  });
  const listScrollRef = useRef(0);
  useEffect(() => {
    const legacyFake = form.estimated && form.calories_per_100g === 180 && form.protein_per_100g === 8 && form.fat_per_100g === 8 && form.carbs_per_100g === 20;
    if (persisted.ready && !editingId && !editingDraftId && legacyFake) {
      persisted.setValue({ editingId: null, editingDraftId: null, form: { ...emptyFoodForm } });
      persisted.clear().catch(console.error);
      setMessage('已自动清除旧版假默认营养草稿。');
    }
  }, [persisted.ready, editingId, editingDraftId, form.calories_per_100g, form.protein_per_100g, form.fat_per_100g, form.carbs_per_100g, form.estimated]);
  const load = async () => {
    const params = new URLSearchParams();
    if (query) params.set('query', query);
    if (category) params.set('category', category);
    if (tag) params.set('tag', tag);
    const [foodData, draftData, taxonomyData] = await Promise.all([
      api<FoodItem[]>(`/api/foods${params.toString() ? `?${params}` : ''}`),
      api<FoodDraft[]>('/api/food-drafts'),
      api<{ categories: string[]; standard_tags: string[] }>('/api/food-taxonomy')
    ]);
    setFoods(foodData);
    setDrafts(draftData);
    setTaxonomy(taxonomyData);
  };
  useEffect(() => {
    load().catch(console.error);
  }, [query, category, tag]);
  useEffect(() => {
    if (!highlightedFoodId || !foods.some((food) => food.id === highlightedFoodId)) return;
    setExpandedFoodIds((current) => new Set(current).add(highlightedFoodId));
    window.requestAnimationFrame(() => document.querySelector(`[data-food-id="${highlightedFoodId}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }));
    localStorage.removeItem('fatLossHighlightFoodId');
    const timer = window.setTimeout(() => setHighlightedFoodId(null), 2600);
    return () => window.clearTimeout(timer);
  }, [foods, highlightedFoodId]);
  useEffect(() => {
    if (persisted.ready && persisted.hasSavedDraft && (editingId !== null || editingDraftId !== null || form.name.trim())) setEditorOpen(true);
  }, [persisted.ready, persisted.hasSavedDraft]);
  const setTextField = (key: keyof FoodForm, value: string) => setForm({ ...form, [key]: value });
  const setNumberField = (key: keyof FoodForm, value: number | null) => setForm({ ...form, [key]: value });
  const rememberListPosition = () => { listScrollRef.current = window.scrollY; };
  const openNewFood = () => {
    rememberListPosition();
    persisted.setValue({ editingId: null, editingDraftId: null, form: { ...emptyFoodForm } });
    setMessage('');
    setFoodError('');
    setEditorOpen(true);
  };
  const editFood = (food: FoodItem) => {
    rememberListPosition();
    persisted.setValue({ editingId: food.id, editingDraftId: null, form: foodFormFromItem(food) });
    setMessage('');
    setFoodError('');
    setEditorOpen(true);
  };
  const editDraft = (draft: FoodDraft) => {
    rememberListPosition();
    persisted.setValue({ editingId: null, editingDraftId: draft.id, form: foodFormFromDraft(draft) });
    setMessage(safeAiNote(draft.note));
    setFoodError('');
    setEditorOpen(true);
  };
  const closeEditor = (clearMessage = true) => {
    setEditorOpen(false);
    persisted.setValue({ editingId: null, editingDraftId: null, form: { ...emptyFoodForm } });
    persisted.clear().catch(console.error);
    if (clearMessage) setMessage('');
    setFoodError('');
    window.requestAnimationFrame(() => window.scrollTo({ top: listScrollRef.current }));
  };
  const foodFormError = () => {
    if (!form.name.trim()) return '食材名称不能为空。';
    if (form.basis_amount <= 0) return '营养基准数量必须大于 0。';
    if ([form.calories_per_100g, form.protein_per_100g, form.fat_per_100g, form.carbs_per_100g].some((value) => value < 0)) return '热量、蛋白、脂肪、碳水不能为负数。';
    return '';
  };
  const finishFoodSave = async (savedFood: FoodItem, successMessage: string) => {
    setMessage(successMessage);
    setEditorOpen(false);
    persisted.setValue({ editingId: null, editingDraftId: null, form: { ...emptyFoodForm } });
    persisted.clear().catch(console.error);
    await load();
    window.requestAnimationFrame(() => {
      window.scrollTo({ top: listScrollRef.current });
      setHighlightedFoodId(savedFood.id);
      window.setTimeout(() => setHighlightedFoodId((current) => current === savedFood.id ? null : current), 1800);
    });
  };
  const validateFoodForSave = () => {
    const validation = foodFormError();
    if (validation) { setFoodError(validation); return false; }
    if (foodSaveBusy) return false;
    return !form.estimated || window.confirm(`该食材属于估算数据${form.estimate_error_percent ? `，预计误差 ${form.estimate_error_percent}%` : ''}。确认后仍会永久标记为估算，继续吗？`);
  };
  const foodPayload = () => ({ ...form, name: form.name.trim(), confirmed_at: form.estimated ? new Date().toISOString() : form.confirmed_at });
  const createFood = async () => {
    if (!validateFoodForSave()) return;
    setFoodSaveBusy(true);
    setFoodError('');
    try {
      const saved = await api<FoodItem>('/api/foods', { method: 'POST', body: JSON.stringify(foodPayload()) });
      await finishFoodSave(saved, '食材已新增。');
    } catch (exc) {
      setFoodError(exc instanceof Error ? exc.message : '食材保存失败');
    } finally {
      setFoodSaveBusy(false);
    }
  };
  const updateFood = async () => {
    if (editingId === null) { setFoodError('编辑目标已丢失，请关闭后重新打开该食材。'); return; }
    if (!validateFoodForSave()) return;
    const targetId = editingId;
    setFoodSaveBusy(true);
    setFoodError('');
    try {
      const saved = await api<FoodItem>(`/api/foods/${targetId}`, { method: 'PUT', body: JSON.stringify(foodPayload()) });
      await finishFoodSave(saved, '食材已更新。');
    } catch (exc) {
      setFoodError(exc instanceof Error ? exc.message : '食材更新失败');
    } finally {
      setFoodSaveBusy(false);
    }
  };
  const deleteFood = async (id: number) => {
    const ok = window.confirm('确定停用这个食材吗？默认食材库会隐藏它，历史饮食日志会保留当时的营养快照。');
    if (!ok) return;
    try {
      await api(`/api/foods/${id}`, { method: 'DELETE' });
      if (editorOpen) closeEditor(false);
      setMessage('食材已停用，可在数据保险库的回收站恢复。');
      await load();
    } catch (exc) {
      setFoodError(exc instanceof Error ? exc.message : '停用失败');
    }
  };
  const permanentDeleteFood = async (id: number) => {
    const ok = window.confirm('永久删除不可恢复。只有未被饮食日志引用的食材才能永久删除，确定继续吗？');
    if (!ok) return;
    try {
      await api(`/api/foods/${id}/permanent`, { method: 'DELETE' });
      if (editorOpen) closeEditor(false);
      setMessage('食材已永久删除。');
      await load();
    } catch (exc) {
      setFoodError(exc instanceof Error ? exc.message : '永久删除失败');
    }
  };
  const deleteDraft = async (id: number) => {
    await api(`/api/food-drafts/${id}`, { method: 'DELETE' });
    if (editingDraftId === id) closeEditor();
    await load();
  };
  const categories = taxonomy.categories;
  const toggleTag = (value: string) => {
    const values = form.tags.split(',').map((item) => item.trim()).filter(Boolean);
    setTextField('tags', (values.includes(value) ? values.filter((item) => item !== value) : [...values, value]).join(','));
  };
  const toggleFoodDetails = (id: number) => setExpandedFoodIds((current) => {
    const next = new Set(current);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });
  return (
    <section className="food-library-layout">
      <div className="panel">
        <div className="panel-header">
          <h1>食材库</h1>
          <button onClick={openNewFood}><Plus size={16} />手动新增</button>
        </div>
        <p className="plain">这里是全局共享食材库。所有成员的饮食日志都可以调用同一套食材数据。</p>
        {message && !editorOpen && <div className={message.includes('失败') ? 'error-box' : 'success-box'}>{message}</div>}
        <div className="food-filters">
          <label><Search size={15} />搜索<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="食材名、别名、品牌" /></label>
          <label>分类<select value={category} onChange={(event) => setCategory(event.target.value)}><option value="">全部</option>{categories.map((item) => <option value={item} key={item}>{item}</option>)}</select></label>
          <label>标签<input value={tag} onChange={(event) => setTag(event.target.value)} placeholder="如 早餐" /></label>
        </div>
        <div className="food-list">
          {foods.map((food) => (
            <div className={`food-card ${highlightedFoodId === food.id ? 'just-saved' : ''}`} data-food-id={food.id} key={food.id}>
              <button className="food-card-main" onClick={() => editFood(food)}>
              {food.media_urls?.[0] ? <img src={food.media_urls[0]} alt={food.name} /> : <div className="food-photo-placeholder"><Package size={24} /></div>}
              <span>{food.brand ? `${food.brand} · ` : ''}{food.name}{food.estimated && <i className="estimate-badge">{food.data_status === 'confirmed_estimate' ? '人工确认估算' : '估算·待确认'}</i>}</span>
              <small>{food.category} · {food.tags || '无标签'} · {food.calories_per_100g} kcal/{food.basis_amount}{food.basis_unit === 'serving' ? '份' : food.basis_unit}</small>
              <em>{food.data_status === 'package_label' && food.protein_per_100g === 0 && food.fat_per_100g === 0 && food.carbs_per_100g === 0 ? '蛋白、碳水、脂肪：待确认' : `蛋白 ${food.protein_per_100g}g · 碳水 ${food.carbs_per_100g}g · 脂肪 ${food.fat_per_100g}g · 纤维 ${food.fiber_per_100g}g`}</em>
              </button>
              <div className="food-card-actions">
                <button onClick={() => editFood(food)}><Pencil size={14} />编辑</button>
                <button onClick={() => toggleFoodDetails(food.id)} aria-expanded={expandedFoodIds.has(food.id)}>{expandedFoodIds.has(food.id) ? '收起详情' : '展开详情'}</button>
                <button className="danger-ghost" onClick={() => deleteFood(food.id)}><Trash2 size={14} />停用</button>
                <button className="danger-ghost" onClick={() => permanentDeleteFood(food.id)}><Trash2 size={14} />永久删除</button>
              </div>
              {expandedFoodIds.has(food.id) && <div className="food-card-details">
                <div><strong>配料</strong><p>{food.ingredients_text || '未记录'}</p></div>
                <div><strong>营养表原文</strong><p>{food.nutrition_text || '未记录'}</p></div>
                <div><strong>烹饪与计算假设</strong><p>{food.cooking_assumptions || '按当前状态每100g记录'}{food.yield_rate ? `；出品率 ${food.yield_rate}` : ''}</p><small>{food.calculation_basis || food.estimation_basis}</small></div>
                <div><strong>完整营养成分 · 每 {food.basis_amount}{food.basis_unit === 'serving' ? '份' : food.basis_unit}</strong><NutrientReadout record={food} source="food" /></div>
              </div>}
            </div>
          ))}
          {foods.length === 0 && <Empty text="没有匹配食材，可以手动新增或上传配料/营养成分表生成草稿。" />}
        </div>
      </div>
      {editorOpen && <div className="food-editor-layer" role="dialog" aria-modal="true" aria-label={editingDraftId ? '核对食材草稿' : editingId !== null ? '编辑食材' : '新增食材'}>
        <button className="food-editor-backdrop" onClick={() => closeEditor()} aria-label="关闭食材编辑器" />
        <aside className="food-editor-drawer form-panel">
          <div className="drawer-head food-editor-head"><div><span className="eyebrow">食材资料</span><h2>{editingDraftId ? '核对食材草稿' : editingId !== null ? '编辑食材' : '新增食材'}</h2></div><button onClick={() => closeEditor()} aria-label="关闭食材编辑器"><X size={18} /></button></div>
        {editingDraftId && drafts.find((draft) => draft.id === editingDraftId) ? <FoodDraftConfirmForm
          draft={drafts.find((draft) => draft.id === editingDraftId)!}
          onSaved={(food) => { finishFoodSave(food, '食材草稿已确认入库。').catch(console.error); }}
          onDiscarded={() => { closeEditor(); load().catch(console.error); }}
        /> : <>
          {persisted.hasSavedDraft && <div className="draft-resume"><ShieldCheck size={15} />表单已自动续接</div>}
          {message && <div className={message.includes('失败') ? 'error-box' : 'success-box'}>{message}</div>}
          {foodError && <div className="error-box">{foodError}</div>}
          {form.media_urls.length > 0 && <div className="food-gallery">{form.media_urls.map((url, index) => <img src={url} alt={`食材照片${index + 1}`} key={url} />)}</div>}
          <div className="settings-grid compact-grid">
          <label>名称<input value={form.name} onChange={(event) => setTextField('name', event.target.value)} /></label>
          <label>品牌<input value={form.brand} onChange={(event) => setTextField('brand', event.target.value)} /></label>
          <label>分类<select value={form.category} onChange={(event) => setTextField('category', event.target.value)}>{taxonomy.categories.map((item) => <option key={item}>{item}</option>)}</select></label>
          <label>标签<input value={form.tags} onChange={(event) => setTextField('tags', event.target.value)} placeholder="逗号分隔" /></label>
          <div className="wide-field tag-picker" aria-label="标准标签">{taxonomy.standard_tags.map((item) => <button type="button" className={form.tags.split(',').includes(item) ? 'selected' : ''} onClick={() => toggleTag(item)} key={item}>{item}</button>)}</div>
          <label>规格<input value={form.spec} onChange={(event) => setTextField('spec', event.target.value)} /></label>
          <label>条形码/编号<input value={form.barcode} onChange={(event) => setTextField('barcode', event.target.value)} /></label>
          <label>每份克重<input type="number" value={form.serving_size_g ?? ''} onChange={(event) => setNumberField('serving_size_g', event.target.value ? Number(event.target.value) : null)} /></label>
          <label>营养基准数量<input type="number" value={form.basis_amount} onChange={(event) => setNumberField('basis_amount', Number(event.target.value))} /></label>
          <label>营养基准单位<select value={form.basis_unit} onChange={(event) => setTextField('basis_unit', event.target.value)}><option value="g">克 g</option><option value="ml">毫升 ml</option><option value="serving">份</option></select></label>
          <label>密度 g/ml（可选）<input type="number" step="0.01" value={form.density_g_per_ml ?? ''} onChange={(event) => setNumberField('density_g_per_ml', event.target.value ? Number(event.target.value) : null)} /></label>
          <label>每份容量 ml（可选）<input type="number" value={form.serving_volume_ml ?? ''} onChange={(event) => setNumberField('serving_volume_ml', event.target.value ? Number(event.target.value) : null)} /></label>
          <label>热量 kcal/基准<input type="number" value={form.calories_per_100g} onChange={(event) => setNumberField('calories_per_100g', Number(event.target.value))} /></label>
          <label>标签原始能量<input type="number" value={form.raw_energy_value ?? ''} onChange={(event) => setNumberField('raw_energy_value', event.target.value ? Number(event.target.value) : null)} /></label>
          <label>原始能量单位<select value={form.raw_energy_unit} onChange={(event) => setTextField('raw_energy_unit', event.target.value)}><option value="kcal">kcal</option><option value="kJ">kJ</option></select></label>
          <label>蛋白 g/基准<input type="number" value={form.protein_per_100g} onChange={(event) => setNumberField('protein_per_100g', Number(event.target.value))} /></label>
          <label>脂肪 g/基准<input type="number" value={form.fat_per_100g} onChange={(event) => setNumberField('fat_per_100g', Number(event.target.value))} /></label>
          <label>碳水 g/基准<input type="number" value={form.carbs_per_100g} onChange={(event) => setNumberField('carbs_per_100g', Number(event.target.value))} /></label>
          <label className="wide-field">配料表原文<textarea value={form.ingredients_text} onChange={(event) => setTextField('ingredients_text', event.target.value)} /></label>
          <label className="wide-field">营养成分表原文<textarea value={form.nutrition_text} onChange={(event) => setTextField('nutrition_text', event.target.value)} /></label>
          <label className="check-field"><input type="checkbox" checked={form.estimated} onChange={(event) => setForm({ ...form, estimated: event.target.checked })} />常规实物估算值（如鸡块、鸡腿）</label>
          {form.estimated && <div className="wide-field estimate-warning"><strong>估算数据 · 需要人工确认</strong><span>{form.estimate_error_percent != null ? `预计误差 ${form.estimate_error_percent}%` : '误差范围尚未确定'}；保存后仍会保留估算标记。</span></div>}
          </div>
          <details className="full-nutrition-editor" open>
            <summary>完整营养成分（具体数值）</summary>
            <p className="plain">按当前营养基准填写；不知道的项目保留 0，展示时会标记为“未录入”。总糖与添加糖请分开填写。</p>
            <FoodNutrientFields form={form} onChange={(key, value) => setNumberField(key, value)} />
          </details>
          <div className="button-row food-editor-actions">
            <button className="primary" onClick={editingId !== null ? updateFood : createFood} disabled={foodSaveBusy || Boolean(foodFormError())}><Save size={16} />{foodSaveBusy ? '保存中...' : editingId !== null ? '保存修改' : '新增食材'}</button>
            {editingId !== null && <button className="danger-ghost" onClick={() => deleteFood(editingId)}><Trash2 size={16} />停用食材</button>}
            {editingId !== null && <button className="danger-ghost" onClick={() => permanentDeleteFood(editingId)}><Trash2 size={16} />永久删除</button>}
          </div>
        </>}
        </aside>
      </div>}
      <div className="panel wide">
        <h2>待确认食材草稿</h2>
        <div className="draft-list">
          {drafts.map((draft) => (
            <div className="draft-card" key={draft.id}>
              <div className="draft-top">
                <strong>{draft.brand ? `${draft.brand} · ` : ''}{draft.name}</strong>
                <span>{Math.round(draft.confidence * 100)}%</span>
              </div>
              <p>{safeAiNote(draft.note) || '请核对后确认入库。'}</p>
              <div className="nutrition-line">
                <span>{draft.calories_per_100g} kcal/100g</span>
                <span>蛋白 {draft.protein_per_100g}g</span>
                <span>碳水 {draft.carbs_per_100g}g</span>
                <span>脂肪 {draft.fat_per_100g}g</span>
              </div>
              <div className="button-row">
                <button onClick={() => editDraft(draft)}><Check size={16} />核对</button>
                <button className="danger-ghost" onClick={() => deleteDraft(draft.id)}><Trash2 size={16} />删除草稿</button>
              </div>
            </div>
          ))}
          {drafts.length === 0 && <Empty text="还没有待确认食材草稿。" />}
        </div>
      </div>
    </section>
  );
}

type ChatSessionSummary = { id: number; title: string; message_count: number; last_message: string; created_at: string; updated_at: string };
type AIConfig = { id: number | null; name: string; base_url: string; text_model: string; vision_model: string; timeout_seconds: number; api_key_configured: boolean; api_key_masked: string; source: string; is_active?: boolean; last_error?: string; last_error_at?: string | null; last_test_ok?: boolean | null; last_test_message?: string; last_test_at?: string | null; updated_at?: string };
type AssistantActionConfirm = { status: string; action_type: string; created_entity_type: string; created_entity_id: number; message: string; module: string; group_id: string };
type AssistantActionGroupResult = { group_id: string; actions: AssistantAction[]; confirmed: number; failed: number; status: string; assistant_message_id?: number; turn_id?: string };
type ChatTimeline = { session_id: number; messages: ChatMessage[]; action_groups: AssistantActionGroupResult[] };

function signalTimelineChanged(sessionId: number | null) {
  window.dispatchEvent(new CustomEvent('assistant-timeline-changed', { detail: { sessionId } }));
}

function MarkdownMessage({ message }: { message: ChatMessage }) {
  const modeLabel = message.mode?.startsWith('structured_') ? '结构化方案' : message.mode === 'ai' ? 'AI 回答' : '本地分析';
  return <div className={`message ${message.role}`}>
    {message.attachments?.map((item) => <figure className="chat-attachment" key={item.url}><img src={item.url} alt={item.name} /><figcaption>{item.name}</figcaption></figure>)}
    {message.role === 'assistant' && message.mode && <span className={`answer-mode ${message.mode}`} title={message.notice}>{modeLabel}</span>}
    <Suspense fallback={<p>{message.content}</p>}><MarkdownContent content={message.content} /></Suspense>
  </div>;
}

function actionPayloadRows(action: AssistantAction): Array<[string, string]> {
  const payload = action.payload || {};
  if (action.action_type === 'create_food_draft') return [['食材', String(payload.name ?? '')], ['分类', String(payload.category ?? '待分类')], ['热量', `${payload.calories_per_100g ?? 0} kcal/100g`]];
  if (action.action_type === 'create_food_item') return [['保存到', '食材库'], ['食材', String(payload.name ?? '')], ['热量', `${payload.calories_per_100g ?? 0} kcal/100g`], ['蛋白/脂肪/碳水', `${payload.protein_per_100g ?? 0}/${payload.fat_per_100g ?? 0}/${payload.carbs_per_100g ?? 0} g/100g`], ['纤维/糖', `${payload.fiber_per_100g ?? 0}/${payload.sugar_per_100g ?? 0} g/100g`], ['钠', `${payload.sodium_mg_per_100g ?? 0} mg/100g`], ['配料估算', String(payload.ingredients_text || '图片未识别到')], ['估算依据', String(payload.estimation_basis || '餐食照片目测估算')]];
  if (action.action_type === 'create_meal_log') {
    const unit = payload.amount_unit === 'serving' ? '份' : String(payload.amount_unit ?? 'g');
    return [['保存到', '当天饮食记录'], ['日期', String(payload.meal_date ?? '')], ['餐次', String(payload.meal_type ?? '')], ['食物', String(payload.food_name ?? '')], ['估算份量', `${payload.amount ?? ''} ${unit} · 约 ${payload.grams ?? '?'}g`], ['估算热量', payload.calories_estimate ? `${payload.calories_estimate} kcal（${payload.estimate_min_kcal ?? '?'}-${payload.estimate_max_kcal ?? '?'}）` : '按食材库换算'], ['蛋白/脂肪/碳水', `${payload.protein_g ?? 0}/${payload.fat_g ?? 0}/${payload.carbs_g ?? 0} g`], ['份量说明', String(payload.serving_description || '未记录')], ['估算假设', String(payload.cooking_assumptions || '无额外假设')], ['估算依据', String(payload.estimation_basis || '未记录')]];
  }
  if (action.action_type === 'create_body_log') return [['保存到', '趋势解释 / 身体数据'], ['日期', String(payload.log_date ?? '')], ['体重', `${payload.weight_kg ?? ''} kg`], ['体脂', payload.body_fat_percent == null ? '--' : `${payload.body_fat_percent}%`], ['肌肉量', payload.muscle_kg == null ? '--' : `${payload.muscle_kg} kg`], ['肌肉率', payload.muscle_rate_percent == null ? '--' : `${payload.muscle_rate_percent}%`], ['BMI', String(payload.bmi ?? '--')]];
  if (action.action_type === 'create_training_plan') return [['名称', String(payload.name ?? '')], ['频率', String(payload.weekday ?? '')], ['目标', String(payload.goal ?? '')]];
  if (action.action_type === 'create_workout_log') return [['保存到', '运动记录'], ['日期', String(payload.log_date ?? '')], ['训练', String(payload.workout_type ?? '')], ['时长', `${payload.duration_minutes ?? ''} 分钟`], ['估算消耗', `${payload.estimated_calories_kcal ?? '--'} kcal`], ['用途', '只记录，不增加可吃额度']];
  const labels: Record<string, string> = { calorie_target: '热量目标', protein_target_g: '蛋白目标', activity_level: '活动水平', deficit_level: '减脂速度', restrictions: '忌口', weight_kg: '体重', waist_cm: '腰围', body_fat_percent: '体脂', muscle_rate_percent: '肌肉率', amount: '数量', amount_unit: '单位', duration_minutes: '时长', weekday: '训练日', calories_per_100g: '热量/100g', protein_per_100g: '蛋白/100g' };
  return Object.entries(payload).filter(([key]) => !['profile_id', 'target_id', 'note', 'source'].includes(key)).slice(0, 6).map(([key, value]) => {
    const oldValue = action.before?.[key];
    return [labels[key] || key, oldValue !== undefined ? `${String(oldValue)} → ${String(value ?? '')}` : String(value ?? '')];
  });
}

const ACTION_STATUS_LABELS: Record<AssistantAction['status'], string> = { draft: '待确认', ready: '可查看', needs_selection: '请选择目标', confirmed: '已执行', cancelled: '已取消', blocked: '已阻止', failed: '执行失败', expired: '已过期' };
const MODULE_LABELS: Record<string, string> = { home: '今日首页', photo: '发送照片', foods: '食材库', chat: 'AI 对话', meals: '饮食日志', training: '训练计划', trend: '趋势解释', calendar: '日历', data: '数据保险库', settings: '设置' };

function AssistantActionCard({ action, onConfirm, onCancel, onSelect, onEdit, onReplan, onNavigate }: { action: AssistantAction; onConfirm: (action: AssistantAction) => Promise<void>; onCancel: (id: number) => Promise<void>; onSelect: (id: number, candidateId: number) => Promise<void>; onEdit: (action: AssistantAction, payload: Record<string, unknown>) => Promise<void>; onReplan: (action: AssistantAction, instruction: string) => Promise<void>; onNavigate: (module: string) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [editing, setEditing] = useState(false);
  const [replanning, setReplanning] = useState(false);
  const [instruction, setInstruction] = useState('');
  const [draftPayload, setDraftPayload] = useState<Record<string, unknown>>(action.payload);
  useEffect(() => { setDraftPayload(action.payload); }, [action.payload, action.version]);
  const operation = useOperationTask();
  const confirmed = action.status === 'confirmed';
  const terminal = ['confirmed', 'cancelled'].includes(action.status);
  const reliability = action.confidence >= 0.8 ? '高' : action.confidence >= 0.55 ? '中' : '低';
  const warnings = [...(action.validation_warnings || []), ...(action.validation?.warnings || [])].filter((item, index, rows) => rows.indexOf(item) === index);
  const confirm = async () => {
    if (busy || confirmed) return;
    setBusy(true);
    setError('');
    operation.start('正在执行动作', `目标：${MODULE_LABELS[action.module] || action.module}`);
    try {
      await onConfirm(action);
      operation.finish('success', '动作已完成', `已写入${MODULE_LABELS[action.result_module || action.module] || '对应模块'}。`);
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : '确认失败';
      setError(message);
      operation.finish('error', '动作执行失败', message);
    } finally {
      setBusy(false);
    }
  };
  const cancel = async () => { if (busy) return; setBusy(true); setError(''); operation.start('正在取消动作', action.title); try { await onCancel(action.id); operation.finish('noop', '动作已取消', '没有写入任何正式数据。'); } catch (exc) { const message = exc instanceof Error ? exc.message : '取消失败'; setError(message); operation.finish('error', '取消失败', message); } finally { setBusy(false); } };
  const editableEntries = Object.entries(action.field_schema || {});
  const firstError = action.validation?.field_errors?.[0]?.field;
  const content = <div className={`assistant-action-card ${action.risk_level} status-${action.status}`}>
    <div className="action-card-head"><div><span>{ACTION_STATUS_LABELS[action.status]} · {MODULE_LABELS[action.module] || action.module}</span><strong>{action.title}</strong>{action.target_summary && <small>{action.target_summary}</small>}</div><em>{reliability}</em></div>
    <div className="recognition-reliability">识别可靠性：{reliability}{warnings[0] ? ` · ${warnings[0]}` : ' · 字段完整且符合当前校验规则'}</div>
    {!editing && <div className="action-payload-grid">{actionPayloadRows(action).map(([key, value]) => <div key={key}><span>{key}</span><b>{value || '--'}</b></div>)}</div>}
    {editing && <div className="action-edit-grid">{editableEntries.map(([key, meta]) => <label key={key} className={action.validation?.field_errors?.some((item) => item.field === key) ? 'field-invalid' : ''}><span>{meta.label}{meta.unit ? `（${meta.unit}）` : ''}</span>{meta.type === 'select' ? <select id={`assistant-action-${action.id}-${key}`} value={String(draftPayload[key] ?? '')} onChange={(event) => setDraftPayload((current) => ({ ...current, [key]: event.target.value }))}>{meta.options?.map((option) => <option key={option} value={option}>{option}</option>)}</select> : meta.type === 'textarea' ? <textarea id={`assistant-action-${action.id}-${key}`} value={String(draftPayload[key] ?? '')} onChange={(event) => setDraftPayload((current) => ({ ...current, [key]: event.target.value }))} /> : <input id={`assistant-action-${action.id}-${key}`} type={meta.type === 'number' ? 'number' : meta.type === 'date' ? 'date' : 'text'} min={meta.min} max={meta.max} value={String(draftPayload[key] ?? '')} onChange={(event) => setDraftPayload((current) => ({ ...current, [key]: meta.type === 'number' ? Number(event.target.value) : event.target.value }))} />}{action.validation?.field_errors?.filter((item) => item.field === key).map((item) => <small key={item.message}>{item.message}</small>)}</label>)}</div>}
    {action.candidates?.length > 0 && <div className="action-candidates"><span>请选择准确记录</span>{action.candidates.map((candidate) => <button key={candidate.id} onClick={() => onSelect(action.id, candidate.id)} disabled={busy}>{candidate.label}</button>)}</div>}
    {warnings.length ? <div className="action-warnings">{warnings.map((warning) => <span key={warning}>{warning}</span>)}</div> : null}
    {action.result_message && <div className="success-box">{action.result_message}</div>}
    {error && <div className="error-box">{error}</div>}
    {action.status === 'draft' && action.validation?.valid === false && <div className="operation-noop">尚未执行：{warnings.join('；') || '字段校验未通过，请先编辑。'}</div>}
    {firstError && !editing && <button className="inline-focus-error" onClick={() => { setEditing(true); window.setTimeout(() => document.getElementById(`assistant-action-${action.id}-${firstError}`)?.focus(), 0); }}>定位第一个错误字段</button>}
    <OperationProgress task={operation.task} compact />
    {replanning && <div className="action-replan"><input value={instruction} onChange={(event) => setInstruction(event.target.value)} placeholder="例如：重量改成 180 克，日期改成明天" /><button onClick={async () => { if (!instruction.trim()) return; setBusy(true); try { await onReplan(action, instruction.trim()); setReplanning(false); setInstruction(''); } catch (exc) { setError(exc instanceof Error ? exc.message : '重新规划失败'); } finally { setBusy(false); } }}>重新规划</button></div>}
    <div className="button-row">
      {action.status === 'draft' && !editing && <button className="primary" onClick={confirm} disabled={busy || action.validation?.valid === false}><Check size={15} />{busy ? '确认中...' : '确认执行'}</button>}
      {action.status === 'draft' && !editing && <button onClick={() => { setDraftPayload(action.payload); setEditing(true); }}><Pencil size={15} />编辑字段</button>}
      {action.status === 'draft' && editing && <button className="primary" onClick={async () => { const changes = Object.fromEntries(editableEntries.filter(([key]) => draftPayload[key] !== action.payload[key]).map(([key]) => [key, draftPayload[key]])); setBusy(true); try { await onEdit(action, changes); setEditing(false); } catch (exc) { setError(exc instanceof Error ? exc.message : '保存编辑失败'); } finally { setBusy(false); } }} disabled={busy}><Save size={15} />保存并校验</button>}
      {action.status === 'draft' && editing && <button onClick={() => setEditing(false)}>放弃编辑</button>}
      {['draft', 'needs_selection', 'failed', 'expired'].includes(action.status) && <button onClick={() => setReplanning((value) => !value)}><Sparkles size={15} />告诉 AI 怎么改</button>}
      {['draft', 'needs_selection', 'ready'].includes(action.status) && <button onClick={cancel} disabled={busy}><X size={15} />取消</button>}
      {(confirmed || action.status === 'ready') && <button onClick={() => onNavigate(String(action.payload.target_module || action.result_module || action.module))}><ArrowRightIcon />查看{MODULE_LABELS[String(action.payload.target_module || action.result_module || action.module)] || '对应模块'}</button>}
    </div>
  </div>;
  if (terminal) return <details className={`assistant-action-collapsed status-${action.status}`}><summary>{ACTION_STATUS_LABELS[action.status]} · {action.title}{action.result_message ? ` · ${action.result_message}` : ''}</summary>{content}</details>;
  return content;
}

function ArrowRightIcon() { return <span aria-hidden="true">→</span>; }

function AssistantActionGroups({ actions, onConfirm, onConfirmGroup, onCancel, onCancelGroup, onSelect, onEdit, onReplan, onNavigate }: { actions: AssistantAction[]; onConfirm: (action: AssistantAction) => Promise<void>; onConfirmGroup: (groupId: string, actions: AssistantAction[]) => Promise<void>; onCancel: (id: number) => Promise<void>; onCancelGroup: (groupId: string) => Promise<void>; onSelect: (id: number, candidateId: number) => Promise<void>; onEdit: (action: AssistantAction, payload: Record<string, unknown>, conflictResolution?: string) => Promise<void>; onReplan: (action: AssistantAction, instruction: string) => Promise<void>; onNavigate: (module: string) => void }) {
  const groups = actions.reduce<Record<string, AssistantAction[]>>((result, action) => { const key = action.group_id || `single-${action.id}`; (result[key] ||= []).push(action); return result; }, {});
  const [busyGroup, setBusyGroup] = useState('');
  const operation = useOperationTask();
  const confirmAll = async (groupId: string, groupActions: AssistantAction[]) => {
    if (busyGroup) return;
    setBusyGroup(groupId);
    operation.start('正在批量保存', `${groupActions.length} 个动作将按顺序写入对应模块`);
    try {
      await onConfirmGroup(groupId, groupActions);
      operation.finish('success', '整组操作已完成', '食材、饮食、体重或运动已按动作卡标明的去向保存。');
    } catch (exc) {
      operation.finish('error', '批量保存失败', exc instanceof Error ? exc.message : '请检查失败项后重试');
    } finally {
      setBusyGroup('');
    }
  };
  return <>{Object.entries(groups).map(([groupId, groupActions]) => <section className="assistant-action-group" key={groupId}>
    {groupActions.length > 1 && <><div className="action-group-head"><div><strong>一次核对，批量保存</strong><span>{groupActions.length} 个动作 · 严格按当前批次和顺序执行</span></div><div className="button-row">{groupActions.some((item) => item.status === 'draft' && item.validation?.valid !== false) && <button className="primary" onClick={() => confirmAll(groupId, groupActions)} disabled={Boolean(busyGroup)}><Check size={15} />{busyGroup === groupId ? '批量保存中…' : '确认并保存全部'}</button>}{groupActions.some((item) => ['draft', 'ready', 'needs_selection', 'failed', 'expired'].includes(item.status)) && <button onClick={() => onCancelGroup(groupId)} disabled={Boolean(busyGroup)}><X size={15} />取消整组</button>}</div></div><OperationProgress task={busyGroup === groupId ? operation.task : null} compact /></>}
    {groupActions.sort((a, b) => a.sequence - b.sequence).map((action) => action.action_type === 'create_food_item'
      ? <FoodActionCard action={action} onConfirm={onConfirm} onCancel={onCancel} onEdit={onEdit} onNavigate={onNavigate} key={action.id} />
      : <AssistantActionCard action={action} onConfirm={onConfirm} onCancel={onCancel} onSelect={onSelect} onEdit={onEdit} onReplan={onReplan} onNavigate={onNavigate} key={action.id} />)}
  </section>)}</>;
}

function sessionGroupLabel(value: string): string {
  const date = new Date(value);
  const now = new Date();
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const diffDays = Math.floor((startToday - new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()) / 86400000);
  if (diffDays <= 0) return '今天';
  if (diffDays <= 7) return '最近 7 天';
  return '更早';
}

function ChatPage({ profileId, sessionId, setSessionId, onDataChanged, onNavigate }: { profileId: number | null; sessionId: number | null; setSessionId: (id: number | null) => void; onDataChanged: () => Promise<void>; onNavigate: (module: string) => void }) {
  const persisted = useModuleDraft(profileId, 'chat-compose', { text: '' });
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: 'assistant', content: '你可以直接让我查询、打开或操作饮食、食材、体重、训练、日历和设置。写入或修改会先生成动作卡，由你确认后执行。' }
  ]);
  const [actionGroups, setActionGroups] = useState<AssistantActionGroupResult[]>([]);
  const [pendingImages, setPendingImages] = useState<File[]>([]);
  const [imageIntent, setImageIntent] = useState<'auto' | 'meal' | 'label' | 'scale' | 'exercise' | 'advice'>('auto');
  const pendingImagePreviews = useMemo(() => pendingImages.map((file) => ({ file, url: URL.createObjectURL(file) })), [pendingImages]);
  const text = persisted.value.text;
  const setText = (text: string) => persisted.setValue({ text });
  const [busy, setBusy] = useState(false);
  const [imageBusy, setImageBusy] = useState(false);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [historyQuery, setHistoryQuery] = useState('');
  const [historyOpen, setHistoryOpen] = useState(false);
  const [configOpen, setConfigOpen] = useState(false);
  const [config, setConfig] = useState<AIConfig | null>(null);
  const [configs, setConfigs] = useState<AIConfig[]>([]);
  const [apiKey, setApiKey] = useState('');
  const [configMessage, setConfigMessage] = useState('');
  const [configMessageKind, setConfigMessageKind] = useState<'success' | 'error' | ''>('');
  const [configBusy, setConfigBusy] = useState(false);
  const imageOperation = useOperationTask();
  const chatOperation = useOperationTask();
  const endRef = useRef<HTMLDivElement | null>(null);
  const newChatRequestedRef = useRef(false);
  useEffect(() => () => { pendingImagePreviews.forEach((item) => URL.revokeObjectURL(item.url)); }, [pendingImagePreviews]);
  const addPendingImages = (files: File[]) => {
    const images = files.filter((file) => file.type.startsWith('image/'));
    if (!images.length) return;
    setPendingImages((current) => [...current, ...images].filter((file, index, rows) => rows.findIndex((item) => item.name === file.name && item.size === file.size && item.lastModified === file.lastModified) === index).slice(0, 8));
  };
  const loadSessions = async () => {
    if (!profileId) return;
    const rows = await api<ChatSessionSummary[]>(`/api/chat-sessions?profile_id=${profileId}`);
    setSessions(rows);
    if (sessionId && !rows.some((row) => row.id === sessionId)) setSessionId(rows[0]?.id ?? null);
    if (!sessionId && rows[0] && !newChatRequestedRef.current) setSessionId(rows[0].id);
  };
  const loadConfigs = async (preferredId?: number | null) => {
    const rows = await api<AIConfig[]>('/api/ai-configs');
    setConfigs(rows);
    const selected = rows.find((item) => item.id === preferredId) || rows.find((item) => item.is_active) || rows[0];
    if (selected) setConfig(selected);
    return rows;
  };
  const loadTimeline = async (targetSessionId: number | null = sessionId) => {
    if (!targetSessionId || !profileId) {
      setMessages([{ role: 'assistant', content: '新对话已准备好。直接说你现在最想解决的问题。' }]);
      setActionGroups([]);
      return;
    }
    const timeline = await api<ChatTimeline>(`/api/chat/${targetSessionId}/timeline?profile_id=${profileId}`);
    setMessages(timeline.messages);
    setActionGroups(timeline.action_groups);
  };
  useEffect(() => {
    loadSessions().catch(console.error);
    loadConfigs().catch(console.error);
    setPendingImages([]);
  }, [profileId]);
  useEffect(() => {
    loadTimeline().catch(console.error);
    const refresh = (event: Event) => { const detail = (event as CustomEvent<{ sessionId: number | null }>).detail; if (!detail?.sessionId || detail.sessionId === sessionId) loadTimeline().catch(console.error); };
    window.addEventListener('assistant-timeline-changed', refresh);
    return () => window.removeEventListener('assistant-timeline-changed', refresh);
  }, [sessionId, profileId]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, busy, imageBusy]);
  const send = async () => {
    if (!text.trim()) return;
    const userText = text.trim();
    newChatRequestedRef.current = false;
    setText('');
    setBusy(true);
    chatOperation.start('正在处理你的请求', '正在读取本次问题和相关记录');
    try {
      const result = await api<{ session_id: number; answer: string; saved_memories: string[]; mode: 'ai' | 'local'; notice: string; actions: AssistantAction[] }>('/api/chat', {
        method: 'POST',
        body: JSON.stringify({ profile_id: profileId, session_id: sessionId, message: userText })
      });
      setSessionId(result.session_id);
      await loadTimeline(result.session_id);
      signalTimelineChanged(result.session_id);
      const navigation = result.actions?.find((item) => item.action_type === 'navigate_module' && item.status === 'ready');
      if (navigation) onNavigate(String(navigation.payload.target_module || navigation.module));
      await loadSessions();
      chatOperation.finish('success', '请求已完成', result.actions?.length ? `已生成 ${result.actions.length} 个待确认动作。` : '已返回回答，没有执行数据写入。');
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : '发送失败，请稍后重试。';
      setMessages((items) => [...items, { role: 'assistant', content: message, mode: 'local' }]);
      chatOperation.finish('error', '请求失败', message);
    } finally {
      setBusy(false);
    }
  };
  const confirmAction = async (action: AssistantAction) => {
    await api<AssistantActionConfirm>(`/api/assistant/actions/${action.id}/confirm`, { method: 'POST', body: JSON.stringify({ version: action.version }) });
    await loadTimeline();
    signalTimelineChanged(sessionId);
    await onDataChanged();
    await loadSessions();
  };
  const confirmGroup = async (groupId: string, groupActions: AssistantAction[]) => {
    await api<AssistantActionGroupResult>(`/api/assistant/action-groups/${groupId}/confirm`, { method: 'POST', body: JSON.stringify({ versions: Object.fromEntries(groupActions.map((item) => [String(item.id), item.version])) }) });
    await loadTimeline();
    signalTimelineChanged(sessionId);
    await onDataChanged();
  };
  const cancelAction = async (id: number) => {
    await api<AssistantAction>(`/api/assistant/actions/${id}/cancel`, { method: 'POST' });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const cancelGroup = async (groupId: string) => { await api(`/api/assistant/action-groups/${groupId}/cancel`, { method: 'POST' }); await loadTimeline(); signalTimelineChanged(sessionId); };
  const selectCandidate = async (id: number, candidateId: number) => {
    await api<AssistantAction>(`/api/assistant/actions/${id}/select-candidate`, { method: 'POST', body: JSON.stringify({ candidate_id: candidateId }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const editAction = async (action: AssistantAction, payload: Record<string, unknown>, conflictResolution?: string) => {
    await api<AssistantAction>(`/api/assistant/actions/${action.id}`, { method: 'PATCH', body: JSON.stringify({ version: action.version, payload, conflict_resolution: conflictResolution }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const replanAction = async (action: AssistantAction, instruction: string) => {
    await api<AssistantAction>(`/api/assistant/actions/${action.id}/replan`, { method: 'POST', body: JSON.stringify({ version: action.version, instruction }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const sendImage = async () => {
    if (!pendingImages.length || imageBusy) {
      if (!pendingImages.length) imageOperation.finish('noop', '尚未执行', '请先选择至少一张图片。');
      return;
    }
    newChatRequestedRef.current = false;
    setImageBusy(true);
    imageOperation.start('正在上传图片', `${pendingImages.length} 张图片已加入同一批次`);
    try {
      const form = new FormData();
      pendingImages.forEach((file) => form.append('files', file));
      form.append('message', text.trim() || '请自动识别这批图片，估算份量和营养，并生成待确认打卡。');
      form.append('intent', imageIntent);
      if (profileId) form.append('profile_id', String(profileId));
      if (sessionId) form.append('session_id', String(sessionId));
      imageOperation.phase('图片已上传，AI 正在分类并提取字段', 32);
      const result = await api<{ session_id: number; answer: string; file_url: string; mode: 'ai' | 'local'; notice: string; actions: AssistantAction[] }>('/api/chat/image', { method: 'POST', body: form });
      imageOperation.phase('识别完成，正在生成分模块动作卡', 94);
      setSessionId(result.session_id);
      setText('');
      setPendingImages([]);
      await loadTimeline(result.session_id);
      signalTimelineChanged(result.session_id);
      await loadSessions();
      if (result.actions.length) {
        imageOperation.finish('success', '多图解析完成', `已生成 ${result.actions.length} 个待确认动作；核对一次后批量保存。`);
      } else {
        imageOperation.finish('noop', '识别完成，但未执行', result.notice || '没有足够可靠的字段，因此没有生成写入动作。');
      }
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : '图片识别失败。';
      setMessages((items) => [...items, { role: 'assistant', content: message }]);
      imageOperation.finish('error', '多图解析失败', message);
    } finally {
      setImageBusy(false);
    }
  };
  const saveConfig = async () => {
    if (!config) return;
    if (!config.id && !apiKey.trim()) {
      setConfigMessageKind('error');
      setConfigMessage('请先输入 API Key，再保存新配置。');
      return;
    }
    setConfigBusy(true);
    try {
      const updated = await api<AIConfig>(config.id ? `/api/ai-configs/${config.id}` : '/api/ai-configs', { method: config.id ? 'PUT' : 'POST', body: JSON.stringify({ name: config.name, base_url: config.base_url, text_model: config.text_model, vision_model: config.vision_model, timeout_seconds: config.timeout_seconds, api_key: apiKey || null }) });
      setConfig(updated);
      setApiKey('');
      await loadConfigs(updated.id);
      setConfigMessageKind('success');
      setConfigMessage(`“${updated.name}”已保存，密钥不会回显或导出。`);
    } catch (exc) {
      setConfigMessageKind('error');
      setConfigMessage(exc instanceof Error ? exc.message : '保存失败');
    } finally {
      setConfigBusy(false);
    }
  };
  const testConfig = async () => {
    if (!config) return;
    if (!config.id && !apiKey.trim()) {
      setConfigMessageKind('error');
      setConfigMessage('请先输入 API Key，再测试新配置。');
      return;
    }
    setConfigBusy(true);
    setConfigMessage('正在执行真实文本与无隐私图片识别测试…');
    setConfigMessageKind('');
    try {
      const result = await api<{ ok: boolean; message: string; config_name: string; base_url: string; model: string; elapsed_ms: number; text_ok: boolean; vision_ok: boolean }>('/api/ai-config/test', { method: 'POST', body: JSON.stringify({ config_id: config.id, name: config.name, base_url: config.base_url, text_model: config.text_model, vision_model: config.vision_model, timeout_seconds: config.timeout_seconds, api_key: apiKey || null }) });
      setConfigMessageKind(result.ok ? 'success' : 'error');
      setConfigMessage(result.ok ? `“${result.config_name}”文本与图片识别实测成功 · ${result.model} · ${result.elapsed_ms}ms。测试图不含私人数据。` : result.message);
      if (config.id) await loadConfigs(config.id);
    } catch (exc) {
      setConfigMessageKind('error');
      setConfigMessage(exc instanceof Error ? exc.message : '连接失败');
      if (config.id) await loadConfigs(config.id).catch(console.error);
    } finally {
      setConfigBusy(false);
    }
  };
  const activateConfig = async () => {
    if (!config?.id) return;
    setConfigBusy(true);
    try {
      const updated = await api<AIConfig>(`/api/ai-configs/${config.id}/activate`, { method: 'POST' });
      await loadConfigs(updated.id);
      setConfigMessageKind('success');
      setConfigMessage(`已启用“${updated.name}”，聊天和图片识别将统一使用这套配置。`);
    } catch (exc) {
      setConfigMessageKind('error');
      setConfigMessage(exc instanceof Error ? exc.message : '启用失败');
    } finally { setConfigBusy(false); }
  };
  const deleteConfig = async () => {
    if (!config?.id || !window.confirm(`确认删除“${config.name}”？此操作会同时删除它保存的 API Key。`)) return;
    setConfigBusy(true);
    try {
      await api(`/api/ai-configs/${config.id}`, { method: 'DELETE' });
      const rows = await loadConfigs();
      setConfigMessageKind('success');
      setConfigMessage(`配置已删除。当前剩余 ${rows.length} 套配置。`);
    } catch (exc) {
      setConfigMessageKind('error');
      setConfigMessage(exc instanceof Error ? exc.message : '删除失败');
    } finally { setConfigBusy(false); }
  };
  const newConfig = () => {
    setConfig({ id: null, name: '新 API 配置', base_url: '', text_model: '', vision_model: '', timeout_seconds: 45, api_key_configured: false, api_key_masked: '', source: 'none', is_active: false });
    setApiKey('');
    setConfigMessage('新配置不会继承其他配置的 API Key。');
    setConfigMessageKind('');
  };
  const filteredSessions = sessions.filter((item) => `${item.title} ${item.last_message}`.toLowerCase().includes(historyQuery.toLowerCase()));
  const groupedSessions = ['今天', '最近 7 天', '更早'].map((label) => ({ label, items: filteredSessions.filter((item) => sessionGroupLabel(item.updated_at || item.created_at) === label) })).filter((group) => group.items.length);
  return (
    <section className="chat-shell">
      <aside className={`chat-history ${historyOpen ? 'open' : ''}`}>
        <div className="history-head"><div><span className="eyebrow">私人教练档案</span><h2>对话历史</h2></div><button className="history-close" aria-label="关闭历史记录" onClick={() => setHistoryOpen(false)}><X size={17} /></button></div>
        <button className="new-chat-button" onClick={() => { newChatRequestedRef.current = true; setSessionId(null); setHistoryOpen(false); }}><Plus size={17} />新对话</button>
        <label className="history-search"><Search size={15} /><input value={historyQuery} onChange={(event) => setHistoryQuery(event.target.value)} placeholder="搜索历史" /></label>
        <div className="history-groups">
          {groupedSessions.map((group) => <div className="history-group" key={group.label}><strong>{group.label}</strong>{group.items.map((item) => <button className={sessionId === item.id ? 'selected' : ''} onClick={() => { setSessionId(item.id); setHistoryOpen(false); }} key={item.id}><MessageSquareText size={16} /><span><b>{item.title}</b><small>{item.last_message || `${item.message_count} 条消息`}</small></span><time>{new Date(item.updated_at || item.created_at).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}</time></button>)}</div>)}
          {filteredSessions.length === 0 && <Empty text="还没有匹配的对话。" />}
        </div>
      </aside>
      {historyOpen && <button className="history-backdrop" aria-label="关闭历史" onClick={() => setHistoryOpen(false)} />}
      <div className="chat-main panel" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); addPendingImages([...(event.dataTransfer.files ?? [])]); }}>
        <header className="chat-topbar"><div className="chat-title"><button className="mobile-history-button" aria-label="打开历史记录" onClick={() => setHistoryOpen(true)}><Menu size={18} /></button><div><span className="eyebrow">结合你的真实记录</span><h1>减脂 AI</h1></div></div><div className="button-row"><span className="conversation-state"><span />{sessionId ? '会话已续接' : '新会话'}</span>{sessionId ? <a className="button-like" href={`/api/chat/${sessionId}/export.md?profile_id=${profileId ?? ''}`} download={`chat-${sessionId}.md`} title="真实下载当前会话的 Markdown 文件"><Download size={16} />导出 Markdown</a> : <button disabled title="发送第一条消息后即可导出"><Download size={16} />导出 Markdown</button>}<button onClick={() => setConfigOpen(true)}><Settings2 size={16} />AI 设置</button></div></header>
        <div className="messages chat-thread">
          {messages.map((message, index) => <React.Fragment key={message.id ?? `${message.role}-${index}`}><MarkdownMessage message={message} />{message.role === 'assistant' && actionGroups.filter((group) => group.assistant_message_id === message.id).map((group) => <AssistantActionGroups actions={group.actions} onConfirm={confirmAction} onConfirmGroup={confirmGroup} onCancel={cancelAction} onCancelGroup={cancelGroup} onSelect={selectCandidate} onEdit={editAction} onReplan={replanAction} onNavigate={onNavigate} key={group.group_id} />)}</React.Fragment>)}
          {busy && <div className="message assistant typing-message"><span /><span /><span /></div>}
          {imageBusy && <div className="message assistant">正在处理本批图片，完成后会明确显示保存去向。</div>}
          <div ref={endRef} />
        </div>
        <div className="chat-composer">
          {pendingImages.length > 0 && <div className="pending-image-batch">
            <div className="pending-batch-head"><div><strong>本批待识别 · {pendingImages.length} 张</strong><span>只使用本批图片，不会串入之前的餐食或体重内容</span></div><button onClick={() => setPendingImages([])} disabled={imageBusy}><X size={15} />清空</button></div>
            <div className="pending-image-grid">{pendingImagePreviews.map(({ file, url }, index) => <figure key={`${file.name}-${file.lastModified}-${index}`}><img src={url} alt={file.name || `第 ${index + 1} 张图片`} /><figcaption><span>{index + 1}</span>{file.name || '剪贴板图片'}<button aria-label={`移除第${index + 1}张图片`} onClick={() => setPendingImages((items) => items.filter((_, itemIndex) => itemIndex !== index))} disabled={imageBusy}><X size={13} /></button></figcaption></figure>)}</div>
            <div className="image-intent-row"><label>本批目的<select value={imageIntent} onChange={(event) => setImageIntent(event.target.value as typeof imageIntent)} disabled={imageBusy}><option value="auto">智能分流并打卡</option><option value="meal">餐食 → 当天饮食</option><option value="label">包装/营养表 → 食材库</option><option value="scale">体重秤 → 趋势</option><option value="exercise">运动 → 消耗记录</option><option value="advice">只分析，不写入</option></select></label><small>智能分流会按图片证据生成复合动作，仍需你一次确认。</small></div>
          </div>}
          <OperationProgress task={imageOperation.task} />
          <OperationProgress task={chatOperation.task} />
          <div className="chat-input">
          <label className="icon-upload" title="选择多张图片给 AI 联合识别">
            <Camera size={16} />
            <input type="file" accept="image/png,image/jpeg,image/webp" multiple onChange={(event) => { addPendingImages([...(event.target.files ?? [])]); event.currentTarget.value = ''; }} />
          </label>
            <textarea rows={1} value={text} onChange={(event) => setText(event.target.value)} onPaste={(event) => { const files = [...event.clipboardData.files].filter((item) => item.type.startsWith('image/')); if (files.length) { event.preventDefault(); addPendingImages(files); } }} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); pendingImages.length ? sendImage() : send(); } }} placeholder={pendingImages.length ? '可补充：这是午餐、营养表、体重秤或今天的运动情况' : '直接问问题，或一次添加多张照片'} />
            <button className="primary send-button" onClick={() => pendingImages.length ? sendImage() : send()} disabled={busy || imageBusy || (!text.trim() && !pendingImages.length)}>{pendingImages.length ? <Sparkles size={16} /> : <Bot size={16} />}{imageBusy ? '处理中…' : pendingImages.length ? '识别并打卡' : '发送'}</button>
          </div>
          <div className="chat-drop-hint">最多 8 张：支持餐食多角度、包装正面、配料表、营养表、体重秤和运动截图混合发送。</div>
        </div>
      </div>
      {configOpen && <div className="modal-layer" role="dialog" aria-modal="true" aria-label="AI 设置"><button className="modal-backdrop" onClick={() => setConfigOpen(false)} aria-label="关闭设置" /><div className="ai-settings-sheet"><div className="drawer-head"><div><span className="eyebrow">连接与隐私</span><h2>AI 设置</h2></div><button onClick={() => setConfigOpen(false)}><X size={18} /></button></div><p className="plain">多套配置的密钥分别保存在 Windows 凭据中，不会回显或进入导出包。当前启用项统一用于聊天和图片识别。</p>{config && <div className="settings-grid compact-grid">
            <div className="wide-field config-picker"><label>已保存配置<select value={config.id ?? ''} onChange={(event) => { const item = configs.find((row) => row.id === Number(event.target.value)); if (item) { setConfig(item); setApiKey(''); setConfigMessage(''); setConfigMessageKind(''); } }}><option value="" disabled>{config.id ? '选择配置' : '正在编辑新配置'}</option>{configs.map((item) => <option value={item.id ?? ''} key={item.id}>{item.is_active ? '● 当前 · ' : ''}{item.name}</option>)}</select></label><button onClick={newConfig} disabled={configBusy}><Plus size={15} />新建</button></div>
            <label className="wide-field">配置名称<input value={config.name} onChange={(event) => setConfig({ ...config, name: event.target.value })} placeholder="例如：官方 OpenAI、备用接口" /></label>
            <label className="wide-field">Base URL<input value={config.base_url} onChange={(event) => setConfig({ ...config, base_url: event.target.value })} placeholder="https://api.openai.com/v1" /></label>
            <label>文本模型<input value={config.text_model} onChange={(event) => setConfig({ ...config, text_model: event.target.value })} /></label>
            <label>视觉模型<input value={config.vision_model} onChange={(event) => setConfig({ ...config, vision_model: event.target.value })} /></label>
            <label>超时秒数<input type="number" value={config.timeout_seconds} onChange={(event) => setConfig({ ...config, timeout_seconds: Number(event.target.value) })} /></label>
            <label>API Key<input type="password" autoComplete="new-password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder={config.api_key_masked ? `已保存 ${config.api_key_masked}；留空不覆盖` : '必须输入 API Key'} /></label>
            <div className={`wide-field secret-status ${config.is_active ? 'active-config' : ''}`}><ShieldCheck size={15} />{config.is_active ? '当前启用 · ' : ''}{config.api_key_configured ? `已保存 ${config.api_key_masked}` : '未配置 API Key'}{config.id ? ` · ${config.source}` : ' · 新配置不继承旧 Key'}</div>
            {config.last_error && <div className="wide-field ai-diagnostic"><strong>最近一次接口诊断</strong><span>{config.last_error}</span>{config.last_error_at && <small>{new Date(config.last_error_at).toLocaleString('zh-CN')}</small>}</div>}
            {config.last_test_at && <div className={`wide-field config-test-history ${config.last_test_ok ? 'passed' : 'failed'}`}><strong>最近文本/视觉实测 · {config.last_test_ok ? '成功' : '失败'}</strong><span>{config.last_test_message}</span><small>{new Date(config.last_test_at).toLocaleString('zh-CN')}</small></div>}
            <div className="button-row wide-field config-actions"><button className="primary" onClick={saveConfig} disabled={configBusy}><Save size={15} />{config.id ? '保存修改' : '保存新配置'}</button><button onClick={testConfig} disabled={configBusy}>{configBusy ? '正在测试…' : '真实测试文本与视觉'}</button>{config.id && !config.is_active && <button onClick={activateConfig} disabled={configBusy}>设为当前</button>}{config.id && <button className="danger-ghost" onClick={deleteConfig} disabled={configBusy || Boolean(config.is_active)}><Trash2 size={15} />删除</button>}</div>
            <p className="wide-field test-disclaimer">测试会真实调用文本和视觉模型并产生少量费用；视觉测试只使用程序生成的“42”图片，不包含私人数据。保存修改不会自动切换当前启用项。</p>
          </div>}
          {configMessage && <div className={configMessageKind === 'error' ? 'error-box' : configMessageKind === 'success' ? 'success-box' : 'info-box'}>{configMessage}</div>}</div></div>}
    </section>
  );
}

function MealsPage({ profileId, meals, refresh, entryDate, setEntryDate, setActive }: { profileId: number | null; meals: MealLog[]; refresh: () => Promise<void>; entryDate: string; setEntryDate: (value: string) => void; setActive: (key: string) => void }) {
  const persisted = useModuleDraft(profileId, 'meals', { name: '鸡蛋', amount: 100, unit: 'g' as 'g' | 'ml' | 'serving', actualWeight: '' as number | '', selectedFoodId: null as number | null });
  const { name, amount, unit, actualWeight, selectedFoodId } = persisted.value;
  const updateDraft = (patch: Partial<typeof persisted.value>) => persisted.setValue((current) => ({ ...current, ...patch }));
  const [foods, setFoods] = useState<FoodItem[]>([]);
  const [preview, setPreview] = useState<Record<string, number> | null>(null);
  const [error, setError] = useState('');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [showAllDates, setShowAllDates] = useState(false);
  const foodNameRef = useRef<HTMLInputElement>(null);
  const [editForm, setEditForm] = useState({ food_name: '', amount: 100, amount_unit: 'g' as 'g' | 'ml' | 'serving', actual_weight_g: '' as number | '', meal_date: today, meal_type: '午餐' });
  const dateGroups = useMemo(() => {
    const visible = showAllDates ? meals : meals.filter((meal) => meal.meal_date === entryDate);
    const groups = new Map<string, MealLog[]>();
    [...visible].sort((a, b) => b.meal_date.localeCompare(a.meal_date) || b.id - a.id).forEach((meal) => {
      const rows = groups.get(meal.meal_date) ?? [];
      rows.push(meal);
      groups.set(meal.meal_date, rows);
    });
    if (!showAllDates && !groups.has(entryDate)) groups.set(entryDate, []);
    return [...groups.entries()];
  }, [meals, entryDate, showAllDates]);
  const totalsFor = (rows: MealLog[]) => rows.reduce((totals, meal) => ({
    calories: totals.calories + meal.calories,
    protein: totals.protein + meal.protein_g,
    carbs: totals.carbs + meal.carbs_g,
    fat: totals.fat + meal.fat_g
  }), { calories: 0, protein: 0, carbs: 0, fat: 0 });
  const formatTotal = (value: number) => Number(value.toFixed(1));
  useEffect(() => {
    const query = encodeURIComponent(name.trim());
    api<FoodItem[]>(`/api/foods${query ? `?query=${query}` : ''}`).then(setFoods).catch(console.error);
  }, [name]);
  const selectFood = (value: string) => {
    const id = value ? Number(value) : null;
    updateDraft({ selectedFoodId: id });
    const food = foods.find((item) => item.id === id);
    if (food) updateDraft({ selectedFoodId: id, name: food.name, unit: food.basis_unit });
  };
  useEffect(() => {
    if (!selectedFoodId || amount <= 0) { setPreview(null); return; }
    const params = new URLSearchParams({ amount: String(amount), unit });
    if (actualWeight !== '') params.set('actual_weight_g', String(actualWeight));
    const timer = window.setTimeout(() => api<Record<string, number>>(`/api/foods/${selectedFoodId}/nutrition?${params}`).then((result) => { setPreview(result); setError(''); }).catch((exc) => { setPreview(null); setError(exc instanceof Error ? exc.message : '无法换算'); }), 250);
    return () => window.clearTimeout(timer);
  }, [selectedFoodId, amount, unit, actualWeight]);
  const save = async () => {
    try {
      await api('/api/meals/manual', { method: 'POST', body: JSON.stringify({ profile_id: profileId, food_id: selectedFoodId, food_name: name, grams: actualWeight || amount, amount, amount_unit: unit, actual_weight_g: actualWeight === '' ? null : actualWeight, meal_date: entryDate, meal_type: '加餐' }) });
      await persisted.clear();
      await refresh();
      setError('');
    } catch (exc) { setError(exc instanceof Error ? exc.message : '保存失败'); }
  };
  const beginEdit = (meal: MealLog) => {
    setEditingId(meal.id);
    setEditForm({
      food_name: meal.food_name,
      amount: meal.amount ?? meal.grams,
      amount_unit: meal.amount_unit ?? 'g',
      actual_weight_g: meal.amount_unit !== 'g' && meal.actual_weight_g ? meal.actual_weight_g : '',
      meal_date: meal.meal_date,
      meal_type: meal.meal_type
    });
    setError('');
  };
  const saveEdit = async (meal: MealLog) => {
    try {
      await api(`/api/meals/${meal.id}`, {
        method: 'PUT',
        body: JSON.stringify({ ...editForm, food_id: meal.food_name === editForm.food_name ? undefined : null, actual_weight_g: editForm.actual_weight_g === '' ? null : editForm.actual_weight_g })
      });
      setEditingId(null);
      setError('');
      await refresh();
    } catch (exc) { setError(exc instanceof Error ? exc.message : '修改失败'); }
  };
  const removeMeal = async (meal: MealLog) => {
    if (!window.confirm(`确定删除「${meal.food_name}」这条记录吗？删除前会自动备份，并可在数据保险库的回收站恢复。`)) return;
    try {
      await api(`/api/meals/${meal.id}`, { method: 'DELETE' });
      if (editingId === meal.id) setEditingId(null);
      setError('');
      await refresh();
    } catch (exc) { setError(exc instanceof Error ? exc.message : '删除失败'); }
  };
  const renderMealTable = (rows: MealLog[]) => <div className="meal-table-scroll"><table>
    <thead><tr><th>日期</th><th>餐次</th><th>食物</th><th>克重</th><th>热量</th><th>蛋白</th><th>碳水</th><th>脂肪</th><th>完整营养</th><th>来源</th><th className="actions-column">操作</th></tr></thead>
    <tbody>{rows.map((meal) => <React.Fragment key={meal.id}>
      <tr className={editingId === meal.id ? 'is-editing' : ''}><td>{meal.meal_date}</td><td>{meal.meal_type}</td><td>{meal.food_name}</td><td>{meal.amount ?? meal.grams}{meal.amount_unit === 'serving' ? '份' : meal.amount_unit || 'g'}{meal.actual_weight_g ? <small>（实重 {meal.actual_weight_g}g）</small> : null}</td><td>{meal.calories}</td><td>{meal.source === 'package_label_corrected' && meal.protein_g === 0 ? '待确认' : `${meal.protein_g}g`}</td><td>{meal.source === 'package_label_corrected' && meal.carbs_g === 0 ? '待确认' : `${meal.carbs_g}g`}</td><td>{meal.source === 'package_label_corrected' && meal.fat_g === 0 ? '待确认' : `${meal.fat_g}g`}</td><td><details className="meal-nutrient-details"><summary>查看具体数值</summary><NutrientReadout record={meal} source="meal" /></details></td><td>{meal.source}</td><td><div className="row-actions"><button className="icon-button" title="编辑记录" aria-label={`编辑${meal.food_name}`} onClick={() => beginEdit(meal)}><Pencil size={15} /></button><button className="icon-button danger" title="删除记录" aria-label={`删除${meal.food_name}`} onClick={() => removeMeal(meal)}><Trash2 size={15} /></button></div></td></tr>
      {editingId === meal.id && <tr className="meal-edit-row"><td colSpan={11}><div className="meal-edit-panel">
        <label>日期<input type="date" value={editForm.meal_date} onChange={(event) => setEditForm({ ...editForm, meal_date: event.target.value })} /></label>
        <label>餐次<input value={editForm.meal_type} onChange={(event) => setEditForm({ ...editForm, meal_type: event.target.value })} /></label>
        <label className="meal-edit-food">食物<input value={editForm.food_name} onChange={(event) => setEditForm({ ...editForm, food_name: event.target.value })} /></label>
        <label>数量<input type="number" min="0.1" step="0.1" value={editForm.amount} onChange={(event) => setEditForm({ ...editForm, amount: Number(event.target.value) })} /></label>
        <label>单位<select value={editForm.amount_unit} onChange={(event) => setEditForm({ ...editForm, amount_unit: event.target.value as 'g' | 'ml' | 'serving', actual_weight_g: event.target.value === 'g' ? '' : editForm.actual_weight_g })}><option value="g">克 g</option><option value="ml">毫升 ml</option><option value="serving">份</option></select></label>
        {editForm.amount_unit !== 'g' && <label>实称克重<input type="number" min="0.1" step="0.1" value={editForm.actual_weight_g} onChange={(event) => setEditForm({ ...editForm, actual_weight_g: event.target.value ? Number(event.target.value) : '' })} /></label>}
        <div className="meal-edit-actions"><button onClick={() => setEditingId(null)}>取消</button><button className="primary" onClick={() => saveEdit(meal)} disabled={!editForm.food_name.trim() || editForm.amount <= 0}><Save size={15} />保存并重算</button></div>
      </div></td></tr>}
    </React.Fragment>)}</tbody>
  </table></div>;
  return (
    <section className="panel meals-page">
      <div className="meal-page-head">
        <div><span className="eyebrow">按日期查看和补录</span><h1>饮食日志</h1></div>
        <label className="show-all-dates"><input type="checkbox" checked={showAllDates} onChange={(event) => setShowAllDates(event.target.checked)} />显示全部日期</label>
      </div>
      <div className="meal-date-toolbar">
        <button onClick={() => setEntryDate(shiftLocalDate(entryDate, -1))}>前一天</button>
        <button onClick={() => setEntryDate(localDateString())}>今天</button>
        <button onClick={() => setEntryDate(shiftLocalDate(entryDate, 1))}>后一天</button>
        <label>查看日期<input type="date" value={entryDate} onChange={(event) => setEntryDate(event.target.value)} /></label>
      </div>
      <div className="quick-add meal-quick-add">
          <input ref={foodNameRef} value={name} onChange={(event) => { updateDraft({ name: event.target.value, selectedFoodId: null }); setError(''); }} placeholder="搜索食材或自由输入" />
          <select value={selectedFoodId ?? ''} onChange={(event) => selectFood(event.target.value)}>
            <option value="">请选择可信食材</option>
            {foods.slice(0, 20).map((food) => <option value={food.id} key={food.id}>{food.brand ? `${food.brand} · ` : ''}{food.name} · {food.calories_per_100g} kcal/100g</option>)}
          </select>
          <input type="number" aria-label="实际数量" value={amount} onChange={(event) => updateDraft({ amount: Number(event.target.value) })} />
          <select aria-label="摄入单位" value={unit} onChange={(event) => updateDraft({ unit: event.target.value as 'g' | 'ml' | 'serving' })}><option value="g">克 g</option><option value="ml">毫升 ml</option><option value="serving">份</option></select>
          {unit !== 'g' && <input type="number" aria-label="实称克重" value={actualWeight} onChange={(event) => updateDraft({ actualWeight: event.target.value ? Number(event.target.value) : '' })} placeholder="实称克重（可选）" />}
          <button onClick={save} disabled={!name.trim() || amount <= 0}><Plus size={16} />新增到 {entryDate}</button>
      </div>
      {persisted.hasSavedDraft && <div className="draft-resume"><ShieldCheck size={15} />未完成录入已自动保存</div>}
      <p className="plain">按食材标签的 g、ml 或每份基准换算；跨容量/重量只有录入密度或实称克重时才计算。</p>
      {preview && <div className="nutrition-preview"><strong>本次预计</strong><span>{preview.calories} kcal</span><span>蛋白 {preview.protein_g}g</span><span>碳水 {preview.carbs_g}g</span><span>脂肪 {preview.fat_g}g</span></div>}
      {error && <div className="error-box">{error}</div>}
      <div className="meal-date-groups">{dateGroups.map(([date, rows]) => {
        const totals = totalsFor(rows);
        const nutrientTotals = Object.fromEntries(NUTRIENT_GROUPS.flatMap((group) => group.items).map((item) => [item.key, rows.reduce((sum, meal) => sum + numericValue(meal, String(item.key)), 0)]));
        return <section className="meal-date-group" key={date}>
          <div className="meal-date-summary"><div><span>{date === localDateString() ? '今天 · ' : ''}{date}</span><strong>{rows.length} 条记录</strong></div><div className="meal-summary-metrics"><span><b>{formatTotal(totals.calories)}</b> kcal</span><span>蛋白 <b>{formatTotal(totals.protein)}</b>g</span><span>碳水 <b>{formatTotal(totals.carbs)}</b>g</span><span>脂肪 <b>{formatTotal(totals.fat)}</b>g</span></div></div>
          {rows.length > 0 && <details className="day-nutrition-details"><summary>查看当天维生素、矿物质与必需脂肪酸合计</summary><p className="plain">未录入不代表实际为 0；合计来自食材库中已有的具体数值。</p><NutrientReadout record={nutrientTotals} source="meal" /></details>}
          {rows.length ? renderMealTable(rows) : <div className="meal-empty-state"><Utensils size={28} /><strong>{date} 还没有饮食记录</strong><span>可以手动新增，也可以发送餐食照片识别。</span><div className="button-row"><button className="primary" onClick={() => foodNameRef.current?.focus()}><Plus size={16} />新增饮食</button><button onClick={() => setActive('photo')}><Camera size={16} />发送照片</button></div></div>}
        </section>;
      })}</div>
      {showAllDates && dateGroups.length === 0 && <Empty text="还没有任何饮食记录。取消“显示全部日期”可回到指定日期新增。" />}
    </section>
  );
}

function TrainingPage({ profileId, refresh }: { profileId: number | null; refresh: () => Promise<void> }) {
  const defaultExercises: TrainingPlanExercise[] = [
    { name: '深蹲或腿举', sets: 3, reps: '8-12', intensity: '中等', note: '保留 2 次余力', sort_order: 0 },
    { name: '俯卧撑或卧推', sets: 3, reps: '8-12', intensity: '中等', note: '', sort_order: 1 },
    { name: '划船', sets: 3, reps: '10-12', intensity: '中等', note: '', sort_order: 2 },
    { name: '快走', sets: 1, reps: '30-45 分钟', intensity: '轻中等', note: '能说话但微喘', sort_order: 3 }
  ];
  const [plans, setPlans] = useState<TrainingPlan[]>([]);
  const [workouts, setWorkouts] = useState<WorkoutLog[]>([]);
  const persisted = useModuleDraft(profileId, 'training', { planName: '减脂周计划', weekday: '周一/周三/周五', goal: '力量训练 + 有氧', exercises: defaultExercises, type: '全身力量', duration: 35, selectedPlan: null as number | null, note: '' });
  const { planName, weekday, goal, exercises, type, duration, selectedPlan } = persisted.value;
  const updateDraft = (patch: Partial<typeof persisted.value>) => persisted.setValue({ ...persisted.value, ...patch });
  const [suggestionMessage, setSuggestionMessage] = useState('');
  const [savingWorkout, setSavingWorkout] = useState(false);
  const workoutOperation = useOperationTask();
  const loadTraining = async () => {
    const suffix = profileId ? `?profile_id=${profileId}` : '';
    const [planData, workoutData] = await Promise.all([
      api<TrainingPlan[]>(`/api/training-plans${suffix}`),
      api<WorkoutLog[]>(`/api/workouts${suffix}`)
    ]);
    setPlans(planData);
    setWorkouts(workoutData);
  };
  useEffect(() => {
    loadTraining().catch(console.error);
  }, [profileId]);
  const updateExercise = (index: number, key: keyof TrainingPlanExercise, value: string | number) => {
    updateDraft({ exercises: exercises.map((item, itemIndex) => itemIndex === index ? { ...item, [key]: value } : item) });
  };
  const savePlan = async () => {
    await api('/api/training-plans', {
      method: 'POST',
      body: JSON.stringify({ profile_id: profileId, name: planName, weekday, goal, note: persisted.value.note, active: true, exercises })
    });
    await loadTraining();
  };
  const suggest = async () => {
    const result = await api<{ name: string; weekday: string; goal: string; note: string; exercises: TrainingPlanExercise[] }>(`/api/training/suggest${profileId ? `?profile_id=${profileId}` : ''}`, { method: 'POST' });
    updateDraft({ planName: result.name, weekday: result.weekday, goal: result.goal, exercises: result.exercises, note: result.note });
    setSuggestionMessage(result.note);
  };
  const deletePlan = async (id: number) => {
    await api(`/api/training-plans/${id}${profileId ? `?profile_id=${profileId}` : ''}`, { method: 'DELETE' });
    await loadTraining();
  };
  const save = async () => {
    if (savingWorkout) return;
    setSavingWorkout(true);
    workoutOperation.start('正在保存训练', '系统会估算消耗区间，但不会增加饮食额度');
    try {
      const result = await api<WorkoutLog>('/api/workouts', { method: 'POST', body: JSON.stringify({ profile_id: profileId, plan_id: selectedPlan, log_date: today, workout_type: type, duration_minutes: duration, intensity: '中等', completed: true }) });
      workoutOperation.finish('success', '训练已保存', result.estimated_calories_kcal == null ? '训练记录已写入。' : `估算消耗约 ${result.estimated_calories_kcal} kcal，仅用于记录。`);
      await loadTraining();
      await refresh();
    } catch (exc) {
      workoutOperation.finish('error', '训练保存失败', exc instanceof Error ? exc.message : '请稍后重试');
    } finally {
      setSavingWorkout(false);
    }
  };
  return (
    <section className="training-layout">
      <div className="panel">
        <div className="panel-header">
          <h1>我的计划</h1>
          <div className="button-row"><button onClick={suggest}><Sparkles size={16} />生成建议</button><button onClick={savePlan}><Save size={16} />保存当前计划</button></div>
        </div>
        {persisted.hasSavedDraft && <div className="draft-resume"><ShieldCheck size={15} />训练草稿已续接</div>}
        {suggestionMessage && <div className="success-box">{suggestionMessage}</div>}
        <div className="settings-grid compact-grid">
          <label>计划名称<input value={planName} onChange={(event) => updateDraft({ planName: event.target.value })} /></label>
          <label>训练日<input value={weekday} onChange={(event) => updateDraft({ weekday: event.target.value })} /></label>
          <label className="wide-field">目标<input value={goal} onChange={(event) => updateDraft({ goal: event.target.value })} /></label>
        </div>
        <div className="training-plan">
          {exercises.map((exercise, index) => (
            <div className="exercise-editor" key={`${exercise.name}-${index}`}>
              <input value={exercise.name} onChange={(event) => updateExercise(index, 'name', event.target.value)} />
              <input type="number" value={exercise.sets} onChange={(event) => updateExercise(index, 'sets', Number(event.target.value))} />
              <input value={exercise.reps} onChange={(event) => updateExercise(index, 'reps', event.target.value)} />
              <input value={exercise.intensity} onChange={(event) => updateExercise(index, 'intensity', event.target.value)} />
            </div>
          ))}
          <button onClick={() => updateDraft({ exercises: [...exercises, { name: '新动作', sets: 3, reps: '8-12', intensity: '中等', note: '', sort_order: exercises.length }] })}><Plus size={16} />添加动作</button>
        </div>
      </div>
      <div className="panel">
        <h2>已保存计划</h2>
        <div className="training-plan">
          {plans.map((plan) => (
            <div key={plan.id}>
              <b>{plan.name}</b><span>{plan.weekday} · {plan.goal} · {plan.exercises.length} 个动作</span>
              <button className="danger-ghost" onClick={() => deletePlan(plan.id)}><Trash2 size={16} />删除</button>
            </div>
          ))}
          {plans.length === 0 && <Empty text="还没有保存的训练计划。" />}
        </div>
      </div>
      <div className="panel form-panel">
        <h2>记录今天训练</h2>
        <label>关联计划
          <select value={selectedPlan ?? ''} onChange={(event) => updateDraft({ selectedPlan: event.target.value ? Number(event.target.value) : null })}>
            <option value="">不关联计划</option>
            {plans.map((plan) => <option value={plan.id} key={plan.id}>{plan.name}</option>)}
          </select>
        </label>
        <label>类型<input value={type} onChange={(event) => updateDraft({ type: event.target.value })} /></label>
        <label>时长<input type="number" value={duration} onChange={(event) => updateDraft({ duration: Number(event.target.value) })} /></label>
        <button className="primary" onClick={save} disabled={savingWorkout}><Save size={16} />{savingWorkout ? '保存中…' : '保存训练并估算消耗'}</button>
        <OperationProgress task={workoutOperation.task} compact />
      </div>
      <div className="panel">
        <h2>历史记录</h2>
        <div className="meal-list">
          {workouts.map((workout) => (
            <div className="meal-row" key={workout.id}>
              <div><strong>{workout.workout_type}</strong><span>{workout.log_date} · {workout.intensity}{workout.estimate_min_kcal != null && workout.estimate_max_kcal != null ? ` · 估算 ${workout.estimate_min_kcal}-${workout.estimate_max_kcal} kcal` : ''}</span></div>
              <b>{workout.duration_minutes} 分钟{workout.estimated_calories_kcal != null ? ` · ${workout.estimated_calories_kcal} kcal` : ''}</b>
            </div>
          ))}
          {workouts.length === 0 && <Empty text="还没有训练记录。" />}
        </div>
      </div>
    </section>
  );
}

type TrendAnalysis = {
  range_days: number;
  sample_count: number;
  unique_body_days: number;
  data_status: 'insufficient' | 'partial' | 'ready';
  latest_weight_kg: number | null;
  target_weight_kg: number;
  weight_7d_avg: number | null;
  previous_7d_avg: number | null;
  weekly_change_kg: number | null;
  latest_body_fat_percent: number | null;
  body_fat_change_pp: number | null;
  latest_muscle_rate_percent: number | null;
  muscle_rate_change_pp: number | null;
  latest_waist_cm: number | null;
  waist_change_cm: number | null;
  logged_days: number;
  average_calories: number | null;
  calorie_target: number;
  calorie_adherence_days: number;
  average_protein_g: number | null;
  protein_target_g: number;
  protein_adherence_days: number;
  workouts_count: number;
  summary: string;
  signals: Array<{ level: 'info' | 'good' | 'watch'; title: string; detail: string }>;
  next_actions: string[];
  daily_series: Array<BodyLog & {
    date: string;
    primary_id: number;
    record_count: number;
    weight_min: number;
    weight_max: number;
    ranges: Partial<Record<keyof BodyLog, { min: number; max: number }>>;
  }>;
};

type BodyMetricKey = 'weight_kg' | 'waist_cm' | 'body_fat_percent' | 'muscle_kg' | 'muscle_rate_percent' | 'bmi' | 'water_percent' | 'basal_metabolism' | 'visceral_fat' | 'bone_mass_kg' | 'protein_percent' | 'body_age';
type BodySaveResult = { status: 'created' | 'duplicate_skipped' | 'needs_resolution' | 'replaced' | 'kept_separate'; record: BodyLog | null; conflicts: BodyLog[] };

const BODY_METRICS: Array<{ key: BodyMetricKey; label: string; unit: string; group: '重点关注' | '参考指标'; what: string; observe: string; reliability: string; trendVisible?: boolean }> = [
  { key: 'weight_kg', label: '体重', unit: 'kg', group: '重点关注', what: '身体总重量，是减脂趋势的基础指标。', observe: '优先比较 7 日均值，并结合体脂、肌肉率和训练表现判断。', reliability: '同一台秤、相似时间测量时较稳定；短期会受饮水、盐分和胃内容物影响。' },
  { key: 'waist_cm', label: '腰围', unit: 'cm', group: '重点关注', what: '腹部围度，可辅助观察中心性脂肪变化。', observe: '固定站姿和测量位置，每周比较 1–2 次。', reliability: '软尺位置、呼吸状态会影响结果，单次小幅变化不必过度解释。', trendVisible: false },
  { key: 'body_fat_percent', label: '体脂', unit: '%', group: '重点关注', what: '体脂秤估算的脂肪占体重比例。', observe: '在相似测量条件下看数周变化，并结合体重与肌肉率。', reliability: 'BIA 推算值受水合状态和设备算法影响，不用于单次医学判断。' },
  { key: 'muscle_kg', label: '肌肉', unit: 'kg', group: '重点关注', what: '体脂秤估算的肌肉相关重量。', observe: '结合力量表现和蛋白摄入看长期方向。', reliability: 'BIA 推算值适合相似条件下看长期变化，不用于单次医学判断。' },
  { key: 'muscle_rate_percent', label: '肌肉率', unit: '%', group: '重点关注', what: '体脂秤估算的肌肉量占体重比例。', observe: '优先在相似测量条件下比较数周趋势，并结合力量表现。', reliability: 'BIA 推算值会受水合状态影响，适合看长期方向，不用于单次医学判断。' },
  { key: 'bmi', label: 'BMI', unit: 'kg/m²', group: '参考指标', what: '体重除以身高平方的筛查指标。', observe: '适合看总体体重区间，不区分脂肪与肌肉。', reliability: '由身高体重计算，数值稳定但个体解释有限。' },
  { key: 'water_percent', label: '水分', unit: '%', group: '参考指标', what: '体脂秤估算的身体水分比例。', observe: '只比较相似饮水、运动和测量时间下的长期方向。', reliability: 'BIA 推算值受水合状态影响明显，不用于单次医学判断。' },
  { key: 'basal_metabolism', label: '基础代谢', unit: 'kcal/天', group: '参考指标', what: '设备根据身体信息推算的静息能量消耗。', observe: '用于理解量级，不应直接当作精确饮食额度。', reliability: '算法估算而非代谢舱实测，误差可能较大。' },
  { key: 'visceral_fat', label: '内脏脂肪', unit: '等级', group: '参考指标', what: '设备算法给出的内脏脂肪风险等级。', observe: '只比较同一设备、相似条件下的长期趋势。', reliability: '不同品牌等级不可直接互换，也不能代替影像检查。' },
  { key: 'bone_mass_kg', label: '骨量', unit: 'kg', group: '参考指标', what: '体脂秤估算的骨相关重量。', observe: '仅作长期参考，短期变化通常没有实际意义。', reliability: '不能代替骨密度检查。' },
  { key: 'protein_percent', label: '蛋白质率', unit: '%', group: '参考指标', what: '体脂秤根据生物电阻抗推算的身体组成指标，不是当天饮食蛋白摄入。', observe: '身体组成趋势在这里看；饮食蛋白仍以饮食日志为准。', reliability: 'BIA 推算值适合相似条件下看长期变化，不用于单次医学判断。' },
  { key: 'body_age', label: '身体年龄', unit: '岁', group: '参考指标', what: '设备将多项估算值映射成的解释性年龄。', observe: '只看同设备长期方向，不和真实年龄混为一谈。', reliability: '缺乏统一算法和医学诊断意义。' },
];

const BODY_FORM_FIELDS: Array<{ key: BodyMetricKey; label: string; step?: string }> = BODY_METRICS.map((item) => ({ key: item.key, label: `${item.label} ${item.unit}`, step: item.key === 'basal_metabolism' || item.key === 'body_age' || item.key === 'visceral_fat' ? '1' : '0.1' }));

function bodyForm(dateValue: string, row?: BodyLog) {
  return Object.fromEntries([['log_date', dateValue], ...BODY_FORM_FIELDS.map(({ key }) => [key, row?.[key] ?? '']), ['note', row?.note ?? '']]) as Record<string, string | number>;
}

function BodyDayDrawer({ profileId, dateValue, open, onClose, onChanged }: { profileId: number | null; dateValue: string; open: boolean; onClose: () => void; onChanged: () => Promise<void> }) {
  const [records, setRecords] = useState<BodyLog[]>([]);
  const [editing, setEditing] = useState<BodyLog | null>(null);
  const [form, setForm] = useState<Record<string, string | number>>(bodyForm(dateValue));
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState<Record<string, unknown> | null>(null);
  const load = async () => {
    if (!profileId || !open) return;
    const rows = await api<BodyLog[]>(`/api/body?profile_id=${profileId}`);
    setRecords(rows.filter((row) => row.log_date === dateValue));
  };
  useEffect(() => { setEditing(null); setForm(bodyForm(dateValue)); setPending(null); setMessage(''); load().catch(console.error); }, [dateValue, profileId, open]);
  if (!open) return null;
  const payload = () => ({ profile_id: profileId, ...Object.fromEntries(Object.entries(form).map(([key, value]) => [key, key === 'log_date' || key === 'note' ? value : value === '' ? null : Number(value)])) });
  const refreshAll = async () => { await load(); await onChanged(); };
  const save = async (resolution?: 'replace_primary' | 'keep_separate') => {
    const values = pending ? { ...pending, resolution } : payload();
    if (editing) {
      await api(`/api/body/${editing.id}`, { method: 'PUT', body: JSON.stringify(values) });
      setMessage('身体记录已更新');
    } else {
      const result = await api<BodySaveResult>('/api/body', { method: 'POST', body: JSON.stringify(values) });
      if (result.status === 'needs_resolution') { setPending(values); setMessage('同日已有不同数据，请选择处理方式。'); return; }
      setMessage(result.status === 'duplicate_skipped' ? '重复记录已跳过' : result.status === 'replaced' ? '已替换当天主记录' : result.status === 'kept_separate' ? '已保留为另一条记录' : '身体记录已新增');
    }
    setPending(null); setEditing(null); setForm(bodyForm(dateValue)); await refreshAll();
  };
  const remove = async (row: BodyLog) => {
    if (!window.confirm(`删除 ${row.log_date} 的 ${row.weight_kg}kg 记录到回收站？`)) return;
    await api(`/api/body/${row.id}`, { method: 'DELETE' }); setMessage('已移到回收站，可在数据管理中恢复'); await refreshAll();
  };
  const setPrimary = async (row: BodyLog) => { await api(`/api/body/${row.id}/set-primary`, { method: 'POST' }); setMessage('已设为当天主记录'); await refreshAll(); };
  return <div className="body-drawer-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <aside className="body-day-drawer" aria-label={`${dateValue} 身体数据详情`}>
      <header><div><span className="eyebrow">{dateValue}</span><h2>当天身体数据</h2><p>{records.length} 条原始记录，主记录用于趋势和分析。</p></div><button aria-label="关闭" onClick={onClose}><X size={18} /></button></header>
      <div className="body-drawer-scroll">
        {message && <div className="success-box">{message}</div>}
        <div className="body-record-list">{records.map((row) => <article className={row.is_daily_primary ? 'primary-record' : ''} key={row.id}>
          <div className="body-record-title"><strong>{row.weight_kg} kg</strong>{row.is_daily_primary && <span>主记录</span>}{row.is_duplicate && <i>完全重复</i>}</div>
          <div className="body-record-metrics">{BODY_METRICS.slice(1).map((item) => row[item.key] != null ? <span key={item.key}>{item.label} <b>{row[item.key]} {item.unit}</b></span> : null)}</div>
          <small>{row.source || 'manual'}{row.note ? ` · ${row.note}` : ''}</small>
          <div className="button-row">{!row.is_daily_primary && <button onClick={() => setPrimary(row)}>设为主记录</button>}<button onClick={() => { setEditing(row); setForm(bodyForm(row.log_date, row)); setPending(null); }}>编辑</button><button className="danger-ghost" onClick={() => remove(row)}><Trash2 size={15} />删除</button></div>
        </article>)}</div>
        {records.length === 0 && <Empty text="当天还没有身体记录，可在下方新增完整数据。" />}
        <div className="body-editor"><div className="panel-header"><h3>{editing ? '编辑身体数据' : '新增完整身体数据'}</h3>{editing && <button onClick={() => { setEditing(null); setForm(bodyForm(dateValue)); }}>改为新增</button>}</div>
          <div className="body-form-grid"><label>日期<input type="date" value={String(form.log_date)} onChange={(event) => setForm({ ...form, log_date: event.target.value })} /></label>{BODY_FORM_FIELDS.map((field) => <label key={field.key}>{field.label}<input type="number" step={field.step} value={form[field.key]} onChange={(event) => setForm({ ...form, [field.key]: event.target.value })} /></label>)}<label className="wide-field">备注<input value={form.note} onChange={(event) => setForm({ ...form, note: event.target.value })} /></label></div>
          {pending && <div className="body-conflict"><strong>同日数据不同，如何处理？</strong><button onClick={() => save('replace_primary')}>替换主记录</button><button onClick={() => save('keep_separate')}>保留为另一条</button></div>}
          {!pending && <button className="primary" onClick={() => save()}><Save size={16} />{editing ? '保存修改' : '新增身体数据'}</button>}
        </div>
      </div>
    </aside>
  </div>;
}

function TrendPage({ profileId, summary, bodyLogs, refresh }: { profileId: number | null; summary: Summary | null; bodyLogs: BodyLog[]; refresh: () => Promise<void> }) {
  const [metric, setMetric] = useState<BodyMetricKey>('weight_kg');
  const [rangeDays, setRangeDays] = useState<7 | 30 | 90>(30);
  const [analysis, setAnalysis] = useState<TrendAnalysis | null>(null);
  const [analysisBusy, setAnalysisBusy] = useState(false);
  const [aiAnalysis, setAiAnalysis] = useState<ChatMessage | null>(null);
  const [drawerDate, setDrawerDate] = useState<string | null>(null);
  const metricInfo = BODY_METRICS.find((item) => item.key === metric)!;
  const chartData = useMemo(() => {
    const rows = (analysis?.daily_series || []).filter((item) => Number(item[metric] ?? 0) > 0);
    return rows.map((item) => {
      const windowRows = rows.filter((row) => {
        const diff = (new Date(item.date).getTime() - new Date(row.date).getTime()) / 86400000;
        return diff >= 0 && diff <= 6;
      });
      const range = item.ranges?.[metric];
      return { date: item.date.slice(5), fullDate: item.date, value: Number(item[metric] ?? 0), recordCount: item.record_count, rangeText: range ? `${range.min}–${range.max} ${metricInfo.unit}` : '—', average: metric === 'weight_kg' && windowRows.length ? Number((windowRows.reduce((sum, row) => sum + Number(row.weight_kg), 0) / windowRows.length).toFixed(2)) : null };
    });
  }, [analysis, metric]);
  const loadAnalysis = async () => {
    if (!profileId) return;
    setAnalysis(await api<TrendAnalysis>(`/api/trends/analysis?profile_id=${profileId}&days=${rangeDays}`));
  };
  useEffect(() => { loadAnalysis().catch(console.error); setAiAnalysis(null); }, [profileId, rangeDays, bodyLogs]);
  const askAI = async () => {
    setAnalysisBusy(true);
    try {
      const result = await api<{ answer: string; mode: 'ai' | 'local'; notice: string }>('/api/trends/analysis/ai', { method: 'POST', body: JSON.stringify({ profile_id: profileId, days: rangeDays }) });
      setAiAnalysis({ role: 'assistant', content: result.answer, mode: result.mode, notice: result.notice });
    } catch (exc) { setAiAnalysis({ role: 'assistant', content: exc instanceof Error ? exc.message : '深度解读失败。', mode: 'local' }); }
    finally { setAnalysisBusy(false); }
  };
  return (
    <section className="trend-dashboard">
      <div className="panel trend-main-panel">
        <div className="trend-hero">
          <div><span className="eyebrow">不被单日波动带偏</span><h1>趋势分析</h1><p>{analysis?.summary || summary?.trend_note}</p></div>
          <div className="trend-actions"><div className="segmented range-tabs">{([7, 30, 90] as const).map((days) => <button className={rangeDays === days ? 'selected' : ''} onClick={() => setRangeDays(days)} key={days}>{days} 天</button>)}</div><button className="ai-analysis-button" onClick={askAI} disabled={analysisBusy}><Sparkles size={16} />{analysisBusy ? '解读中...' : 'AI 深度解读'}</button></div>
        </div>
        {analysis && <div className="trend-stat-grid">
          <div><span>最新体重</span><strong>{analysis.latest_weight_kg ?? '—'}<small>{analysis.latest_weight_kg ? ' kg' : ''}</small></strong></div>
          <div><span>7 日均重</span><strong>{analysis.weight_7d_avg ?? '—'}<small>{analysis.weight_7d_avg ? ' kg' : ''}</small></strong></div>
          <div><span>周均变化</span><strong className={analysis.weekly_change_kg !== null && analysis.weekly_change_kg < 0 ? 'positive' : ''}>{analysis.weekly_change_kg === null ? '—' : `${analysis.weekly_change_kg > 0 ? '+' : ''}${analysis.weekly_change_kg}`}<small>{analysis.weekly_change_kg !== null ? ' kg' : ''}</small></strong></div>
          <div><span>记录完整度</span><strong>{analysis.unique_body_days}<small> / {rangeDays} 天</small></strong></div>
        </div>}
        {(['重点关注', '参考指标'] as const).map((group) => <div className="metric-group" key={group}><b>{group}</b><div className="segmented metric-tabs">{BODY_METRICS.filter((item) => item.group === group && item.trendVisible !== false).map((item) => <button key={item.key} className={metric === item.key ? 'selected' : ''} onClick={() => setMetric(item.key)}>{item.label}</button>)}</div></div>)}
        <div className="metric-explainer"><strong>{metricInfo.label}<small>{metricInfo.unit}</small></strong><p><b>是什么：</b>{metricInfo.what}</p><p><b>怎么观察：</b>{metricInfo.observe}</p><p><b>可靠性：</b>{metricInfo.reliability}</p></div>
        {chartData.length >= 2 ? <div className="chart-box trend-chart">
          <Suspense fallback={<div className="chart-loading">正在加载图表…</div>}>
            <TrendChart data={chartData} metricLabel={metricInfo.label} showWeightLines={metric === 'weight_kg'} targetWeight={analysis?.target_weight_kg ?? null} />
          </Suspense>
        </div> : <div className="trend-empty-chart"><TrendingDown size={34} /><strong>还不能画出趋势线</strong><span>当前只有 {chartData.length} 个有效样本，至少需要 2 个。</span></div>}
        <div className="chart-legend"><span><i className="raw-line" />每日主记录</span>{metric === 'weight_kg' && <><span><i className="average-line" />7 日均线</span><span><i className="target-line" />目标体重</span></>}</div>
        <div className="daily-series-list"><div className="daily-series-head"><strong>每日数据列表</strong><span>点击日期查看当天全部原始记录</span></div>{analysis?.daily_series.slice().reverse().map((row) => <button key={row.date} onClick={() => setDrawerDate(row.date)}><b>{row.date}</b><span>{row.weight_kg} kg</span><span>{row.body_fat_percent ?? '—'}%</span><span>{row.muscle_rate_percent ?? '—'}%</span><span>{row.water_percent ?? '—'}%</span><span>{row.basal_metabolism ?? '—'} kcal</span><i>{row.record_count} 条</i></button>)}</div>
      </div>
      <div className="trend-side-stack">
        <div className="panel trend-insights"><div className="panel-header"><div><span className="eyebrow">本地确定性分析</span><h2>影响因素</h2></div><span className={`data-status ${analysis?.data_status || 'insufficient'}`}>{analysis?.data_status === 'ready' ? '数据充足' : analysis?.data_status === 'partial' ? '形成中' : '样本不足'}</span></div>
          {analysis?.signals.map((signal) => <div className={`trend-signal ${signal.level}`} key={`${signal.title}-${signal.detail}`}><span /><div><strong>{signal.title}</strong><p>{signal.detail}</p></div></div>)}
          {analysis?.next_actions.length ? <div className="next-action-list"><strong>下一步只做这些</strong>{analysis.next_actions.map((action, index) => <div key={action}><b>{index + 1}</b><span>{action}</span></div>)}</div> : null}
          <p className="analysis-disclaimer">水分、体脂、肌肉等 BIA 推算值适合在相似测量条件下看长期变化，不用于单次医学判断。参见 <a href="https://pubmed.ncbi.nlm.nih.gov/16215137/" target="_blank" rel="noreferrer">临床综述</a> 和 <a href="https://pmc.ncbi.nlm.nih.gov/articles/PMC8399582/" target="_blank" rel="noreferrer">测量方法说明</a>。</p>
        </div>
        {aiAnalysis && <div className="panel ai-trend-result"><div className="panel-header"><h2>AI 深度解读</h2><button aria-label="关闭深度解读" onClick={() => setAiAnalysis(null)}><X size={16} /></button></div><MarkdownMessage message={aiAnalysis} /></div>}
        <div className="panel form-panel body-log-card"><div><span className="eyebrow">统一身体数据入口</span><h2>记录身体数据</h2><p>新增时会先检查完全重复和同日冲突。</p></div><button className="primary" onClick={() => setDrawerDate(localDateString())}><Activity size={16} />新增完整身体数据</button></div>
      </div>
      <BodyDayDrawer profileId={profileId} dateValue={drawerDate || localDateString()} open={!!drawerDate} onClose={() => setDrawerDate(null)} onChanged={refresh} />
    </section>
  );
}

function CalendarPage({ profileId, setActive, setEntryDate, refresh }: { profileId: number | null; setActive: (key: string) => void; setEntryDate: (value: string) => void; refresh: () => Promise<void> }) {
  const now = new Date();
  const [cursor, setCursor] = useState(new Date(now.getFullYear(), now.getMonth(), 1));
  const [days, setDays] = useState<CalendarDay[]>([]);
  const [selected, setSelected] = useState<CalendarDay | null>(null);
  const [detail, setDetail] = useState<{ meals: MealLog[]; workouts: WorkoutLog[]; body_logs: BodyLog[]; meal_drafts: MealDraft[] } | null>(null);
  const [bodyDrawerDate, setBodyDrawerDate] = useState<string | null>(null);
  const loadMonth = () => {
    const year = cursor.getFullYear();
    const month = cursor.getMonth() + 1;
    return api<CalendarDay[]>(`/api/calendar?profile_id=${profileId ?? ''}&year=${year}&month=${month}`).then((items) => {
      setDays(items);
      setSelected((current) => items.find((item) => item.date === current?.date) ?? items.find((item) => item.date === today) ?? items[0] ?? null);
    });
  };
  useEffect(() => {
    loadMonth().catch(console.error);
  }, [profileId, cursor]);
  useEffect(() => {
    if (!selected) { setDetail(null); return; }
    api<typeof detail>(`/api/calendar/day?profile_id=${profileId ?? ''}&target_date=${selected.date}`).then(setDetail).catch(console.error);
  }, [profileId, selected?.date]);
  const refreshCalendarBody = async () => {
    await refresh();
    await loadMonth();
    if (selected) setDetail(await api<typeof detail>(`/api/calendar/day?profile_id=${profileId ?? ''}&target_date=${selected.date}`));
  };
  const firstWeekday = new Date(cursor.getFullYear(), cursor.getMonth(), 1).getDay();
  const cells = [...Array(firstWeekday).fill(null), ...days];
  const moveMonth = (step: number) => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + step, 1));
  return (
    <section className="calendar-layout">
      <div className="panel">
        <div className="panel-header">
          <h1>日历</h1>
          <div className="button-row">
            <button onClick={() => moveMonth(-1)}>上月</button>
            <button onClick={() => setCursor(new Date(now.getFullYear(), now.getMonth(), 1))}>今天</button>
            <button onClick={() => moveMonth(1)}>下月</button>
          </div>
        </div>
        <h2 className="calendar-title">{cursor.getFullYear()} 年 {cursor.getMonth() + 1} 月</h2>
        <div className="calendar-grid">
          {['日', '一', '二', '三', '四', '五', '六'].map((item) => <b key={item}>{item}</b>)}
          {cells.map((day, index) => day ? (
            <button key={day.date} className={`calendar-cell ${selected?.date === day.date ? 'selected-day' : ''}`} onClick={() => setSelected(day)}>
              <strong>{Number(day.date.slice(-2))}</strong>
              <span>{day.calories ? `${day.calories} kcal` : '未记餐'}</span>
              <i>{day.weight_kg ? `${day.weight_kg}kg` : day.body_count ? '有身体记录' : ''}</i>
              <em>{day.workouts_count ? '练' : ''}{day.meal_drafts_count || day.scale_drafts_count ? ' 草稿' : ''}</em>
            </button>
          ) : <div className="calendar-cell blank" key={`blank-${index}`} />)}
        </div>
      </div>
      <div className="panel calendar-detail">
        <h2>{selected?.date ?? '选择日期'}</h2>
        {selected ? (
          <>
            <MetricMini label="摄入" value={`${selected.calories} / ${selected.calorie_target} kcal`} />
            <MetricMini label="蛋白" value={`${selected.protein_g} / ${selected.protein_target_g} g`} />
            <MetricMini label="体重" value={selected.weight_kg ? `${selected.weight_kg} kg` : '--'} />
            <MetricMini label="体脂" value={selected.body_fat_percent ? `${selected.body_fat_percent}%` : '--'} />
            <p className="plain">饮食 {selected.meals_count} 条，训练 {selected.workouts_count} 条，身体记录 {selected.body_count} 条，待确认草稿 {selected.meal_drafts_count + selected.scale_drafts_count} 条。</p>
            <div className="calendar-records">
              <h3>当天饮食</h3>
              {detail?.meals.map((meal) => <div className="calendar-record" key={meal.id}><div><strong>{meal.meal_type} · {meal.food_name}</strong><span>{meal.amount ?? meal.grams}{meal.amount_unit === 'serving' ? '份' : meal.amount_unit || 'g'} · {meal.calories} kcal</span></div><button className="icon-button danger" aria-label={`删除${meal.food_name}`} onClick={async () => { if (!window.confirm(`删除 ${meal.food_name}？`)) return; await api(`/api/meals/${meal.id}`, { method: 'DELETE' }); await refresh(); await loadMonth(); setDetail((current) => current ? { ...current, meals: current.meals.filter((item) => item.id !== meal.id) } : current); }}><Trash2 size={14} /></button></div>)}
              {!detail?.meals.length && <span className="muted-record">当天还没有饮食记录</span>}
              <h3>身体数据</h3>{detail?.body_logs.map((row) => <button className={`calendar-record body-calendar-record ${row.is_daily_primary ? 'primary-record' : ''}`} key={row.id} onClick={() => setBodyDrawerDate(selected.date)}><div><strong>{row.weight_kg} kg {row.is_daily_primary ? '· 主记录' : ''}</strong><span>{BODY_METRICS.slice(1).filter((item) => row[item.key] != null).map((item) => `${item.label} ${row[item.key]}${item.unit}`).join(' · ') || '仅记录体重'}</span></div><span>查看/编辑</span></button>)}
              {!detail?.body_logs.length && <span className="muted-record">当天还没有身体记录</span>}
              {!!detail?.workouts.length && <><h3>训练</h3>{detail.workouts.map((row) => <div className="calendar-record" key={row.id}><div><strong>{row.workout_type}</strong><span>{row.duration_minutes} 分钟 · {row.intensity}</span></div></div>)}</>}
            </div>
            <div className="button-row">
              <button onClick={() => { setEntryDate(selected.date); setActive('meals'); }}>补录/编辑饮食</button>
              <button onClick={() => { setEntryDate(selected.date); setActive('photo'); }}>为当天发照片</button>
              <button onClick={() => setBodyDrawerDate(selected.date)}>新增/管理身体数据</button>
              <button onClick={() => setActive('trend')}>看趋势</button>
            </div>
          </>
        ) : <Empty text="选择日期后查看当天详情。" />}
      </div>
      <BodyDayDrawer profileId={profileId} dateValue={bodyDrawerDate || selected?.date || localDateString()} open={!!bodyDrawerDate} onClose={() => setBodyDrawerDate(null)} onChanged={refreshCalendarBody} />
    </section>
  );
}

function GlobalAssistant({ profileId, module, sessionId, setSessionId, onClose, onDataChanged, onNavigate }: { profileId: number | null; module: string; sessionId: number | null; setSessionId: (id: number | null) => void; onClose: () => void; onDataChanged: () => Promise<void>; onNavigate: (module: string) => void }) {
  const persisted = useModuleDraft(profileId, 'global-ai-compose', { prompt: '' });
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [actionGroups, setActionGroups] = useState<AssistantActionGroupResult[]>([]);
  const [busy, setBusy] = useState(false);
  const operation = useOperationTask();
  const endRef = useRef<HTMLDivElement | null>(null);
  const loadTimeline = async (targetSessionId: number | null = sessionId) => {
    if (!targetSessionId || !profileId) { setMessages([]); setActionGroups([]); return; }
    const timeline = await api<ChatTimeline>(`/api/chat/${targetSessionId}/timeline?profile_id=${profileId}`);
    setMessages(timeline.messages); setActionGroups(timeline.action_groups);
  };
  useEffect(() => {
    loadTimeline().catch(console.error);
    const refresh = (event: Event) => { const detail = (event as CustomEvent<{ sessionId: number | null }>).detail; if (!detail?.sessionId || detail.sessionId === sessionId) loadTimeline().catch(console.error); };
    window.addEventListener('assistant-timeline-changed', refresh);
    return () => window.removeEventListener('assistant-timeline-changed', refresh);
  }, [sessionId, profileId]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages, busy]);
  const send = async () => {
    const prompt = persisted.value.prompt.trim();
    if (!prompt) return;
    persisted.setValue({ prompt: '' });
    setBusy(true);
    operation.start('AI 正在跨模块处理', `当前入口：${MODULE_LABELS[module] || module}`);
    try {
      const result = await api<{ session_id: number; answer: string; actions: AssistantAction[]; mode: 'ai' | 'local'; notice: string }>('/api/assistant', {
        method: 'POST',
        body: JSON.stringify({ profile_id: profileId, session_id: sessionId, module, prompt, draft_context: { active_module: module } })
      });
      setSessionId(result.session_id);
      await loadTimeline(result.session_id);
      signalTimelineChanged(result.session_id);
      const navigation = result.actions?.find((item) => item.action_type === 'navigate_module' && item.status === 'ready');
      if (navigation) { onNavigate(String(navigation.payload.target_module || navigation.module)); onClose(); }
      operation.finish('success', 'AI 请求完成', result.actions?.length ? `已生成 ${result.actions.length} 个待确认动作。` : '已回答，没有执行数据写入。');
    } catch (exc) {
      const message = exc instanceof Error ? exc.message : '发送失败，请稍后重试。';
      setMessages((rows) => [...rows, { role: 'assistant', content: message, mode: 'local' }]);
      operation.finish('error', 'AI 请求失败', message);
    } finally { setBusy(false); }
  };
  const confirmAction = async (action: AssistantAction) => {
    await api<AssistantActionConfirm>(`/api/assistant/actions/${action.id}/confirm`, { method: 'POST', body: JSON.stringify({ version: action.version }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
    await onDataChanged();
  };
  const confirmGroup = async (groupId: string, groupActions: AssistantAction[]) => {
    await api<AssistantActionGroupResult>(`/api/assistant/action-groups/${groupId}/confirm`, { method: 'POST', body: JSON.stringify({ versions: Object.fromEntries(groupActions.map((item) => [String(item.id), item.version])) }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
    await onDataChanged();
  };
  const cancelAction = async (id: number) => {
    await api<AssistantAction>(`/api/assistant/actions/${id}/cancel`, { method: 'POST' });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const cancelGroup = async (groupId: string) => { await api(`/api/assistant/action-groups/${groupId}/cancel`, { method: 'POST' }); await loadTimeline(); signalTimelineChanged(sessionId); };
  const selectCandidate = async (id: number, candidateId: number) => {
    await api<AssistantAction>(`/api/assistant/actions/${id}/select-candidate`, { method: 'POST', body: JSON.stringify({ candidate_id: candidateId }) });
    await loadTimeline(); signalTimelineChanged(sessionId);
  };
  const editAction = async (action: AssistantAction, payload: Record<string, unknown>, conflictResolution?: string) => { await api(`/api/assistant/actions/${action.id}`, { method: 'PATCH', body: JSON.stringify({ version: action.version, payload, conflict_resolution: conflictResolution }) }); await loadTimeline(); signalTimelineChanged(sessionId); };
  const replanAction = async (action: AssistantAction, instruction: string) => { await api(`/api/assistant/actions/${action.id}/replan`, { method: 'POST', body: JSON.stringify({ version: action.version, instruction }) }); await loadTimeline(); signalTimelineChanged(sessionId); };
  return <aside className="global-ai-drawer">
    <div className="drawer-head"><div><span className="module-pill">当前模块 · {module}</span><h2><Sparkles size={18} />随时问 AI</h2></div><div className="button-row"><button aria-label="新建对话" title="新对话" onClick={() => { setSessionId(null); setMessages([]); }}><Plus size={17} /></button><button aria-label="关闭随时问 AI" onClick={onClose}><X size={18} /></button></div></div>
    <p className="plain">可跨模块查询、打开页面并生成操作草稿；写入或修改仍由你确认。</p><button className="drawer-photo-shortcut" onClick={() => { onNavigate('chat'); onClose(); }}><Camera size={16} />发送多张照片并智能打卡</button>
    <div className="drawer-messages">{messages.length ? messages.map((item, index) => <React.Fragment key={item.id ?? index}><MarkdownMessage message={item} />{item.role === 'assistant' && actionGroups.filter((group) => group.assistant_message_id === item.id).map((group) => <AssistantActionGroups actions={group.actions} onConfirm={confirmAction} onConfirmGroup={confirmGroup} onCancel={cancelAction} onCancelGroup={cancelGroup} onSelect={selectCandidate} onEdit={editAction} onReplan={replanAction} onNavigate={(target) => { onNavigate(target); onClose(); }} key={group.group_id} />)}</React.Fragment>) : <div className="drawer-empty"><MessageSquareText size={24} /><strong>直接说你现在的问题</strong><span>例如：今天蛋白还差多少？</span></div>}{busy && <div className="message assistant typing-message"><span /><span /><span /></div>}<div ref={endRef} /></div>
    <OperationProgress task={operation.task} compact /><div className="drawer-input"><textarea value={persisted.value.prompt} onChange={(event) => persisted.setValue({ prompt: event.target.value })} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send(); } }} placeholder="问饮食、体重或训练，Enter 发送" /><button className="primary" onClick={send} disabled={busy || !persisted.value.prompt.trim()}><Bot size={16} />发送</button></div>
  </aside>;
}

type BackupRow = { id: number; kind: string; reason: string; size_bytes: number; checksum: string; created_at: string };
type RecycleRow = { id: number; entity_type: string; label: string; status: string; created_at: string };

function DataCenterPage() {
  const [backups, setBackups] = useState<BackupRow[]>([]);
  const [recycle, setRecycle] = useState<RecycleRow[]>([]);
  const [message, setMessage] = useState('');
  const load = () => Promise.all([api<BackupRow[]>('/api/backups'), api<RecycleRow[]>('/api/recycle')]).then(([backupRows, recycleRows]) => { setBackups(backupRows); setRecycle(recycleRows); });
  useEffect(() => { load().catch(console.error); }, []);
  const createBackup = async (kind: 'data' | 'source') => {
    await api(`/api/backups?kind=${kind}`, { method: 'POST' });
    setMessage(kind === 'data' ? '数据快照已完成。' : '源码快照已完成，密钥和依赖未包含。');
    await load();
  };
  const exportAll = async () => {
    const result = await api<{ download_url: string }>('/api/export', { method: 'POST' });
    window.location.href = result.download_url;
    setMessage('整库导出包已生成并开始下载。');
    await load();
  };
  const importZip = async (file: File | null) => {
    if (!file) return;
    const form = new FormData();
    form.append('file', file);
    try {
      const result = await api<{ message: string }>('/api/import', { method: 'POST', body: form });
      setMessage(result.message);
      await load();
    } catch (exc) { setMessage(exc instanceof Error ? exc.message : '导入失败'); }
  };
  const restore = async (id: number) => {
    await api(`/api/recycle/${id}/restore`, { method: 'POST' });
    setMessage('回收项已恢复。');
    await load();
  };
  return <section className="data-center-layout">
    <div className="hero-panel vault-hero"><div><span className="section-kicker">本地双保险</span><h1>数据保险库</h1><p>数据库、照片和源码分开保护；密钥永不进入导出包。</p></div><ShieldCheck size={44} /></div>
    {message && <div className={message.includes('失败') ? 'error-box wide' : 'success-box wide'}>{message}</div>}
    <div className="panel vault-actions"><h2>立即保护</h2><div className="button-row"><button className="primary" onClick={() => createBackup('data')}><DatabaseIcon />数据快照</button><button onClick={() => createBackup('source')}><Archive size={16} />源码快照</button><button onClick={exportAll}><Download size={16} />导出整库 ZIP</button><label className="button-like"><Upload size={16} />校验导入 ZIP<input type="file" accept=".zip,application/zip" onChange={(event) => importZip(event.target.files?.[0] ?? null)} /></label></div><p className="plain">每日及删除前自动快照，默认保留 30 天。源码恢复先进入 recovered，不覆盖运行中的文件。</p></div>
    <div className="panel"><h2>快照与下载</h2><div className="backup-list">{backups.map((row) => <div key={row.id}><div><strong>{row.kind === 'source' ? '源码' : row.kind === 'export' ? '导出包' : '数据'} · {row.reason}</strong><span>{new Date(row.created_at).toLocaleString()} · {(row.size_bytes / 1024 / 1024).toFixed(2)} MB</span></div><a href={`/api/backups/${row.id}/download`}><Download size={15} />下载</a></div>)}{backups.length === 0 && <Empty text="还没有快照。" />}</div></div>
    <div className="panel"><h2>回收站</h2><div className="backup-list">{recycle.map((row) => <div key={row.id}><div><strong>{row.label || row.entity_type}</strong><span>{row.entity_type} · {new Date(row.created_at).toLocaleString()}</span></div><button onClick={() => restore(row.id)}>恢复</button></div>)}{recycle.length === 0 && <Empty text="回收站为空。" />}</div></div>
  </section>;
}

function DatabaseIcon() { return <ShieldCheck size={16} />; }

function SettingsPage({ profile, refresh }: { profile: Profile; refresh: () => Promise<void> }) {
  const persisted = useModuleDraft(profile.id, 'settings', profile);
  const form = persisted.ready ? persisted.value : profile;
  const setForm = persisted.setValue;
  const targets = calculateLocalTargets(form);
  const update = (key: keyof Profile, value: string | number | boolean) => setForm({ ...form, [key]: value });
  const applyTargets = () => {
    setForm({
      ...form,
      calorie_target: targets.recommendedCalories,
      protein_target_g: targets.recommendedProtein,
      calorie_target_manual: false,
      protein_target_manual: false
    });
  };
  const save = async () => {
    await api(`/api/profile?profile_id=${profile.id}`, { method: 'PUT', body: JSON.stringify(form) });
    await persisted.clear();
    await refresh();
  };
  return (
    <section className="panel settings-panel">
      <h1>设置</h1>
      {persisted.hasSavedDraft && <div className="draft-resume"><ShieldCheck size={15} />设置草稿已续接</div>}
      <div className="calculator-strip">
        <div><span>BMR <Explain term="BMR" /></span><b>{targets.bmr}</b><small>基础代谢 kcal</small></div>
        <div><span>TDEE <Explain term="TDEE" /></span><b>{targets.maintenance}</b><small>维持热量 kcal</small></div>
        <div><span>建议热量</span><b>{targets.recommendedCalories}</b><small>减脂目标 kcal</small></div>
        <div><span>建议蛋白</span><b>{targets.recommendedProtein}</b><small>g/天</small></div>
      </div>
      <div className="settings-grid">
        <label>昵称<input value={form.name} onChange={(event) => update('name', event.target.value)} /></label>
        <label>性别
          <select value={form.sex} onChange={(event) => update('sex', event.target.value)}>
            <option value="unknown">不指定</option>
            <option value="male">男</option>
            <option value="female">女</option>
          </select>
        </label>
        <label>年龄<input type="number" value={form.age} onChange={(event) => update('age', Number(event.target.value))} /></label>
        <label>身高 cm<input type="number" value={form.height_cm} onChange={(event) => update('height_cm', Number(event.target.value))} /></label>
        <label>当前体重 kg<input type="number" value={form.current_weight_kg} onChange={(event) => update('current_weight_kg', Number(event.target.value))} /></label>
        <label>目标体重 kg<input type="number" value={form.target_weight_kg} onChange={(event) => update('target_weight_kg', Number(event.target.value))} /></label>
        <label>活动水平
          <select value={form.activity_level} onChange={(event) => update('activity_level', event.target.value)}>
            <option value="sedentary">久坐</option>
            <option value="light">轻度活动</option>
            <option value="moderate">中等活动</option>
            <option value="active">高活动</option>
            <option value="very_active">很高活动</option>
          </select>
        </label>
        <label>减脂速度
          <select value={form.deficit_level} onChange={(event) => update('deficit_level', event.target.value)}>
            <option value="slow">稳妥 -300 kcal</option>
            <option value="moderate">标准 -500 kcal</option>
            <option value="aggressive">激进 -700 kcal</option>
          </select>
        </label>
        <label>热量目标 kcal<input type="number" value={form.calorie_target} onChange={(event) => setForm({ ...form, calorie_target: Number(event.target.value), calorie_target_manual: true })} /></label>
        <label>蛋白目标 g<input type="number" value={form.protein_target_g} onChange={(event) => setForm({ ...form, protein_target_g: Number(event.target.value), protein_target_manual: true })} /></label>
        <label className="toggle-row"><input type="checkbox" checked={!form.calorie_target_manual && !form.protein_target_manual} onChange={(event) => {
          const auto = event.target.checked;
          setForm({ ...form, calorie_target_manual: !auto, protein_target_manual: !auto });
        }} />自动使用计算目标</label>
        <label className="wide-field">限制/忌口<textarea value={form.restrictions} onChange={(event) => update('restrictions', event.target.value)} /></label>
      </div>
      <div className="button-row">
        <button onClick={applyTargets}><Target size={16} />套用推荐值</button>
        <button className="primary" onClick={save}><Save size={16} />保存设置</button>
      </div>
    </section>
  );
}

function calculateLocalTargets(profile: Profile) {
  const sexOffset = profile.sex === 'male' ? 5 : profile.sex === 'female' ? -161 : -78;
  const bmr = Math.round(10 * profile.current_weight_kg + 6.25 * profile.height_cm - 5 * profile.age + sexOffset);
  const activityFactor = ({ sedentary: 1.2, light: 1.375, moderate: 1.55, active: 1.725, very_active: 1.9 } as Record<string, number>)[profile.activity_level] ?? 1.375;
  const deficit = ({ slow: 300, moderate: 500, aggressive: 700 } as Record<string, number>)[profile.deficit_level] ?? 500;
  const maintenance = Math.round(bmr * activityFactor);
  const floor = profile.sex === 'female' ? 1200 : 1500;
  const recommendedCalories = Math.max(floor, maintenance - deficit);
  const proteinBase = Math.min(profile.current_weight_kg, Math.max(profile.target_weight_kg, profile.current_weight_kg * 0.85));
  const recommendedProtein = Math.round(proteinBase * 1.8);
  return { bmr, maintenance, recommendedCalories, recommendedProtein };
}

function Empty({ text }: { text: string }) {
  return <div className="empty">{text}</div>;
}

function Loading() {
  return <div className="panel">加载中...</div>;
}
