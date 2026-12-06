"""Reproducible command-line demonstrations of the applied AI workflow."""
from datetime import date
from pawpal_system import Owner, Pet, Task
from agent import PlanningAgent


def scenario(name, budget, specs):
    owner = Owner("Demo owner", available_minutes=budget)
    pet = Pet("Mochi", "Dog")
    owner.add_pet(pet)
    for description, start, minutes, priority in specs:
        pet.add_task(Task(description, start, date.today(), minutes, priority))
    print(f"\n=== {name} ===")
    print(f"Input: budget={budget}; tasks={specs}")
    result = PlanningAgent(owner).run()
    print(f"Status: {result.status}; strategy: {result.strategy}")
    for error in result.errors:
        print(f"ERROR: {error}")
    if result.evaluation:
        e = result.evaluation
        print(f"Checks: {e.passed}/{len(e.checks)}; scheduled minutes: {e.minutes}")
        for pet, task in result.plan:
            print(f"  {task.time} | {pet.name}: {task.description} ({task.duration_minutes} min)")
        for pet, task in e.missing_high:
            print(f"UNRESOLVED HIGH PRIORITY: {pet.name}: {task.description}")
        for explanation in result.explanations:
            print(f"  {explanation}")
    for event in result.trace:
        print(f"TRACE: {event}")


def main():
    scenario("Normal plan", 60, [("Walk", "08:00", 30, "high"), ("Feeding", "09:00", 10, "high"), ("Play", "10:00", 15, "low")])
    scenario("Revision improves essential coverage", 40, [("Long care activity", "08:00", 40, "high"), ("Feeding", "09:00", 10, "high"), ("Short walk", "10:00", 20, "high")])
    scenario("Impossible overlap", 60, [("Feeding", "08:00", 20, "high"), ("Walk", "08:10", 30, "high")])
    scenario("Invalid input", -5, [("Walk", "08:00", 20, "high")])


if __name__ == "__main__":
    main()
