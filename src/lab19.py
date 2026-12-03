"""Generate Vietnamese order tasks and audit FEFO responses with the standard library."""

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import combinations
import json
import math
from pathlib import Path
import random
import re
import tempfile
from zipfile import BadZipFile, ZipFile


SCHEMA_VERSION = 2
MODEL_ID = "Qwen/Qwen3.8-27B"
MODEL_REPO = "ggml-org/Qwen3.8-27B-GGUF"
MODEL_REVISION = "04022f64f79dd60cc01a1916a0021683f6bf5a06"
MODEL_FILE = "Qwen3.8-27B-Q4_K_M.gguf"
LLAMA_VERSION = "v1.1.0"
LEVELS = {"easy": 1, "normal": 2, "hard": 3}
RUN_LEVELS = (*LEVELS, "mixed")
PHASES = {"calibration": (3000, 18, 5), "main": (10000, 42, 5)}
PRODUCTS = (("CAM", 6), ("DAO", 8), ("TAO", 10), ("CHANH", 12), ("NHO", 6))
ARCHIVE_FILES = ("manifest.json", "responses.jsonl", "errors.jsonl")
JOB_FIELDS = {"id", "phase", "seed", "level", "attempt"}
RESPONSE_FIELDS = JOB_FIELDS | {"prompt", "output", "batch_size", "seconds"}


@dataclass(frozen=True)
class Lot:
    sku: str
    lot: str
    expiry: date
    qty: int


@dataclass(frozen=True)
class Task:
    ship_date: date
    messages: tuple[str, ...]
    pack_sizes: dict[str, int]
    lots: tuple[Lot, ...]
    order: dict[str, int]


def reset(seed: int, level: str) -> Task:
    """Build a feasible task using a random stream stable across Python versions."""
    if type(seed) is not int or seed < 0 or level not in LEVELS:
        raise ValueError("Seed phải là số nguyên không âm và mức phải là easy, normal hoặc hard.")
    rng = random.Random(seed)

    def draw(low, high):
        return low + int(rng.random() * (high - low + 1))

    ship_date = date(2026, 1, 1) + timedelta(days=draw(0, 364))
    count = LEVELS[level]
    products = sorted(PRODUCTS, key=lambda _: rng.random())[:count + 1]
    pack_sizes = dict(products)
    messages, lines, lots, order = [], [], [], {}
    for index, (sku, pack) in enumerate(products):
        if index == 0:
            qty = draw(9, 21)
            initial = qty + draw(2, 6)
            lines.append(f"{initial} chai {sku}")
            correction = draw(0, 2)
            if correction == 0:
                messages.append(f"À, sửa {sku} còn {qty} chai nhé.")
            elif correction == 1:
                messages.append(f"Chốt lại {sku} {qty} chai, thay số mình nhắn lúc đầu nhé.")
            else:
                messages.append(f"Bớt {initial - qty} chai {sku} so với tin trước giúp mình.")
        elif index < count:
            cases, loose = draw(1, 2), draw(1, pack - 1)
            qty = cases * pack + loose
            lines.append(f"{cases} thùng và {loose} chai {sku}")
        else:
            qty = draw(9, 21)  # SKU có trong kho và không thuộc đơn.

        if index < count:
            order[sku] = qty
        early_days = draw(0, 3)
        late_days = early_days + draw(1, 5)
        remaining = draw(3, qty - 2)
        stock = [(early_days, qty - remaining), (late_days, qty + draw(0, 5))]
        if index < count and (level == "hard" or draw(0, 2) == 0):
            stock.append((late_days, draw(2, qty)))
        if index < count and (level != "easy" or draw(0, 1) == 0):
            stock.append((-draw(1, 4), qty + draw(0, 6)))
        for number, (days, available) in enumerate(stock, 1):
            lot_id = f"{sku}-{number}"
            lots.append(Lot(sku, lot_id, ship_date + timedelta(days=days), available))

    messages.insert(0, "Cho mình " + ", ".join(lines) + " nhé.")
    if count > 1:
        messages.append("Các món khác giữ nguyên nha.")
    lots.sort(key=lambda _: rng.random())
    return Task(ship_date, tuple(messages), pack_sizes, tuple(lots), order)


def make_prompt(task: Task) -> str:
    messages = "\n".join(f"{i}. {message}" for i, message in enumerate(task.messages, 1))
    packs = ", ".join(f"{sku} {size} chai/thùng" for sku, size in task.pack_sizes.items())
    lots = "\n".join(f"{lot.sku} | {lot.lot} | {lot.expiry} | {lot.qty}" for lot in task.lots)
    return (
        "Đọc tin nhắn đặt hàng và xuất kho theo FEFO. Chỉ trả về JSON, bắt đầu bằng { "
        "và kết thúc bằng }. Không dùng Markdown.\n"
        "Ví dụ: Khách đặt 9 chai XOAI rồi sửa còn 5. Lô XOAI-B còn 3 chai, "
        "hạn sớm hơn lô XOAI-A còn 10 chai. Cả hai đều còn hạn.\n"
        'Đáp án ví dụ: {"order":{"XOAI":5},"picks":[{"sku":"XOAI","lot":"XOAI-B","qty":3},'
        '{"sku":"XOAI","lot":"XOAI-A","qty":2}]}\n\n'
        "BÀI CẦN GIẢI\n"
        f"Tin nhắn theo thứ tự:\n{messages}\n"
        f"Ngày xuất: {task.ship_date}\nQuy cách: {packs}\n"
        f"Tồn kho (mã SKU | mã lô | hạn dùng | tồn theo chai):\n{lots}\n\n"
        "1. Tính đơn sau tin cuối, đổi thùng sang chai. Chỉ ghi SKU khách đặt. "
        "Giá trị trong order là số chai khách đặt, không phải số chai tồn.\n"
        "2. Với mỗi SKU đó, bỏ qua lô có hạn trước ngày xuất. Lấy từ lô hạn sớm đến muộn "
        "đến khi đủ đơn. Cùng hạn có thể chọn lô tùy ý.\n"
        "3. Trả JSON như ví dụ. Trong picks, sku là mã ở cột 1, lot là mã ở cột 2 "
        "và qty là số chai lấy. Không đưa dữ liệu của ví dụ vào đáp án."
    )


def reference(task: Task) -> dict:
    """Construct one valid answer, using lot ID to break equal-expiry ties."""
    remaining = task.order.copy()
    picks = []
    for lot in sorted(task.lots, key=lambda item: (item.expiry, item.lot)):
        qty = min(lot.qty, remaining.get(lot.sku, 0))
        if lot.expiry >= task.ship_date and qty > 0:
            picks.append({"sku": lot.sku, "lot": lot.lot, "qty": qty})
            remaining[lot.sku] -= qty
    if any(remaining.values()):
        raise ValueError("Task không đủ tồn kho hợp lệ.")
    return {"order": task.order.copy(), "picks": picks}


class InvalidAction(ValueError):
    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code


def positive_int(value):
    return type(value) is int and value > 0


def is_object(value, fields):
    return isinstance(value, dict) and value.keys() == fields


def step(task: Task, stock: dict[str, int], action: dict) -> Lot:
    """Apply one pick to a fresh stock state. A failed pick leaves stock intact."""
    if not is_object(action, {"sku", "lot", "qty"}):
        raise InvalidAction("schema", "Mỗi lượt lấy phải có đúng sku, lot và qty.")
    sku, lot_id, qty = action["sku"], action["lot"], action["qty"]
    if not isinstance(sku, str) or not isinstance(lot_id, str):
        raise InvalidAction("schema", "Mã SKU và mã lô phải là chuỗi.")
    if not positive_int(qty):
        raise InvalidAction("quantity", "Số chai lấy phải là số nguyên dương.")
    lot = next((lot for lot in task.lots if lot.lot == lot_id), None)
    if lot is None:
        raise InvalidAction("unknown_lot", f"Không có lô {lot_id!r}.")
    if lot.sku != sku:
        raise InvalidAction("lot_sku", f"Lô {lot_id} thuộc SKU {lot.sku}, khác {sku!r}.")
    if lot.expiry < task.ship_date:
        raise InvalidAction("expired_lot", f"Lô {lot_id} đã hết hạn ngày {lot.expiry}.")
    if qty > stock[lot_id]:
        raise InvalidAction("overstock", f"Lô {lot_id} lấy {qty}, tồn còn {stock[lot_id]}.")
    stock[lot_id] -= qty
    return lot


def strict_json(text):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Khóa JSON trùng: {key}")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError(f"Hằng JSON không hợp lệ: {value}")

    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def verify(task: Task, raw_output: str) -> dict:
    def fail(code, reason):
        return {"label": "FAIL", "code": code, "reason": reason}

    try:
        output = strict_json(raw_output)
    except (TypeError, ValueError, RecursionError):
        return fail("json", "Đầu ra phải là một đối tượng JSON chuẩn, không có khóa trùng.")
    if not is_object(output, {"order", "picks"}):
        return fail("schema", "Đối tượng phải có đúng hai khóa order và picks.")
    order, picks = output["order"], output["picks"]
    if not isinstance(order, dict) or not isinstance(picks, list):
        return fail("schema", "order phải là đối tượng và picks phải là danh sách.")
    if not all(positive_int(qty) for qty in order.values()):
        return fail("quantity", "Số chai trong đơn phải là số nguyên dương.")
    if order != task.order:
        return fail("order", f"Đơn cuối phải là {task.order} chai theo SKU.")

    stock = {lot.lot: lot.qty for lot in task.lots}
    picked = Counter()
    picked_by_expiry = Counter()
    try:
        for action in picks:
            lot = step(task, stock, action)
            picked[lot.sku] += action["qty"]
            picked_by_expiry[lot.sku, lot.expiry] += action["qty"]
    except InvalidAction as exc:
        return fail(exc.code, str(exc))
    if dict(picked) != task.order:
        return fail("pick_total", f"Tổng lấy {dict(picked)} khác đơn cuối {task.order}.")

    for sku, required in task.order.items():
        available_by_expiry = Counter()
        for lot in task.lots:
            if lot.sku == sku and lot.expiry >= task.ship_date:
                available_by_expiry[lot.expiry] += lot.qty
        for expiry, available in sorted(available_by_expiry.items()):
            expected = min(required, available)
            actual = picked_by_expiry[sku, expiry]
            if actual != expected:
                return fail("fefo", f"{sku}, hạn {expiry}: phải lấy {expected} chai, thực lấy {actual}.")
            required -= expected
    return {"label": "PASS", "code": "ok", "reason": "Đúng đơn, tổng lấy, tồn kho và FEFO."}


def level_for_seed(level, seed):
    return tuple(LEVELS)[seed % len(LEVELS)] if level == "mixed" else level


def jobs(config):
    """Enumerate expected attempts. The phase and seed make the ID reproducible."""
    phase = config["phase"]
    for seed in range(config["seed_start"], config["seed_start"] + config["task_count"]):
        level = level_for_seed(config["level"], seed)
        for attempt in range(1, config["attempts_per_task"] + 1):
            yield {"id": f"{phase}-{seed}-{attempt}", "phase": phase, "seed": seed,
                   "level": level, "attempt": attempt}


def dump_json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def dump_jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows)


def read_jsonl(text, source):
    rows = []
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        try:
            rows.append(strict_json(line))
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"{source} dòng {number}: {exc}") from exc
    return rows


def write_text(path, contents):
    """Replace one complete UTF-8 file, keeping the previous file if the write fails."""
    handle = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False)
    pending = Path(handle.name)
    try:
        with handle:
            handle.write(contents)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def read_archive(path):
    with ZipFile(path) as archive:
        if sorted(archive.namelist()) != sorted(ARCHIVE_FILES):
            raise ValueError(f"{path}: ZIP phải chứa đúng {', '.join(ARCHIVE_FILES)}.")
        files = {name: archive.read(name).decode("utf-8") for name in ARCHIVE_FILES}
    return (strict_json(files["manifest.json"]),
            read_jsonl(files["responses.jsonl"], f"{path}/responses.jsonl"),
            read_jsonl(files["errors.jsonl"], f"{path}/errors.jsonl"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run_counts(config, responses, errors):
    planned = config["task_count"] * config["attempts_per_task"]
    return {"planned": planned, "responded": len(responses), "errors": len(errors),
            "missing": planned - len(responses) - len(errors),
            "batch_sizes": sorted({row["batch_size"] for row in responses})}


def validate_run(manifest, responses, errors):
    require(is_object(manifest, {"schema_version", "config", "counts", "runtimes"}), "Sai cấu trúc manifest.")
    require(type(manifest["schema_version"]) is int and manifest["schema_version"] == SCHEMA_VERSION,
            "Không hỗ trợ phiên bản manifest này.")
    config = manifest["config"]
    config_fields = {"phase", "level", "seed_start", "task_count", "attempts_per_task",
                     "model_id", "model_repo", "model_revision", "model_file", "sampling_seed", "generation"}
    require(is_object(config, config_fields),
            "Sai cấu trúc cấu hình manifest.")
    require(config["phase"] in PHASES and config["level"] in RUN_LEVELS, "Sai phase hoặc level.")
    for key in ("seed_start", "sampling_seed"):
        require(type(config[key]) is int and config[key] >= 0, f"{key} phải là số nguyên không âm.")
    if config["phase"] == "calibration":
        require(config["seed_start"] == PHASES["calibration"][0], "Sai seed bắt đầu của đợt hiệu chỉnh.")
    for key in ("task_count", "attempts_per_task"):
        require(positive_int(config[key]), f"{key} phải là số nguyên dương.")
    require((config["model_id"], config["model_repo"], config["model_revision"], config["model_file"])
            == (MODEL_ID, MODEL_REPO, MODEL_REVISION, MODEL_FILE), "Sai model, bản GGUF hoặc revision.")
    generation = config["generation"]
    generation_fields = {"batch_size", "max_new_tokens", "temperature", "top_p", "top_k",
                         "context_size", "tensor_split", "response_format", "enable_thinking"}
    require(is_object(generation, generation_fields)
            and positive_int(generation["batch_size"]) and positive_int(generation["max_new_tokens"])
            and positive_int(generation["context_size"]) and positive_int(generation["top_k"])
            and generation["tensor_split"] == "1,1" and generation["response_format"] == "json_object"
            and generation["enable_thinking"] is False
            and type(generation["temperature"]) in (float, int) and 0 < generation["temperature"] < math.inf
            and type(generation["top_p"]) in (float, int) and 0 < generation["top_p"] <= 1,
            "Cấu hình sampling không hợp lệ.")
    runtime_fields = {"gpu", "cuda", "python", "llama_cpp"}
    require(isinstance(responses, list) and isinstance(errors, list), "Phản hồi và lỗi phải là danh sách.")
    runtimes = manifest["runtimes"]
    require(isinstance(runtimes, list) and runtimes and all(
        is_object(runtime, runtime_fields)
        and all(isinstance(value, str) and value for value in runtime.values()) for runtime in runtimes
    ), "Thiếu thông tin runtime.")

    seen, task_cache = set(), {}
    for rows, fields in ((responses, RESPONSE_FIELDS), (errors, JOB_FIELDS | {"error"})):
        for row in rows:
            require(is_object(row, fields), "Sai cấu trúc dòng phản hồi hoặc dòng lỗi.")
            row_id, seed, attempt = row["id"], row["seed"], row["attempt"]
            require(isinstance(row_id, str) and row_id == f"{config['phase']}-{seed}-{attempt}"
                    and row["phase"] == config["phase"] and type(seed) is int
                    and config["seed_start"] <= seed < config["seed_start"] + config["task_count"]
                    and row["level"] == level_for_seed(config["level"], seed)
                    and positive_int(attempt) and attempt <= config["attempts_per_task"],
                    f"Lượt ngoài cấu hình: {row_id!r}.")
            require(row_id not in seen, f"Trùng ID: {row_id}.")
            seen.add(row_id)
            if rows is errors:
                require(isinstance(row["error"], str) and row["error"], f"Thiếu lỗi của {row_id}.")
                continue
            require(isinstance(row["output"], str), f"Sai kiểu output của {row_id}.")
            require(positive_int(row["batch_size"]) and row["batch_size"] <= generation["batch_size"]
                    and type(row["seconds"]) in (float, int) and 0 < row["seconds"] < math.inf,
                    f"Sai số liệu thời gian/batch của {row_id}.")
            if seed not in task_cache:
                task = reset(seed, row["level"])
                task_cache[seed] = (task, make_prompt(task))
            require(row["prompt"] == task_cache[seed][1], f"Prompt của {row_id} không khớp seed và level.")

    counts = run_counts(config, responses, errors)
    require(json.dumps(counts, sort_keys=True) == json.dumps(manifest["counts"], sort_keys=True),
            "Số liệu manifest không khớp các dòng thực tế.")
    return task_cache


def score_run(manifest, responses, errors):
    task_cache = validate_run(manifest, responses, errors)
    kept, rejected = [], []
    labels_by_seed, rejection_codes = {}, Counter()
    json_objects = 0
    for row in responses:
        verdict = verify(task_cache[row["seed"]][0], row["output"])
        record = {**row, **verdict}
        if verdict["code"] != "json" and isinstance(strict_json(row["output"]), dict):
            json_objects += 1
        labels_by_seed.setdefault(row["seed"], set()).add(verdict["label"])
        if verdict["label"] == "PASS":
            kept.append(record)
        else:
            rejected.append(record)
            rejection_codes[verdict["code"]] += 1
    seconds = math.fsum(row["seconds"] for row in responses)
    summary = {**manifest["counts"], "json_objects": json_objects, "kept": len(kept), "rejected": len(rejected),
               "tasks_responded": len(labels_by_seed),
               "tasks_mixed": sum(len(labels) == 2 for labels in labels_by_seed.values()),
               "rejection_codes": dict(rejection_codes),
               "responses_per_second": round(len(responses) / seconds, 3) if seconds else None}
    if manifest["config"]["level"] == "mixed":
        levels = LEVELS
        attempts = Counter(job["level"] for job in jobs(manifest["config"]))
        accepted = Counter(row["level"] for row in kept)
        failed = Counter(row["level"] for row in rejected)
        run_errors = Counter(row["level"] for row in errors)
        codes_by_level = {level: Counter() for level in levels}
        for row in rejected:
            codes_by_level[row["level"]][row["code"]] += 1
        summary["by_level"] = {
            level: {"planned": attempts[level], "kept": accepted[level], "rejected": failed[level],
                    "errors": run_errors[level],
                    "missing": attempts[level] - accepted[level] - failed[level] - run_errors[level],
                    "rejection_codes": dict(codes_by_level[level])}
            for level in levels
        }
    return {"manifest": manifest, "errors": errors, "summary": summary}, kept, rejected


def check_phase_split(runs):
    configs = (run["manifest"]["config"] for run in runs.values())
    for first, second in combinations(configs, 2):
        phases = f"{first['phase']} và {second['phase']}"
        start = max(first["seed_start"], second["seed_start"])
        end = min(config["seed_start"] + config["task_count"] for config in (first, second))
        require(start >= end, f"Seed task của {phases} bị trùng.")
        if {first["phase"], second["phase"]} == {"calibration", "main"}:
            require((first["model_id"], first["model_revision"]) == (second["model_id"], second["model_revision"]),
                    f"{phases} phải dùng cùng model và revision.")


def pack(destination, archives):
    dataset = {"schema_version": SCHEMA_VERSION, "runs": {}, "kept": [], "rejected": []}
    for archive in archives:
        manifest, responses, errors = read_archive(archive)
        run, kept, rejected = score_run(manifest, responses, errors)
        phase = manifest["config"]["phase"]
        require(phase not in dataset["runs"], f"Có nhiều ZIP cho phase {phase}.")
        dataset["runs"][phase] = run
        dataset["kept"].extend(kept)
        dataset["rejected"].extend(rejected)
    check_phase_split(dataset["runs"])
    write_text(destination, dump_json(dataset))


def audit(dataset):
    require(is_object(dataset, {"schema_version", "runs", "kept", "rejected"})
            and type(dataset["schema_version"]) is int and dataset["schema_version"] == SCHEMA_VERSION,
            "Sai cấu trúc hoặc phiên bản dataset.")
    runs = dataset["runs"]
    require(isinstance(runs, dict) and runs.keys() <= PHASES.keys(), "Sai nhóm phase của dataset.")
    records = {}
    for group in ("kept", "rejected"):
        require(isinstance(dataset[group], list), f"{group} phải là danh sách.")
        for record in dataset[group]:
            require(is_object(record, RESPONSE_FIELDS | {"label", "code", "reason"}), "Sai cấu trúc mẫu.")
            row_id, phase = record["id"], record["phase"]
            require(isinstance(row_id, str) and row_id not in records, f"ID không hợp lệ hoặc trùng: {row_id!r}.")
            require(isinstance(phase, str) and phase in runs, f"Mẫu {row_id} thiếu phase tương ứng.")
            records[row_id] = (group, record)

    result = {}
    for phase, run in runs.items():
        require(is_object(run, {"manifest", "errors", "summary"}), f"Sai cấu trúc phase {phase}.")
        rows = [{key: value for key, value in row.items() if key in RESPONSE_FIELDS}
                for _, row in records.values() if row["phase"] == phase]
        computed, kept, rejected = score_run(run["manifest"], rows, run["errors"])
        require(computed["manifest"]["config"]["phase"] == phase, f"Sai phase manifest của {phase}.")
        require(json.dumps(run["summary"], sort_keys=True) == json.dumps(computed["summary"], sort_keys=True),
                f"Số liệu {phase} không khớp khi chấm lại.")
        for group, expected in (("kept", kept), ("rejected", rejected)):
            for record in expected:
                require(records[record["id"]] == (group, record),
                        f"Sai nhãn, lý do hoặc nhóm của {record['id']}.")
        result[phase] = computed["summary"]
    check_phase_split(runs)
    return result


def diagnose_markdown(dataset):
    """Inspect the contents of Markdown fences without changing any stored verdicts."""
    by_phase = {}
    for row in dataset["rejected"]:
        if row["code"] != "json":
            continue
        output = row["output"].strip()
        if not output.startswith("```"):
            continue
        notes = by_phase.setdefault(row["phase"], Counter())
        match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", output, re.IGNORECASE | re.DOTALL)
        if match:
            task = reset(row["seed"], row["level"])
            notes["closed_fence"] += 1
            notes[f"inner_{verify(task, match[1])['code']}"] += 1
        else:
            notes["incomplete_fence"] += 1
    return by_phase


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("pack", help="Chấm các ZIP Kaggle và dựng lại dataset.")
    build.add_argument("dataset", type=Path)
    build.add_argument("archives", type=Path, nargs="+")
    check = commands.add_parser("audit", help="Dựng lại task và chấm từng phản hồi trong dataset.")
    check.add_argument("dataset", type=Path)
    check.add_argument("--diagnose-json", action="store_true", help="Đếm lỗi bên trong khối Markdown.")
    args = parser.parse_args()
    try:
        if args.command == "pack":
            pack(args.dataset, args.archives)
        dataset = strict_json(args.dataset.read_text(encoding="utf-8"))
        phases = audit(dataset)
        waiting = {name: count * attempts for name, (_, count, attempts) in PHASES.items() if name not in phases}
        result = {"audit": "PASS", "runs": phases, "pending_unstarted": waiting}
        if args.command == "audit" and args.diagnose_json:
            result["markdown_diagnostics"] = diagnose_markdown(dataset)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, TypeError, KeyError, RecursionError, BadZipFile) as exc:
        parser.exit(1, f"{args.command}: {exc}\n")


if __name__ == "__main__":
    main()
