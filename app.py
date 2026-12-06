from agent_ui import render_agent

import streamlit as st
from datetime import date, time

from pawpal_system import Owner, Pet, Task, Scheduler


st.set_page_config(
    page_title="PawPal+",
    page_icon="🐾",
    layout="wide"
)

st.title("🐾 PawPal AI")

st.caption(
    "Intelligent pet care planning, "
    "explainable reasoning, and reliability validation."
)

# Initialize application memory.
if "owner" not in st.session_state:
    st.session_state.owner = Owner("Jordan")

if "show_schedule" not in st.session_state:
    st.session_state.show_schedule = False

owner = st.session_state.owner
scheduler = Scheduler(owner)


# Owner settings
st.sidebar.header("👤 Owner Settings")

owner.name = st.sidebar.text_input(
    "Owner name",
    value=owner.name
)

owner.available_minutes = st.sidebar.number_input(
    "Available care time (minutes)",
    min_value=0,
    max_value=1440,
    value=owner.available_minutes
)

owner.preferences = st.sidebar.text_area(
    "Preferred task keyword or phrase",
    value=owner.preferences,
    help="Example: walk or medication. Used to break priority ties."
)

st.sidebar.divider()
st.sidebar.caption("PawPal+ Smart Scheduling System")


def save_changes():
    """Preserve updated objects and refresh the interface."""
    st.session_state.owner = owner
    st.rerun()


def task_fields(prefix, task=None):
    """Display fields for creating or editing a task."""

    description = st.text_input(
        "Task description",
        value=task.description if task else "",
        key=f"{prefix}_description"
    )

    col1, col2 = st.columns(2)

    with col1:
        due_date = st.date_input(
            "Due date",
            value=task.due_date if task else date.today(),
            key=f"{prefix}_date"
        )

        scheduled_time = st.time_input(
            "Scheduled time",
            value=time.fromisoformat(task.time)
            if task else time(8, 0),
            key=f"{prefix}_time"
        )

        duration = st.number_input(
            "Duration (minutes)",
            min_value=1,
            max_value=240,
            value=task.duration_minutes if task else 15,
            key=f"{prefix}_duration"
        )

    with col2:
        priorities = ["low", "medium", "high"]

        priority = st.selectbox(
            "Priority",
            priorities,
            index=priorities.index(task.priority)
            if task else 1,
            key=f"{prefix}_priority"
        )

        frequencies = ["Once", "Daily", "Weekly"]

        frequency = st.selectbox(
            "Frequency",
            frequencies,
            index=frequencies.index(task.frequency)
            if task else 0,
            key=f"{prefix}_frequency"
        )

    return {
        "description": description.strip(),
        "time": scheduled_time.strftime("%H:%M"),
        "due_date": due_date,
        "duration_minutes": int(duration),
        "priority": priority,
        "frequency": frequency
    }


# Dashboard
st.subheader(f"Welcome, {owner.name}!")

all_tasks = owner.get_all_tasks()

completed_count = sum(
    task.completed for pet, task in all_tasks
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Pets", len(owner.pets))
col2.metric("Total Tasks", len(all_tasks))
col3.metric("Completed", completed_count)
col4.metric("Pending", len(all_tasks) - completed_count)

st.divider()


# Main navigation
pets_tab, tasks_tab, schedule_tab = st.tabs([
    "🐶 Pets",
    "📋 Tasks",
    "📅 Smart Schedule"
])


# PET MANAGEMENT
with pets_tab:

    st.header("Manage Pets")

    with st.form("add_pet_form", clear_on_submit=True):

        pet_name = st.text_input("Pet name")

        species = st.selectbox(
            "Species",
            ["Dog", "Cat", "Bird", "Rabbit", "Other"]
        )

        if st.form_submit_button("Add Pet"):

            if not pet_name.strip():
                st.error("Please enter a pet name.")

            elif any(
                pet.name.lower() == pet_name.strip().lower()
                for pet in owner.pets
            ):
                st.error("A pet with that name already exists.")

            else:
                owner.add_pet(
                    Pet(pet_name.strip(), species)
                )

                save_changes()

    if owner.pets:
        for pet in owner.pets:
            with st.expander(
                f"🐾 {pet.name} — {pet.species}"
            ):
                st.write(f"Total tasks: {len(pet.tasks)}")

                st.write(
                    f"Completed: "
                    f"{sum(task.completed for task in pet.tasks)}"
                )

    else:
        st.info("Add your first pet to get started.")


# TASK MANAGEMENT
with tasks_tab:

    st.header("Manage Tasks")

    if owner.pets:

        pet_names = [
            pet.name for pet in owner.pets
        ]

        selected_name = st.selectbox(
            "Select a pet",
            pet_names,
            key="task_pet_selector"
        )

        selected_pet = next(
            pet for pet in owner.pets
            if pet.name == selected_name
        )

        with st.expander("➕ Add New Task", expanded=True):

            with st.form("create_task_form"):

                fields = task_fields("new")

                if st.form_submit_button("Add Task"):

                    if not fields["description"]:
                        st.error("Enter a task description.")

                    else:
                        selected_pet.add_task(
                            Task(**fields)
                        )

                        save_changes()

        # Edit existing tasks.
        with st.expander("✏️ Edit Existing Task"):

            editable_tasks = [
                task for task in selected_pet.tasks
                if not task.completed
            ]

            if editable_tasks:

                selected_index = st.selectbox(
                    "Choose a task to edit",
                    list(range(len(editable_tasks))),
                    format_func=lambda index: (
                        f"{editable_tasks[index].description} "
                        f"({editable_tasks[index].due_date})"
                    ),
                    key=f"edit_selector_{selected_pet.name}"
                )

                selected_task = editable_tasks[selected_index]

                edit_key = f"edit_{id(selected_task)}"

                with st.form(edit_key):

                    changes = task_fields(
                        edit_key,
                        selected_task
                    )

                    if st.form_submit_button("Save Changes"):

                        if not changes["description"]:
                            st.error("Enter a task description.")

                        else:
                            selected_pet.edit_task(
                                selected_task,
                                **changes
                            )

                            save_changes()

            else:
                st.info("No pending tasks available to edit.")

    else:
        st.info("Add a pet before scheduling tasks.")

    st.divider()

    # Task filtering
    st.subheader("🔎 Filter Tasks")

    filter_col1, filter_col2 = st.columns(2)

    with filter_col1:
        pet_filter = st.selectbox(
            "Filter by pet",
            [None] + [pet.name for pet in owner.pets],
            format_func=lambda name: name or "All Pets"
        )

    with filter_col2:
        status_filter = st.selectbox(
            "Filter by status",
            ["All", "Pending", "Completed"]
        )

    completion_filter = {
        "All": None,
        "Pending": False,
        "Completed": True
    }[status_filter]

    filtered_tasks = scheduler.filter_tasks(
        pet_name=pet_filter,
        completed=completion_filter
    )

    filtered_tasks = scheduler.sort_by_time(
        filtered_tasks
    )

    st.caption(
        f"Showing {len(filtered_tasks)} matching tasks"
    )

    for pet, task in filtered_tasks:

        col1, col2 = st.columns([4, 1])

        with col1:
            st.write(
                f"**{pet.name}: {task.description}**"
            )

            st.caption(
                f"{task.due_date} | {task.time} | "
                f"{task.duration_minutes} min | "
                f"{task.priority} priority | "
                f"{task.frequency}"
            )

        with col2:

            if task.completed:
                st.success("Completed")

            elif st.button(
                "Complete",
                key=f"complete_{id(task)}"
            ):
                scheduler.mark_task_complete(pet, task)

                save_changes()

    if not filtered_tasks:
        st.info("No tasks match the selected filters.")


# AI SMART SCHEDULING
with schedule_tab:
    render_agent(owner)


st.divider()
st.caption(
    "PawPal+ | Python • Object-Oriented Design • Streamlit"
)
