"""Validación JSON Schema.

Usa `jsonschema` (Draft 2020-12) si está instalado. Si no, aplica un validador interno
que cubre exactamente el subconjunto que usan los esquemas de este repositorio:
type, enum, const, pattern, minLength, maxLength, minimum, minItems, uniqueItems,
required, properties, additionalProperties, items y $ref locales (#/$defs/...).

Los tests comprueban que ambos validadores coinciden con los esquemas del proyecto.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, List

try:  # pragma: no cover - depende del entorno
    import jsonschema as _jsonschema  # type: ignore

    # Las versiones < 4 no soportan Draft 2020-12: en ese caso se usa el validador interno.
    HAVE_JSONSCHEMA = hasattr(_jsonschema, "Draft202012Validator")
except Exception:  # pragma: no cover
    _jsonschema = None
    HAVE_JSONSCHEMA = False

_SCHEMA_CACHE: dict = {}


def load_schema(path: Path) -> dict:
    key = str(path)
    if key not in _SCHEMA_CACHE:
        _SCHEMA_CACHE[key] = json.loads(path.read_text(encoding="utf-8"))
    return _SCHEMA_CACHE[key]


def validate(instance: Any, schema: dict, force_builtin: bool = False) -> List[str]:
    """Devuelve una lista de errores legibles (vacía si es válido)."""
    if HAVE_JSONSCHEMA and not force_builtin:
        validator = _jsonschema.Draft202012Validator(schema)
        errors = []
        for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path)):
            where = "/".join(str(p) for p in err.absolute_path) or "(raíz)"
            errors.append(f"{where}: {err.message}")
        return errors
    errors: List[str] = []
    _validate(instance, schema, schema, "", errors)
    return errors


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _resolve(ref: str, root: dict) -> dict:
    if not ref.startswith("#/"):
        raise ValueError(f"$ref no soportado: {ref}")
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def _canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _validate(value: Any, schema: dict, root: dict, path: str, errors: List[str]) -> None:
    where = path or "(raíz)"
    if "$ref" in schema:
        _validate(value, _resolve(schema["$ref"], root), root, path, errors)
        return
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPES[t](value) for t in types):
            errors.append(f"{where}: {_canon(value)[:60]} no es de tipo {types}")
            return
    if "const" in schema and _canon(value) != _canon(schema["const"]):
        errors.append(f"{where}: debe ser {_canon(schema['const'])}")
    if "enum" in schema and _canon(value) not in {_canon(e) for e in schema["enum"]}:
        errors.append(f"{where}: {_canon(value)[:60]} no es uno de {schema['enum']}")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{where}: longitud menor que {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{where}: longitud mayor que {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{where}: {value!r} no cumple el patrón {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{where}: menor que {schema['minimum']}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{where}: necesita al menos {schema['minItems']} elemento(s)")
        if schema.get("uniqueItems"):
            seen = set()
            for item in value:
                c = _canon(item)
                if c in seen:
                    errors.append(f"{where}: elementos duplicados")
                    break
                seen.add(c)
        if "items" in schema:
            for i, item in enumerate(value):
                _validate(item, schema["items"], root, f"{path}/{i}" if path else str(i), errors)
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: falta la propiedad obligatoria '{key}'")
        props = schema.get("properties", {})
        for key, sub in value.items():
            child = f"{path}/{key}" if path else key
            if key in props:
                _validate(sub, props[key], root, child, errors)
            else:
                extra = schema.get("additionalProperties", True)
                if extra is False:
                    errors.append(f"{where}: propiedad no permitida '{key}'")
                elif isinstance(extra, dict):
                    _validate(sub, extra, root, child, errors)
