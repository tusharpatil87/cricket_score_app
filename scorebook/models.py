from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Tuple
import json
import io
import tempfile
import os


@dataclass
class Player:
    name: str
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    out: bool = False
    dismissal: Optional[str] = None

    def record_ball(self, runs: int, legal: bool):
        if runs == 4:
            self.fours += 1
        if runs == 6:
            self.sixes += 1
        self.runs += runs
        if legal:
            self.balls += 1


@dataclass
class Bowler:
    name: str
    runs_conceded: int = 0
    balls: int = 0
    wickets: int = 0

    def record_ball(self, runs: int, legal: bool, is_wicket: bool = False):
        self.runs_conceded += runs
        if legal:
            self.balls += 1
        if is_wicket:
            self.wickets += 1

    def overs(self) -> str:
        o = self.balls // 6
        b = self.balls % 6
        return f"{o}.{b}"


@dataclass
class Ball:
    over_number: int
    ball_in_over: int
    runs: int
    batsman: str
    bowler: str
    legal: bool = True
    extras: Dict[str, int] = field(default_factory=dict)
    is_wicket: bool = False
    wicket_type: Optional[str] = None
    next_batsman: Optional[str] = None
    scoring_zone: Optional[str] = None


@dataclass
class Team:
    name: str
    players: List[str]
    batsman: str
    bowler: str
    legal: bool = True
    extras: Dict[str, int] = field(default_factory=dict)
    is_wicket: bool = False
    wicket_type: Optional[str] = None
    next_batsman: Optional[str] = None
    # For wagon wheel: basic zones (V, Square Leg, Cover, etc.)
    scoring_zone: Optional[str] = None


class Innings:
    def __init__(self, batting_team_name: str, bowling_team_name: str, players: List[str], overs_limit: int = 20):
        self.team_name = batting_team_name
        self.players: Dict[str, Player] = {p: Player(p) for p in players}
        self.bowlers: Dict[str, Bowler] = {}
        self.overs_limit = overs_limit
        self.balls: List[Ball] = []
        self.total_runs = 0
        self.wickets = 0
        self.over_number = 0
        self.ball_in_over = 0
        self.scores_over_time: List[int] = []
        self.partnerships: List[Dict] = []
        self.current_partnership: Optional[Dict] = None
        self.striker: Optional[str] = None
        self.non_striker: Optional[str] = None
        # Track runs in different zones for wagon wheel
        self.zones = {
            "V": 0,  # Straight
            "Cover": 0,  # Off side front
            "Point": 0,  # Off side square
            "Third Man": 0,  # Off side behind
            "Square Leg": 0,  # On side square
            "Midwicket": 0,  # On side front
            "Fine Leg": 0  # On side behind
        }

    def ensure_bowler(self, name: str):
        if name not in self.bowlers:
            self.bowlers[name] = Bowler(name)

    def start_openers(self, striker: str, non_striker: str):
        if striker not in self.players or non_striker not in self.players:
            raise ValueError("Openers must be in players list")
        self.striker = striker
        self.non_striker = non_striker
        self.current_partnership = {"batsmen": [striker, non_striker], "runs": 0, "balls": 0}
        self.partnerships.append(self.current_partnership)

    def add_ball(self, runs: int, batsman: str, bowler: str, extras: Optional[Dict[str, int]] = None, is_wicket: bool = False, wicket_type: Optional[str] = None, next_batsman: Optional[str] = None):
        extras = extras or {}
        legal = not (extras.get("wide", 0) or extras.get("no_ball", 0))

        # initialize over counters
        if legal:
            self.ball_in_over += 1
            if self.ball_in_over > 6:
                self.over_number += 1
                self.ball_in_over = 1
                # end of over: swap strike
                if self.striker and self.non_striker:
                    self.striker, self.non_striker = self.non_striker, self.striker
        else:
            if self.over_number == 0 and self.ball_in_over == 0:
                self.over_number = 1

        if self.over_number == 0:
            self.over_number = 1

        total_runs_this_ball = runs + sum(extras.values())
        self.total_runs += total_runs_this_ball
        if is_wicket:
            self.wickets += 1

        # update batsman
        if batsman in self.players:
            player = self.players[batsman]
            player.record_ball(runs, legal)
            if is_wicket:
                player.out = True
                player.dismissal = wicket_type

        # update bowler
        self.ensure_bowler(bowler)
        self.bowlers[bowler].record_ball(runs + sum(extras.values()), legal, is_wicket)

        # update partnership
        if self.current_partnership is None:
            # if partnership not started, assume striker/non-striker exist
            if self.striker and self.non_striker:
                self.current_partnership = {"batsmen": [self.striker, self.non_striker], "runs": 0, "balls": 0}
                self.partnerships.append(self.current_partnership)

        if self.current_partnership is not None:
            self.current_partnership["runs"] += total_runs_this_ball
            if legal:
                self.current_partnership["balls"] += 1

        # record ball
        b = Ball(over_number=self.over_number, ball_in_over=self.ball_in_over, runs=runs, batsman=batsman, bowler=bowler, legal=legal, extras=extras, is_wicket=is_wicket, wicket_type=wicket_type, next_batsman=next_batsman)
        self.balls.append(b)
        self.scores_over_time.append(self.total_runs)

        # handle strike rotation for runs
        if legal and runs % 2 == 1:
            # odd runs swap strike
            if self.striker and self.non_striker:
                self.striker, self.non_striker = self.non_striker, self.striker

        # handle wicket: set next batsman if provided and start new partnership
        if is_wicket:
            if next_batsman:
                if next_batsman not in self.players:
                    raise ValueError("Next batsman must be in players list")
                # new partnership between remaining not-out batsman and next
                remaining = None
                if self.striker == batsman:
                    remaining = self.non_striker
                else:
                    remaining = self.striker
                self.striker = next_batsman
                # keep non-striker as remaining
                self.current_partnership = {"batsmen": [self.striker, self.non_striker], "runs": 0, "balls": 0}
                self.partnerships.append(self.current_partnership)
            else:
                # wicket without specifying next batsman: just clear striker if striker got out
                if self.striker == batsman:
                    self.striker = None
                else:
                    self.non_striker = None

    def undo_last(self):
        if not self.balls:
            return False
        last = self.balls.pop()
        total_runs_last = last.runs + sum(last.extras.values())
        self.total_runs -= total_runs_last
        if last.is_wicket:
            self.wickets -= 1

        # revert batsman
        if last.batsman in self.players:
            p = self.players[last.batsman]
            p.runs -= last.runs
            if last.legal:
                p.balls -= 1
            if last.runs == 4:
                p.fours -= 1
            if last.runs == 6:
                p.sixes -= 1
            if last.is_wicket:
                p.out = False
                p.dismissal = None

        # revert bowler
        if last.bowler in self.bowlers:
            b = self.bowlers[last.bowler]
            b.runs_conceded -= total_runs_last
            if last.legal:
                b.balls -= 1
            if last.is_wicket:
                b.wickets -= 1

        # recompute over counters from remaining balls
        if self.balls:
            lr = self.balls[-1]
            self.over_number = lr.over_number
            self.ball_in_over = lr.ball_in_over
        else:
            self.over_number = 0
            self.ball_in_over = 0

        if self.scores_over_time:
            self.scores_over_time.pop()

        # partnerships: naive approach - recompute partnerships from balls
        self._recompute_partnerships()
        return True

    def _recompute_partnerships(self):
        # rebuild partnerships from scratch from balls and striker/non-striker status
        self.partnerships = []
        self.current_partnership = None
        # This is a simplified recomputation: will not fully restore striker state; used mainly to keep partnership data consistent after undos.
        for b in self.balls:
            if self.current_partnership is None:
                self.current_partnership = {"batsmen": [b.batsman, None], "runs": 0, "balls": 0}
                self.partnerships.append(self.current_partnership)
            self.current_partnership["runs"] += b.runs + sum(b.extras.values())
            if b.legal:
                self.current_partnership["balls"] += 1

    def batting_scorecard(self) -> List[Dict]:
        rows = []
        for p in self.players.values():
            sr = round((p.runs / p.balls * 100), 2) if p.balls > 0 else 0.0
            rows.append({"player": p.name, "runs": p.runs, "balls": p.balls, "4s": p.fours, "6s": p.sixes, "SR": sr, "out": p.out})
        return rows

    def bowling_scorecard(self) -> List[Dict]:
        rows = []
        for b in self.bowlers.values():
            overs = f"{b.balls//6}.{b.balls%6}"
            econ = round((b.runs_conceded / (b.balls/6)) , 2) if b.balls > 0 else 0.0
            rows.append({"bowler": b.name, "overs": overs, "runs": b.runs_conceded, "wickets": b.wickets, "econ": econ})
        return rows

    def add_ball(self, runs: int, batsman: str, bowler: str, extras: Optional[Dict[str, int]] = None, 
             is_wicket: bool = False, wicket_type: Optional[str] = None, next_batsman: Optional[str] = None,
             scoring_zone: Optional[str] = None):
        extras = extras or {}
        legal = not (extras.get("wide", 0) or extras.get("no_ball", 0))

        # Track scoring zone if provided and valid
        if scoring_zone and scoring_zone in self.zones and runs > 0:
            self.zones[scoring_zone] += runs

        # Rest of the existing add_ball logic...
        if legal:
            self.ball_in_over += 1
            if self.ball_in_over > 6:
                self.over_number += 1
                self.ball_in_over = 1
                if self.striker and self.non_striker:
                    self.striker, self.non_striker = self.non_striker, self.striker
        else:
            if self.over_number == 0 and self.ball_in_over == 0:
                self.over_number = 1

        if self.over_number == 0:
            self.over_number = 1

        total_runs_this_ball = runs + sum(extras.values())
        self.total_runs += total_runs_this_ball
        if is_wicket:
            self.wickets += 1

        if batsman in self.players:
            player = self.players[batsman]
            player.record_ball(runs, legal)
            if is_wicket:
                player.out = True
                player.dismissal = wicket_type

        self.ensure_bowler(bowler)
        self.bowlers[bowler].record_ball(runs + sum(extras.values()), legal, is_wicket)

        if self.current_partnership is None:
            if self.striker and self.non_striker:
                self.current_partnership = {"batsmen": [self.striker, self.non_striker], "runs": 0, "balls": 0}
                self.partnerships.append(self.current_partnership)

        if self.current_partnership is not None:
            self.current_partnership["runs"] += total_runs_this_ball
            if legal:
                self.current_partnership["balls"] += 1

        b = Ball(
            over_number=self.over_number, 
            ball_in_over=self.ball_in_over,
            runs=runs,
            batsman=batsman,
            bowler=bowler,
            legal=legal,
            extras=extras,
            is_wicket=is_wicket,
            wicket_type=wicket_type,
            next_batsman=next_batsman,
            scoring_zone=scoring_zone
        )
        self.balls.append(b)
        self.scores_over_time.append(self.total_runs)

        if legal and runs % 2 == 1 and self.striker and self.non_striker:
            self.striker, self.non_striker = self.non_striker, self.striker

        if is_wicket and next_batsman:
            if next_batsman not in self.players:
                raise ValueError("Next batsman must be in players list")
            remaining = self.non_striker if self.striker == batsman else self.striker
            self.striker = next_batsman
            self.current_partnership = {"batsmen": [self.striker, self.non_striker], "runs": 0, "balls": 0}
            self.partnerships.append(self.current_partnership)
        elif is_wicket:
            if self.striker == batsman:
                self.striker = None
            else:
                self.non_striker = None

    def to_dict(self):
        return {
            "team_name": self.team_name,
            "players": {n: asdict(p) for n, p in self.players.items()},
            "bowlers": {n: asdict(b) for n, b in self.bowlers.items()},
            "balls": [asdict(b) for b in self.balls],
            "total_runs": self.total_runs,
            "wickets": self.wickets,
            "overs_limit": self.overs_limit,
            "scores_over_time": self.scores_over_time,
            "partnerships": self.partnerships,
            "zones": self.zones,
        }
    
    def to_json(self) -> str:
        """Serialize this innings to a JSON string."""
        return json.dumps(self.to_dict(), indent=2)
        
    def get_runs_per_over(self) -> Dict[int, int]:
        """Calculate runs scored in each over."""
        runs_by_over = {}
        for b in self.balls:
            over = b.over_number
            if over not in runs_by_over:
                runs_by_over[over] = 0
            runs_by_over[over] += b.runs + sum(b.extras.values())
        return runs_by_over

    def get_wagon_wheel_data(self) -> Dict[str, Dict[str, List[int]]]:
        """Get detailed wagon wheel data with runs by zone and batsman."""
        data = {
            "zones": self.zones,
            "by_batsman": {}
        }
        for b in self.balls:
            if b.scoring_zone and b.runs > 0:
                if b.batsman not in data["by_batsman"]:
                    data["by_batsman"][b.batsman] = {zone: 0 for zone in self.zones}
                data["by_batsman"][b.batsman][b.scoring_zone] += b.runs
        return data

    def get_partnership_progression(self) -> List[Dict]:
        """Get ball-by-ball partnership details for visualization."""
        progression = []
        current_runs = 0
        current_balls = 0
        current_batsmen = None
        
        for b in self.balls:
            if not current_batsmen:
                current_batsmen = (b.batsman, None)
            
            # Track partnership details
            current_runs += b.runs + sum(b.extras.values())
            if b.legal:
                current_balls += 1
            
            # Record point
            progression.append({
                "over": f"{b.over_number}.{b.ball_in_over}",
                "runs": current_runs,
                "balls": current_balls,
                "rr": round(current_runs * 6 / current_balls, 2) if current_balls > 0 else 0,
                "batsmen": current_batsmen,
                "active": True
            })
            
            # Handle wicket - start new partnership
            if b.is_wicket and b.next_batsman:
                # Save current partnership as complete
                progression[-1]["active"] = False
                current_runs = 0
                current_balls = 0
                # Update current batsmen
                if b.batsman == current_batsmen[0]:
                    current_batsmen = (b.next_batsman, current_batsmen[1])
                else:
                    current_batsmen = (current_batsmen[0], b.next_batsman)
        
        return progression

    def get_bowler_analysis(self) -> Dict[str, List[Dict]]:
        """Get detailed over-by-over bowling analysis."""
        analysis = {}
        
        for b in self.balls:
            if b.bowler not in analysis:
                analysis[b.bowler] = []
            
            # Find or create over entry
            over_key = f"{b.over_number}.{b.ball_in_over}"
            over_entry = None
            if analysis[b.bowler] and analysis[b.bowler][-1]["over"] == b.over_number:
                over_entry = analysis[b.bowler][-1]
            else:
                over_entry = {
                    "over": b.over_number,
                    "runs": 0,
                    "wickets": 0,
                    "dots": 0,
                    "balls": 0,
                    "extras": 0
                }
                analysis[b.bowler].append(over_entry)
            
            # Update over stats
            over_entry["balls"] += 1 if b.legal else 0
            over_entry["runs"] += b.runs + sum(b.extras.values())
            over_entry["wickets"] += 1 if b.is_wicket else 0
            over_entry["dots"] += 1 if b.legal and (b.runs + sum(b.extras.values())) == 0 else 0
            over_entry["extras"] += sum(b.extras.values())
        
        return analysis

    def to_pdf(self) -> bytes:
        """Generate a PDF scorecard with detailed stats and charts."""
        from fpdf import FPDF
        import matplotlib.pyplot as plt
        import io
        
        class ScorecardPDF(FPDF):
            def footer(self):
                self.set_y(-15)
                self.set_font('Arial', 'I', 8)
                self.cell(0, 10, f'Page {self.page_no()}/{{nb}}', 0, 0, 'C')
        
        pdf = ScorecardPDF()
        pdf.alias_nb_pages()
        pdf.add_page()
        
        # Title and Match Info
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, f"Detailed Scorecard: {self.team_name}", ln=True, align="C")
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, f"Score: {self.total_runs}/{self.wickets} in {int(self.over_number)-1}.{self.ball_in_over}", ln=True, align="C")
        
        if self.current_partnership:
            pdf.set_font("Arial", "", 12)
            pdf.cell(0, 7, f"Current Partnership: {self.current_partnership['runs']} runs from {self.current_partnership['balls']} balls", ln=True, align="C")
        
        pdf.ln(5)
        
        # Match Summary Box
        pdf.set_fill_color(240, 240, 240)
        pdf.set_font("Arial", "B", 10)
        pdf.cell(0, 7, "MATCH SUMMARY", 1, 1, 'C', True)
        pdf.set_font("Arial", "", 10)
        
        rr = round(self.total_runs * 6 / (self.over_number * 6 + self.ball_in_over), 2) if (self.over_number * 6 + self.ball_in_over) > 0 else 0
        summary_data = [
            f"Run Rate: {rr}",
            f"Boundaries: {sum(p.fours for p in self.players.values())}x4s, {sum(p.sixes for p in self.players.values())}x6s",
            f"Extras: {sum(sum(b.extras.values()) for b in self.balls)}",
            f"Dot Balls: {sum(1 for b in self.balls if b.legal and b.runs == 0 and not b.extras)}"
        ]
        
        for item in summary_data:
            pdf.cell(0, 6, item, 'LR', 1, 'C')
        pdf.cell(0, 1, "", 'T', 1)  # Bottom border
        
        pdf.ln(5)
        
        # Batting
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "BATTING", ln=True)
        pdf.set_font("Arial", "", 10)
        cols = ["Batsman", "Runs", "Balls", "4s", "6s", "SR", "Phase SR*"]
        col_widths = [50, 15, 15, 12, 12, 20, 25]
        
        # Header
        pdf.set_fill_color(230, 230, 230)
        for col, width in zip(cols, col_widths):
            pdf.cell(width, 7, col, 1, 0, 'C', True)
        pdf.ln()
        
        # Data
        for p in self.players.values():
            sr = round((p.runs / p.balls * 100), 2) if p.balls > 0 else 0.0
            # Calculate phase SR (first 10 balls vs rest)
            phase_sr = "-"
            if p.balls > 10:
                phase_balls = sum(1 for b in self.balls if b.batsman == p.name and b.legal)[-10:]
                phase_runs = sum(b.runs for b in self.balls if b.batsman == p.name)[-10:]
                if phase_balls > 0:
                    phase_sr = f"{(phase_runs/phase_balls*100):.1f}"
            
            row = [
                f"{p.name} {'*' if not p.out else ''}",
                str(p.runs),
                str(p.balls),
                str(p.fours),
                str(p.sixes),
                f"{sr:.1f}",
                phase_sr
            ]
            for val, width in zip(row, col_widths):
                pdf.cell(width, 7, val, 1)
            if p.out and p.dismissal:
                pdf.cell(0, 7, f" ({p.dismissal})", ln=True)
            else:
                pdf.ln()
        
        pdf.set_font("Arial", "I", 8)
        pdf.cell(0, 5, "*Phase SR: Strike rate in last 10 balls (if applicable)", ln=True)
        
        pdf.ln(5)
        
        # Bowling with Enhanced Stats
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 10, "BOWLING", ln=True)
        pdf.set_font("Arial", "", 10)
        
        cols = ["Bowler", "O", "M", "R", "W", "Econ", "Dots%"]
        col_widths = [50, 15, 15, 15, 15, 20, 20]
        
        # Header
        pdf.set_fill_color(230, 230, 230)
        for col, width in zip(cols, col_widths):
            pdf.cell(width, 7, col, 1, 0, 'C', True)
        pdf.ln()
        
        # Data with maiden overs and dot percentage
        for name, b in self.bowlers.items():
            dots = sum(1 for ball in self.balls if ball.bowler == name and ball.legal and ball.runs == 0 and not ball.extras)
            dot_percentage = round((dots / b.balls * 100), 1) if b.balls > 0 else 0
            maidens = sum(1 for over in range(1, self.over_number + 1) 
                         if sum(ball.runs + sum(ball.extras.values()) 
                             for ball in self.balls 
                             if ball.bowler == name and ball.over_number == over) == 0)
            
            econ = round((b.runs_conceded / (b.balls/6)), 2) if b.balls > 0 else 0.0
            row = [
                name,
                b.overs(),
                str(maidens),
                str(b.runs_conceded),
                str(b.wickets),
                f"{econ:.1f}",
                f"{dot_percentage:.1f}%"
            ]
            for val, width in zip(row, col_widths):
                pdf.cell(width, 7, val, 1)
            pdf.ln()
        
        # Charts Page
        pdf.add_page()
        pdf.set_font("Arial", "B", 14)
        pdf.cell(0, 10, "Match Analysis", ln=True, align="C")
        
        # Manhattan Chart (runs per over)
        runs_per_over = self.get_runs_per_over()
        if runs_per_over:
            plt.figure(figsize=(10, 4))
            plt.bar(runs_per_over.keys(), runs_per_over.values())
            plt.title("Runs per Over")
            plt.xlabel("Over")
            plt.ylabel("Runs")
            
            # Save plot to a temporary PNG file and add to PDF
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
            try:
                plt.savefig(tmp.name, format='png', bbox_inches='tight')
                tmp.close()
                plt.close()
                pdf.image(tmp.name, x=20, y=None, w=170)
            finally:
                try:
                    os.unlink(tmp.name)
                except Exception:
                    pass
        
        # Wagon Wheel summary
        if any(v > 0 for v in self.zones.values()):
            pdf.ln(5)
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Scoring Zones", ln=True)
            
            zone_data = [(zone, runs) for zone, runs in self.zones.items() if runs > 0]
            if zone_data:
                zones, runs = zip(*zone_data)
                
                plt.figure(figsize=(8, 4))
                plt.bar(zones, runs)
                plt.xticks(rotation=45)
                plt.title("Runs by Scoring Zone")
                
                # Save zone chart to a temporary PNG file and add to PDF
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
                try:
                    plt.savefig(tmp.name, format='png', bbox_inches='tight')
                    tmp.close()
                    plt.close()
                    pdf.image(tmp.name, x=20, y=None, w=170)
                finally:
                    try:
                        os.unlink(tmp.name)
                    except Exception:
                        pass
        
        # Partnership Progression
        partnerships = self.get_partnership_progression()
        if partnerships:
            pdf.add_page()
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Partnership Analysis", ln=True)
            
            # Table of partnerships
            pdf.set_font("Arial", "", 10)
            cols = ["Partnership", "Runs", "Balls", "Run Rate"]
            col_widths = [80, 25, 25, 25]
            
            for col, width in zip(cols, col_widths):
                pdf.cell(width, 7, col, 1, 0, 'C', True)
            pdf.ln()
            
            current_pair = None
            pair_runs = 0
            pair_balls = 0
            
            for p in partnerships:
                if p["batsmen"] != current_pair:
                    if current_pair:
                        rr = round((pair_runs * 6 / pair_balls), 2) if pair_balls > 0 else 0
                        row = [
                            " & ".join(filter(None, current_pair)),
                            str(pair_runs),
                            str(pair_balls),
                            f"{rr:.2f}"
                        ]
                        for val, width in zip(row, col_widths):
                            pdf.cell(width, 7, val, 1)
                        pdf.ln()
                    
                    current_pair = p["batsmen"]
                    pair_runs = p["runs"]
                    pair_balls = p["balls"]
                else:
                    pair_runs = p["runs"]
                    pair_balls = p["balls"]
        
        return pdf.output(dest='S').encode('latin-1')

    def to_csv(self) -> Dict[str, str]:
        """Export various aspects of the innings as CSV strings."""
        import csv
        from io import StringIO
        
        csvs = {}
        
        # Batting card
        batting = StringIO()
        writer = csv.writer(batting)
        writer.writerow(["Batsman", "Runs", "Balls", "4s", "6s", "SR", "Dismissal"])
        for p in self.players.values():
            sr = round((p.runs / p.balls * 100), 2) if p.balls > 0 else 0.0
            writer.writerow([
                p.name, p.runs, p.balls, p.fours, p.sixes, sr,
                p.dismissal if p.out else "not out"
            ])
        csvs["batting"] = batting.getvalue()
        
        # Bowling card
        bowling = StringIO()
        writer = csv.writer(bowling)
        writer.writerow(["Bowler", "Overs", "Runs", "Wickets", "Economy"])
        for b in self.bowlers.values():
            econ = round((b.runs_conceded / (b.balls/6)), 2) if b.balls > 0 else 0.0
            writer.writerow([
                b.name, b.overs(), b.runs_conceded, b.wickets, econ
            ])
        csvs["bowling"] = bowling.getvalue()
        
        # Ball by ball
        balls = StringIO()
        writer = csv.writer(balls)
        writer.writerow(["Over", "Ball", "Batsman", "Bowler", "Runs", "Extras", "Total", "Wicket", "Zone"])
        for b in self.balls:
            writer.writerow([
                b.over_number, b.ball_in_over, b.batsman, b.bowler,
                b.runs, sum(b.extras.values()), b.runs + sum(b.extras.values()),
                b.wicket_type if b.is_wicket else "", b.scoring_zone or ""
            ])
        csvs["balls"] = balls.getvalue()
        
        # Partnerships
        partnerships = StringIO()
        writer = csv.writer(partnerships)
        writer.writerow(["Batsmen", "Runs", "Balls"])
        for p in self.partnerships:
            writer.writerow([
                " & ".join(p["batsmen"]), p["runs"], p["balls"]
            ])
        csvs["partnerships"] = partnerships.getvalue()
        
        return csvs


class Match:
    def __init__(self, team1_name: str, team2_name: str, players_team1: List[str], players_team2: List[str], overs: int = 20):
        self.team1_name = team1_name
        self.team2_name = team2_name
        self.players_team1 = players_team1
        self.players_team2 = players_team2
        self.overs_limit = overs
        self.innings: List[Innings] = []
        self.current_innings_index: Optional[int] = None

    def start_innings(self, batting_team: int, striker: str, non_striker: str):
        # batting_team: 1 for team1, 2 for team2
        if batting_team == 1:
            players = self.players_team1
            bowling = self.team2_name
            batting = self.team1_name
        else:
            players = self.players_team2
            bowling = self.team1_name
            batting = self.team2_name
        inn = Innings(batting, bowling, players, overs_limit=self.overs_limit)
        inn.start_openers(striker, non_striker)
        self.innings.append(inn)
        self.current_innings_index = len(self.innings) - 1
        return inn

    @property
    def current_innings(self) -> Optional[Innings]:
        if self.current_innings_index is None:
            return None
        return self.innings[self.current_innings_index]

    def switch_innings(self):
        # end current and start next automatically if possible
        if self.current_innings_index is None:
            raise RuntimeError("No innings active")
        if len(self.innings) == 1:
            # start second innings with other team
            # assume team2 bats second
            # default openers: first two players
            return self.start_innings(2, self.players_team2[0], self.players_team2[1])
        else:
            raise RuntimeError("Two innings already started")

    def to_json(self) -> str:
        data = {
            "team1": {"name": self.team1_name, "players": self.players_team1},
            "team2": {"name": self.team2_name, "players": self.players_team2},
            "overs_limit": self.overs_limit,
            "innings": [inn.to_dict() for inn in self.innings],
        }
        return json.dumps(data, indent=2)

    @classmethod
    def from_json(cls, s: str):
        data = json.loads(s)
        m = cls(data["team1"]["name"], data["team2"]["name"], data["team1"]["players"], data["team2"]["players"], overs=data.get("overs_limit", 20))
        # recreate innings
        for inn_d in data.get("innings", []):
            inn = Innings(inn_d.get("team_name", ""), "", list(inn_d.get("players", {}).keys()), overs_limit=inn_d.get("overs_limit", 20))
            # restore players
            for n, pd in inn_d.get("players", {}).items():
                pl = inn.players[n]
                pl.runs = pd.get("runs", 0)
                pl.balls = pd.get("balls", 0)
                pl.fours = pd.get("fours", 0)
                pl.sixes = pd.get("sixes", 0)
                pl.out = pd.get("out", False)
            # bowlers
            for n, bd in inn_d.get("bowlers", {}).items():
                ib = Bowler(n)
                ib.runs_conceded = bd.get("runs_conceded", 0)
                ib.balls = bd.get("balls", 0)
                ib.wickets = bd.get("wickets", 0)
                inn.bowlers[n] = ib
            # balls
            for b in inn_d.get("balls", []):
                ball = Ball(**b)
                inn.balls.append(ball)
            inn.total_runs = inn_d.get("total_runs", 0)
            inn.wickets = inn_d.get("wickets", 0)
            inn.scores_over_time = inn_d.get("scores_over_time", [])
            inn.partnerships = inn_d.get("partnerships", [])
            m.innings.append(inn)
        if m.innings:
            m.current_innings_index = 0
        return m
