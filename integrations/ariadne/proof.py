"""Read only Ariadne summary metadata. Never treat its pass bit as a test receipt."""
import re


def validate_source(source):
    if type(source) is not dict or set(source) != {"task", "run", "sha256", "passed", "count", "failures"}:
        raise ValueError("invalid Ariadne provenance")
    for key in ("task", "run"):
        if not isinstance(source[key], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", source[key]):
            raise ValueError("invalid Ariadne identifier")
    if not isinstance(source["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", source["sha256"]):
        raise ValueError("invalid Ariadne summary digest")
    if type(source["passed"]) is not bool or any(
            type(source[k]) is not int or source[k] < 0 for k in ("count", "failures")):
        raise ValueError("invalid Ariadne CI fields")
    return source


def provenance(summary, digest, task, run):
    """Cross-check identifiers supplied independently by the operator."""
    if type(summary) is not dict or summary.get("task_id") != task or summary.get("run_id") != run:
        raise ValueError("wrong Ariadne task or run")
    ci = summary.get("ci")
    if type(ci) is not dict:
        raise ValueError("missing Ariadne CI record")
    return validate_source(dict(task=task, run=run, sha256=digest, passed=ci.get("passed"),
                                count=ci.get("test_count"), failures=ci.get("failures")))
