import re
import time
import requests
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="GFG & LeetCode Student Tracker",
    page_icon="📊",
    layout="wide",
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def clean_gfg_username(raw: str) -> str:
    """Extracts handle from /profile/<user>, /user/<user>/, or returns raw string."""
    if not raw or pd.isna(raw):
        return ""
    s = str(raw).strip().rstrip("/").split("?")[0]
    m = re.search(r"geeksforgeeks\.org/(?:user|profile)/([^/]+)", s, re.IGNORECASE)
    return m.group(1).strip() if m else s


def clean_leetcode_username(raw: str) -> str:
    """Extracts handle from leetcode.com/u/<user>/, leetcode.com/<user>/, or raw string."""
    if not raw or pd.isna(raw):
        return ""
    s = str(raw).strip().rstrip("/").split("?")[0]
    m = re.search(r"leetcode\.com/(?:u/)?([^/]+)", s, re.IGNORECASE)
    return m.group(1).strip() if m else s


def fetch_gfg_stats(username: str) -> dict:
    """Fetches public GFG stats from gfg-stats.tashif.codes."""
    empty = {
        "GFG Total": 0,
        "GFG Active Days": 0,
        "GFG Contests": 0,
        "GFG Rating": "-",
        "GFG Rank": "-",
        "GFG Badges": 0,
        "GFG Status": "Missing",
    }
    if not username:
        return empty

    url = f"https://gfg-stats.tashif.codes/{username}"
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code != 200:
            empty["GFG Status"] = f"HTTP {res.status_code}"
            return empty

        payload = res.json()
        if payload.get("status") != "success":
            empty["GFG Status"] = "Not Found"
            return empty

        data = payload.get("data") or {}
        total_solved = payload.get("totalProblemsSolved")
        if total_solved is None:
            total_solved = data.get("totalSolved", 0)

        return {
            "GFG Total": int(total_solved or 0),
            "GFG Active Days": int(data.get("totalActiveDays") or 0),
            "GFG Contests": int(data.get("totalContests") or 0),
            "GFG Rating": data.get("currentRating") if data.get("currentRating") is not None else "-",
            "GFG Rank": data.get("rank") if data.get("rank") is not None else "-",
            "GFG Badges": int(data.get("badgesCount") or 0),
            "GFG Status": "OK",
        }
    except Exception as exc:
        empty["GFG Status"] = f"Error: {type(exc).__name__}"
        return empty


def fetch_leetcode_stats(username: str) -> dict:
    """Fetches public LeetCode solved counts via GraphQL."""
    empty = {
        "LC Total": 0,
        "LC Easy": 0,
        "LC Medium": 0,
        "LC Hard": 0,
        "LC Status": "Missing",
    }
    if not username:
        return empty

    query = """
    query getUserProfile($username: String!) {
      matchedUser(username: $username) {
        username
        submitStatsGlobal {
          acSubmissionNum {
            difficulty
            count
          }
        }
      }
    }
    """
    headers = {
        **HEADERS,
        "Content-Type": "application/json",
        "Referer": "https://leetcode.com",
    }
    try:
        res = requests.post(
            "https://leetcode.com/graphql",
            json={"query": query, "variables": {"username": username}},
            headers=headers,
            timeout=15,
        )
        if res.status_code != 200:
            empty["LC Status"] = f"HTTP {res.status_code}"
            return empty

        data = res.json().get("data", {})
        matched = data.get("matchedUser")
        if not matched:
            empty["LC Status"] = "Not Found"
            return empty

        counts = {
            item["difficulty"]: int(item["count"])
            for item in matched.get("submitStatsGlobal", {}).get("acSubmissionNum", [])
        }
        return {
            "LC Total": counts.get("All", 0),
            "LC Easy": counts.get("Easy", 0),
            "LC Medium": counts.get("Medium", 0),
            "LC Hard": counts.get("Hard", 0),
            "LC Status": "OK",
        }
    except Exception as exc:
        empty["LC Status"] = f"Error: {type(exc).__name__}"
        return empty


# ──────────────────── UI Layout ────────────────────
st.title("📊 GFG & LeetCode Student Progress Dashboard")
st.caption("Upload a student roster (CSV or Excel) or enter usernames manually to generate a combined leaderboard.")

with st.sidebar:
    st.header("1. Load Student Roster")
    input_mode = st.radio("Choose input method", ["Upload CSV / Excel", "Manual Entry"])
    delay_sec = st.slider("Delay between students (seconds)", 0.2, 2.0, 0.5, 0.1)

    roster_df = None

    if input_mode == "Upload CSV / Excel":
        st.markdown(
            "Expected columns: `Reg No`, `Name`, `GFG Username`, `LeetCode Username` "
            "(full profile URLs are also accepted)."
        )
        uploaded = st.file_uploader("Upload file", type=["csv", "xlsx"])
        if uploaded:
            if uploaded.name.endswith(".csv"):
                roster_df = pd.read_csv(uploaded)
            else:
                roster_df = pd.read_excel(uploaded)
    else:
        st.markdown("One student per line: `RegNo, Name, GFG_Username, LeetCode_Username`")
        sample_text = (
            "21AI001, Gurutheja, gurutheja, \n"
            "21AI002, Sample Student, mecdmuokyt, "
        )
        raw_text = st.text_area("Student list", value=sample_text, height=160)
        rows = []
        for line in raw_text.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2 and parts[1]:
                rows.append(
                    {
                        "Reg No": parts[0],
                        "Name": parts[1],
                        "GFG Username": parts[2] if len(parts) > 2 else "",
                        "LeetCode Username": parts[3] if len(parts) > 3 else "",
                    }
                )
        if rows:
            roster_df = pd.DataFrame(rows)

    fetch_btn = st.button("🚀 Fetch Live Stats", type="primary", use_container_width=True)

if roster_df is not None:
    st.subheader("Loaded Roster Preview")
    st.dataframe(roster_df.head(10), use_container_width=True)

if fetch_btn and roster_df is not None and len(roster_df) > 0:
    progress_bar = st.progress(0.0, text="Starting fetch...")
    results = []
    total = len(roster_df)

    for idx, row in roster_df.iterrows():
        reg_no = str(row.get("Reg No", "")).strip()
        name = str(row.get("Name", "")).strip()
        gfg_user = clean_gfg_username(row.get("GFG Username", ""))
        lc_user = clean_leetcode_username(row.get("LeetCode Username", ""))

        progress_bar.progress(
            (idx + 1) / total,
            text=f"Fetching {idx + 1}/{total}: {name or reg_no}",
        )

        gfg = fetch_gfg_stats(gfg_user)
        lc = fetch_leetcode_stats(lc_user)

        results.append(
            {
                "Reg No": reg_no,
                "Name": name,
                "GFG User": gfg_user,
                **gfg,
                "LC User": lc_user,
                **lc,
                "Combined Total": gfg["GFG Total"] + lc["LC Total"],
            }
        )
        if idx < total - 1:
            time.sleep(delay_sec)

    progress_bar.empty()
    df_results = pd.DataFrame(results).sort_values(by="Combined Total", ascending=False).reset_index(drop=True)
    df_results.index += 1
    df_results.index.name = "Rank"
    st.session_state["leaderboard"] = df_results

if "leaderboard" in st.session_state:
    df = st.session_state["leaderboard"]

    # KPI Summary Row
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students", len(df))
    c2.metric("Avg Combined Solved", f"{df['Combined Total'].mean():.1f}")
    c3.metric("Total GFG Solved", int(df["GFG Total"].sum()))
    c4.metric("Total LeetCode Solved", int(df["LC Total"].sum()))

    st.divider()

    # Search Filter
    search = st.text_input("🔍 Filter by Name, Reg No, or Username", "")
    filtered_df = df
    if search:
        mask = (
            df["Name"].str.contains(search, case=False, na=False)
            | df["Reg No"].str.contains(search, case=False, na=False)
            | df["GFG User"].str.contains(search, case=False, na=False)
            | df["LC User"].str.contains(search, case=False, na=False)
        )
        filtered_df = df[mask]

    st.subheader("Combined Leaderboard")
    st.dataframe(filtered_df, use_container_width=True)

    # Download button
    csv_bytes = filtered_df.to_csv().encode("utf-8")
    st.download_button(
        label="⬇️ Download Leaderboard CSV",
        data=csv_bytes,
        file_name="gfg_leetcode_leaderboard.csv",
        mime="text/csv",
    )

    # Top 15 Chart
    st.subheader("Top Students — GFG vs LeetCode Solved")
    chart_df = filtered_df.head(15).set_index("Name")[["GFG Total", "LC Total"]]
    st.bar_chart(chart_df)
elif not fetch_btn:
    st.info("Load your student roster in the left sidebar and click **Fetch Live Stats** to build the leaderboard.")
