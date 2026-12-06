"""Rule-based planning agent: retrieve, plan, check, revise and explain."""
from dataclasses import dataclass, field
from datetime import date
import logging
from pawpal_system import Scheduler
from guardrails import validate_owner
from evaluator import Evaluation, evaluate_plan, entry_key, overlaps

logger = logging.getLogger(__name__)
PRIORITIES = {"high": 0, "medium": 1, "low": 2}


@dataclass
class PlanResult:
    status: str
    plan: list = field(default_factory=list)
    evaluation: Evaluation | None = None
    errors: list = field(default_factory=list)
    unscheduled: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    strategy: str = "none"
    explanations: list = field(default_factory=list)


class PlanningAgent:
    def __init__(self, owner):
        self.owner = owner
        self.scheduler = Scheduler(owner)

    def _alternative(self, pending, strategy):
        preference = self.owner.preferences.strip().lower()
        def key(entry):
            task = entry[1]
            preferred = 0 if preference and preference in task.description.lower() else 1
            priority = PRIORITIES[task.priority.lower()]
            if strategy == "shortest-first within priority":
                return priority, task.duration_minutes, preferred, task.time
            return priority, task.time, preferred, task.duration_minutes
        plan = []
        remaining = self.owner.available_minutes
        for pet, task in sorted(pending, key=key):
            if task.duration_minutes <= remaining and not any(overlaps(task, other) for _, other in plan):
                plan.append((pet, task))
                remaining -= task.duration_minutes
        return self.scheduler.sort_by_time(plan)

    @staticmethod
    def _quality(plan, evaluation):
        # Structural validity is mandatory; maximize coverage of essential tasks first.
        return (evaluation.structural_valid, -len(evaluation.missing_high),
                sum(t.priority.lower() == "medium" for _, t in plan),
                sum(t.priority.lower() == "low" for _, t in plan))

    def run(self):
        result = PlanResult(status="invalid_input")
        today = date.today()
        def record(event, **details):
            entry = {"event": event, **details}
            result.trace.append(entry)
            logger.info("%s", entry)
        try:
            result.errors = validate_owner(self.owner)
            if result.errors:
                record("input_rejected", error_count=len(result.errors))
                return result
            pending = [(p, t) for p, t in self.scheduler.get_today_tasks() if not t.completed]
            record("retrieved", pending_count=len(pending))
            best = None
            # The baseline is always evaluated. At most two alternatives follow.
            for strategy in ("original scheduler", "shortest-first within priority", "earliest-first within priority"):
                plan = (self.scheduler.generate_schedule() if strategy == "original scheduler"
                        else self._alternative(pending, strategy))
                evaluation = evaluate_plan(self.owner, plan, today)
                record("evaluated", strategy=strategy, passed=evaluation.passed,
                       total=len(evaluation.checks), missing_high=len(evaluation.missing_high))
                quality = self._quality(plan, evaluation)
                if best is None or quality > best[0]:
                    best = quality, plan, evaluation, strategy
                if evaluation.ready:
                    break
            _, plan, evaluation, strategy = best
            if not evaluation.structural_valid:
                result.status = "failed"
                result.errors = ["No structurally valid plan was found."]
                record("failed_validation")
                return result
            result.plan = plan
            result.evaluation = evaluation
            result.strategy = strategy
            result.status = "ready" if evaluation.ready else "needs_review"
            selected = {entry_key(p, t) for p, t in plan}
            result.unscheduled = [(p, t) for p, t in pending if entry_key(p, t) not in selected]
            for pet, task in plan:
                result.explanations.append(f"{pet.name}: {task.description} at {task.time}; {task.priority} priority, {task.duration_minutes} min; fits the selected plan.")
            for pet, task in result.unscheduled:
                reasons = []
                if task.duration_minutes > self.owner.available_minutes - evaluation.minutes:
                    reasons.append("insufficient remaining time")
                if any(overlaps(task, other) for _, other in plan):
                    reasons.append("overlaps a selected task")
                result.explanations.append(f"Unscheduled: {pet.name}: {task.description}; " + (" and ".join(reasons) or "not selected by the bounded planning strategy") + ".")
            for pet, task in evaluation.overdue_high:
                result.explanations.append(f"Overdue high-priority task: {pet.name}: {task.description}; review manually.")
            record("finished", status=result.status, strategy=strategy, scheduled=len(plan))
            return result
        except (ValueError, TypeError, AttributeError, OverflowError) as exc:
            result.status = "failed"
            result.errors = ["Planning could not safely complete; review stored task data."]
            record("planning_error", error_type=type(exc).__name__)
            return result
