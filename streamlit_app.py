import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from scorebook.models import Match
from scorebook import persistence


st.set_page_config(page_title="Cricket Scorebook", layout="wide")

st.title("Cricket Scorebook — Streamlit")

# Initialize session state for active match
if "match" not in st.session_state:
    st.session_state.match = None

with st.sidebar:
    with st.form(key="match_setup"):
        st.subheader("Create Match")
        team1 = st.text_input("Team 1 name", "Team A")
        team2 = st.text_input("Team 2 name", "Team B")
        overs = st.selectbox("Match format (overs)", list(range(1, 21)) + [50, 90], index=19)
        p1 = st.text_area("Team 1 players (one per line)", "Player 1\nPlayer 2\nPlayer 3\nPlayer 4\nPlayer 5\nPlayer 6\nPlayer 7\nPlayer 8\nPlayer 9\nPlayer 10\nPlayer 11")
        p2 = st.text_area("Team 2 players (one per line)", "Player A\nPlayer B\nPlayer C\nPlayer D\nPlayer E\nPlayer F\nPlayer G\nPlayer H\nPlayer I\nPlayer J\nPlayer K")
        create = st.form_submit_button("Create match")
    
    if create:
        players1 = [x.strip() for x in p1.splitlines() if x.strip()]
        players2 = [x.strip() for x in p2.splitlines() if x.strip()]
        st.session_state.match = Match(team1, team2, players1, players2, overs=overs)
        st.rerun()

    # Innings controls
    if st.session_state.match:
        match = st.session_state.match
        st.markdown("---")
        st.subheader("Innings Control")
        
        if not match.innings:
            # No innings started - show start first innings form
            with st.form("start_first_innings"):
                st.markdown("#### Start First Innings")
                batting_team = st.radio("Batting Team", [match.team1_name, match.team2_name])
                if batting_team == match.team1_name:
                    available_players = match.players_team1
                else:
                    available_players = match.players_team2
                striker = st.selectbox("Striker", available_players)
                non_striker = st.selectbox("Non-striker", [p for p in available_players if p != striker])
                start = st.form_submit_button("Start Innings")
                
                if start:
                    batting_team_num = 1 if batting_team == match.team1_name else 2
                    match.start_innings(batting_team_num, striker, non_striker)
                    st.rerun()
        
        elif len(match.innings) == 1 and (match.current_innings.wickets == 10 or match.current_innings.over_number >= match.current_innings.overs_limit):
            # First innings complete - show start second innings
            with st.form("start_second_innings"):
                st.markdown("#### Start Second Innings")
                # Other team automatically bats
                batting_team = match.team2_name if match.innings[0].team_name == match.team1_name else match.team1_name
                st.write(f"Batting team: {batting_team}")
                if batting_team == match.team1_name:
                    available_players = match.players_team1
                else:
                    available_players = match.players_team2
                striker = st.selectbox("Striker", available_players)
                non_striker = st.selectbox("Non-striker", [p for p in available_players if p != striker])
                target = match.innings[0].total_runs + 1
                st.write(f"Target: {target} runs")
                start = st.form_submit_button("Start Second Innings")
                
                if start:
                    batting_team_num = 1 if batting_team == match.team1_name else 2
                    match.start_innings(batting_team_num, striker, non_striker)
                    st.rerun()

if "match" not in st.session_state:
    st.session_state.match = None

if create:
    players1 = [x.strip() for x in p1.splitlines() if x.strip()]
    players2 = [x.strip() for x in p2.splitlines() if x.strip()]
    st.session_state.match = Match(team1, team2, players1, players2, overs=overs)

if st.session_state.match is None:
    st.info("Create a match from the sidebar to begin ball-by-ball scoring.")
    st.stop()

match: Match = st.session_state.match

col1, col2 = st.columns([2, 3])

with col1:
    st.header("Ball entry")
    # show current innings status
    inn = match.current_innings
    if inn is None:
        st.warning("No innings active. Start innings from the sidebar.")
        st.stop()

    st.markdown(f"#### Current Partnership")
    if inn.striker and inn.non_striker:
        st.markdown(f"**On strike:** {inn.striker} with {inn.non_striker}")
        if inn.current_partnership:
            p = inn.current_partnership
            st.markdown(f"**Current partnership:** {p['runs']} runs from {p['balls']} balls")
    else:
        st.warning("Set striker/non-striker to begin")

    # Use striker as default batsman
    batsman = st.selectbox("Batsman", options=list(inn.players.keys()), index=list(inn.players.keys()).index(inn.striker) if inn.striker else 0)
    bowler = st.text_input("Bowler name", value="Bowler 1")
    runs = st.number_input("Runs (off the bat)", min_value=0, max_value=36, value=0)
    c1, c2 = st.columns(2)
    with c1:
        wide = st.checkbox("Wide")
        noball = st.checkbox("No-ball")
    with c2:
        bye = st.number_input("Byes", min_value=0, max_value=10, value=0)
        legbye = st.number_input("Leg-byes", min_value=0, max_value=10, value=0)
    wicket = st.checkbox("Wicket")
    wicket_type = st.selectbox("Wicket type", ["bowled", "caught", "lbw", "run out", "stumped", "other"]) if wicket else None
    # Filter out current batsmen from next batsman options
    available_next = [p for p in inn.players.keys() if not inn.players[p].out and p not in (inn.striker, inn.non_striker)]
    next_batsman = st.selectbox("Next batsman (if wicket)", [""] + available_next) if wicket else None
    
    # Scoring zone for wagon wheel
    zone = st.selectbox("Scoring zone", 
                       ["", "V", "Cover", "Point", "Third Man", "Square Leg", "Midwicket", "Fine Leg"]) if runs > 0 else None
    add = st.button("Add ball")
    undo = st.button("Undo last ball")
    save_path = st.text_input("Save path (JSON)", value="match.json")
    if st.button("Save match"):
        persistence.save_match_to_file(match, save_path)
        st.success(f"Saved match to {save_path}")
    if st.button("Load match"):
        try:
            loaded = persistence.load_match_from_file(save_path)
            st.session_state.match = loaded
            st.rerun()
        except Exception as e:
            st.error(f"Failed to load: {e}")

    if add:
        extras = {"wide": 1 if wide else 0, "no_ball": 1 if noball else 0, "bye": bye, "leg_bye": legbye}
        match.current_innings.add_ball(
            int(runs), batsman, bowler, 
            extras=extras, 
            is_wicket=wicket, 
            wicket_type=wicket_type, 
            next_batsman=next_batsman if next_batsman else None,
            scoring_zone=zone if zone else None
        )
        st.rerun()

    if undo:
        ok = match.current_innings.undo_last()
        if not ok:
            st.warning("No balls to undo")
        else:
            st.rerun()

with col2:
    st.header("Live scorecard (current innings)")
    df_bat = pd.DataFrame(inn.batting_scorecard())
    df_bowl = pd.DataFrame(inn.bowling_scorecard())
    st.markdown("#### Batting")
    st.table(df_bat)
    st.markdown("#### Bowling")
    st.table(df_bowl)

    st.markdown("#### Partnerships")
    if inn.partnerships:
        st.table(pd.DataFrame(inn.partnerships))

    # Charts tabs for better organization
    charts_tab, export_tab = st.tabs(["Analysis & Charts", "Export Options"])
    
    with charts_tab:
        # Score progression
        st.markdown("#### Score progression")
        if inn.scores_over_time:
            st.line_chart(pd.DataFrame({"score": inn.scores_over_time}))
        else:
            st.info("No scoring events yet for this innings.")
        
        # Manhattan chart (runs per over)
        st.markdown("#### Manhattan Chart (Runs per Over)")
        runs_per_over = inn.get_runs_per_over()
        if runs_per_over:
            import plotly.graph_objects as go
            
            fig = go.Figure(data=[
                go.Bar(
                    x=list(runs_per_over.keys()),
                    y=list(runs_per_over.values()),
                    text=list(runs_per_over.values()),
                    textposition='auto',
                )
            ])
            fig.update_layout(
                title="Runs scored in each over",
                xaxis_title="Over Number",
                yaxis_title="Runs",
                showlegend=False
            )
            st.plotly_chart(fig)
        
        # Wagon wheel with polar plot
        st.markdown("#### Wagon Wheel")
        if any(v > 0 for v in inn.zones.values()):
            import plotly.express as px
            import numpy as np
            
            # Define fixed angles for each zone
            zone_angles = {
                "V": 0,          # Straight
                "Cover": 45,     # Off side front
                "Point": 90,     # Off side square
                "Third Man": 135, # Off side behind
                "Fine Leg": 225,  # On side behind
                "Square Leg": 270, # On side square
                "Midwicket": 315  # On side front
            }
            
            # Prepare data for polar plot
            wheel_data = []
            for zone, angle in zone_angles.items():
                runs = inn.zones[zone]
                if runs > 0:
                    wheel_data.extend([angle] * runs)  # Repeat angle for each run
            
            if wheel_data:
                fig = go.Figure()
                
                # Add scatter plot in polar coordinates
                fig.add_trace(go.Scatterpolar(
                    r=[1] * len(wheel_data),  # Unit radius
                    theta=wheel_data,         # Angles from data
                    mode='markers',
                    marker=dict(size=8),
                    name='Runs'
                ))
                
                # Customize layout
                fig.update_layout(
                    polar=dict(
                        radialaxis=dict(visible=False, range=[0, 1]),
                        angularaxis=dict(
                            ticktext=list(zone_angles.keys()),
                            tickvals=list(zone_angles.values()),
                            direction="clockwise",
                            rotation=90,
                        )
                    ),
                    showlegend=False
                )
                
                st.plotly_chart(fig)
                
                # Show runs breakdown by batsman
                st.markdown("#### Runs by Zone and Batsman")
                wagon_data = inn.get_wagon_wheel_data()
                if wagon_data["by_batsman"]:
                    df = pd.DataFrame(wagon_data["by_batsman"]).fillna(0)
                    st.dataframe(df)
    
    with export_tab:
        st.markdown("#### Export Options")
        export_type = st.selectbox("Export format", ["PDF Scorecard", "CSV Files", "JSON Data"])
        
        if st.button("Export"):
            if export_type == "PDF Scorecard":
                pdf_bytes = inn.to_pdf()
                st.download_button(
                    "Download PDF Scorecard",
                    pdf_bytes,
                    file_name=f"{inn.team_name}_scorecard.pdf",
                    mime="application/pdf"
                )
            elif export_type == "CSV Files":
                csvs = inn.to_csv()
                for name, content in csvs.items():
                    st.download_button(
                        f"Download {name.title()} CSV",
                        content,
                        file_name=f"{inn.team_name}_{name}.csv",
                        mime="text/csv"
                    )
            else:  # JSON
                st.download_button(
                    "Download JSON",
                    inn.to_json(),
                    file_name=f"{inn.team_name}_innings.json",
                    mime="application/json"
                )
