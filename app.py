"""Layer 1A: Streamlit Web Dashboard for the Freelancing Project Management System."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from fpms.models.entities import User
from fpms.services.fpms_service import FPMSError, FPMSService

st.set_page_config(
    page_title="FPMS | Freelance Workspace",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="auto",
)

CUSTOM_CSS = """
<style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2.5rem;
    }
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 12px;
        border: 1px solid rgba(128, 128, 128, 0.22);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
        padding: 0.35rem 0.5rem;
    }
    .fpms-badge {
        display: inline-block;
        padding: 0.18rem 0.65rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.01em;
        line-height: 1.4;
    }
    .fpms-badge-blue {
        background-color: #dbeafe;
        color: #1d4ed8;
        border: 1px solid #bfdbfe;
    }
    .fpms-badge-amber {
        background-color: #fef3c7;
        color: #b45309;
        border: 1px solid #fde68a;
    }
    .fpms-badge-green {
        background-color: #dcfce7;
        color: #15803d;
        border: 1px solid #bbf7d0;
    }
    .fpms-badge-slate {
        background-color: #f1f5f9;
        color: #475569;
        border: 1px solid #e2e8f0;
    }
    .fpms-badge-red {
        background-color: #fee2e2;
        color: #b91c1c;
        border: 1px solid #fecaca;
    }
</style>
"""


def inject_theme() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def status_badge(status: str) -> str:
    """Render a pill-style HTML badge for project, proposal, and milestone statuses."""
    tone_map = {
        "Open": "fpms-badge-blue",
        "Pending": "fpms-badge-blue",
        "In Progress": "fpms-badge-amber",
        "Submitted": "fpms-badge-amber",
        "Revision Requested": "fpms-badge-red",
        "Rejected": "fpms-badge-red",
        "Completed": "fpms-badge-green",
        "Accepted": "fpms-badge-green",
        "Approved & Paid": "fpms-badge-green",
    }
    css_class = tone_map.get(status, "fpms-badge-slate")
    return f'<span class="fpms-badge {css_class}">{status}</span>'


def queue_toast(message: str, icon: str = "✅") -> None:
    st.session_state["pending_toast"] = (message, icon)


def flush_toast() -> None:
    pending = st.session_state.pop("pending_toast", None)
    if pending:
        message, icon = pending
        st.toast(message, icon=icon)


@st.cache_resource
def get_service() -> FPMSService:
    return FPMSService()


service = get_service()


def get_authenticated_user() -> User | None:
    user_id = st.session_state.get("current_user_id")
    if not user_id:
        return None
    try:
        return service.get_user(int(user_id))
    except FPMSError:
        st.session_state.pop("current_user_id", None)
        return None


def render_auth_gate() -> None:
    """Centered Sign In / Create Account landing card."""
    _, center_col, _ = st.columns([1, 1.8, 1])
    with center_col:
        with st.container(border=True):
            st.markdown("## 💼 FPMS Portal")
            st.caption(
                "Manage freelance projects, proposals, milestones, and payouts in one workspace."
            )
            st.divider()

            sign_in_tab, register_tab = st.tabs(["Sign In", "Create Account"])

            with sign_in_tab:
                with st.form("login_form"):
                    email = st.text_input("Email", placeholder="sarah.ahmed@client.io")
                    password = st.text_input(
                        "Password", type="password", placeholder="demo123"
                    )
                    if st.form_submit_button(
                        "Sign In", type="primary", use_container_width=True
                    ):
                        try:
                            user = service.authenticate_user(email=email, password=password)
                            st.session_state["current_user_id"] = user.user_id
                            queue_toast(f"Welcome back, {user.name}!", "👋")
                            st.rerun()
                        except FPMSError as exc:
                            st.error(str(exc))

                st.caption("Quick Demo Login (password: `demo123`)")
                q1, q2, q3 = st.columns(3)
                if q1.button("Sarah Ahmed (Client)", use_container_width=True):
                    try:
                        u = service.authenticate_user("sarah.ahmed@client.io", "demo123")
                        st.session_state["current_user_id"] = u.user_id
                        queue_toast("Signed in as Sarah Ahmed", "👋")
                        st.rerun()
                    except FPMSError as exc:
                        st.error(str(exc))
                if q2.button("Ali Hassan (Freelancer)", use_container_width=True):
                    try:
                        u = service.authenticate_user("ali.hassan@freelance.dev", "demo123")
                        st.session_state["current_user_id"] = u.user_id
                        queue_toast("Signed in as Ali Hassan", "👋")
                        st.rerun()
                    except FPMSError as exc:
                        st.error(str(exc))
                if q3.button("System Admin (Admin)", use_container_width=True):
                    try:
                        u = service.authenticate_user("admin@fpms.io", "demo123")
                        st.session_state["current_user_id"] = u.user_id
                        queue_toast("Signed in as System Admin", "👋")
                        st.rerun()
                    except FPMSError as exc:
                        st.error(str(exc))

            with register_tab:
                with st.form("register_form"):
                    full_name = st.text_input("Full Name", placeholder="Bilal Raza")
                    reg_email = st.text_input(
                        "Email", placeholder="bilal.raza@freelance.dev"
                    )
                    reg_password = st.text_input(
                        "Password", type="password", placeholder="Minimum 4 characters"
                    )
                    role = st.selectbox("Account Role", ["Client", "Freelancer", "Admin"])
                    skills = st.text_input(
                        "Skills / Focus", placeholder="Python, FastAPI, Streamlit"
                    )
                    if st.form_submit_button(
                        "Create Account", type="primary", use_container_width=True
                    ):
                        try:
                            created = service.register_user(
                                name=full_name,
                                email=reg_email,
                                role=role,
                                skills=skills,
                                password=reg_password,
                            )
                            st.session_state["current_user_id"] = created.user_id
                            queue_toast(f"Account created for {created.name}!", "🎉")
                            st.rerun()
                        except FPMSError as exc:
                            st.error(str(exc))


def render_authenticated_sidebar(user: User) -> None:
    """Clean sidebar displaying only the signed-in user's profile and Sign Out."""
    with st.sidebar:
        st.markdown("## 💼 FPMS")
        st.divider()
        st.markdown(f"### {user.name}")
        st.markdown(
            f'<span class="fpms-badge fpms-badge-blue">{user.role}</span>',
            unsafe_allow_html=True,
        )
        st.write("")
        st.caption(f"📧 {user.email}")
        if user.skills:
            st.caption(f"🛠️ {user.skills}")

        with st.expander("Access Permissions", expanded=False):
            for perm in user.get_permissions():
                st.write(f"• `{perm}`")

        st.divider()
        if st.button("Sign Out", use_container_width=True):
            st.session_state.clear()
            st.rerun()


def render_notifications_feed(user: User) -> None:
    st.subheader("Activity Alerts")
    notes = service.get_notifications(user.user_id)  # type: ignore[arg-type]
    if not notes:
        st.info("You're all caught up — no activity alerts yet.")
        return
    for note in notes:
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{note['message']}**")
            c2.caption(note["created_at"])
            st.caption(f"Event: `{note['event_type']}`")


def render_client_dashboard(client: User) -> None:
    my_projects = [
        p for p in service.list_projects() if p.client_id == client.user_id
    ]
    in_progress = sum(1 for p in my_projects if p.status == "In Progress")
    completed = sum(1 for p in my_projects if p.status == "Completed")

    k1, k2, k3 = st.columns(3)
    k1.metric("Total Projects", len(my_projects))
    k2.metric("In Progress", in_progress)
    k3.metric("Completed", completed)

    tab_post, tab_manage, tab_notes = st.tabs(
        ["Post a Project", "Projects & Milestones", "Activity Alerts"]
    )

    with tab_post:
        with st.container(border=True):
            st.subheader("Create a New Project")
            with st.form("client_post_project"):
                title = st.text_input("Project Title", placeholder="AI Analytics Portal")
                description = st.text_area(
                    "Project Scope",
                    placeholder="Describe deliverables, goals, and timeline...",
                )
                budget = st.number_input(
                    "Budget (USD)", min_value=50.0, value=1200.0, step=50.0
                )
                if st.form_submit_button("Publish Project", type="primary"):
                    try:
                        proj = service.post_project(
                            client_id=client.user_id,  # type: ignore[arg-type]
                            title=title,
                            description=description,
                            budget_usd=budget,
                        )
                        queue_toast(f"Project '{proj.title}' published!", "🚀")
                        st.rerun()
                    except FPMSError as exc:
                        st.error(str(exc))

    with tab_manage:
        st.subheader("Your Projects & Milestones")
        if not my_projects:
            st.info("You haven't posted any projects yet.")
        for proj in my_projects:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                c1.markdown(
                    f"### #{proj.project_id} — {proj.title} &nbsp; {status_badge(proj.status)}",
                    unsafe_allow_html=True,
                )
                c1.write(proj.description)
                c2.metric("Budget", f"${proj.budget_usd:,.2f}")

                proposals = service.list_project_proposals(proj.project_id)  # type: ignore[arg-type]
                if proposals:
                    st.markdown("**Proposals**")
                    for prop in proposals:
                        with st.container(border=True):
                            p1, p2, p3 = st.columns([3, 1.2, 1])
                            p1.write(
                                f"**Freelancer #{prop.freelancer_id}** — {prop.cover_letter}"
                            )
                            p2.markdown(
                                f"**${prop.bid_amount_usd:,.2f}** &nbsp; {status_badge(prop.status)}",
                                unsafe_allow_html=True,
                            )
                            if proj.status == "Open" and prop.status == "Pending":
                                if p3.button(
                                    "Accept Bid",
                                    type="primary",
                                    key=f"acc_{prop.proposal_id}",
                                    use_container_width=True,
                                ):
                                    try:
                                        service.accept_proposal(
                                            client.user_id, prop.proposal_id  # type: ignore[arg-type]
                                        )
                                        queue_toast("Proposal accepted and contract started!", "🤝")
                                        st.rerun()
                                    except FPMSError as exc:
                                        st.error(str(exc))

                if proj.status in ("In Progress", "Completed"):
                    milestones = service.list_project_milestones(proj.project_id)  # type: ignore[arg-type]
                    if milestones:
                        paid_count = sum(
                            1 for m in milestones if m.status == "Approved & Paid"
                        )
                        st.progress(
                            paid_count / len(milestones),
                            text=f"Milestone Progress: {paid_count}/{len(milestones)} Paid",
                        )

                    with st.expander("➕ Add Milestone"):
                        with st.form(f"ms_create_{proj.project_id}"):
                            ms_title = st.text_input(
                                "Milestone Title", key=f"mt_{proj.project_id}"
                            )
                            ms_desc = st.text_input(
                                "Deliverable Scope", key=f"md_{proj.project_id}"
                            )
                            ms_amt = st.number_input(
                                "Amount (USD)",
                                min_value=10.0,
                                value=500.0,
                                key=f"ma_{proj.project_id}",
                            )
                            ms_due = st.text_input(
                                "Due Date (YYYY-MM-DD)",
                                value="2026-12-31",
                                key=f"mdue_{proj.project_id}",
                            )
                            if st.form_submit_button("Create Milestone"):
                                try:
                                    service.create_milestone(
                                        client.user_id,  # type: ignore[arg-type]
                                        proj.project_id,  # type: ignore[arg-type]
                                        ms_title,
                                        ms_desc,
                                        ms_amt,
                                        ms_due,
                                    )
                                    queue_toast(f"Milestone '{ms_title}' added!", "📌")
                                    st.rerun()
                                except FPMSError as exc:
                                    st.error(str(exc))

                    for ms in milestones:
                        with st.container(border=True):
                            m1, m2, m3 = st.columns([3, 1.3, 1.7])
                            m1.markdown(
                                f"**{ms.title}** (${ms.amount_usd:,.2f}) &nbsp; {status_badge(ms.status)}",
                                unsafe_allow_html=True,
                            )
                            m1.caption(
                                f"Deliverable: {ms.deliverable_note or 'Awaiting submission'}"
                            )
                            if ms.status != "Approved & Paid":
                                with m2:
                                    rev_fb = st.text_input(
                                        "Revision feedback",
                                        placeholder="Optional note...",
                                        key=f"rev_fb_{ms.milestone_id}",
                                    )
                                    if st.button(
                                        "Request Revision",
                                        key=f"rev_{ms.milestone_id}",
                                        use_container_width=True,
                                    ):
                                        try:
                                            service.request_milestone_revision(
                                                client.user_id,  # type: ignore[arg-type]
                                                ms.milestone_id,  # type: ignore[arg-type]
                                                rev_fb or "Please refine deliverable.",
                                            )
                                            queue_toast("Revision requested", "🔄")
                                            st.rerun()
                                        except FPMSError as exc:
                                            st.error(str(exc))
                                with m3:
                                    gw = st.selectbox(
                                        "Payout Gateway",
                                        ["Stripe", "JazzCash"],
                                        key=f"gw_{ms.milestone_id}",
                                    )
                                    if st.button(
                                        "Approve & Pay",
                                        type="primary",
                                        key=f"pay_{ms.milestone_id}",
                                        use_container_width=True,
                                    ):
                                        try:
                                            _, receipt = service.approve_and_pay_milestone(
                                                client.user_id,  # type: ignore[arg-type]
                                                ms.milestone_id,  # type: ignore[arg-type]
                                                gw,
                                            )
                                            queue_toast(
                                                f"Payment released via {receipt.gateway} ({receipt.transaction_ref})",
                                                "💸",
                                            )
                                            st.rerun()
                                        except FPMSError as exc:
                                            st.error(str(exc))

    with tab_notes:
        render_notifications_feed(client)


def render_freelancer_dashboard(freelancer: User) -> None:
    open_jobs = service.list_projects(status="Open")
    active_contracts = [
        p for p in service.list_projects() if p.freelancer_id == freelancer.user_id
    ]
    notifications = service.get_notifications(freelancer.user_id)  # type: ignore[arg-type]

    k1, k2, k3 = st.columns(3)
    k1.metric("Open Jobs", len(open_jobs))
    k2.metric("Active Contracts", len(active_contracts))
    k3.metric("Notifications", len(notifications))

    tab_find, tab_contracts, tab_notes = st.tabs(
        ["Find Work", "My Active Contracts", "Activity Alerts"]
    )

    with tab_find:
        st.subheader("Open Marketplace")
        keyword = st.text_input(
            "Search Jobs", placeholder="Filter by title or skills..."
        )
        filtered = open_jobs
        if keyword.strip():
            q = keyword.strip().lower()
            filtered = [
                p for p in open_jobs if q in p.title.lower() or q in p.description.lower()
            ]
        if not filtered:
            st.info("No open jobs match your search.")
        for proj in filtered:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                c1.markdown(
                    f"### #{proj.project_id} — {proj.title} &nbsp; {status_badge(proj.status)}",
                    unsafe_allow_html=True,
                )
                c1.write(proj.description)
                c2.metric("Budget", f"${proj.budget_usd:,.2f}")
                with st.form(f"bid_form_{proj.project_id}"):
                    bid_amt = st.number_input(
                        "Your Bid (USD)",
                        min_value=10.0,
                        value=float(proj.budget_usd),
                        key=f"bid_{proj.project_id}",
                    )
                    cover = st.text_area("Cover Letter", key=f"cov_{proj.project_id}")
                    if st.form_submit_button("Submit Proposal", type="primary"):
                        try:
                            service.submit_proposal(
                                freelancer.user_id,  # type: ignore[arg-type]
                                proj.project_id,  # type: ignore[arg-type]
                                bid_amt,
                                cover,
                            )
                            queue_toast("Proposal submitted!", "📨")
                            st.rerun()
                        except FPMSError as exc:
                            st.error(str(exc))

    with tab_contracts:
        st.subheader("My Active Contracts")
        if not active_contracts:
            st.info("You have no active contracts yet.")
        for proj in active_contracts:
            with st.container(border=True):
                st.markdown(
                    f"### #{proj.project_id} — {proj.title} &nbsp; {status_badge(proj.status)}",
                    unsafe_allow_html=True,
                )
                milestones = service.list_project_milestones(proj.project_id)  # type: ignore[arg-type]
                if not milestones:
                    st.caption("Waiting for the client to define project milestones.")
                for ms in milestones:
                    with st.container(border=True):
                        st.markdown(
                            f"**{ms.title}** (${ms.amount_usd:,.2f}) &nbsp; {status_badge(ms.status)}",
                            unsafe_allow_html=True,
                        )
                        if ms.deliverable_note:
                            st.caption(f"Last note: {ms.deliverable_note}")
                        if ms.status != "Approved & Paid":
                            with st.form(f"sub_ms_{ms.milestone_id}"):
                                note = st.text_input(
                                    "Deliverable Link / Summary",
                                    placeholder="https://github.com/...",
                                    key=f"dn_{ms.milestone_id}",
                                )
                                if st.form_submit_button(
                                    "Submit Deliverable", type="primary"
                                ):
                                    try:
                                        service.submit_milestone_deliverable(
                                            freelancer.user_id,  # type: ignore[arg-type]
                                            ms.milestone_id,  # type: ignore[arg-type]
                                            note,
                                        )
                                        queue_toast("Deliverable submitted for review!", "📦")
                                        st.rerun()
                                    except FPMSError as exc:
                                        st.error(str(exc))

    with tab_notes:
        render_notifications_feed(freelancer)


def render_admin_dashboard(admin: User) -> None:
    users = service.list_users()
    projects = service.list_projects()
    payments = service.get_payment_audit_logs(admin_id=admin.user_id)

    k1, k2, k3 = st.columns(3)
    k1.metric("Users", len(users))
    k2.metric("Projects", len(projects))
    k3.metric("Total Paid USD", f"${sum(p.amount_usd for p in payments):,.2f}")

    tab_users, tab_projects, tab_audit = st.tabs(
        ["User Directory", "All Projects", "Payment Audit Log"]
    )

    with tab_users:
        st.dataframe(
            pd.DataFrame([u.to_dict() for u in users]),
            use_container_width=True,
            hide_index=True,
        )

    with tab_projects:
        if projects:
            st.dataframe(
                pd.DataFrame([p.to_dict() for p in projects]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No projects found.")

    with tab_audit:
        if payments:
            st.dataframe(
                pd.DataFrame([p.to_dict() for p in payments]),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No payment transactions recorded yet.")


def main() -> None:
    inject_theme()
    flush_toast()

    user = get_authenticated_user()
    if user is None:
        render_auth_gate()
        return

    render_authenticated_sidebar(user)
    st.title(f"💼 {user.role} Workspace")

    if user.role == "Client":
        render_client_dashboard(user)
    elif user.role == "Freelancer":
        render_freelancer_dashboard(user)
    else:
        render_admin_dashboard(user)


if __name__ == "__main__":
    main()
