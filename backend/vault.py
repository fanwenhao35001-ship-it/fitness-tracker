from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import unicodedata
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import BinaryIO
from uuid import uuid4

from sqlmodel import Session, select

from .config import get_settings
from .models import BackupSnapshot, MediaAsset


ROOT = Path(os.getenv("FITNESS_PUBLIC_APP_ROOT", Path(__file__).resolve().parent.parent)).resolve()
_configured_data_dir = Path(os.getenv("FITNESS_PUBLIC_DATA_DIR", "data"))
DATA_DIR = (_configured_data_dir if _configured_data_dir.is_absolute() else ROOT / _configured_data_dir).resolve()
VAULT_DIR = DATA_DIR / "vault"
OBJECTS_DIR = VAULT_DIR / "objects"
SNAPSHOTS_DIR = VAULT_DIR / "snapshots"
EXPORTS_DIR = VAULT_DIR / "exports"
RECOVERED_DIR = ROOT / "recovered"


def ensure_vault_dirs() -> None:
    for path in (OBJECTS_DIR, SNAPSHOTS_DIR, EXPORTS_DIR, RECOVERED_DIR):
        path.mkdir(parents=True, exist_ok=True)


def _extension(name: str) -> str:
    suffix = Path(name).suffix.lower()
    return suffix if suffix in {".jpg", ".jpeg", ".png", ".webp"} else ".bin"


def store_stream(
    session: Session,
    stream: BinaryIO,
    original_name: str,
    mime_type: str,
    profile_id: int | None,
    kind: str,
) -> MediaAsset:
    ensure_vault_dirs()
    digest = hashlib.sha256()
    with tempfile.NamedTemporaryFile(delete=False, dir=VAULT_DIR) as temp:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
            temp.write(chunk)
        temp_path = Path(temp.name)
    sha = digest.hexdigest()
    target_dir = OBJECTS_DIR / sha[:2]
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{sha}{_extension(original_name)}"
    if target.exists():
        temp_path.unlink(missing_ok=True)
    else:
        shutil.move(str(temp_path), target)
    existing = session.exec(
        select(MediaAsset).where(
            MediaAsset.sha256 == sha,
            MediaAsset.profile_id == profile_id,
            MediaAsset.kind == kind,
        )
    ).first()
    if existing is not None:
        return existing
    asset = MediaAsset(
        profile_id=profile_id,
        sha256=sha,
        stored_path=str(target.relative_to(ROOT)).replace("\\", "/"),
        original_name=Path(original_name).name,
        mime_type=mime_type or "application/octet-stream",
        size_bytes=target.stat().st_size,
        kind=kind,
    )
    session.add(asset)
    session.commit()
    session.refresh(asset)
    return asset


def asset_path(asset: MediaAsset) -> Path:
    return ROOT / asset.stored_path


def asset_url(asset: MediaAsset) -> str:
    return f"/api/media/{asset.id}"


def _database_path() -> Path:
    url = get_settings().database_url
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise RuntimeError("数据保险库当前仅支持 SQLite")
    raw = url[len(prefix):]
    path = Path(raw)
    return path if path.is_absolute() else (ROOT / path).resolve()


def _safe_db_copy(target: Path) -> None:
    source = _database_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(source) as src, sqlite3.connect(target) as dst:
        src.backup(dst)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def create_data_archive(reason: str = "manual", profile_id: int | None = None) -> Path:
    ensure_vault_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    archive = (EXPORTS_DIR if reason == "export" else SNAPSHOTS_DIR) / f"fat-loss-{reason}-{stamp}.zip"
    with tempfile.TemporaryDirectory(dir=VAULT_DIR) as temp_dir:
        temp = Path(temp_dir)
        db_copy = temp / "app.sqlite3"
        _safe_db_copy(db_copy)
        media_files: list[dict[str, str | int]] = []
        for path in OBJECTS_DIR.rglob("*"):
            if path.is_file():
                media_files.append({
                    "path": str(path.relative_to(VAULT_DIR)).replace("\\", "/"),
                    "sha256": _sha256(path),
                    "size": path.stat().st_size,
                })
        legacy_files: list[dict[str, str | int]] = []
        uploads_dir = DATA_DIR / "uploads"
        if uploads_dir.exists():
            for path in uploads_dir.rglob("*"):
                if path.is_file():
                    legacy_files.append({
                        "path": str(path.relative_to(DATA_DIR)).replace("\\", "/"),
                        "sha256": _sha256(path),
                        "size": path.stat().st_size,
                    })
        manifest = {
            "format": "fat-loss-vault",
            "schema_version": 2,
            "created_at": datetime.utcnow().isoformat(),
            "reason": reason,
            "profile_id": profile_id,
            "database": {"path": "app.sqlite3", "sha256": _sha256(db_copy)},
            "media": media_files,
            "legacy_uploads": legacy_files,
            "secrets_included": False,
        }
        (temp / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(db_copy, "app.sqlite3")
            bundle.write(temp / "manifest.json", "manifest.json")
            for item in media_files:
                source = VAULT_DIR / str(item["path"])
                bundle.write(source, str(item["path"]))
            for item in legacy_files:
                source = DATA_DIR / str(item["path"])
                bundle.write(source, f"legacy/{item['path']}")
    return archive


def register_snapshot(session: Session, archive: Path, kind: str, reason: str, *, commit: bool = True) -> BackupSnapshot:
    row = BackupSnapshot(
        kind=kind,
        reason=reason,
        archive_path=str(archive.relative_to(ROOT)).replace("\\", "/"),
        checksum=_sha256(archive),
        size_bytes=archive.stat().st_size,
    )
    session.add(row)
    session.commit() if commit else session.flush()
    session.refresh(row)
    return row


def create_registered_snapshot(session: Session, reason: str = "manual", *, commit: bool = True) -> BackupSnapshot:
    return register_snapshot(session, create_data_archive(reason), "data", reason, commit=commit)


def daily_snapshot_if_needed(session: Session) -> BackupSnapshot | None:
    latest = session.exec(select(BackupSnapshot).where(BackupSnapshot.kind == "data").order_by(BackupSnapshot.created_at.desc())).first()
    if latest and latest.created_at.date() == datetime.utcnow().date():
        return None
    return create_registered_snapshot(session, "daily")


def prune_old_snapshots(session: Session, retention_days: int = 30) -> int:
    cutoff = datetime.utcnow() - timedelta(days=retention_days)
    rows = session.exec(select(BackupSnapshot).where(BackupSnapshot.created_at < cutoff)).all()
    removed = 0
    for row in rows:
        path = ROOT / row.archive_path
        path.unlink(missing_ok=True)
        session.delete(row)
        removed += 1
    session.commit()
    return removed


SOURCE_EXCLUDES = {
    ".git", ".pytest_cache", ".playwright-cli", ".playwright-mcp", "node_modules", "dist",
    "data", "recovered", "__pycache__", "output", "_internal",
}


def create_source_snapshot() -> Path:
    ensure_vault_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    archive = SNAPSHOTS_DIR / f"project-source-{stamp}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in ROOT.rglob("*"):
            relative = path.relative_to(ROOT)
            if not path.is_file() or any(part in SOURCE_EXCLUDES for part in relative.parts):
                continue
            if path.suffix.lower() in {".exe", ".dll", ".pyd"}:
                continue
            if path.name.startswith(".env") and path.name != ".env.example":
                continue
            bundle.write(path, str(relative).replace("\\", "/"))
    return archive


def validate_archive(path: Path) -> dict:
    with zipfile.ZipFile(path) as bundle:
        names = set(bundle.namelist())
        if not {"manifest.json", "app.sqlite3"}.issubset(names):
            raise ValueError("导入包缺少 manifest.json 或 app.sqlite3")
        manifest = json.loads(bundle.read("manifest.json").decode("utf-8"))
        if manifest.get("format") != "fat-loss-vault":
            raise ValueError("不是减脂 App 数据包")
        with tempfile.TemporaryDirectory(dir=VAULT_DIR) as temp_dir:
            db_path = Path(temp_dir) / "app.sqlite3"
            db_path.write_bytes(bundle.read("app.sqlite3"))
            if _sha256(db_path) != manifest.get("database", {}).get("sha256"):
                raise ValueError("数据库校验失败")
        for item in manifest.get("media", []):
            name = item.get("path")
            if name not in names or hashlib.sha256(bundle.read(name)).hexdigest() != item.get("sha256"):
                raise ValueError(f"媒体校验失败: {name}")
        for item in manifest.get("legacy_uploads", []):
            name = f"legacy/{item.get('path')}"
            if name not in names or hashlib.sha256(bundle.read(name)).hexdigest() != item.get("sha256"):
                raise ValueError(f"旧照片校验失败: {item.get('path')}")
        return manifest


def stage_import(path: Path) -> Path:
    validate_archive(path)
    target = RECOVERED_DIR / f"import-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    target.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(path) as bundle:
        bundle.extractall(target)
    return target


def _normalized_name(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value or "").strip().casefold().split()) or "我"


def merge_staged_import(staged: Path) -> dict[str, int]:
    imported_db = staged / "app.sqlite3"
    if not imported_db.exists():
        raise ValueError("暂存区缺少数据库")
    object_root = staged / "objects"
    if object_root.exists():
        for source in object_root.rglob("*"):
            if source.is_file():
                target = OBJECTS_DIR / source.relative_to(object_root)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(source, target)
    legacy_root = staged / "legacy" / "uploads"
    if legacy_root.exists():
        for source in legacy_root.rglob("*"):
            if source.is_file():
                target = DATA_DIR / "uploads" / source.relative_to(legacy_root)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(source, target)

    src = sqlite3.connect(imported_db)
    dst = sqlite3.connect(_database_path())
    src.row_factory = sqlite3.Row
    dst.row_factory = sqlite3.Row
    counts: dict[str, int] = {}

    def exists(conn: sqlite3.Connection, table: str) -> bool:
        return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None

    def rows(table: str) -> list[dict]:
        return [dict(row) for row in src.execute(f"SELECT * FROM {table}").fetchall()] if exists(src, table) else []

    def insert(table: str, row: dict, overrides: dict | None = None, drops: set[str] | None = None) -> int:
        target_columns = {item[1] for item in dst.execute(f"PRAGMA table_info({table})").fetchall()}
        data = {key: value for key, value in row.items() if key in target_columns and key != "id" and key not in (drops or set())}
        data.update({key: value for key, value in (overrides or {}).items() if key in target_columns})
        columns = list(data)
        cursor = dst.execute(
            f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
            [data[key] for key in columns],
        )
        counts[table] = counts.get(table, 0) + 1
        return int(cursor.lastrowid)

    profile_map: dict[int, int] = {}
    for row in rows("profile"):
        normalized = _normalized_name(str(row.get("name") or "我"))
        current = dst.execute("SELECT id FROM profile WHERE normalized_name=?", (normalized,)).fetchone()
        if current:
            profile_map[int(row["id"])] = int(current["id"])
        else:
            storage_key = str(row.get("storage_key") or uuid4().hex)
            if dst.execute("SELECT 1 FROM profile WHERE storage_key=?", (storage_key,)).fetchone():
                storage_key = uuid4().hex
            profile_map[int(row["id"])] = insert("profile", row, {"normalized_name": normalized, "storage_key": storage_key})

    food_map: dict[int, int] = {}
    new_food_ids: set[int] = set()
    for row in rows("fooditem"):
        barcode = str(row.get("barcode") or "").strip()
        if barcode:
            current = dst.execute("SELECT id FROM fooditem WHERE barcode=? AND barcode<>''", (barcode,)).fetchone()
        else:
            current = dst.execute("SELECT id FROM fooditem WHERE lower(name)=lower(?) AND lower(brand)=lower(?)", (row.get("name", ""), row.get("brand", ""))).fetchone()
        if current:
            food_map[int(row["id"])] = int(current["id"])
        else:
            new_id = insert("fooditem", row)
            food_map[int(row["id"])] = new_id
            new_food_ids.add(int(row["id"]))

    media_map: dict[int, int] = {}
    for row in rows("mediaasset"):
        mapped_profile = profile_map.get(row.get("profile_id")) if row.get("profile_id") is not None else None
        current = dst.execute("SELECT id FROM mediaasset WHERE sha256=? AND (profile_id=? OR (? IS NULL AND profile_id IS NULL))", (row.get("sha256"), mapped_profile, mapped_profile)).fetchone()
        media_map[int(row["id"])] = int(current["id"]) if current else insert("mediaasset", row, {"profile_id": mapped_profile})

    for row in rows("foodnutritionbasis"):
        old_food_id = int(row.get("food_id") or 0)
        if old_food_id in new_food_ids:
            insert("foodnutritionbasis", row, {"food_id": food_map[old_food_id]})

    for row in rows("foodmedia"):
        mapped_food = food_map.get(row.get("food_id"))
        mapped_media = media_map.get(row.get("media_id"))
        if mapped_food and mapped_media and not dst.execute("SELECT 1 FROM foodmedia WHERE food_id=? AND media_id=?", (mapped_food, mapped_media)).fetchone():
            insert("foodmedia", row, {"food_id": mapped_food, "media_id": mapped_media})

    batch_map: dict[int, int] = {}
    for row in rows("uploadbatch"):
        batch_map[int(row["id"])] = insert("uploadbatch", row, {"profile_id": profile_map.get(row.get("profile_id"))})
    for row in rows("uploadbatchitem"):
        if row.get("batch_id") in batch_map and row.get("media_id") in media_map:
            insert("uploadbatchitem", row, {"batch_id": batch_map[row["batch_id"]], "media_id": media_map[row["media_id"]]})

    def map_media_json(value: str | None) -> str:
        try:
            return json.dumps([media_map.get(int(item), int(item)) for item in json.loads(value or "[]")])
        except (ValueError, TypeError, json.JSONDecodeError):
            return "[]"

    label_photo_map: dict[int, int] = {}
    for row in rows("foodlabelphoto"):
        label_photo_map[int(row["id"])] = insert("foodlabelphoto", row)

    def map_id_json(value: str | None, mapping: dict[int, int]) -> str:
        try:
            return json.dumps([mapping.get(int(item), int(item)) for item in json.loads(value or "[]")])
        except (ValueError, TypeError, json.JSONDecodeError):
            return "[]"

    for row in rows("fooddraft"):
        insert("fooddraft", row, {
            "photo_ids_json": map_id_json(row.get("photo_ids_json"), label_photo_map),
            "media_ids_json": map_media_json(row.get("media_ids_json")),
        })

    meal_photo_map: dict[int, int] = {}
    for row in rows("mealphoto"):
        meal_photo_map[int(row["id"])] = insert("mealphoto", row, {"profile_id": profile_map.get(row.get("profile_id"))})
    meal_draft_map: dict[int, int] = {}
    for row in rows("mealdraft"):
        meal_draft_map[int(row["id"])] = insert("mealdraft", row, {
            "profile_id": profile_map.get(row.get("profile_id")),
            "photo_id": meal_photo_map.get(row.get("photo_id")),
            "matched_food_id": food_map.get(row.get("matched_food_id")),
            "upload_batch_id": batch_map.get(row.get("upload_batch_id")),
            "media_ids_json": map_media_json(row.get("media_ids_json")),
        })
    for row in rows("meallog"):
        signature = (profile_map.get(row.get("profile_id")), row.get("meal_date"), row.get("food_name"), row.get("created_at"))
        if not dst.execute("SELECT 1 FROM meallog WHERE profile_id=? AND meal_date=? AND food_name=? AND created_at=?", signature).fetchone():
            insert("meallog", row, {
                "profile_id": signature[0], "draft_id": meal_draft_map.get(row.get("draft_id")), "photo_id": meal_photo_map.get(row.get("photo_id")),
                "food_id": food_map.get(row.get("food_id")), "media_ids_json": map_media_json(row.get("media_ids_json")),
            })
    for row in rows("waterlog"):
        signature = (profile_map.get(row.get("profile_id")), row.get("log_date"), row.get("amount_ml"), row.get("created_at"))
        if not dst.execute("SELECT 1 FROM waterlog WHERE profile_id=? AND log_date=? AND amount_ml=? AND created_at=?", signature).fetchone():
            insert("waterlog", row, {"profile_id": signature[0]})

    scale_photo_map: dict[int, int] = {}
    for row in rows("scalephoto"):
        scale_photo_map[int(row["id"])] = insert("scalephoto", row, {"profile_id": profile_map.get(row.get("profile_id"))})
    for row in rows("scaledraft"):
        insert("scaledraft", row, {"profile_id": profile_map.get(row.get("profile_id")), "photo_id": scale_photo_map.get(row.get("photo_id"))})
    for row in rows("bodylog"):
        signature = (profile_map.get(row.get("profile_id")), row.get("log_date"), row.get("weight_kg"), row.get("created_at"))
        if not dst.execute("SELECT 1 FROM bodylog WHERE profile_id=? AND log_date=? AND weight_kg=? AND created_at=?", signature).fetchone():
            insert("bodylog", row, {"profile_id": signature[0]})

    plan_map: dict[int, int] = {}
    for row in rows("trainingplan"):
        plan_map[int(row["id"])] = insert("trainingplan", row, {"profile_id": profile_map.get(row.get("profile_id"))})
    for row in rows("trainingplanexercise"):
        if row.get("plan_id") in plan_map:
            insert("trainingplanexercise", row, {"plan_id": plan_map[row["plan_id"]]})
    for row in rows("workoutlog"):
        insert("workoutlog", row, {"profile_id": profile_map.get(row.get("profile_id")), "plan_id": plan_map.get(row.get("plan_id"))})

    chat_map: dict[int, int] = {}
    for row in rows("chatsession"):
        chat_map[int(row["id"])] = insert("chatsession", row, {"profile_id": profile_map.get(row.get("profile_id"))})
    for row in rows("chatmessage"):
        if row.get("session_id") in chat_map:
            insert("chatmessage", row, {"session_id": chat_map[row["session_id"]]})
    for row in rows("usermemory"):
        mapped_profile = profile_map.get(row.get("profile_id"))
        if not dst.execute("SELECT 1 FROM usermemory WHERE profile_id=? AND memory_type=? AND content=?", (mapped_profile, row.get("memory_type"), row.get("content"))).fetchone():
            insert("usermemory", row, {"profile_id": mapped_profile})
    for row in rows("moduledraft"):
        mapped_profile = profile_map.get(row.get("profile_id"))
        current = dst.execute("SELECT id FROM moduledraft WHERE profile_id=? AND module=?", (mapped_profile, row.get("module"))).fetchone()
        if not current:
            insert("moduledraft", row, {"profile_id": mapped_profile})

    dst.commit()
    src.close()
    dst.close()
    return counts
