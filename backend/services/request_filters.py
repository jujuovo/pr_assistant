"""Parse each identifier exactly once, before building a database query."""
import re

from flask import abort, request


def single_argument(*names):
    values = [value for name in names for value in request.args.getlist(name)]
    if len(values) > 1:
        abort(400, description=f"{names[0]} 不能重复或混用不同写法")
    return values[0] if values else None


def positive_id(value, name):
    if not re.fullmatch(r"[0-9]{1,10}", str(value)) or not 1 <= int(value) <= 2147483647:
        abort(400, description=f"{name} 必须是正整数")
    return int(value)


def organization_filters(*, fields=("faculty", "department", "major"), short=False):
    result = {}
    for field in ("faculty", "department", "major"):
        key = field + "_id"
        names = [key, field + "Id"]
        if short:
            names.append(field)
        value = single_argument(*names)
        if value is not None:
            if field not in fields:
                abort(400, description=f"此查询不支持 {key}")
            result[key] = positive_id(value, key)
    return result


def valid_student_id(value):
    # Existing identifiers include S1 and student001 as well as numeric IDs.
    return bool(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,19}", value)
                and re.search(r"[0-9]", value))
