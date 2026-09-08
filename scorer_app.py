import streamlit as st
import sqlite3
import os
import pandas as pd
from datetime import datetime

DB_NAME = "cricket.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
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
            
            cursor.execute("SELECT COUNT(*) FROM current_match")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                    INSERT INTO current_match (id, total_runs, wickets, total_balls_bowled, max_overs, innings_over)
                    VALUES (1, 0, 0, 0, 20, 1);
                """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS batsmen (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    start_time DATETIME,
                    end_time DATETIME,
                    status TEXT
                );
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ball_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    batsman_id INTEGER,
                    runs INTEGER,
                    is_boundary BOOLEAN,
                    shot_direction TEXT,
                    ball_timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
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

def get_active_batsman():
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM batsmen WHERE status = 'batting' ORDER BY id DESC LIMIT 1")
        return cursor.fetchone()

def start_batsman(name):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO batsmen (name, start_time, status) VALUES (?, ?, 'batting')", (name, datetime.now()))
        conn.commit()

def retire_batsman(batsman_id):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE batsmen SET end_time = ?, status = 'out' WHERE id = ?", (datetime.now(), batsman_id))
        conn.commit()

def record_batsman_ball(batsman_id, runs, is_boundary, shot_direction):
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO ball_records (batsman_id, runs, is_boundary, shot_direction, ball_timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (batsman_id, runs, is_boundary, shot_direction, datetime.now()))
        conn.commit()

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
        st.stop()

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
        # Retire all active batsmen on new match
        with get_db_connection() as conn:
            conn.cursor().execute("UPDATE batsmen SET status = 'out', end_time = ? WHERE status = 'batting'", (datetime.now(),))
            conn.commit()
        st.success(f"New {new_max_overs} over match started!")

over_str = format_overs(st.session_state.balls)
max_balls = st.session_state.max_overs * 6

st.header(f"SCORE: {st.session_state.runs} / {st.session_state.wickets}")
st.subheader(f"OVERS: {over_str} ({st.session_state.max_overs})")

# Active Batsman Management
active_batsman = get_active_batsman()

st.divider()

if not active_batsman and not st.session_state.innings_over:
    st.subheader("Batsman setup")
    new_batsman_name = st.text_input("Enter new batsman name:")
    if st.button("Start Innings"):
        if new_batsman_name:
            start_batsman(new_batsman_name)
            st.rerun()
        else:
            st.warning("Please enter a name.")
elif active_batsman:
    b_id = active_batsman['id']
    b_name = active_batsman['name']
    
    # Handle datetime parsing correctly, taking into account potential missing microseconds
    start_time_str = active_batsman['start_time']
    try:
        b_start = datetime.strptime(start_time_str, '%Y-%m-%d %H:%M:%S.%f')
    except ValueError:
        b_start = datetime.strptime(start_time_str, '%Y-%m-%d %H:%M:%S')

    time_played = datetime.now() - b_start
    mins_played = time_played.total_seconds() // 60
    
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT count(*), sum(runs) FROM ball_records WHERE batsman_id = ?", (b_id,))
        balls_faced, runs_scored = cursor.fetchone()
        balls_faced = balls_faced or 0
        runs_scored = runs_scored or 0
        sr = (runs_scored / balls_faced * 100) if balls_faced > 0 else 0
        
    st.markdown(f"### Current Striker: **{b_name}**")
    st.write(f"**Runs:** {runs_scored} ({balls_faced}) | **SR:** {sr:.1f} | **Time at Crease:** {int(mins_played)} mins")
    
    if st.button("Batsman Out / Retire"):
        retire_batsman(b_id)
        st.rerun()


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
            "Total Runs Added To Score",
            min_value=0,
            max_value=7,
            value=0
        )
        
        st.write("---")
        st.write("Batsman Stats (For Active Batsman)")
        runs_off_bat = st.number_input(
            "Runs off bat (for batsman)",
            min_value=0,
            max_value=6,
            value=0
        )
        shot_direction = st.selectbox(
            "Shot Direction",
            ["None", "Third Man", "Point", "Covers", "Long Off", "Straight", "Long On", "Mid-wicket", "Square Leg", "Fine Leg"]
        )
        is_boundary = st.checkbox("Is it a Boundary? (4 or 6)")

        is_wicket = st.checkbox("Is it a Wicket?")

        submitted = st.form_submit_button("Record Ball")

        if submitted:
            total_runs_added = runs_scored
            is_legal_ball = True

            if delivery_type == "Wide":
                is_legal_ball = False
            elif delivery_type == "No-Ball":
                is_legal_ball = False

            record_ball(
                runs=total_runs_added,
                legal_ball=is_legal_ball,
                is_wicket=is_wicket
            )
            
            if active_batsman:
                record_batsman_ball(active_batsman['id'], runs_off_bat, is_boundary, shot_direction)
            
            if is_wicket and active_batsman:
                 retire_batsman(active_batsman['id'])

            st.rerun()

# Display Batsman Stats Phase Wise and Direction Wise
if active_batsman:
    st.divider()
    st.subheader(f"Detailed Stats: {b_name}")
    
    with get_db_connection() as conn:
        df = pd.read_sql_query("SELECT * FROM ball_records WHERE batsman_id = ?", conn, params=(b_id,))
    
    if not df.empty:
        # Phase wise SR
        st.markdown("#### Phase-wise Strike Rate")
        df['ball_num'] = range(1, len(df) + 1)
        df['phase'] = pd.cut(df['ball_num'], bins=[0, 10, 20, 30, 40, 50, 100], labels=['1-10', '11-20', '21-30', '31-40', '41-50', '50+'])
        
        phase_stats = df.groupby('phase', observed=True).agg(
            Runs=('runs', 'sum'),
            Balls=('runs', 'count')
        ).reset_index()
        phase_stats['Strike Rate'] = (phase_stats['Runs'] / phase_stats['Balls'] * 100).fillna(0).round(1)
        st.dataframe(phase_stats[phase_stats['Balls'] > 0], hide_index=True)
        
        # Direction wise Boundary %
        st.markdown("#### Shot Direction Analysis")
        direction_stats = df[df['shot_direction'] != 'None'].groupby('shot_direction').agg(
            Shots=('runs', 'count'),
            Runs=('runs', 'sum'),
            Boundaries=('is_boundary', 'sum')
        ).reset_index()
        
        if not direction_stats.empty:
            direction_stats['Boundary %'] = (direction_stats['Boundaries'] / direction_stats['Shots'] * 100).round(1)
            st.dataframe(direction_stats, hide_index=True)
        else:
            st.info("No shot directions recorded yet.")
