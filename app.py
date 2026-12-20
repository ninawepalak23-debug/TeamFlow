import streamlit as st
import pandas as pd
import os
from datetime import date

st.set_page_config(page_title="TeamFlow", page_icon="⚖️", layout="wide")

SKILLS = ["Python", "Design", "Research", "Writing", "Presentation", "Data Analysis"]
PRIORITIES = ["High", "Medium", "Low"]
PRIORITY_RANK = {"High": 0, "Medium": 1, "Low": 2}
STATUSES = ["Pending", "In Progress", "Completed"]

# ---------------- SESSION DATA ----------------

if "members" not in st.session_state:
    st.session_state.members = []
if "tasks" not in st.session_state:
    st.session_state.tasks = []
if "next_member_id" not in st.session_state:
    st.session_state.next_member_id = 1
if "next_task_id" not in st.session_state:
    st.session_state.next_task_id = 1

members = st.session_state.members
tasks = st.session_state.tasks


# ---------------- HELPER FUNCTIONS ----------------

def get_member(member_id):
    return next((m for m in members if m["id"] == member_id), None)


def get_task(task_id):
    return next((t for t in tasks if t["id"] == task_id), None)


def member_load(member_id):
    # Completed tasks remain part of used project capacity.
    return sum(t["hours"] for t in tasks if t["member_id"] == member_id)


def member_remaining(member_id):
    member = get_member(member_id)
    if member is None:
        return 0
    return member["capacity"] - member_load(member_id)


def eligible_members(task):
    matches = []

    for member in members:
        if (
            member["available"]
            and task["skill"] in member["skills"]
            and member_remaining(member["id"]) >= task["hours"]
        ):
            matches.append(member)

    return sorted(
        matches,
        key=lambda m: (
            member_load(m["id"]) / max(m["capacity"], 1),
            m["name"].lower()
        )
    )


def recommendation_for(task):
    candidates = eligible_members(task)

    if candidates:
        chosen = candidates[0]
        return {
            "member": chosen,
            "reason": (
                f"Recommended: {chosen['name']} "
                f"({member_remaining(chosen['id'])} hours available)."
            ),
        }

    skilled_available = [
        m for m in members
        if m["available"] and task["skill"] in m["skills"]
    ]

    if not members:
        reason = "No team members have been added yet."
    elif not any(m["available"] for m in members):
        reason = "All team members are currently unavailable."
    elif not skilled_available:
        reason = f"No available member has the required skill: {task['skill']}."
    else:
        reason = (
            "Suitable members exist, but none has enough remaining capacity "
            f"for this {task['hours']}-hour task."
        )

    return {"member": None, "reason": reason}


def assign_task(task_id, member_id):
    task = get_task(task_id)
    member = get_member(member_id)

    if task is None or member is None:
        return False, "Task or team member could not be found."

    if not member["available"]:
        return False, f"{member['name']} is unavailable."

    if task["skill"] not in member["skills"]:
        return False, f"{member['name']} does not have the required skill."

    if member_remaining(member_id) < task["hours"]:
        return False, f"{member['name']} does not have enough remaining capacity."

    task["member_id"] = member_id
    return True, f"Assigned '{task['title']}' to {member['name']}."


def auto_assign():
    assigned = 0

    pending = [
        t for t in tasks
        if t["member_id"] is None and t["status"] != "Completed"
    ]

    pending.sort(
        key=lambda t: (
            PRIORITY_RANK[t["priority"]],
            t["deadline"],
            -t["hours"]
        )
    )

    for task in pending:
        candidates = eligible_members(task)

        if candidates:
            task["member_id"] = candidates[0]["id"]
            assigned += 1

    return assigned


def set_member_availability(member_id, is_available):
    member = get_member(member_id)

    if member is None:
        return 0

    member["available"] = is_available
    released = 0

    if not is_available:
        # Release unfinished work, but preserve completed work.
        for task in tasks:
            if (
                task["member_id"] == member_id
                and task["status"] != "Completed"
            ):
                task["member_id"] = None
                released += 1

    return released


def add_member(name, skills, capacity):
    member = {
        "id": st.session_state.next_member_id,
        "name": name.strip().title(),
        "skills": list(skills),
        "capacity": int(capacity),
        "available": True,
    }

    members.append(member)
    st.session_state.next_member_id += 1


def add_task(title, skill, hours, priority, deadline, description):
    task = {
        "id": st.session_state.next_task_id,
        "title": title.strip().title(),
        "skill": skill,
        "hours": int(hours),
        "priority": priority,
        "deadline": deadline,
        "description": description.strip().title(),
        "member_id": None,
        "status": "Pending",
    }

    tasks.append(task)
    st.session_state.next_task_id += 1


def member_name(member_id):
    member = get_member(member_id)
    return member["name"] if member else "Unassigned"


# ---------------- HEADER AND NAVIGATION ----------------

st.title("⚖️ TeamFlow")
st.caption("Fairer workloads. Better collaboration. Stronger teams.")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Team Management",
        "Task Management",
        "Smart Assignment",
        "Workload Recovery",
        "Progress Tracking",
        "AI Team Advisor",
    ],
)


# ---------------- DASHBOARD ----------------

if page == "Dashboard":

    st.header("Team Dashboard")

    total_tasks = len(tasks)

    completed = sum(
        t["status"] == "Completed" for t in tasks
    )

    unassigned = sum(
        t["member_id"] is None and t["status"] != "Completed"
        for t in tasks
    )

    available_members = sum(
        m["available"] for m in members
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Team members", len(members))
    c2.metric("Available members", available_members)
    c3.metric("Total tasks", total_tasks)
    c4.metric("Unassigned tasks", unassigned)

    st.subheader("Team workload")

    if members:

        workload_data = pd.DataFrame([
            {
                "Member": m["name"],
                "Assigned hours": member_load(m["id"]),
                "Capacity": m["capacity"],
                "Remaining hours": member_remaining(m["id"]),
            }
            for m in members
        ])

        st.dataframe(
            workload_data,
            use_container_width=True,
            hide_index=True
        )

        st.bar_chart(
            workload_data.set_index("Member")[
                ["Assigned hours", "Capacity"]
            ]
        )

        for m in members:

            used = member_load(m["id"])

            if used > m["capacity"]:
                st.error(
                    f"Overload alert: {m['name']} is over capacity "
                    f"by {used - m['capacity']} hours."
                )

            elif used == m["capacity"]:
                st.warning(
                    f"{m['name']} has no remaining capacity."
                )

    else:
        st.info("Add team members to see workload information.")

    st.subheader("Project progress")

    if total_tasks:

        progress = completed / total_tasks

        st.progress(progress)

        st.write(
            f"{completed} of {total_tasks} tasks completed "
            f"({progress:.0%})."
        )

    else:
        st.info("Add tasks to begin tracking project progress.")

    st.subheader("Smart recommendations")

    unassigned_tasks = [
        t for t in tasks
        if t["member_id"] is None and t["status"] != "Completed"
    ]

    if unassigned_tasks:

        for task in unassigned_tasks:

            result = recommendation_for(task)

            st.write(
                f"**{task['title']}** — {result['reason']}"
            )

    else:
        st.success("There are no unassigned unfinished tasks.")


# ---------------- TEAM MANAGEMENT ----------------

elif page == "Team Management":

    st.header("Team Management")

    with st.form("add_member_form", clear_on_submit=True):

        st.subheader("Add a team member")

        name = st.text_input("Member name")

        skills = st.multiselect(
            "Skills",
            SKILLS
        )

        capacity = st.number_input(
            "Available project hours",
            min_value=1,
            max_value=500,
            value=8,
            step=1
        )

        submitted = st.form_submit_button("Add member")

        if submitted:

            if not name.strip():
                st.error("Please enter a member name.")

            elif not skills:
                st.error("Select at least one skill.")

            elif any(
                m["name"].lower() == name.strip().lower()
                for m in members
            ):
                st.error("A member with this name already exists.")

            else:
                add_member(name, skills, capacity)
                st.success(f"Added {name.strip()}.")
                st.rerun()

    st.divider()

    st.subheader("Current team")

    if not members:

        st.info("No team members added yet.")

    else:

        for member in list(members):

            with st.container(border=True):

                left, middle, right = st.columns([3, 2, 2])

                left.markdown(f"**{member['name']}**")

                left.write(
                    "Skills: " + ", ".join(member["skills"])
                )

                middle.write(
                    f"Capacity: {member['capacity']} hours"
                )

                middle.write(
                    f"Used: {member_load(member['id'])} hours"
                )

                right.write(
                    "Available"
                    if member["available"]
                    else "Unavailable"
                )

                if member["available"]:

                    if right.button(
                        "Mark unavailable",
                        key=f"unavailable_{member['id']}"
                    ):

                        released = set_member_availability(
                            member["id"],
                            False
                        )

                        st.success(
                            f"Marked unavailable. Released "
                            f"{released} unfinished task(s)."
                        )

                        st.rerun()

                else:

                    if right.button(
                        "Mark available",
                        key=f"available_{member['id']}"
                    ):

                        set_member_availability(
                            member["id"],
                            True
                        )

                        st.success(
                            f"{member['name']} is available again."
                        )

                        st.rerun()

                if st.button(
                    "Remove member",
                    key=f"remove_member_{member['id']}"
                ):

                    for task in tasks:

                        if task["member_id"] == member["id"]:
                            task["member_id"] = None

                    members.remove(member)

                    st.rerun()


# ---------------- TASK MANAGEMENT ----------------

elif page == "Task Management":

    st.header("Task Management")

    with st.form("add_task_form", clear_on_submit=True):

        st.subheader("Create a task")

        title = st.text_input("Task title")

        skill = st.selectbox(
            "Required skill",
            SKILLS
        )

        hours = st.number_input(
            "Estimated hours",
            min_value=1,
            max_value=500,
            value=2,
            step=1
        )

        priority = st.selectbox(
            "Priority",
            PRIORITIES
        )

        deadline = st.date_input(
            "Target date",
            value=date.today()
        )

        description = st.text_area(
            "Task description (optional)"
        )

        submitted = st.form_submit_button("Add task")

        if submitted:

            if not title.strip():

                st.error("Please enter a task title.")

            else:

                add_task(
                    title,
                    skill,
                    hours,
                    priority,
                    deadline,
                    description
                )

                st.success(f"Added task: {title.strip()}.")
                st.rerun()

    st.divider()

    st.subheader("Task list")

    if not tasks:

        st.info("No tasks added yet.")

    else:

        for task in list(tasks):

            with st.container(border=True):

                st.markdown(f"**{task['title']}**")

                st.write(
                    f"Skill: {task['skill']} | "
                    f"Hours: {task['hours']} | "
                    f"Priority: {task['priority']} | "
                    f"Deadline: {task['deadline']}"
                )

                st.write(
                    f"Assigned to: {member_name(task['member_id'])} | "
                    f"Status: {task['status']}"
                )

                if task["description"]:
                    st.caption(task["description"])

                with st.expander("Edit task"):

                    with st.form(f"edit_task_{task['id']}"):

                        edit_title = st.text_input(
                            "Title",
                            value=task["title"],
                            key=f"title_{task['id']}"
                        )

                        edit_skill = st.selectbox(
                            "Skill",
                            SKILLS,
                            index=SKILLS.index(task["skill"]),
                            key=f"skill_{task['id']}"
                        )

                        edit_hours = st.number_input(
                            "Hours",
                            min_value=1,
                            max_value=500,
                            value=task["hours"],
                            step=1,
                            key=f"hours_{task['id']}"
                        )

                        edit_priority = st.selectbox(
                            "Priority",
                            PRIORITIES,
                            index=PRIORITIES.index(task["priority"]),
                            key=f"priority_{task['id']}"
                        )

                        edit_deadline = st.date_input(
                            "Target date",
                            value=task["deadline"],
                            key=f"deadline_{task['id']}"
                        )

                        edit_description = st.text_area(
                            "Description",
                            value=task["description"],
                            key=f"description_{task['id']}"
                        )

                        save_edit = st.form_submit_button(
                            "Save changes"
                        )

                        if save_edit:

                            if not edit_title.strip():

                                st.error(
                                    "Task title cannot be empty."
                                )

                            else:

                                task.update({
                                    "title": edit_title.strip(),
                                    "skill": edit_skill,
                                    "hours": int(edit_hours),
                                    "priority": edit_priority,
                                    "deadline": edit_deadline,
                                    "description": edit_description.strip(),
                                })

                                assigned_member = get_member(
                                    task["member_id"]
                                )

                                if assigned_member and (
                                    not assigned_member["available"]
                                    or edit_skill not in assigned_member["skills"]
                                    or member_remaining(
                                        assigned_member["id"]
                                    ) < 0
                                ):
                                    task["member_id"] = None

                                st.success("Task updated.")
                                st.rerun()

                if st.button(
                    "Delete task",
                    key=f"delete_task_{task['id']}"
                ):

                    tasks.remove(task)
                    st.rerun()


# ---------------- SMART ASSIGNMENT ----------------

elif page == "Smart Assignment":

    st.header("Smart Assignment")

    st.write(
        "TeamFlow matches tasks with members by skill "
        "and remaining capacity."
    )

    if st.button(
        "Run automatic assignment",
        type="primary"
    ):

        count = auto_assign()

        st.success(f"Assigned {count} task(s).")
        st.rerun()

    st.subheader("Unassigned tasks")

    pending = [
        t for t in tasks
        if t["member_id"] is None and t["status"] != "Completed"
    ]

    if not pending:

        st.success("All unfinished tasks are assigned.")

    else:

        for task in pending:

            result = recommendation_for(task)

            st.markdown(f"**{task['title']}**")

            st.write(
                f"{task['skill']} • {task['hours']} hours • "
                f"{task['priority']} priority • Due {task['deadline']}"
            )

            if result["member"]:

                st.info(result["reason"])

                if st.button(
                    f"Assign to {result['member']['name']}",
                    key=f"smart_assign_{task['id']}"
                ):

                    ok, message = assign_task(
                        task["id"],
                        result["member"]["id"]
                    )

                    if ok:
                        st.success(message)
                    else:
                        st.error(message)

                    st.rerun()

            else:

                st.warning(result["reason"])

            st.divider()


# ---------------- WORKLOAD RECOVERY ----------------

elif page == "Workload Recovery":

    st.header("Smart Workload Recovery")

    st.write(
        "When someone becomes unavailable, unfinished tasks "
        "are released so the manager can redistribute them safely."
    )

    unassigned = [
        t for t in tasks
        if t["member_id"] is None and t["status"] != "Completed"
    ]

    if unassigned:

        st.subheader("Recovery queue")

        for task in unassigned:

            result = recommendation_for(task)

            st.markdown(
                f"**{task['title']}** — "
                f"{task['hours']} hours, {task['skill']}"
            )

            if result["member"]:

                st.info(result["reason"])

                if st.button(
                    f"Reassign to {result['member']['name']}",
                    key=f"recovery_{task['id']}"
                ):

                    ok, message = assign_task(
                        task["id"],
                        result["member"]["id"]
                    )

                    if ok:
                        st.success(message)
                    else:
                        st.error(message)

                    st.rerun()

            else:

                st.warning(result["reason"])

    else:

        st.success(
            "No unfinished tasks are waiting for recovery."
        )

    st.divider()

    st.subheader("Manager-controlled redistribution")

    assignable_tasks = [
        t for t in tasks
        if t["status"] != "Completed"
    ]

    available_members_list = [
        m for m in members
        if m["available"]
    ]

    if assignable_tasks and available_members_list:

        selected_task_id = st.selectbox(
            "Choose an unfinished task",
            options=[t["id"] for t in assignable_tasks],
            format_func=lambda task_id: get_task(task_id)["title"],
        )

        selected_task = get_task(selected_task_id)

        candidates = eligible_members(selected_task)

        if candidates:

            selected_member_id = st.selectbox(
                "Choose an eligible member",
                options=[m["id"] for m in candidates],
                format_func=lambda member_id: get_member(member_id)["name"],
                key="manager_member_choice",
            )

            if st.button("Confirm redistribution"):

                ok, message = assign_task(
                    selected_task_id,
                    selected_member_id
                )

                if ok:
                    st.success(message)
                else:
                    st.error(message)

                st.rerun()

        else:

            st.warning(
                "No available member currently has both the required "
                "skill and enough capacity. Keep the task unassigned; "
                "consider adding capacity, reviewing task scope, "
                "or discussing the deadline."
            )

    elif not assignable_tasks:

        st.info("There are no unfinished tasks to redistribute.")

    else:

        st.info(
            "Add an available team member before redistributing tasks."
        )


# ---------------- PROGRESS TRACKING ----------------

elif page == "Progress Tracking":

    st.header("Progress Tracking")

    total = len(tasks)

    completed = sum(
        t["status"] == "Completed" for t in tasks
    )

    in_progress = sum(
        t["status"] == "In Progress" for t in tasks
    )

    pending_count = total - completed - in_progress

    c1, c2, c3 = st.columns(3)

    c1.metric("Total tasks", total)
    c2.metric("Completed", completed)
    c3.metric("Still pending", total - completed)

    st.subheader("Overall progress")

    if total:

        progress = completed / total

        st.progress(progress)

        st.write(f"{progress:.0%} complete")

        chart_data = pd.DataFrame({
            "Status": [
                "Completed",
                "In Progress",
                "Pending"
            ],
            "Tasks": [
                completed,
                in_progress,
                pending_count
            ],
        })

        st.bar_chart(
            chart_data.set_index("Status")
        )

    else:

        st.info("Add tasks to start tracking progress.")

    st.divider()

    st.subheader("Update task status")

    if tasks:

        selected_id = st.selectbox(
            "Select a task",
            options=[t["id"] for t in tasks],
            format_func=lambda task_id: get_task(task_id)["title"],
        )

        selected = get_task(selected_id)

        new_status = st.selectbox(
            "Status",
            STATUSES,
            index=STATUSES.index(selected["status"]),
            key=f"progress_status_{selected_id}",
        )

        if st.button("Save status"):

            selected["status"] = new_status

            st.success("Task status updated.")
            st.rerun()

        st.subheader("Task overview")

        overview = pd.DataFrame([
            {
                "Task": t["title"],
                "Assigned member": member_name(t["member_id"]),
                "Skill": t["skill"],
                "Hours": t["hours"],
                "Priority": t["priority"],
                "Deadline": t["deadline"],
                "Status": t["status"],
            }
            for t in tasks
        ])

        st.dataframe(
            overview,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info("No tasks are available yet.")




# ---------------- AI TEAM ADVISOR ----------------

elif page == "AI Team Advisor":

    st.header("🤖 AI Team Advisor")
    st.write(
        "Get an AI-generated review of team workload, available skills, "
        "unassigned tasks, and possible improvements."
    )

    st.info(
        "The advisor provides suggestions only. It does not change task "
        "assignments. Review its advice and use Smart Assignment or "
        "Workload Recovery to make changes."
    )

    st.subheader("Team snapshot")

    if not members:
        st.warning("Add team members first in Team Management.")
    elif not tasks:
        st.warning("Add some tasks first in Task Management.")
    else:
        member_snapshot = []
        for m in members:
            member_snapshot.append({
                "name": m["name"],
                "skills": m["skills"],
                "available": m["available"],
                "capacity_hours": m["capacity"],
                "assigned_hours": member_load(m["id"]),
                "remaining_hours": member_remaining(m["id"]),
            })

        task_snapshot = []
        for t in tasks:
            task_snapshot.append({
                "title": t["title"],
                "required_skill": t["skill"],
                "estimated_hours": t["hours"],
                "priority": t["priority"],
                "deadline": str(t["deadline"]),
                "status": t["status"],
                "assigned_to": member_name(t["member_id"]),
            })

        snapshot_col1, snapshot_col2 = st.columns(2)
        snapshot_col1.metric("Team members", len(members))
        snapshot_col2.metric(
            "Unassigned unfinished tasks",
            sum(t["member_id"] is None and t["status"] != "Completed" for t in tasks)
        )

        st.caption(
            "For this demo, use fictional or non-sensitive team information. "
            "If you use the online AI option, the team snapshot below is sent "
            "to Google's Gemini service for analysis."
        )

        with st.expander("Preview information to be analysed"):
            st.write("**Team members**")
            st.json(member_snapshot)
            st.write("**Tasks**")
            st.json(task_snapshot)

        api_key = None
        try:
            api_key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            api_key = None
        api_key = api_key or os.getenv("GEMINI_API_KEY")

        consent = st.checkbox(
            "I confirm this demo uses only fictional or non-sensitive data "
            "and I agree to send this snapshot to the AI service."
        )

        if api_key:
            st.success("Gemini API key detected. AI analysis is available.")
            if st.button("Generate AI team analysis", type="primary", disabled=not consent):
                prompt = f"""
You are TeamFlow's team workload advisor for a student hackathon prototype.
Analyse the following fictional/non-sensitive team and task data.

TEAM MEMBERS:
{member_snapshot}

TASKS:
{task_snapshot}

Give a concise, practical report with these headings:
1. Workload balance: identify members with high or low utilisation.
2. Unassigned tasks: explain why they may be difficult to assign, considering
   required skills, availability, and remaining capacity.
3. Suggested actions: suggest possible next steps without changing assignments.
4. Limitations: mention that the manager must verify all suggestions.

Important rules:
- Use only the supplied data. Do not invent skills, hours, or people.
- Do not recommend assigning a task to someone who lacks its skill, is unavailable,
  or lacks enough remaining capacity.
- Distinguish facts from suggestions.
- Keep the language clear and suitable for a Class 11 hackathon demonstration.
"""
                try:
                    from google import genai
                    client = genai.Client(api_key=api_key)
                    with st.spinner("AI is analysing the team snapshot..."):
                        response = client.models.generate_content(
                            model="gemini-2.5-flash",
                            contents=prompt
                        )
                    if response and response.text:
                        st.session_state["teamflow_ai_report"] = response.text
                        st.session_state["teamflow_ai_error"] = None
                    else:
                        st.session_state["teamflow_ai_error"] = (
                            "The AI service returned an empty response. Please try again."
                        )
                    st.rerun()
                except Exception as e:
                    st.session_state["teamflow_ai_error"] = (
                        "AI analysis could not be completed. Check the API key, "
                        "internet connection, model availability, and API quota. "
                        f"Technical detail: {str(e)[:300]}"
                    )
                    st.rerun()
        else:
            st.warning(
                "Gemini is not configured yet. Add a GEMINI_API_KEY in "
                "Streamlit Cloud → App settings → Secrets (or in local "
                "Streamlit secrets) to enable genuine AI analysis. "
                "Without a key, this page will not pretend that rule-based "
                "recommendations are AI."
            )

        if st.session_state.get("teamflow_ai_error"):
            st.error(st.session_state["teamflow_ai_error"])

        if st.session_state.get("teamflow_ai_report"):
            st.subheader("AI analysis")
            st.markdown(st.session_state["teamflow_ai_report"])
            st.caption(
                "AI output can be inaccurate. Verify every suggestion against "
                "the actual skills, availability, and capacity shown in TeamFlow."
            )
            if st.button("Clear AI report"):
                st.session_state.pop("teamflow_ai_report", None)
                st.session_state.pop("teamflow_ai_error", None)
                st.rerun()


# ---------------- FOOTER ----------------

st.divider()

st.caption(
    "TeamFlow | Fairer Workloads. Better Collaboration. Stronger Teams."
)

st.caption(
    "Prototype note: assignments use transparent rule-based skill "
    "and capacity matching. Data is stored in the current app session "
    "and resets when the session is restarted."
)
