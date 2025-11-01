# Cricket Scorebook App

A Streamlit-based cricket scoring application that provides detailed match statistics, visualizations, and export capabilities.

## Features

- **Live Scoring**
  - Ball-by-ball scoring
  - Support for extras (wides, no-balls, byes, leg-byes)
  - Automatic strike rotation and over completion
  - Wicket handling with different dismissal types

- **Real-time Statistics**
  - Batting scorecard with strike rates
  - Bowling figures with economy rates
  - Partnership analysis
  - Manhattan charts (runs per over)
  - Wagon wheel (scoring zones)
  - Current partnership details

- **Export Options**
  - PDF scorecard with detailed statistics and charts
  - CSV exports (batting, bowling, ball-by-ball, partnerships)
  - JSON data export for full match details

- **Match Management**
  - Save and load matches
  - Support for multiple innings
  - Configurable match format (1-20, 50, or 90 overs)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd ideas_app
```

2. Create and activate a virtual environment (recommended):
```bash
# Windows
python -m venv venv
.\venv\Scripts\activate

# Linux/MacOS
python3 -m venv venv
source venv/bin/activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

1. Start the Streamlit app:
```bash
streamlit run streamlit_app.py
or 
python -m streamlit run .\streamlit_app.py
```

2. In the sidebar:
   - Enter team names and player lists
   - Select match format (overs)
   - Click "Create match"

3. Start an innings:
   - Select batting team
   - Choose striker and non-striker
   - Click "Start Innings"

4. Score each ball:
   - Select batsman and bowler
   - Enter runs scored
   - Check appropriate boxes for extras
   - Add wicket details if applicable
   - Select scoring zone (optional)
   - Click "Add ball"

5. Export options:
   - PDF scorecard with charts
   - CSV files for detailed data
   - JSON format for full match data

## Project Structure

```
ideas_app/
├── streamlit_app.py      # Main Streamlit application
├── requirements.txt      # Project dependencies
├── README.md            # This file
├── scorebook/          # Core scoring module
│   ├── __init__.py
│   ├── models.py       # Data models (Match, Innings, Player, etc.)
│   └── persistence.py  # Save/load functionality
└── tests/             # Test suite
    └── test_models.py # Unit tests
```

## Development

Run tests:
```bash
pytest
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## License

This is provided as-is for learning and experimentation.