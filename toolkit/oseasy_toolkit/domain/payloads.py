# -*- coding: utf-8 -*-
"""报文构造、序列化与校验的纯逻辑：目录 + 表单值 -> 报文 dict / 字节（无 IO）。"""
from __future__ import annotations

import json

# 目录里允许的字段类型；不在其中的类型按 str 处理（与历史实现一致）。
FIELD_TYPES = ("str", "int", "bool", "choice")


def field_type(field):
    """返回字段类型（缺省 str；兼容旧目录里的 kind 别名）。"""
    return field.get("type") or field.get("kind") or "str"


def field_name(field):
    """返回字段名（缺失时给占位名，避免拼错误文案时抛 KeyError）。"""
    return field.get("name") or "<未命名字段>"


def is_blank(raw):
    """判断是否“未填”：None，或 strip 后为空的字符串；0 / False 都是合法值。"""
    return raw is None or (isinstance(raw, str) and not raw.strip())


def as_bool(raw, name="value", blank_is_false=False):
    """把值转成 bool（接受 True/False/1/0 与常见字符串写法）。

    blank_is_false=False（默认，严格）：空值/空串无法识别，抛 ValueError；
    blank_is_false=True（宽松）：None 与空白串按 False 处理。
    """
    if is_blank(raw):
        if blank_is_false:
            return False
        raise ValueError("字段 %s 需要布尔值，得到 %r" % (name, raw))
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(raw)
    text = str(raw).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    raise ValueError("字段 %s 需要布尔值，得到 %r" % (name, raw))


def coerce_field(field, raw):
    """按字段 type 转换单个已填值，返回 (ok, value, error)；不抛异常。"""
    name = field_name(field)
    ftype = field_type(field)
    if ftype == "int":
        try:
            return True, int(str(raw).strip(), 0), None
        except (TypeError, ValueError):
            return False, None, "字段 %s 需要整数，得到 %r" % (name, raw)
    if ftype == "bool":
        try:
            return True, as_bool(raw, name), None
        except ValueError as exc:
            return False, None, str(exc)
    if ftype == "choice":
        text = raw if isinstance(raw, str) else str(raw)
        choices = list(field.get("choices") or [])
        if choices and text not in choices:
            return False, None, "字段 %s 必须是 %s 之一，得到 %r" % (
                name, "/".join(choices), text)
        return True, text, None
    # str（以及未知类型）：非字符串值原样保留，只有字符串才 strip
    return True, raw.strip() if isinstance(raw, str) else raw, None


def coerce_or_raise(field, raw):
    """按字段 type 转换单个已填值；不合法时抛 ValueError（文案取自 coerce_field）。"""
    ok, value, error = coerce_field(field, raw)
    if not ok:
        raise ValueError(error)
    return value


def blank_value(field):
    """宽松模式下未填字段的补位值：bool→False、int→0、choice/str→""。"""
    ftype = field_type(field)
    if ftype == "bool":
        return False
    if ftype == "int":
        return 0
    return ""


def build_object(cmd, values, *, strict_defaults=True, textify_str=False):
    """按目录定义生成报文 dict（type 在首位，字段按 type 转成 int/bool/choice/str）。

    strict_defaults=True（默认，MMPC 9030 语义）：未填且必填则抛 ValueError，
    未填且非必填则省略该键。
    strict_defaults=False（宽松）：从不因未填抛错，按 blank_value 补齐零值。
    textify_str=True：str 类字段一律用 str() 转文本（None 变 ""），与 8045 的历史
    实现一致（该实现把任何非 None 值都 str() 进报文）。默认 False 保持 9030 原样。
    values 允许为 None（按空表单处理）。
    """
    if values is None:
        values = {}
    obj = {"type": cmd["type"]}
    for field in cmd.get("fields") or ():
        name = field_name(field)
        raw = values.get(name, field.get("default"))
        if is_blank(raw):
            if strict_defaults:
                if field.get("required"):
                    raise ValueError("字段 %s 为必填" % name)
                continue
            if field_type(field) == "choice":
                # choice 即使未填也必须落在允许集合内：静默补 "" 会让探测误发一条
                # 服务端必然拒绝的报文。这条与 8045 的历史实现逐字一致。
                obj[name] = coerce_or_raise(field, "" if raw is None else raw)
                continue
            if field_type(field) == "int" and field.get("default") is None:
                # int 且没有默认值时不猜 0：直接按"需要整数"报错（旧实现同样报错，
                # 文案一致），避免把漏填变成一个看起来合法的 0 发出去。
                obj[name] = coerce_or_raise(field, raw)
                continue
            obj[name] = blank_value(field)
            continue
        value = coerce_or_raise(field, raw)
        if textify_str and field_type(field) == "str":
            value = "" if value is None else str(value)
        obj[name] = value
    return obj


def build_object_lenient(cmd, values):
    """宽松构造（LissHelper 8045 语义）：不校验必填、未填补零值、str 统一转文本。

    与严格版的差异只有三点，都已由 8045 的历史实现证明是它需要的：
      1) 缺必填字段不抛错（8045 目录里 required 全为 False，属预防性）；
      2) int/choice/str 未填补 0/""，bool 未填补 False（协议侧吃默认值）；
      3) str 字段的值统一 str()（8045 报文里这些字段必须是 JSON 字符串）。
    """
    return build_object(cmd, values, strict_defaults=False, textify_str=True)


def serialize(obj):
    """报文 dict -> JSON 文本（紧凑分隔符、不转义中文）。"""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def payload_bytes(obj):
    """报文 dict -> 待发送字节（UTF-8）。"""
    return serialize(obj).encode("utf-8")


def check_payload(obj, limit, detail=""):
    """按字节上限检查报文，返回 (ok, size, msg)；msg 在 ok 时为 "ok"。

    detail 追加在超限提示末尾（9030 用它补"服务端会丢弃"，8045 不补）。
    """
    data = payload_bytes(obj)
    if not data:
        return False, 0, "空报文"
    if len(data) > limit:
        return False, len(data), "报文 %d 字节，超过上限 %d%s" % (
            len(data), limit, detail)
    return True, len(data), "ok"


def validate_object(cmd, obj):
    """校验报文 dict 是否符合目录定义，返回问题列表（空列表=通过），不抛异常。"""
    if not isinstance(obj, dict):
        return ["报文必须是 dict，得到 %s" % type(obj).__name__]
    problems = []
    if obj.get("type") != cmd["type"]:
        problems.append("type 应为 %r，得到 %r"
                        % (cmd["type"], obj.get("type")))
    known = set(["type"])
    for field in cmd.get("fields") or ():
        name = field_name(field)
        known.add(name)
        raw = obj.get(name)
        if name not in obj or is_blank(raw):
            if field.get("required"):
                problems.append("字段 %s 为必填" % name)
            continue
        ok, _value, error = coerce_field(field, raw)
        if not ok:
            problems.append(error)
    for key in sorted(obj):
        if key not in known:
            problems.append("未知字段 %r（%s 的目录未定义）"
                            % (key, cmd["type"]))
    return problems
