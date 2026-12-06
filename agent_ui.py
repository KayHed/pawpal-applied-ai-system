"""Streamlit integration for the planning agent."""
import streamlit as st
from datetime import date
from agent import PlanningAgent


def render_agent(owner):
    st.header("Today's AI Care Plan")
    st.caption("Rule-based planning with independent validation and up to two revisions.")
    st.info("Mark essential tasks as high priority. This tool organizes owner-entered tasks; it does not give veterinary advice or execute care.")
    # Snapshot of all planning inputs: invalidate an approval when data changes.
    signature = (date.today(), owner.name, owner.available_minutes, owner.preferences,
                 tuple((p.name, p.species, t.description, t.time, t.due_date,
                        t.duration_minutes, t.priority, t.frequency, t.completed)
                       for p, t in owner.get_all_tasks()))
    if st.button("Generate AI Plan", type="primary", key="ai_generate"):
        st.session_state.ai_signature = signature
        st.session_state.ai_approved = False
    if st.session_state.get("ai_signature") != signature:
        st.session_state.ai_approved = False
        st.caption("Generate a plan after entering or changing your tasks or settings.")
        return
    result = PlanningAgent(owner).run()
    if result.errors:
        for error in result.errors:
            st.error(error)
        return
    evaluation = result.evaluation
    if result.status == "ready":
        st.success("Plan passed all automated checks; human review is still required.")
    else:
        st.warning("Partial plan: unresolved high-priority tasks require human review. Approval is blocked.")
    st.write(f"Planning strategy: {result.strategy}")
    cols = st.columns(3)
    cols[0].metric("Scheduled minutes", evaluation.minutes)
    cols[1].metric("Remaining minutes", owner.available_minutes - evaluation.minutes)
    cols[2].metric("Checks passed", f"{evaluation.passed}/{len(evaluation.checks)}")
    st.caption("Check pass count is a structural reliability indicator, not a probability of safety or correctness.")
    if result.plan:
        st.table([{"Time": t.time, "Pet": p.name, "Task": t.description,
                   "Minutes": t.duration_minutes, "Priority": t.priority}
                  for p, t in result.plan])
    else:
        st.info("No tasks selected for today.")
    for p, t in evaluation.missing_high:
        st.error(f"High-priority task not scheduled: {p.name}: {t.description}")
    for p, t in evaluation.overdue_high:
        st.error(f"Overdue high-priority task: {p.name}: {t.description}")
    with st.expander("Why this plan?", expanded=True):
        for explanation in result.explanations:
            st.write(explanation)
    with st.expander("Validation and decision log"):
        for name, passed in evaluation.checks.items():
            st.write(f"{'PASS' if passed else 'FAIL'} — {name}")
        st.json(result.trace)
    if st.button("Approve reviewed plan", disabled=result.status != "ready" or not result.plan, key="ai_approve"):
        st.session_state.ai_approved = True
    if st.session_state.get("ai_approved") and result.status == "ready" and result.plan:
        st.success("Plan approved for review purposes. No task has been executed or marked complete.")
