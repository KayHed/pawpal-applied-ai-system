"""Validate planning inputs without changing the owner's data."""
from datetime import date, datetime


def task_interval(task):
    """Return minute offsets within the task's scheduled day."""
    start = datetime.strptime(task.time, "%H:%M")
    minutes = start.hour * 60 + start.minute
    return minutes, minutes + task.duration_minutes


def validate_owner(owner):
    errors = []
    budget = owner.available_minutes
    if type(budget) is not int or not 0 <= budget <= 1440:
        errors.append("Available care time must be an integer from 0 to 1440 minutes.")
    if not isinstance(owner.name, str) or not owner.name.strip():
        errors.append("Owner name cannot be empty.")
    if not isinstance(owner.preferences, str):
        errors.append("Owner preferences must be text.")
    entries = owner.get_all_tasks()
    if len(entries) > 500:
        errors.append("This prototype supports at most 500 stored tasks per session.")
        return errors
    for i, (pet, task) in enumerate(entries, 1):
        label = f"Task {i}"
        if not isinstance(task.description, str) or not task.description.strip():
            errors.append(f"{label}: description cannot be empty.")
        if type(task.due_date) is not date:
            errors.append(f"{label}: invalid due date.")
        if type(task.completed) is not bool:
            errors.append(f"{label}: completion status must be boolean.")
        if not isinstance(task.priority, str) or task.priority.lower() not in {"low", "medium", "high"}:
            errors.append(f"{label}: invalid priority.")
        if not isinstance(task.frequency, str) or task.frequency.lower() not in {"once", "daily", "weekly"}:
            errors.append(f"{label}: invalid recurrence.")
        duration_ok = type(task.duration_minutes) is int and 1 <= task.duration_minutes <= 240
        if not duration_ok:
            errors.append(f"{label}: duration must be 1–240 minutes.")
        try:
            parsed = datetime.strptime(task.time, "%H:%M")
            if parsed.strftime("%H:%M") != task.time:
                raise ValueError("Noncanonical time")
            if duration_ok and task_interval(task)[1] > 1440:
                errors.append(f"{label}: tasks crossing midnight are not supported.")
        except (ValueError, TypeError):
            errors.append(f"{label}: time must be HH:MM in 24-hour format.")
    return errors
