import { Check, Pencil, Save, X } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';

export type AssistantCandidate = { id: number; label: string };
export type ActionField = { type: string; label: string; unit?: string; required?: boolean; min?: number; max?: number; options?: string[] };
export type AssistantAction = {
  id: number; version: number; group_id: string; sequence: number; module: string; action_type: string;
  tool_name: string; operation: string; title: string; payload: Record<string, unknown>; before: Record<string, unknown>;
  candidates: AssistantCandidate[]; target_summary: string; confidence: number; risk_level: string; requires_confirmation: boolean;
  validation_warnings: string[]; validation?: { valid?: boolean; warnings?: string[]; field_errors?: Array<{ field: string; message: string }> };
  field_schema?: Record<string, ActionField>; conflict?: { existing_food_id?: number; existing_name?: string; existing?: Record<string, number>; proposed?: Record<string, number>; differences?: Array<{ field: string; existing: number; proposed: number }>; allowed_resolutions?: string[]; requires_resolution?: boolean };
  plan_id?: string; schema_version?: string; session_id?: number; turn_id?: string;
  edited_by_user?: boolean; created_at: string; status: 'draft' | 'ready' | 'needs_selection' | 'confirmed' | 'cancelled' | 'blocked' | 'failed' | 'expired';
  result_message: string; result_module: string; result_entity_type?: string; result_entity_id?: number;
};

type Props = {
  action: AssistantAction;
  onConfirm: (action: AssistantAction) => Promise<void>;
  onCancel: (id: number) => Promise<void>;
  onEdit: (action: AssistantAction, payload: Record<string, unknown>, conflictResolution?: string) => Promise<void>;
  onNavigate: (module: string) => void;
};

const nutrientLabels: Record<string, string> = { calories_per_100g: '热量', protein_per_100g: '蛋白质', fat_per_100g: '脂肪', carbs_per_100g: '碳水' };
const statusLabels: Record<AssistantAction['status'], string> = { draft: '待确认', ready: '可查看', needs_selection: '待选择', confirmed: '已入库', cancelled: '已取消', blocked: '已阻止', failed: '失败', expired: '已过期' };

export default function FoodActionCard({ action, onConfirm, onCancel, onEdit, onNavigate }: Props) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [draft, setDraft] = useState<Record<string, unknown>>(action.payload);
  const [resolution, setResolution] = useState('');
  useEffect(() => { setDraft(action.payload); }, [action.payload, action.version]);
  const fields = useMemo(() => Object.entries(action.field_schema || {}), [action.field_schema]);
  const warnings = [...(action.validation_warnings || []), ...(action.validation?.warnings || [])].filter((value, index, rows) => rows.indexOf(value) === index);
  const conflict = action.status === 'draft' && action.conflict?.requires_resolution ? action.conflict : null;
  const firstError = action.validation?.field_errors?.[0]?.field;

  const save = async () => {
    const changes = Object.fromEntries(fields.filter(([key]) => draft[key] !== action.payload[key]).map(([key]) => [key, draft[key]]));
    setBusy(true); setError('');
    try { await onEdit(action, changes, resolution || undefined); setEditing(false); setResolution(''); }
    catch (exc) { setError(exc instanceof Error ? exc.message : '保存编辑失败'); }
    finally { setBusy(false); }
  };
  const chooseConflict = async (choice: string) => {
    if (choice === 'rename') { setResolution(choice); setEditing(true); window.setTimeout(() => document.getElementById(`food-action-${action.id}-name`)?.focus(), 0); return; }
    setBusy(true); setError('');
    try { await onEdit(action, {}, choice); }
    catch (exc) { setError(exc instanceof Error ? exc.message : '冲突处理失败'); }
    finally { setBusy(false); }
  };
  const confirm = async () => { setBusy(true); setError(''); try { await onConfirm(action); } catch (exc) { setError(exc instanceof Error ? exc.message : '确认失败'); } finally { setBusy(false); } };
  const navigate = () => { if (action.result_entity_id) localStorage.setItem('fatLossHighlightFoodId', String(action.result_entity_id)); onNavigate('foods'); };

  return <div className={`assistant-action-card food-action-card ${action.risk_level} status-${action.status}`}>
    <div className="action-card-head"><div><span>{statusLabels[action.status]} · 食材库</span><strong>{action.title}</strong></div><em>{Math.round(action.confidence * 100)}%</em></div>
    {!editing ? <>
      <div className="food-action-macros"><strong>{String(action.payload.name || '未命名')}</strong><span>{String(action.payload.calories_per_100g ?? 0)} kcal/100g</span><span>蛋白 {String(action.payload.protein_per_100g ?? 0)}g</span><span>脂肪 {String(action.payload.fat_per_100g ?? 0)}g</span><span>碳水 {String(action.payload.carbs_per_100g ?? 0)}g</span></div>
      <div className="food-action-evidence"><span>烹饪/状态</span><b>{String(action.payload.cooking_method || action.payload.preparation_state || '按当前状态')}</b><span>出品率</span><b>{String(action.payload.yield_rate ?? 1)}（{String(action.payload.yield_min ?? '?')}-{String(action.payload.yield_max ?? '?')}）</b><span>估算区间</span><b>{String(action.payload.estimate_min_kcal ?? '?')}-{String(action.payload.estimate_max_kcal ?? '?')} kcal/100g</b><span>假设</span><b>{String(action.payload.cooking_assumptions || '无额外假设')}</b><span>依据</span><b>{String(action.payload.estimation_basis || '未记录')}</b></div>
    </> : <div className="action-edit-grid">{fields.map(([key, meta]) => <label key={key} className={action.validation?.field_errors?.some((item) => item.field === key) ? 'field-invalid' : ''}><span>{meta.label}{meta.unit ? `（${meta.unit}）` : ''}</span>{meta.type === 'select' ? <select id={`food-action-${action.id}-${key}`} value={String(draft[key] ?? '')} onChange={(event) => setDraft((current) => ({ ...current, [key]: event.target.value }))}>{meta.options?.map((option) => <option key={option}>{option}</option>)}</select> : meta.type === 'textarea' ? <textarea id={`food-action-${action.id}-${key}`} value={String(draft[key] ?? '')} onChange={(event) => setDraft((current) => ({ ...current, [key]: event.target.value }))} /> : <input id={`food-action-${action.id}-${key}`} type={meta.type === 'number' ? 'number' : 'text'} min={meta.min} max={meta.max} value={String(draft[key] ?? '')} onChange={(event) => setDraft((current) => ({ ...current, [key]: meta.type === 'number' ? Number(event.target.value) : event.target.value }))} />}{action.validation?.field_errors?.filter((item) => item.field === key).map((item) => <small key={item.message}>{item.message}</small>)}</label>)}</div>}
    {conflict && <div className="food-conflict-box"><strong>食材库已有「{conflict.existing_name}」 #{conflict.existing_food_id}</strong><div>{conflict.differences?.length ? conflict.differences.map((item) => <span key={item.field}>{nutrientLabels[item.field] || item.field}：{item.existing} → {item.proposed}</span>) : <span>营养数值基本一致</span>}</div><div className="button-row"><button onClick={() => chooseConflict('reuse')} disabled={busy}>复用已有</button><button onClick={() => chooseConflict('update')} disabled={busy}>更新已有</button><button onClick={() => chooseConflict('rename')} disabled={busy}>改名另存</button></div></div>}
    {warnings.length > 0 && <div className="action-warnings">{warnings.map((warning) => <span key={warning}>{warning}</span>)}</div>}
    {firstError && !editing && <button className="inline-focus-error" onClick={() => { setEditing(true); window.setTimeout(() => document.getElementById(`food-action-${action.id}-${firstError}`)?.focus(), 0); }}>定位第一个错误字段</button>}
    {action.result_message && <div className="success-box">{action.result_message}{action.result_entity_id ? `（食材 ID ${action.result_entity_id}）` : ''}</div>}
    {error && <div className="error-box">{error}</div>}
    <div className="button-row">
      {action.status === 'draft' && !editing && <button className="primary" onClick={confirm} disabled={busy || action.validation?.valid === false}><Check size={15} />{busy ? '处理中…' : '确认并入库'}</button>}
      {action.status === 'draft' && !editing && <button onClick={() => setEditing(true)}><Pencil size={15} />编辑</button>}
      {action.status === 'draft' && editing && <button className="primary" onClick={save} disabled={busy}><Save size={15} />保存并重新校验</button>}
      {action.status === 'draft' && editing && <button onClick={() => { setEditing(false); setDraft(action.payload); setResolution(''); }}>放弃编辑</button>}
      {['draft', 'ready', 'needs_selection'].includes(action.status) && <button onClick={() => onCancel(action.id)} disabled={busy}><X size={15} />取消</button>}
      {action.status === 'confirmed' && <button onClick={navigate}>查看食材库定位 →</button>}
    </div>
  </div>;
}
