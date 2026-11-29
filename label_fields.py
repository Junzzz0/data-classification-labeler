"""Classify field metadata locally with explainable demo rules."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import unicodedata


@dataclass(frozen=True)
class Field:
    table: str
    name: str
    description: str


@dataclass(frozen=True)
class Rule:
    category: str
    level: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class Label:
    category: str
    level: str
    status: str
    reason: str


RULES = (
    Rule("authentication", "restricted", ("password", "password hash", "access token", "密码", "访问令牌")),
    Rule("email", "confidential", ("email", "email address", "contact email", "电子邮箱", "邮箱地址")),
    Rule("phone", "confidential", ("phone number", "mobile number", "telephone", "手机号", "联系电话")),
    Rule("birth_date", "confidential", ("birth date", "date of birth", "出生日期")),
    Rule("order_value", "confidential", ("order total", "payment amount", "订单金额", "付款金额")),
    Rule("record_id", "internal", ("account id", "record id", "internal record identifier", "内部记录编号")),
    Rule("catalog", "public", ("product title", "public catalog title", "公开商品标题")),
)

REPORT_COLUMNS = ("table", "field", "category", "level", "status", "reason")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def classify(field: Field) -> Label:
    name = normalize(field.name)
    description = normalize(field.description)
    exact = [rule for rule in RULES if name in rule.aliases or description in rule.aliases]
    matches = exact or [
        rule
        for rule in RULES
        if any(
            f" {alias} " in f" {description} " or (not alias.isascii() and alias in description)
            for alias in rule.aliases
        )
    ]
    if not matches:
        return Label("", "", "review", "no rule matched")
    if len(matches) > 1:
        return Label("", "", "review", "conflicting rules")

    rule = matches[0]
    evidence = "exact name or description" if exact else "description phrase"
    return Label(rule.category, rule.level, "labeled", evidence)


def read_fields(path: Path) -> list[Field]:
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        headers = reader.fieldnames or []
        required = {"table", "field"}
        allowed = required | {"description"}
        if len(headers) != len(set(headers)) or not required <= set(headers) <= allowed:
            raise ValueError("CSV headers must be table, field, and optionally description")

        fields = []
        seen = set()
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"wrong number of CSV columns at line {reader.line_num}")
            table, name = row["table"].strip(), row["field"].strip()
            if not table or not name:
                raise ValueError(f"missing table or field at line {reader.line_num}")
            key = (table, name)
            if key in seen:
                raise ValueError(f"duplicate field at line {reader.line_num}")
            seen.add(key)
            fields.append(Field(table, name, row.get("description", "")))
    return fields


def spreadsheet_text(text: str) -> str:
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def write_report(destination, fields: list[Field], labels: list[Label]) -> None:
    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(REPORT_COLUMNS)
    for field, label in zip(fields, labels, strict=True):
        writer.writerow((
            spreadsheet_text(field.table), spreadsheet_text(field.name),
            label.category, label.level, label.status, label.reason,
        ))


def save_report(path: Path, fields: list[Field], labels: list[Label]) -> None:
    temporary = NamedTemporaryFile(
        mode="w", encoding="utf-8-sig", newline="", dir=path.parent, delete=False,
    )
    temp_path = Path(temporary.name)
    try:
        with temporary:
            write_report(temporary, fields, labels)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="CSV field catalog")
    parser.add_argument("--output", type=Path, help="write the CSV report to this path")
    parser.add_argument("--workers", type=int, default=4, help="parallel workers (1–32, default 4)")
    args = parser.parse_args()
    if not 1 <= args.workers <= 32:
        parser.error("--workers must be between 1 and 32")
    if args.output and args.output.resolve() == args.input.resolve():
        parser.error("the report path must differ from the input path")

    try:
        fields = read_fields(args.input)
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            labels = list(executor.map(classify, fields))
        if args.output:
            save_report(args.output, fields, labels)
        else:
            write_report(sys.stdout, fields, labels)
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
