# DHWANI Annotation Studio

A small Flask + MongoDB Atlas application for independent Malayalam social media annotation.

## Render setup

1. Create an Atlas M0 free cluster. Create a database user with readWrite access to the database named dhwani. Copy its driver connection URI. URL-encode special characters in its password.
2. Create a Render **Web Service** connected to this repository (main), runtime Python. Choose a free instance if appropriate. Build command: pip install -r requirements.txt. Start command: gunicorn --workers 1 --threads 4 --timeout 60 app:app. Health check path: /health.
3. Add the Render outbound IP ranges to the Atlas project IP access list (Render service Connect > Outbound, or settings). Do not expose Atlas to the whole internet if avoidable.
4. Set these environment variables in Render, never in GitHub:
   - MONGODB_URI: Atlas connection string
   - MONGODB_DB: dhwani
   - SECRET_KEY: random secret, at least 32 characters (generate using Python: python -c "import secrets; print(secrets.token_hex(32))")
   - ADMIN_USERNAME: admin (or your choice)
   - ADMIN_PASSWORD: unique strong password at least 12 characters
5. Deploy, then sign in using the admin account. Admin > Create team account creates individual annotators. Share passwords privately. No public registration.

## Import

Upload a UTF-8 CSV in Admin (max request size 2 MB). Required fields: text, data_origin (collected/public_dataset/synthetic). Recommended header:

record_id,text,platform,domain,platform_context,source_url,source,source_citation,data_origin,split_group,collector_id,collection_date,dataset_version

Only upload anonymized comments with reuse permission. Basic redaction is NOT a substitute for manual review. Source metadata is private. Do not commit real data or credentials. Existing labels are ignored. Exact normalized text duplicates and repeated record IDs are rejected. Near-duplicate grouping is still a manual responsibility.

## Annotation

Each annotator signs in and sees comments not yet annotated by them, prioritizing comments with zero annotations. They may choose from the first 100 eligible comments or skip. Target is two independent labels per comment; concurrent requests can yield an additional independent annotation. One annotation per comment per account is enforced by a unique index. No other annotator's labels are displayed in the ordinary annotation screen. Admin review is explicit; ideally a reviewer who did not label the item adjudicates disagreements. Unclear or out-of-scope records must be resolved or excluded. Implicit fields are derived from the emotion and expression selections.

Export independent annotations for agreement calculation, and the gold CSV for training after human review. Synthetic comments must be excluded from real-data evaluation. CSV outputs contain raw text; import as text in spreadsheet tools, not formulas. Do not share private exports publicly.

## Limitations

This is an MVP for a trusted four-member team, not a production-grade public annotation service. No invitation emails, password reset or automatic agreement statistic yet. Use strong unique passwords and keep backups via exports. Render free service may sleep when idle; MongoDB retains data independently. Atlas access is required to run the app, including initialization.

## Local development

Create a Python virtual environment, install requirements, set the same environment variables and run python app.py. Open http://localhost:8000.
