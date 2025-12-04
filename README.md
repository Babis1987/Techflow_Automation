# TechFlow Automation Suite

Automated document processing pipeline with intelligent extraction using BERT and LLM fallback strategies.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Usage](#usage)
- [Export Options](#export-options)
- [Development](#development)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)

## Overview

TechFlow Automation Suite is a Human-in-the-Loop (HITL) document processing system that:

1. **Parses** emails, invoices, and contact forms
2. **Extracts** structured data using a 3-tier strategy (Base Parser → BERT → LLM)
3. **Validates** and flags records for human review
4. **Exports** approved records to Excel or Google Sheets

## Features

- 🔄 **3-Tier Extraction Strategy**: Base regex parsing → BERT NER fallback → LLM API fallback
- 🧠 **Intelligent Error Handling**: Automatic retry with progressively smarter extractors
- 👤 **Human-in-the-Loop**: Review and approve/reject records via Streamlit UI
- 📊 **Audit Logging**: Track all changes and extraction strategies used
- 📤 **Multi-format Export**: Excel and Google Sheets support
- 🔍 **Duplicate Detection**: Prevents duplicate record ingestion

## Architecture

```
automation_suite/
├── app/
│   └── techflow_automation/
│       ├── backend/
│       │   ├── extractors/       # BERT & LLM extractors
│       │   ├── exporters/        # Excel & Google Sheets
│       │   ├── parsers/          # Email, Invoice, Form parsers
│       │   ├── runner.py         # Main orchestration
│       │   └── storage.py        # SQLite database
│       ├── core/
│       │   ├── schema.py         # Pydantic models
│       │   └── validation.py     # Data validation
│       ├── frontend/
│       │   └── main.py           # Streamlit UI
│       └── config.py             # Settings management
├── data/
│   ├── input/                    # Source files (emails, invoices, forms)
│   ├── DB/                       # SQLite database (gitignored)
│   └── exports/                  # Exported files
├── credentials/                  # Google credentials (gitignored)
├── tests/                        # Pytest test suite
└── .env.local                    # Environment variables (gitignored)
```

### Extraction Flow

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│ Base Parser │────▶│ Has Errors?  │────▶│    Done     │
└─────────────┘     └──────────────┘     └─────────────┘
                           │ Yes
                           ▼
                    ┌──────────────┐     ┌─────────────┐
                    │ BERT NER     │────▶│ Has Errors? │────▶ Done
                    │ Extraction   │     └─────────────┘
                    └──────────────┘            │ Yes
                                               ▼
                                        ┌─────────────┐
                                        │ LLM API     │────▶ Done
                                        │ Extraction  │
                                        └─────────────┘
```

## Quick Start

### Prerequisites

- Python 3.10+
- CUDA-capable GPU (recommended for BERT)
- OpenAI API key (for LLM fallback)
- Google Cloud credentials (for Google Sheets export)

### Installation

```powershell
# 1. Clone the repository
git clone <repository-url>
cd automation_suite

# 2. Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1  # Windows
# source venv/bin/activate   # Linux/Mac

# 3. Install dependencies
pip install -e ".[dev]"

# 4. Install PyTorch (for BERT - choose based on your CUDA version)
# CPU only:
pip install torch
# CUDA 11.8:
pip install torch --index-url https://download.pytorch.org/whl/cu118
# CUDA 12.1:
pip install torch --index-url https://download.pytorch.org/whl/cu121

# 5. Create configuration file
copy .env.example .env.local
```

### First Run

```powershell
# 1. Place your input files in data/input/
#    - Emails: data/input/emails/*.eml
#    - Invoices: data/input/invoices/*.html
#    - Forms: data/input/contact_forms/*.html

# 2. Run the ingestion pipeline
python -c "from techflow_automation.backend.runner import ingest_and_store; ingest_and_store()"

# 3. Start the UI
streamlit run app/techflow_automation/frontend/main.py
```

## Configuration

### Environment Variables

Create a `.env.local` file in the project root (copy from `.env.example`):

```dotenv
# =============================================================================
# PATHS
# =============================================================================
DATA_ROOT=./data/input
DB_PATH=./data/DB/records.db
EXPORT_PATH=./data/exports/approved_records.xlsx

# =============================================================================
# BERT MODEL SETTINGS
# =============================================================================
BERT_MODEL_NAME=dslim/bert-base-NER

# =============================================================================
# OPENAI LLM SETTINGS (for LLM fallback extraction)
# =============================================================================
# Option 1: Set in .env.local
OPENAI_API_KEY=sk-your-key-here

# Option 2: Set in system environment (recommended for security)
# PowerShell: $env:OPENAI_API_KEY = "sk-your-key-here"
# Bash: export OPENAI_API_KEY="sk-your-key-here"

# Model configuration
OPENAI_MODEL=gpt-4o-mini
OPENAI_TEMPERATURE=0.0
OPENAI_MAX_TOKENS=500

# =============================================================================
# GOOGLE SHEETS EXPORT (optional)
# =============================================================================
GOOGLE_SHEETS_CREDENTIALS_FILE=./credentials/google_service_account.json
GOOGLE_SHEETS_SPREADSHEET_ID=your-spreadsheet-id-here
GOOGLE_SHEETS_WORKSHEET_NAME=Approved Records

# =============================================================================
# RUNTIME OPTIONS
# =============================================================================
LOG_LEVEL=INFO
APP_ENV=local
```

### OpenAI API Setup

1. Get an API key from https://platform.openai.com/api-keys
2. Set it via environment variable (recommended):
   ```powershell
   # PowerShell (permanent)
   [Environment]::SetEnvironmentVariable("OPENAI_API_KEY", "sk-your-key", "User")
   
   # Or in .env.local (less secure but convenient)
   OPENAI_API_KEY=sk-your-key-here
   ```

### Google Sheets Setup

#### Step 1: Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable these APIs:
   - Google Sheets API
   - Google Drive API

#### Step 2: Create Service Account

1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → Service Account**
3. Fill in the service account details
4. Click **Done** (no need for optional steps)
5. Click on the created service account
6. Go to **Keys → Add Key → Create new key → JSON**
7. Download the JSON file

#### Step 3: Configure Credentials

```powershell
# Create credentials folder (gitignored)
mkdir credentials

# Move your downloaded JSON file
move ~\Downloads\your-project-*.json .\credentials\google_service_account.json

# Update .env.local
GOOGLE_SHEETS_CREDENTIALS_FILE=./credentials/google_service_account.json
```

#### Step 4: Create and Share Spreadsheet

**Important**: Create the spreadsheet with YOUR Google account, then share with the service account. This uses YOUR storage quota (not the service account's limited 15GB).

1. Go to [Google Sheets](https://sheets.google.com)
2. Create a new spreadsheet (e.g., "TechFlow Exports")
3. Copy the spreadsheet ID from the URL:
   ```
   https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit
                                          ^^^^^^^^^^^^^^^^^^^^^^^^
                                          This is your spreadsheet ID
   ```
4. Click **Share** and add the service account email (found in your JSON file as `client_email`)
5. Give **Editor** access
6. Update `.env.local`:
   ```dotenv
   GOOGLE_SHEETS_SPREADSHEET_ID=1AbCdEfGhIjKlMnOpQrStUvWxYz
   ```

## Usage

### Command Line

```powershell
# Ingest and process all files
python -c "from techflow_automation.backend.runner import ingest_and_store; ingest_and_store()"

# Ingest without LLM fallback (faster, uses only Base + BERT)
python -c "from techflow_automation.backend.runner import ingest_and_store; ingest_and_store(use_llm_fallback=False)"

# Export approved records to Excel
python -c "from techflow_automation.backend.runner import export_approved_to_excel; export_approved_to_excel()"

# Export to Google Sheets
python -c "from techflow_automation.backend.runner import export_approved; from techflow_automation.backend.runner import ExportFormat; export_approved(ExportFormat.google_sheets)"
```

### Streamlit UI

```powershell
streamlit run app/techflow_automation/frontend/main.py
```

The UI provides:
- **Dashboard**: Overview of record counts by status
- **Record Browser**: View and filter records
- **Review Panel**: Approve/reject records with comments
- **Export**: Export approved records to Excel or Google Sheets

## Export Options

### Excel Export

- **Location**: `./data/exports/approved_records.xlsx`
- **Requirements**: None (openpyxl included in dependencies)
- **Usage**: Select "Excel" in UI dropdown or use `export_approved_to_excel()`

### Google Sheets Export

- **Location**: Specified spreadsheet in your Google Drive
- **Requirements**: 
  - Service account credentials JSON
  - Spreadsheet shared with service account
- **Usage**: Select "Google Sheets" in UI dropdown

| Feature | Excel | Google Sheets |
|---------|-------|---------------|
| Offline access | ✅ | ❌ |
| Real-time collaboration | ❌ | ✅ |
| Storage location | Local | Cloud |
| Setup complexity | None | Moderate |

## Development

### Project Structure

```
app/techflow_automation/
├── backend/
│   ├── extractors/
│   │   ├── base.py          # Extractor factory
│   │   ├── bert.py          # BERT NER extraction
│   │   └── llm_api.py       # OpenAI LLM extraction
│   ├── exporters/
│   │   ├── excel.py         # Excel export
│   │   └── google_sheets.py # Google Sheets export
│   ├── parsers/
│   │   ├── email_parser.py  # .eml file parsing
│   │   ├── invoice_parser.py# HTML invoice parsing
│   │   └── form_parser.py   # Contact form parsing
│   ├── runner.py            # Main orchestration
│   └── storage.py           # SQLite operations
├── core/
│   ├── schema.py            # Pydantic models & enums
│   └── validation.py        # Data validation rules
├── frontend/
│   └── main.py              # Streamlit application
└── config.py                # Settings & env loading
```

### Adding New Extractors

```python
# 1. Create extractor in app/techflow_automation/backend/extractors/
# 2. Implement the extraction function signature:
def extract_my_method(text: str, **kwargs) -> dict:
    """Extract fields from text."""
    return {"field1": "value1", "field2": "value2"}

# 3. Register in base.py get_extractor() function
```

### Adding New Parsers

```python
# 1. Create parser in app/techflow_automation/backend/parsers/
# 2. Implement parse function returning ExtractionData
# 3. Add to parse_directories() in runner.py
```

## Testing

```powershell
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=app/techflow_automation --cov-report=html

# Run specific test file
pytest tests/test_extractors.py -v

# Run integration tests (requires credentials)
pytest tests/ -v -m integration

# Show skipped test reasons
pytest tests/ -v -rs
```

### Test Categories

| Category | Command | Requirements |
|----------|---------|--------------|
| Unit tests | `pytest tests/` | None |
| Integration | `pytest -m integration` | API keys, credentials |
| All tests | `pytest tests/ -v` | Full setup |

## Troubleshooting

### Common Issues

#### "name 'torch' is not defined"
```powershell
# Install PyTorch
pip install torch
```

#### "OPENAI_API_KEY not found"
```powershell
# Set in environment
$env:OPENAI_API_KEY = "sk-your-key"
# Or add to .env.local
```

#### "Google Drive storage quota exceeded"
The service account has its own 15GB limit. Solution:
1. Create spreadsheet with YOUR account
2. Share with service account email
3. Set `GOOGLE_SHEETS_SPREADSHEET_ID` in `.env.local`

#### "Spreadsheet not found"
1. Verify the spreadsheet ID is correct
2. Ensure spreadsheet is shared with service account email
3. Check service account has Editor access

#### "No module named 'gspread'"
```powershell
pip install gspread
```

### Logs

Check logs for detailed error information:
```powershell
# Set debug logging
$env:LOG_LEVEL = "DEBUG"
```

Log location: Console output (configurable via `LOG_LEVEL`)

## License

[Your License Here]

## Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Run tests (`pytest tests/`)
4. Commit changes (`git commit -m 'Add amazing feature'`)
5. Push to branch (`git push origin feature/amazing-feature`)
6. Open Pull Request