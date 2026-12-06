from datetime import date, timedelta
from pawpal_system import Owner, Pet, Task
from agent import PlanningAgent
from evaluator import evaluate_plan


def setup(budget=60):
    owner = Owner("Jordan", available_minutes=budget)
    pet = Pet("Mochi", "Dog")
    owner.add_pet(pet)
    return owner, pet


def add(pet, name, start, duration, priority="high", due=None):
    task = Task(name, start, due or date.today(), duration, priority)
    pet.add_task(task)
    return task


def test_valid_plan():
    owner, pet = setup()
    add(pet, "Walk", "08:00", 30)
    add(pet, "Feeding", "09:00", 10)
    result = PlanningAgent(owner).run()
    assert result.status == "ready"
    assert result.evaluation.passed == 6
    assert result.evaluation.minutes == 40


def test_revision_improves_coverage():
    owner, pet = setup(40)
    add(pet, "Long care", "08:00", 40)
    add(pet, "Feeding", "09:00", 10)
    add(pet, "Short walk", "10:00", 20)
    result = PlanningAgent(owner).run()
    assert result.strategy == "shortest-first within priority"
    assert len(result.evaluation.missing_high) == 1
    assert len(result.plan) == 2
    assert result.status == "needs_review"
    assert sum(event["event"] == "evaluated" for event in result.trace) <= 3


def test_overlap_requires_review():
    owner, pet = setup()
    add(pet, "Feeding", "08:00", 20)
    add(pet, "Walk", "08:10", 30)
    result = PlanningAgent(owner).run()
    assert result.status == "needs_review"
    assert result.evaluation.checks["no overlaps"]
    assert len(result.evaluation.missing_high) == 1


def test_invalid_budget():
    owner, _ = setup(-1)
    result = PlanningAgent(owner).run()
    assert result.status == "invalid_input"
    assert result.plan == []


def test_invalid_time():
    owner, pet = setup()
    add(pet, "Walk", "25:00", 20)
    assert PlanningAgent(owner).run().status == "invalid_input"


def test_cross_midnight_rejected():
    owner, pet = setup()
    add(pet, "Walk", "23:50", 20)
    assert PlanningAgent(owner).run().status == "invalid_input"


def test_overdue_high_requires_review():
    owner, pet = setup()
    add(pet, "Feeding", "08:00", 10, due=date.today()-timedelta(days=1))
    result = PlanningAgent(owner).run()
    assert result.status == "needs_review"
    assert len(result.evaluation.overdue_high) == 1


def test_zero_budget_no_silent_omission():
    owner, pet = setup(0)
    add(pet, "Feeding", "08:00", 10)
    result = PlanningAgent(owner).run()
    assert result.plan == []
    assert result.status == "needs_review"


def test_evaluator_rejects_duplicate_and_overlap():
    owner, pet = setup()
    task = add(pet, "Feeding", "08:00", 10)
    result = evaluate_plan(owner, [(pet, task), (pet, task)])
    assert not result.structural_valid
    assert not result.checks["no duplicates"]
    assert not result.checks["no overlaps"]


def test_no_task_mutation():
    owner, pet = setup()
    task = add(pet, "Walk", "08:00", 10)
    PlanningAgent(owner).run()
    assert not task.completed
    assert task.time == "08:00"
    assert len(pet.tasks) == 1


def test_evaluator_rejects_foreign_task():
    owner, pet = setup()
    task = Task("Unknown", "09:00", date.today(), 10)
    result = evaluate_plan(owner, [(pet, task)])
    assert not result.checks["known pending tasks"]


def test_future_and_completed_excluded():
    owner, pet = setup()
    done = add(pet, "Done", "08:00", 10)
    done.completed = True
    add(pet, "Future", "09:00", 10, due=date.today()+timedelta(days=1))
    result = PlanningAgent(owner).run()
    assert result.status == "ready"
    assert not result.plan
