"""Streamlit UI: dashboard for reviewing and updating records."""
from __future__ import annotations

import pandas as pd
import streamlit as st
from pathlib import Path
from st_aggrid import AgGrid, GridOptionsBuilder, GridUpdateMode, JsCode

from techflow_automation.backend.runner import (
    clear_all_data,
    edit_record,
    export_approved,
    export_approved_to_excel,
    ExportFormat,
    fetch_audit,
    fetch_records,
    get_db_stats,
    ingest_and_store,
    set_status,
)
from techflow_automation.config import load_settings
from techflow_automation.core.schema import RecordStatus


def badge(text: str, color: str = "blue") -> str:
    """Render a small badge via Markdown."""
    return f"<span style='background:{color};color:white;border-radius:12px;padding:2px 8px;font-size:0.8rem;'>{text}</span>"


def _safe_dict(obj) -> dict:
    """Convert Pydantic model to dict with string values for safe display."""
    d = obj.dict()
    result = {}
    for k, v in d.items():
        if v is None:
            result[k] = ""
        elif hasattr(v, 'isoformat'):  # date/datetime
            result[k] = v.isoformat()
        else:
            result[k] = str(v)
    return result


def render_record_details(record):
    st.subheader("Details")
    st.markdown(
        f"{badge(record.status.value, '#0b7285')} &nbsp; "
        f"{badge(record.source_type.value, '#5c7cfa')}"
        f" &nbsp; ID: `{record.id}`",
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.write("**Contact**")
        st.table(_safe_dict(record.contact))
        st.write("**Invoice**")
        st.table(_safe_dict(record.invoice))
    with col2:
        st.write("**Amounts**")
        st.table(_safe_dict(record.amounts))

    with st.expander("Raw Fields"):
        st.json(record.raw_fields)
    if record.raw_text:
        with st.expander("Raw Text"):
            st.code(record.raw_text, language="text")

    if record.errors:
        st.error("Errors: " + ", ".join(e.value for e in record.errors))
    if record.warnings:
        st.warning("Warnings: " + ", ".join(record.warnings))


def main():
    st.set_page_config(page_title="TechFlow Data Intake", layout="wide")
    st.title("TechFlow Automation - Human-in-the-Loop Dashboard")

    try:
        _main_content()
    except Exception as e:
        st.error(f"❌ Application Error: {e}")
        import traceback
        st.code(traceback.format_exc(), language="python")


def _main_content():
    settings = load_settings()

    # Ensure export directory exists so the Excel writer does not fail.
    export_dir = Path(settings.export_path).resolve().parent
    export_dir.mkdir(parents=True, exist_ok=True)

    # Controls
    with st.sidebar:
        st.header("Controls")
        
        # AI Extraction Mode selection
        st.subheader("AI Extraction Mode")
        ai_mode = st.selectbox(
            "Select extraction strategy",
            options=[
                "NO AI",
                "BERT",
                "ChatGPT", 
                "BOTH",
            ],
            index=3,  # Default to Full AI
            key="ai_mode_select",
            help="Choose which AI models to use for data extraction fallback"
        )
        
        # Map selection to flags
        use_bert = ai_mode in ["BERT", "BOTH"]
        use_llm = ai_mode in ["ChatGPT", "BOTH"]
        
        # Show current mode indicator
        if ai_mode == "NO AI":
            st.info("🔧 Parsers only")
        elif ai_mode == "BERT":
            st.info("🤖 Parsers + Bert NER ✅")
        elif ai_mode == "ChatGPT":
            st.info("🧠 Parsers + ChatGPT ✅")
        else:
            st.info("🚀 Full AI Assist✅")
        
        st.divider()
        
        # Pull fresh data from input directory and persist to DB
        if st.button("Ingest data"):
            ingest_and_store(use_bert_fallback=use_bert, use_llm_fallback=use_llm)
            # Clear selected_id and increment grid_key to force AgGrid refresh
            st.session_state["selected_id"] = None
            st.session_state["grid_key"] = st.session_state.get("grid_key", 0) + 1
            st.success("Ingestion completed.")
            st.rerun()
        
        # Export section with format selection
        st.subheader("Export Approved Records")
        export_format = st.selectbox(
            "Export format",
            options=["Excel", "Google Sheets"],
            key="export_format_select",
        )
        
        if st.button("Export approved", key="export_btn"):
            try:
                if export_format == "Excel":
                    result = export_approved(format=ExportFormat.excel)
                    if result:
                        st.success(f"Exported to Excel! ✅\nPath: {result}")
                    else:
                        st.warning("No approved records to export.")
                else:  # Google Sheets
                    result = export_approved(format=ExportFormat.google_sheets)
                    if result:
                        st.success(f"Exported to Google Sheets! ✅")
                        st.markdown(f"[Open Spreadsheet]({result})")
                    else:
                        st.warning("No approved records to export.")
            except ValueError as e:
                st.error(f"Export failed: {e}")
            except Exception as e:
                st.error(f"Export error: {e}")
        
        # --- Database Management ---
        st.divider()
        st.subheader("🗄️ Database")
        
        # Show current stats
        stats = get_db_stats()
        st.caption(f"Records: {stats['total_records']} | Audit: {stats['audit_entries']}")
        
        # Clear database with confirmation
        if "confirm_clear_db" not in st.session_state:
            st.session_state.confirm_clear_db = False
        
        if not st.session_state.confirm_clear_db:
            if st.button("🗑️ Clear Database", key="clear_db_btn", type="secondary"):
                st.session_state.confirm_clear_db = True
                st.rerun()
        else:
            st.warning("⚠️ This will delete ALL records and audit logs!")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Confirm", key="confirm_clear", type="primary"):
                    records_deleted, audit_deleted = clear_all_data(clear_audit=True)
                    st.session_state.confirm_clear_db = False
                    # Clear selected_id and increment grid_key to force AgGrid refresh
                    st.session_state["selected_id"] = None
                    st.session_state["grid_key"] = st.session_state.get("grid_key", 0) + 1
                    st.success(f"Deleted {records_deleted} records, {audit_deleted} audit entries")
                    st.rerun()
            with col2:
                if st.button("❌ Cancel", key="cancel_clear"):
                    st.session_state.confirm_clear_db = False
                    st.rerun()
        
        st.divider()
        status_filter = st.selectbox(
            "Status filter", options=["ALL"] + [s.value for s in RecordStatus]
        )

    # Fetch records
    status = None if status_filter == "ALL" else RecordStatus(status_filter)
    records = fetch_records(status=status)
    edited_ids = set()

    st.write(f"Loaded {len(records)} records from {settings.data_root}")

    # Metrics toggle
    if records:
        if st.toggle("Metrics", value=False):
            status_counts = {}
            for r in records:
                status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1
            try:
                all_audit = fetch_audit()
            except Exception:
                all_audit = []
            edits_count = sum(1 for entry in all_audit if entry.get("action") == "EDIT")
            errors_count = sum(1 for r in records if r.errors)

            col_a, col_b, col_c, col_d, col_e, col_f = st.columns(6)
            col_a.metric("Total", len(records))
            col_b.metric("Needs review", status_counts.get("NEEDS_REVIEW", 0))
            col_c.metric("Approved", status_counts.get("APPROVED", 0))
            col_d.metric("Rejected", status_counts.get("REJECTED", 0))
            col_e.metric("Edited", edits_count)
            col_f.metric("Errors", errors_count)

    # Global Audit Log - shows ALL actions across ALL records
    with st.expander("📋 Global Audit Log (all records)", expanded=False):
        try:
            all_audit_entries = fetch_audit()  # No record_id = get all
            if all_audit_entries:
                st.caption(f"Total: {len(all_audit_entries)} audit entries")
                # Convert to DataFrame
                audit_df = pd.DataFrame(all_audit_entries)
                # Reorder columns for better readability
                if 'ts' in audit_df.columns:
                    audit_df = audit_df[['ts', 'action', 'record_id', 'user', 'reason']]
                    audit_df.columns = ['Timestamp', 'Action', 'Record ID', 'User', 'Reason']
                # Sort by timestamp descending (newest first)
                audit_df = audit_df.sort_values('Timestamp', ascending=False)
                # Convert to string for Arrow compatibility
                audit_df = audit_df.astype(str)
                st.dataframe(audit_df, use_container_width=True, hide_index=True)
            else:
                st.info("No audit entries yet. Actions like edits, approvals, and rejections will appear here.")
        except Exception as e:
            st.error(f"Error loading audit log: {e}")

    # Persist selection across reruns
    if "selected_id" not in st.session_state:
        st.session_state["selected_id"] = None

    selected_record = None
    if records:
        # Get stored selection
        stored_id = st.session_state.get("selected_id")
        # Check if stored ID still exists in current records
        record_ids = {str(r.id) for r in records}
        if stored_id and stored_id in record_ids:
            selected_id = stored_id
        else:
            # Default to first record if stored ID doesn't exist (e.g., after DB clear)
            selected_id = str(records[0].id)
            st.session_state["selected_id"] = selected_id
        selected_record = next((r for r in records if str(r.id) == selected_id), records[0])

    if records:
        # Collect edited ids from audit log for coloring
        try:
            all_audit = fetch_audit()
        except Exception:
            all_audit = []
        edited_ids = {entry.get("record_id") for entry in all_audit if entry.get("action") == "EDIT"}

        # Lightweight summary (progressive disclosure): show key fields only
        summary_rows = []
        for idx, r in enumerate(records, start=1):
            summary_rows.append(
                {
                    "row": idx,
                    "id": str(r.id),
                    "status": r.status.value,
                    "client_name": str(r.contact.name or ""),
                    "source": r.source_type.value,
                    "date": r.invoice.invoice_date.isoformat() if r.invoice.invoice_date else "",
                    "amount_total": str(r.amounts.total or ""),
                    "has_errors": bool(r.errors),
                    "edited": str(r.id) in edited_ids,
                }
            )

        summary_df = pd.DataFrame(summary_rows)

        # Build AgGrid with row click selection
        gb = GridOptionsBuilder.from_dataframe(
            summary_df[["row", "status", "client_name", "source", "date", "amount_total"]]
        )
        gb.configure_selection(
            selection_mode="single", use_checkbox=False, rowMultiSelectWithClick=False, suppressRowDeselection=True
        )
        # Row style based on status/errors/edits
        row_style = JsCode(
            """
            function(params) {
                const status = params.data.status;
                const hasErrors = params.data.has_errors;
                const edited = params.data.edited;
                if (hasErrors) { return {color: 'red'}; }
                if (status === 'REJECTED') { return {color: 'orange'}; }
                if (status === 'APPROVED') { return {color: 'green'}; }
                if (edited) { return {color: 'blue'}; }
                return {color: 'black'};
            }
            """
        )
        gb.configure_grid_options(getRowStyle=row_style)
        grid_options = gb.build()

        st.markdown("Legend: 🔴 Errors, 🟠 Rejected, 🟢 Approved, 🔵 Edited, ⚫ Other")
        # Use grid_key to force refresh when data changes (ingest/clear)
        grid_key = f"records_grid_{st.session_state.get('grid_key', 0)}"
        grid_response = AgGrid(
            summary_df,
            gridOptions=grid_options,
            update_on=["selectionChanged"],
            allow_unsafe_jscode=True,
            height=300,
            key=grid_key,
        )

        sel_rows_raw = grid_response.get("selected_rows", [])
        # selected_rows may be a DataFrame or list; normalize to list[dict]
        if isinstance(sel_rows_raw, pd.DataFrame):
            selected_rows = sel_rows_raw.to_dict("records")
        else:
            selected_rows = list(sel_rows_raw) if sel_rows_raw is not None else []

        if len(selected_rows) > 0:
            sel = selected_rows[0]
            sel_id = sel.get("id") if isinstance(sel, dict) else None
            if sel_id:
                selected_record = next((r for r in records if str(r.id) == sel_id), None)
                # Only update session state if we found a valid record
                if selected_record:
                    st.session_state["selected_id"] = sel_id
                else:
                    # Selection was invalid (stale ID), fall back to first record
                    selected_record = records[0]
                    st.session_state["selected_id"] = str(records[0].id)
            else:
                # No valid ID in selection, use first record
                selected_record = records[0]
                st.session_state["selected_id"] = str(records[0].id)

    else:
        st.info("No records found. Click 'Ingest data' to load files.")

    if selected_record:
        try:
            record = selected_record
            render_record_details(record)
        except Exception as e:
            st.error(f"Error rendering record details: {e}")
            st.write("Record ID:", selected_record.id if selected_record else "None")

        with st.expander("Edit record"):
            with st.form(key=f"edit_form_{record.id}"):
                name = st.text_input("Name", value=record.contact.name or "")
                email = st.text_input("Email", value=record.contact.email or "")
                phone = st.text_input("Phone", value=record.contact.phone or "")
                company = st.text_input("Company", value=record.contact.company or "")
                invoice_no = st.text_input(
                    "Invoice number", value=record.invoice.invoice_number or ""
                )
                invoice_date = st.text_input(
                    "Invoice date (YYYY-MM-DD)",
                    value=record.invoice.invoice_date.isoformat()
                    if record.invoice.invoice_date
                    else "",
                )
                amount_total = st.text_input(
                    "Total amount", value=str(record.amounts.total or "")
                )
                currency = st.text_input("Currency", value=record.amounts.currency or "")
                service_interest = st.text_input(
                    "Service interest", value=record.service_interest or ""
                )
                message = st.text_area("Message", value=record.message or "")
                priority = st.selectbox(
                    "Priority", options=["Low", "Medium", "High"], index=1
                )
                reason = st.text_input("Edit reason", value="edit by user")

                submitted = st.form_submit_button("Save edits")
                if submitted:
                    edit_record(
                        str(record.id),
                        {
                            "client_name": name,
                            "email": email,
                            "phone": phone,
                            "company": company,
                            "invoice_number": invoice_no,
                            "invoice_date": invoice_date,
                            "amount_total": amount_total,
                            "currency": currency,
                            "service_interest": service_interest,
                            "message": message,
                            "priority": priority,
                        },
                        user="ui",
                        reason=reason,
                    )
                    st.success("Edits saved. Status set to NEEDS_REVIEW.")
                    st.rerun()

        # Actions
        st.subheader("Actions")
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Approve"):
                set_status(str(record.id), RecordStatus.approved, user="ui")
                st.success("Approved.")
                st.rerun()
        with col_b:
            reason = st.text_input("Reason for rejection", key=f"reject_reason_{record.id}")
            if st.button("Reject"):
                set_status(str(record.id), RecordStatus.rejected, user="ui", reason=reason)
                st.info("Rejected.")
                st.rerun()

        # Audit log for this specific record
        with st.expander("Audit log (this record)"):
            audit_entries = fetch_audit(record_id=str(record.id))
            if audit_entries:
                # Convert to DataFrame with string types to avoid Arrow serialization issues
                audit_df = pd.DataFrame(audit_entries)
                # Convert all columns to string to prevent mixed type errors
                audit_df = audit_df.astype(str)
                st.dataframe(audit_df, use_container_width=True, hide_index=True)
            else:
                st.info("No audit entries yet.")


if __name__ == "__main__":
    main()

