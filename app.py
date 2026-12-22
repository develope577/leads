
import os
import pandas as pd
import streamlit as st

from pipeline import run_pipeline

st.set_page_config(page_title="Outreach Lead Finder", layout="wide")
st.title("Outreach Lead Finder")

CSV_FILE = "leads.csv"


# ---------------------------------------------------------------------------
# Load existing leads
# ---------------------------------------------------------------------------

def load_leads():
    if os.path.exists(CSV_FILE):
        try:
            return pd.read_csv(CSV_FILE)
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    return pd.DataFrame()


# ---------------------------------------------------------------------------
# Run form
# ---------------------------------------------------------------------------

with st.form("run_form"):
    col1, col2 = st.columns(2)

    business_type = col1.text_input(
        "Business type",
        placeholder="import trading company"
    )

    country = col2.text_input(
        "Country",
        placeholder="United Arab Emirates"
    )

    max_results = st.number_input(
        "Max businesses to collect (leave at 0 for no limit)",
        min_value=0,
        value=0,
        step=10,
        help="0 = no cap, Apify runs its own default."
    )

    submitted = st.form_submit_button("Run pipeline")


# ---------------------------------------------------------------------------
# Execute pipeline and save results
# ---------------------------------------------------------------------------

if submitted:
    if not business_type or not country:
        st.error("Fill in both fields.")

    else:
        with st.spinner(
            "Collecting businesses, finding emails, verifying..."
        ):
            try:
                result = run_pipeline(
                    business_type,
                    country,
                    max_results or None
                )

                new_leads = pd.DataFrame(result["leads"])
                existing_leads = load_leads()

                if not new_leads.empty:

                    if not existing_leads.empty:
                        combined = pd.concat(
                            [existing_leads, new_leads],
                            ignore_index=True
                        )
                    else:
                        combined = new_leads.copy()

                    # Remove duplicate emails, keeping the latest record
                    if "email" in combined.columns:
                        has_email = combined["email"].notna() & (
                            combined["email"].astype(str).str.strip() != ""
                        )

                        with_email = combined[has_email].drop_duplicates(
                            subset=["email"],
                            keep="last"
                        )

                        without_email = combined[~has_email]

                        combined = pd.concat(
                            [with_email, without_email],
                            ignore_index=True
                        )

                    combined.to_csv(CSV_FILE, index=False)

                emails_found = sum(
                    1 for lead in result["leads"]
                    if lead.get("email")
                )

                st.success(
                    f"Done. {len(result['leads'])} businesses collected, "
                    f"{emails_found} emails found."
                )

            except Exception as e:
                st.error(f"Pipeline failed: {e}")


st.divider()


# ---------------------------------------------------------------------------
# Note on email verification
# ---------------------------------------------------------------------------

st.caption(
    "Note: Streamlit Cloud blocks outbound port 25 like most cloud hosts, "
    "so the verifier may mark most emails as 'unknown'. "
    "Run verification from a machine or VPS that allows port 25 "
    "if you need real valid/invalid results."
)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

st.subheader("Results")

status_filter = st.selectbox(
    "Filter by verification status",
    ["all", "valid", "invalid", "risky", "unknown", "not found"]
)

df = load_leads()

if not df.empty:

    filtered_df = df.copy()

    if status_filter == "not found":
        if "email" in filtered_df.columns:
            filtered_df = filtered_df[
                filtered_df["email"].isna()
                | (filtered_df["email"].astype(str).str.strip() == "")
            ]

    elif status_filter != "all":
        if "verified" in filtered_df.columns:
            filtered_df = filtered_df[
                filtered_df["verified"] == status_filter
            ]

    st.write(f"Total saved leads: {len(df)}")
    st.write(f"Showing {len(filtered_df)} leads")

    st.dataframe(
        filtered_df,
        use_container_width=True
    )

    # Download filtered results that have an email
    if "email" in filtered_df.columns:
        with_email = filtered_df[
            filtered_df["email"].notna()
            & (filtered_df["email"].astype(str).str.strip() != "")
        ]
    else:
        with_email = filtered_df

    csv_data = with_email.to_csv(index=False)
    json_data = with_email.to_json(
        orient="records",
        indent=2
    )

else:
    st.info("No leads yet. Run the pipeline above to collect businesses.")

    csv_data = ""
    json_data = ""


# ---------------------------------------------------------------------------
# Download buttons — always visible
# ---------------------------------------------------------------------------

st.subheader("Download results")

dl_col1, dl_col2 = st.columns(2)

dl_col1.download_button(
    label="Download results (CSV)",
    data=csv_data,
    file_name="leads.csv",
    mime="text/csv",
    disabled=not bool(csv_data),
    use_container_width=True
)

dl_col2.download_button(
    label="Download results (JSON)",
    data=json_data,
    file_name="leads.json",
    mime="application/json",
    disabled=not bool(json_data),
    use_container_width=True
)
