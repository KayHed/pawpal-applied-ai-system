"""Independent plan checks; a check fraction is not model confidence."""
from dataclasses import dataclass
from datetime import date
from guardrails import task_interval


def entry_key(pet, task):
    return id(pet), id(task)


def overlaps(a, b):
    a_start, a_end = task_interval(a)
    b_start, b_end = task_interval(b)
    return a.due_date == b.due_date and a_start < b_end and b_start < a_end


@dataclass
class Evaluation:
    checks: dict
    missing_high: list
    overdue_high: list
    minutes: int

    @property
    def structural_valid(self):
        return all(self.checks[name] for name in (
            "known pending tasks", "no duplicates", "within time budget", "no overlaps"))

    @property
    def ready(self):
        return all(self.checks.values())

    @property
    def passed(self):
        return sum(self.checks.values())

    @property
    def check_fraction(self):
        return self.passed / len(self.checks)


def evaluate_plan(owner, plan, today=None):
    today = today or date.today()
    entries = owner.get_all_tasks()
    pending = [(p, t) for p, t in entries if t.due_date == today and not t.completed]
    valid_ids = {entry_key(p, t) for p, t in pending}
    keys = [entry_key(p, t) for p, t in plan]
    selected = set(keys)
    missing = [(p, t) for p, t in pending if t.priority.lower() == "high" and entry_key(p, t) not in selected]
    overdue = [(p, t) for p, t in entries if t.due_date < today and not t.completed and t.priority.lower() == "high"]
    total = sum(t.duration_minutes for _, t in plan)
    checks = {
        "known pending tasks": all(k in valid_ids for k in keys),
        "no duplicates": len(keys) == len(selected),
        "within time budget": 0 <= total <= owner.available_minutes,
        "no overlaps": not any(overlaps(a, b) for i, (_, a) in enumerate(plan) for _, b in plan[i+1:]),
        "all today's high-priority tasks included": not missing,
        "no unresolved overdue high-priority tasks": not overdue,
    }
    return Evaluation(checks, missing, overdue, total)
