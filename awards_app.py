import streamlit as st
import json
from datetime import datetime
import pandas as pd

# --- Core Logic from Your Script (with new enhancements) ---

def calculate_age(dob_str, as_of_date):
    """Calculates age based on a date of birth string and a cutoff date object."""
    dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
    return as_of_date.year - dob.year - ((as_of_date.month, as_of_date.day) < (dob.month, dob.day))

def extract_persons(person_list, cutoff_date):
    """Processes the list of persons and calculates their age."""
    persons = {}
    for p in person_list:
        persons[p["id"]] = {
            "name": p["name"],
            "wcaId": p["wcaId"] if p["wcaId"] else None,
            "gender": p["gender"],
            "dob": p["dob"],
            "age": calculate_age(p["dob"], cutoff_date)
        }
    return persons

def extract_event_results(events, persons, config):
    """Extracts results for the events specified in the config."""
    results_by_event = {}
    for event in events:
        event_id = event["eventId"]
        if event_id not in config["events"]:
            continue

        if not event.get("rounds"):
            continue
        first_round = event["rounds"][0]
        
        valid_results = []
        for result in first_round.get("results", []):
            if result["average"] <= 0:
                continue
            
            pid = result["personId"]
            if pid not in persons:
                continue
            
            person = persons[pid]
            valid_results.append({
                "name": person["name"],
                "wcaId": person["wcaId"],
                "live_id": pid,
                "gender": person["gender"],
                "age": person["age"],
                "single": result["best"],
                "average": result["average"],
                "eventId": event_id,
                "dob": person["dob"]
            })
        results_by_event[event_id] = valid_results
    return results_by_event

def generate_awards(results_by_event, config):
    """
    Generates a list of awards, now including per-event options for 
    Fastest Female and Best Debutant.
    """
    all_awards = []

    for event_id, age_limits in config["events"].items():
        results = results_by_event.get(event_id, [])
        if not results:
            continue

        # Age category awards
        sorted_limits = sorted(age_limits)
        prev_limit = 0
        for limit in sorted_limits:
            filtered = [r for r in results if prev_limit <= r["age"] < limit]
            top = sorted(filtered, key=lambda x: x["average"])[:3]
            if top:
                all_awards.append({
                    "title": f"{event_id} - Age {prev_limit} to <{limit}",
                    "data": pd.DataFrame(top)
                })
            prev_limit = limit

        # --- NEW: Per-event special awards ---
        if config.get("include_per_event_female"):
            females = [r for r in results if r["gender"] == "f"]
            top_females = sorted(females, key=lambda x: x["average"])[:3]
            if top_females:
                all_awards.append({
                    "title": f"{event_id} - Fastest Female",
                    "data": pd.DataFrame(top_females)
                })

        if config.get("include_per_event_debutant"):
            debutants = [r for r in results if not r["wcaId"]]
            top_debutants = sorted(debutants, key=lambda x: x["average"])[:3]
            if top_debutants:
                all_awards.append({
                    "title": f"{event_id} - Best Debutant",
                    "data": pd.DataFrame(top_debutants)
                })

    # Overall awards (based on 3x3x3 results)
    if "333" in config["events"]:
        results_333 = results_by_event.get("333", [])
        if results_333:
            if config.get("include_overall_fastest_female"):
                females = [r for r in results_333 if r["gender"] == "f"]
                top = sorted(females, key=lambda x: x["average"])[:3]
                if top:
                    all_awards.append({
                        "title": "333 - Overall Fastest Female",
                        "data": pd.DataFrame(top)
                    })

            if config.get("include_overall_best_debutants"):
                debutants = [r for r in results_333 if not r["wcaId"]]
                top = sorted(debutants, key=lambda x: x["average"])[:3]
                if top:
                    all_awards.append({
                        "title": "333 - Overall Best Debutants",
                        "data": pd.DataFrame(top)
                    })

    return all_awards


# --- Streamlit User Interface ---

st.set_page_config(layout="wide")
st.title("🏆 Competition Awards Generator")
st.markdown("Upload your competition's JSON export file and configure the awards you want to generate.")

WCA_EVENTS = ["333", "222", "444", "555", "666", "777", "333bf", "333fm", "333oh", "clock", "minx", "pyram", "skewb", "sq1", "444bf", "555bf"]

# --- Sidebar for Configuration ---
st.sidebar.header("⚙️ Configuration")

uploaded_file = st.sidebar.file_uploader("1. Upload Competition JSON", type=["json"])
cutoff_date = st.sidebar.date_input("2. Age Cutoff Date", datetime(2025, 9, 7))

selected_events = st.sidebar.multiselect("3. Select Events", WCA_EVENTS, default=["333", "222", "pyram"])

event_age_categories = {}
if selected_events:
    st.sidebar.markdown("---")
    st.sidebar.markdown("**4. Set Age Categories (comma-separated)**")
    for event in selected_events:
        default_ages = "8, 10, 12, 14" if event == "333" else "8, 10, 12"
        age_input = st.sidebar.text_input(f"Ages for {event}", default_ages)
        try:
            event_age_categories[event] = [int(age.strip()) for age in age_input.split(',') if age.strip()]
        except ValueError:
            st.sidebar.error(f"Invalid age format for {event}. Please use numbers separated by commas.")
            event_age_categories[event] = []

st.sidebar.markdown("---")
st.sidebar.markdown("**5. Per-Event Awards**")
include_per_event_female = st.sidebar.checkbox("Fastest Female (for each event)", False)
include_per_event_debutant = st.sidebar.checkbox("Best Debutant (for each event)", False)

st.sidebar.markdown("---")
st.sidebar.markdown("**6. Overall Awards (based on 3x3x3)**")
include_overall_female = st.sidebar.checkbox("Include Overall Fastest Female", True)
include_overall_debutants = st.sidebar.checkbox("Include Overall Best Debutants", True)

# --- Main App Logic ---
if st.button("Generate Awards"):
    if uploaded_file is not None:
        with st.spinner("Processing data and generating awards..."):
            try:
                app_config = {
                    "events": event_age_categories,
                    "include_overall_fastest_female": include_overall_female,
                    "include_overall_best_debutants": include_overall_debutants,
                    # --- NEW: Add new checkbox values to config ---
                    "include_per_event_female": include_per_event_female,
                    "include_per_event_debutant": include_per_event_debutant,
                }

                data = json.load(uploaded_file)
                persons = extract_persons(data.get("persons", []), cutoff_date)
                results_by_event = extract_event_results(data.get("events", []), persons, app_config)
                
                awards = generate_awards(results_by_event, app_config)

                if awards:
                    st.success(f"Generated {len(awards)} award categories!")
                    for award in awards:
                        st.subheader(f"🏅 {award['title']}")
                        df = award['data']
                        display_cols = ['name', 'wcaId', 'age', 'single', 'average', 'dob', 'live_id', 'eventId']
                        df_display = df[[col for col in display_cols if col in df.columns]]
                        st.dataframe(df_display.style.format({"single": "{:.2f}", "average": "{:.2f}"}), use_container_width=True)
                else:
                    st.warning("No award categories could be generated with the current configuration.")

            except Exception as e:
                st.error(f"An error occurred: {e}")
                st.exception(e) # This will print the full traceback for debugging
    else:
        st.error("Please upload a JSON file to begin.")