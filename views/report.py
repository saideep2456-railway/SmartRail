"""Academic report and exports."""
import streamlit as st

from reports.pdf_generator import STUDENT_FIELDS, academic_pdf

from . import common


def show() -> None:
    common.header("Report & Export", "Fill in your details to create the AAT report from your own results.")
    experiment, verdict = common.require_experiment()
    common.experiment_caption(experiment)
    saved = st.session_state.setdefault("student", {})
    with st.form("student_form"):
        columns = st.columns(2)
        values = {}
        for i, (key, label) in enumerate(STUDENT_FIELDS.items()):
            values[key] = columns[i % 2].text_input(label, saved.get(key, ""), max_chars=80)
        submitted = st.form_submit_button("Create academic report", type="primary", icon=":material/picture_as_pdf:")
    if submitted:
        st.session_state.student = values
        with st.spinner("Creating the report and its charts…"):
            st.session_state.report = (experiment.config.fingerprint, experiment.created,
                                       academic_pdf(experiment, verdict, values, common.all_results()))
        missing = [STUDENT_FIELDS[k] for k, v in values.items() if not v.strip()]
        if missing:
            st.warning("These details are blank in the report: " + ", ".join(missing) + ".")
    ready = st.session_state.get("report")
    if ready and ready[:2] == (experiment.config.fingerprint, experiment.created):
        st.success("The report is ready.")
        st.download_button("Download final academic report (PDF)", ready[2], "SmartRail_AAT_Report.pdf",
                           "application/pdf", icon=":material/download:", on_click="ignore")
    st.markdown("The report covers the problem, both algorithms, the mathematics, the method, the results of "
                f"**{experiment.config.scenario}**, charts, statistics, the verdict and references. Choose another "
                "scenario in the sidebar to report on it instead.")
    st.markdown("Timetable and experiment CSV files, and the short comparison PDF, are on the final verdict page.")
    st.page_link(st.session_state.pages["verdict"], label="Open the final verdict page", icon=":material/trophy:")
