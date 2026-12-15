import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


FONT_PATHS = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\seguibl.ttf",
]
LOCAL_SCALE_PARSER_VERSION = "mi_scale_layout_v2"


def normalize_digit(image: Image.Image, size: tuple[int, int] = (28, 42)) -> Image.Image | None:
    bw = image.convert("L").point(lambda value: 0 if value < 150 else 255)
    bbox = ImageOps.invert(bw).getbbox()
    if bbox is None:
        return None
    glyph = bw.crop(bbox)
    glyph.thumbnail((size[0] - 4, size[1] - 4))
    canvas = Image.new("L", size, 255)
    canvas.paste(glyph, ((size[0] - glyph.width) // 2, (size[1] - glyph.height) // 2))
    return canvas


def bitmap_distance(left: Image.Image, right: Image.Image) -> float:
    left_data = left.get_flattened_data() if hasattr(left, "get_flattened_data") else left.getdata()
    right_data = right.get_flattened_data() if hasattr(right, "get_flattened_data") else right.getdata()
    total = left.width * left.height
    return sum(1 for a, b in zip(left_data, right_data) if (a < 128) != (b < 128)) / total


@lru_cache(maxsize=1)
def digit_templates() -> list[tuple[str, Image.Image]]:
    templates: list[tuple[str, Image.Image]] = []
    for font_path in FONT_PATHS:
        if not Path(font_path).exists():
            continue
        for size in range(30, 180, 10):
            font = ImageFont.truetype(font_path, size)
            for char in "0123456789":
                image = Image.new("L", (220, 220), 255)
                ImageDraw.Draw(image).text((15, 5), char, font=font, fill=0)
                normalized = normalize_digit(image)
                if normalized is not None:
                    templates.append((char, normalized))
    return templates


def connected_components(image: Image.Image) -> list[tuple[int, int, int, int, int]]:
    bw = image.convert("L").point(lambda value: 0 if value < 145 else 255)
    pixels = bw.load()
    width, height = bw.size
    seen: set[tuple[int, int]] = set()
    components: list[tuple[int, int, int, int, int]] = []
    for y in range(height):
        for x in range(width):
            if pixels[x, y] >= 128 or (x, y) in seen:
                continue
            stack = [(x, y)]
            seen.add((x, y))
            xs: list[int] = []
            ys: list[int] = []
            while stack:
                current_x, current_y = stack.pop()
                xs.append(current_x)
                ys.append(current_y)
                for next_x in (current_x - 1, current_x, current_x + 1):
                    for next_y in (current_y - 1, current_y, current_y + 1):
                        if 0 <= next_x < width and 0 <= next_y < height and (next_x, next_y) not in seen and pixels[next_x, next_y] < 128:
                            seen.add((next_x, next_y))
                            stack.append((next_x, next_y))
            if len(xs) > 20:
                components.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1, len(xs)))
    return components


def classify_digit(image: Image.Image) -> str | None:
    normalized = normalize_digit(image)
    if normalized is None:
        return None
    best = min((bitmap_distance(normalized, template), char) for char, template in digit_templates())
    return best[1] if best[0] < 0.34 else None


def read_numeric_text(image: Image.Image) -> str:
    bw = image.convert("L").point(lambda value: 0 if value < 145 else 255)
    components = connected_components(bw)
    if not components:
        return ""
    max_height = max(y2 - y1 for x1, y1, x2, y2, area in components)
    max_width = max(x2 - x1 for x1, y1, x2, y2, area in components)
    values: list[tuple[int, str]] = []
    for x1, y1, x2, y2, area in sorted(components):
        width = x2 - x1
        height = y2 - y1
        if height < max_height * 0.35 and width < max_width * 0.35 and area > 20:
            values.append((x1, "."))
            continue
        if height < max_height * 0.45:
            continue
        digit = classify_digit(bw.crop((x1, y1, x2, y2)))
        if digit is not None:
            values.append((x1, digit))
    return "".join(value for _, value in sorted(values))


def decimal_value(text: str, places: int = 1, max_value: float | None = None) -> float | None:
    cleaned = re.sub(r"\.{2,}", ".", text)
    match = re.search(r"\d+\.\d", cleaned)
    if match:
        value = float(match.group(0))
        if max_value is None or value <= max_value:
            return value
    digits = "".join(re.findall(r"\d", text))
    if not digits:
        return None
    if max_value is not None and max_value <= 3 and digits.startswith("0") and len(digits) >= 2:
        digits = digits[:2]
    elif len(digits) >= 3:
        digits = digits[:3]
    if len(digits) <= places:
        return float(digits)
    value = round(float(f"{digits[:-places]}.{digits[-places:]}"), places)
    return value if max_value is None or value <= max_value else None


def int_value(text: str, digits_count: int | None = None) -> float | None:
    digits = "".join(re.findall(r"\d", text))
    if not digits:
        return None
    if digits_count is not None:
        digits = digits[:digits_count]
    return float(digits)


def crop_by_base(image: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    scale = image.width / 1280
    return image.crop(tuple(int(value * scale) for value in box))


def local_mi_scale_result(image_path: str) -> dict[str, object]:
    image = Image.open(image_path).convert("L")
    if image.width < 600 or image.height / max(1, image.width) < 3:
        return {}

    regions = {
        "weight_kg": ((350, 500, 930, 780), "decimal"),
        "bmi": ((90, 1530, 330, 1660), "decimal"),
        "body_fat_percent": ((680, 1530, 850, 1645), "decimal"),
        "water_mass_kg": ((730, 1980, 1000, 2120), "decimal"),
        "fat_mass_kg": ((730, 2185, 1000, 2325), "decimal"),
        "bone_mass_kg": ((730, 2390, 980, 2530), "decimal"),
        "protein_mass_kg": ((730, 2595, 1000, 2735), "decimal"),
        "muscle_kg": ((90, 2960, 360, 3100), "decimal"),
        "muscle_rate_percent": ((700, 2960, 980, 3100), "decimal"),
        "water_percent": ((90, 3310, 360, 3450), "decimal"),
        "protein_percent": ((700, 3310, 980, 3450), "decimal"),
        "bone_salt_percent": ((90, 3660, 330, 3810), "decimal"),
        "skeletal_muscle_kg": ((700, 3660, 910, 3800), "decimal"),
        "visceral_fat": ((90, 4020, 220, 4160), "int"),
        "basal_metabolism": ((700, 4020, 1050, 4170), "bmr"),
        "waist_hip_ratio": ((90, 4380, 300, 4530), "decimal"),
        "body_age": ((700, 4380, 830, 4520), "age"),
        "lean_body_mass_kg": ((90, 4740, 310, 4880), "decimal"),
        "heart_rate": ((700, 4740, 850, 4880), "heart"),
    }
    max_values = {
        "weight_kg": 300,
        "bmi": 80,
        "body_fat_percent": 80,
        "water_mass_kg": 150,
        "fat_mass_kg": 150,
        "bone_mass_kg": 20,
        "protein_mass_kg": 80,
        "muscle_kg": 200,
        "muscle_rate_percent": 100,
        "water_percent": 90,
        "protein_percent": 50,
        "bone_salt_percent": 20,
        "skeletal_muscle_kg": 120,
        "waist_hip_ratio": 2,
        "lean_body_mass_kg": 250,
    }

    raw: dict[str, str] = {}
    parsed: dict[str, object] = {}
    for key, (box, kind) in regions.items():
        text = read_numeric_text(crop_by_base(image, box))
        raw[key] = text
        if kind == "int":
            value = int_value(text, 2)
        elif kind == "bmr":
            value = int_value(text, 4)
        elif kind == "age":
            value = int_value(text, 2)
        elif kind == "heart":
            value = int_value(text, 2)
        elif key == "bmi" and text and "." not in text:
            value = int_value(text, 2)
        else:
            value = decimal_value(text, max_value=max_values.get(key))
        if value is not None:
            parsed[key] = value

    if parsed.get("lean_body_mass_kg", 0) < 20 and parsed.get("weight_kg") and parsed.get("fat_mass_kg"):
        parsed["lean_body_mass_kg"] = round(float(parsed["weight_kg"]) - float(parsed["fat_mass_kg"]), 1)

    if "weight_kg" not in parsed and "body_fat_percent" not in parsed:
        return {}

    return {
        "log_date": None,
        "weight_kg": parsed.get("weight_kg"),
        "bmi": parsed.get("bmi"),
        "body_fat_percent": parsed.get("body_fat_percent"),
        "muscle_kg": parsed.get("muscle_kg"),
        "muscle_rate_percent": parsed.get("muscle_rate_percent"),
        "water_percent": parsed.get("water_percent"),
        "basal_metabolism": parsed.get("basal_metabolism"),
        "visceral_fat": parsed.get("visceral_fat"),
        "bone_mass_kg": parsed.get("bone_mass_kg"),
        "protein_percent": parsed.get("protein_percent"),
        "body_age": parsed.get("body_age"),
        "confidence": 0.58,
        "note": "AI 接口不可用，已使用本地米家截图版式兜底识别。请核对后再保存。",
        "extra": {"local_parser": LOCAL_SCALE_PARSER_VERSION, "raw_digits": raw, **parsed},
    }
