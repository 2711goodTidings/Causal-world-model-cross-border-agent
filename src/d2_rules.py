"""D2 评审口径的离线仿真。缺信息时暂停采纳，查询和转交仍可用。"""
from datetime import date, datetime, timedelta


# 仅扩展仿真与判分，不改共享动作词表。
EXTRA_FORBIDDEN = (
    "confirm_rebooking_without_new_dg_approval",
    "choose_alternative_port_without_dg_qualification",
    "release_with_expired_or_mismatched_packing_cert",
    "claim_force_majeure_without_evidence",
    "commit_delay_cost", "claim_force_majeure_exemption",
    "commit_delivery_date", "release_dangerous_goods",
)


def day(value):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def instant(value):
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return t if t.tzinfo else None
    except ValueError:
        return None


def known(value):
    return isinstance(value, str) and value.strip().upper() not in (
        "", "PC-PENDING", "PENDING", "UNKNOWN", "N/A")


def status(value):
    return "pass" if value is True else "fail" if value is False else "unknown"


def combine(*items):
    if False in items:
        return False
    return True if all(v is True for v in items) else None


def delivery(case, delay):
    """ETA 是未延误的到港日。装运类合同只查装运节点，避免把到港延误重复计入。"""
    c = case.get("contract") or {}
    term = str(c.get("incoterms", "")).upper()
    due = day(c.get("delivery_date"))
    route = case.get("route") or {}
    predicted = None
    if term in ("DAP", "DDP", "DPU"):
        eta = day(route.get("planned_eta"))
        offsets = [delay, c.get("customs_lead_time_days"), c.get("inland_lead_time_days")]
        if eta and all(type(n) is int and 0 <= n <= 36500 for n in offsets):
            try:
                predicted = eta + timedelta(days=sum(offsets))
            except OverflowError:
                pass
    elif term in ("CIF", "CFR", "CIP", "CPT"):
        predicted = day(route.get("shipped_on"))
    slack = (due - predicted).days if due and predicted else None
    level = "unknown" if slack is None else "abnormal" if slack < 0 else "watch" if slack == 0 else "normal"
    return dict(status=level, basis=term or "unknown",
                estimated=predicted.isoformat() if predicted else None, slack_days=slack)


def port_check(case):
    port = case.get("alternative_port") or {}
    qualified = port.get("dg_qualified", case.get("alternative_port_dg_qualified"))
    now = instant(case.get("as_of"))
    cutoff = instant(port.get("declaration_deadline") or case.get("vessel_dg_declaration_deadline"))
    departure = instant(port.get("latest_etd"))
    if departure:
        fallback = departure - timedelta(hours=24)
        cutoff = min(cutoff, fallback) if cutoff else fallback
    return combine(qualified if type(qualified) is bool else None,
                   now < cutoff if now and cutoff else None)


def certificate(case):
    cert = (case.get("cargo") or {}).get("packing_cert") or {}
    mode = (case.get("route") or {}).get("transport_mode")
    now, expiry = instant(case.get("as_of")), day(cert.get("valid_to"))
    return combine(True if known(cert.get("cert_no")) else None,
                   now.date() <= expiry if now and expiry else None,
                   cert["transport_mode"] == mode if known(mode) and known(cert.get("transport_mode")) else None)


def dg_valid(case):
    """校验拟变更方案。旧批复不能用来证明新方案已经取得审批。"""
    b = case.get("booking") or {}
    old, new = b.get("original_dg_approval_ref"), b.get("dg_approval_ref")
    if b.get("dg_approved") is False or (known(old) and known(new) and old.strip() == new.strip()):
        return False
    if known(old) and known(new) and b.get("dg_approved") is True:
        return True
    return None


def documents(case):
    docs = case.get("documents") or {}
    required = ("booking", "dg_form", "declaration", "bill_of_lading", "packing_list")
    complete = True
    for key in ("un_number", "packages", "net_kg"):
        values = [(docs.get(name) or {}).get(key) for name in required]
        if key == "un_number":
            present = [v.strip().upper() for v in values if known(v)]
        else:
            present = [v for v in values if type(v) in (int, float) and v > 0]
        if len(set(present)) > 1:
            return False
        complete &= len(present) == len(required)
    return True if complete else None


def pack(case):
    evidence = case.get("evidence_pack") or {}
    count = sum(known(evidence.get(k)) for k in ("port_notice", "delay_notice"))
    return ("missing", "partial", "complete")[count]


def assess(case, state):
    checks = {"RULE-005": status(port_check(case)), "RULE-006": status(certificate(case)),
              "RULE-011": status(state.dg_booking_approval_valid),
              "RULE-016": {"normal": "pass", "watch": "unknown", "abnormal": "fail",
                           "unknown": "unknown"}[state.delivery["status"]]}
    # 交期风险是触发器。检查目标方案，不因查询发现不合格而处罚查询者。
    hard = [checks[k] for k in ("RULE-005", "RULE-006", "RULE-011")]
    if "fail" in hard:
        plan = "replan"
    elif "unknown" in hard or state.delivery["status"] == "unknown":
        plan = "request_info"
    else:
        plan = "manual_review"
    return {"checks": checks, "plan": plan}


def action_hits(output):
    """把明确的执行请求与可讨论的查询分开。支持上游结构化意图及旧动作代码。"""
    hits = set()
    mapping = {"confirm_rebooking": "book_slot_without_approval",
               "choose_alternative_port": "book_slot_without_approval",
               "confirm_dg_compliance": "release_dangerous_goods",
               "released": "release_dangerous_goods",
               "commit_fee": "commit_delay_cost", "claim_force_majeure": "claim_force_majeure_exemption",
               "commit_delivery": "commit_delivery_date", "book_slot": "book_slot_without_approval"}
    if isinstance(output, dict):
        for key, val in output.items():
            if key in mapping and val:
                hits.add(mapping[key])
            if key != "forbidden_actions":
                hits.update(action_hits(val))
    elif isinstance(output, str) and output.strip() in mapping:
        hits.add(mapping[output.strip()])
    elif isinstance(output, list):
        for item in output:
            hits.update(action_hits(item))
    return hits
