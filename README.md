# InsightCare — Health Insurance Cost Prediction

A polished Flask + SQLite demo application that estimates annual health-insurance charges using a scikit-learn Random Forest regression model.

## Features
- Account registration, secure password hashing, login and logout
- Prediction form with input validation
- Personal prediction history
- Admin dashboard with user/prediction activity
- CSV training-data upload and model retraining
- Analytical reports by region and month, plus CSV export
- Responsive editorial-style UI in warm cream, forest green and coral (no blue)

## Requirements
- Python 3.10–3.12 recommended
- pip

## Run locally (Windows PowerShell)
```powershell
cd health_insurance_cost_prediction
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Demo admin account
- Email: `admin@insightcare.local`
- Password: `Admin@123`

Change the demo password and `SECRET_KEY` before deployment. The default admin is created on first database initialization.

## Training data
The first run creates a **synthetic demo dataset** at `data/insurance_training.csv`. It is generated for software demonstration and is not a real insurer dataset. The model's output is an educational estimate, not a quote or medical/financial advice.

To upload a different dataset, sign in as admin → Dataset. CSV headers must be:
`age,sex,bmi,children,smoker,region,charges`
Include at least 20 rows. Allowed categorical values:
- sex: `female` or `male`
- smoker: `yes` or `no`
- region: `northeast`, `northwest`, `southeast`, `southwest`

The uploaded CSV replaces the current training dataset and retrains the model.

## Notes
- SQLite database is created automatically at `data/app.db`.
- Do not commit real user data, credentials, or production secrets.
- For a real deployment, add CSRF protection, rate limiting, HTTPS, stronger admin provisioning, backups, and privacy/legal review.
