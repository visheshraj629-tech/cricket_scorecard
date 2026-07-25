import streamlit as st
import sqlite3
import os

DB_NAME = "cricket.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if os.path.exists(DB_NAME):
        return

    print("Initializing new database...")
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS current_match (
                    id INTEGER PRIMARY KEY,
                    total_runs INTEGER,
                    wickets INTEGER,
                    total_balls_bowled INTEGER,
                    max_overs INTEGER,
                    innings_over BOOLEAN
                );
            """)
            cursor.execute("""
                INSERT INTO current_match (id, total_runs, wickets, total_balls_bowled, max_overs, innings_over)
                VALUES (1, 0, 0, 0, 20, 1);
            """)
            conn.commit()
        print("Database initialized successfully.")
    except sqlite3.Error as e:
        print(f"An error occurred during DB initialization: {e}")
        st.error(f"Failed to initialize database: {e}")


def load_match_state():
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM current_match WHERE id = 1;")
            state = cursor.fetchone()
            if state:
                return dict(state)
            else:
                return None
    except sqlite3.Error as e:
        st.error(f"Error loading state from database: {e}")
        return None


def save_match_state(state):
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE current_match
                SET total_runs = ?, wickets = ?, total_balls_bowled = ?, max_overs = ?, innings_over = ?
                WHERE id = 1;
            """, (state.runs, state.wickets, state.balls, state.max_overs, state.innings_over))
            conn.commit()
    except sqlite3.Error as e:
        st.error(f"Error saving state to database: {e}")


def format_overs(total_balls):
    overs = total_balls // 6
    balls = total_balls % 6
    return f"{overs}.{balls}"


def record_ball(runs=0, legal_ball=True, is_wicket=False):
    if st.session_state.innings_over:
        st.warning("Innings is over. Start a new match to record balls.")
        return

    st.session_state.runs += runs
    if legal_ball:
        st.session_state.balls += 1
    if is_wicket:
        st.session_state.wickets += 1

    max_balls = st.session_state.max_overs * 6
    if st.session_state.wickets >= 10 or st.session_state.balls >= max_balls:
        st.session_state.innings_over = True
        st.balloons()

    save_match_state(st.session_state)

    if is_wicket:
        st.toast("Wicket!")
    else:
        st.toast(f"{runs} runs. Legal: {legal_ball}")


st.title("Cricket Scorer 🏏")

init_db()

if 'initialized' not in st.session_state:
    db_state = load_match_state()
    if db_state:
        st.session_state.runs = db_state['total_runs']
        st.session_state.wickets = db_state['wickets']
        st.session_state.balls = db_state['total_balls_bowled']
        st.session_state.max_overs = db_state['max_overs']
        st.session_state.innings_over = bool(db_state['innings_over'])
        st.session_state.initialized = True
    else:
        st.error("Could not load match state from database.")
        st.stop()  # Use st.stop() to halt execution if DB fails

with st.sidebar:
    st.header("Match Setup")
    new_max_overs = st.number_input(
        "Set Total Overs",
        min_value=1,
        max_value=50,
        value=st.session_state.max_overs
    )

    if st.button("Start New Match"):
        st.session_state.runs = 0
        st.session_state.wickets = 0
        st.session_state.balls = 0
        st.session_state.max_overs = new_max_overs
        st.session_state.innings_over = False
        save_match_state(st.session_state)
        st.success(f"New {new_max_overs} over match started!")

over_str = format_overs(st.session_state.balls)
max_balls = st.session_state.max_overs * 6

st.header(f"SCORE: {st.session_state.runs} / {st.session_state.wickets}")
st.subheader(f"OVERS: {over_str} ({st.session_state.max_overs})")

if st.session_state.innings_over:
    st.success("Innings Over!")
    st.write("Start a new match from the sidebar to continue.")
else:
    st.divider()
    st.subheader(f"Record Ball {format_overs(st.session_state.balls)}")

    with st.form("ball_form"):
        delivery_type = st.radio(
            "Delivery Type",
            ["Legal", "Wide", "No-Ball"],
            horizontal=True
        )

        runs_scored = st.number_input(
            "Runs Scored (off bat/byes)",
            min_value=0,
            max_value=7,
            value=0
        )

        is_wicket = st.checkbox("Is it a Wicket?")

        submitted = st.form_submit_button("Record Ball")

        if submitted:
            total_runs_added = runs_scored
            is_legal_ball = True

            if delivery_type == "Wide":
                total_runs_added += 1
                is_legal_ball = False
            elif delivery_type == "No-Ball":
                total_runs_added += 1
                is_legal_ball = False

            record_ball(
                runs=total_runs_added,
                legal_ball=is_legal_ball,
                is_wicket=is_wicket
            )
            st.rerun()

