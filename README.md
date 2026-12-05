# DHWANI Annotation Studio

**A collaborative annotation platform for Malayalam and Malayalam–English social media text.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB_Atlas-00684A?logo=mongodb&logoColor=white)
![Render](https://img.shields.io/badge/Render-000000?logo=render&logoColor=white)

[Live application](https://dhwani-label.onrender.com) · Access restricted to authorized research collaborators.

## Overview

DHWANI Annotation Studio supports the creation of human-annotated datasets for sentiment analysis, emotion classification and implicit emotion recognition in Malayalam, Manglish and Malayalam–English code-mixed text.

The platform brings data ingestion, independent annotation, adjudication and dataset export into a single browser-based workspace. It is designed for small research teams working on low-resource language NLP, with particular attention to emotional meaning that cannot be determined from literal wording alone.

## Features

| Capability | Description |
| --- | --- |
| Collaborative annotation | Individual accounts and a shared comment queue accessible remotely. |
| Multi-dimensional labeling | Sentiment, dominant emotion, emotion expression and language style. |
| Linguistic analysis | Optional sarcasm, irony, negation, rhetorical questions, emoji, slang and context-dependence tags. |
| Annotation independence | Other annotators' judgments remain hidden during ordinary annotation. |
| Data ingestion | UTF-8 CSV import, normalized exact-text deduplication and basic personal-identifier redaction. |
| Research quality control | Two independent annotations targeted per comment, followed by human review and adjudication. |
| Progress tracking | Personal annotation history and team contribution counts. |
| Dataset export | Independent annotation CSV and finalized gold-standard CSV. |
| Persistent storage | MongoDB Atlas-backed comments, accounts, annotations and reviews. |

## Annotation taxonomy

| Dimension | Labels |
| --- | --- |
| Sentiment | Positive, negative, neutral |
| Dominant emotion | Anger, disgust, joy, neutral, sadness |
| Emotion expression | Explicit, implicit, none |
| Language style | Native Malayalam, Manglish, mixed |

Unclear and out-of-scope options support uncertainty handling during annotation. They must be resolved or excluded before finalization. Implicit emotion presence and type are derived from the emotion and expression labels rather than entered redundantly.

## Research workflow

```mermaid
flowchart LR
    A[Collected text] --> B[CSV ingestion]
    B --> C[Shared annotation queue]
    C --> D[Independent annotation]
    C --> E[Independent annotation]
    D --> F[Human adjudication]
    E --> F
    F --> G[Validated dataset]
    G --> H[NLP model training]
```

Each comment is associated with its own source metadata and independent annotation records. A compound unique index prevents the same account from annotating a comment twice. Reviewers can resolve disagreements or exclude unsuitable records; the gold export contains only human-validated records. The raw export preserves independent judgments for external inter-annotator agreement analysis.

## Architecture

```mermaid
flowchart TD
    A[Annotator browser] --> C[Flask application]
    B[Administrator browser] --> C
    subgraph Render
        C --> D[Authentication and annotation routes]
        C --> E[Import, review and export routes]
    end
    D --> F[(MongoDB Atlas)]
    E --> F
```

| Layer | Technology |
| --- | --- |
| User interface | HTML, CSS, Jinja templates |
| Application | Python, Flask |
| Database access | PyMongo |
| Database | MongoDB Atlas |
| Application server | Gunicorn |
| Hosting | Render |

### Data model

- **users** — annotator accounts and hashed passwords
- **comments** — source text, provenance and deduplication identifiers
- **annotations** — independent labels, notes and submission metadata
- **reviews** — adjudicated labels, validation status and exclusion records
- **login_attempts** — temporary login rate-limit records

### Dataset schema

CSV ingestion requires `text` and `data_origin`. The supported provenance schema is:

```text
record_id,text,platform,domain,platform_context,source_url,source,source_citation,
data_origin,split_group,collector_id,collection_date,dataset_version
```

Accepted origins are `collected`, `public_dataset` and `synthetic`. Imported labels are ignored to preserve independent annotation. Exports add the annotation taxonomy, derived implicit-emotion fields, linguistic features, notes and relevant review or annotator metadata.

## Repository structure

```text
dhwani-label/
├── app.py              # Flask application, routes, templates and database logic
├── wsgi.py             # Deployment entry point
├── requirements.txt    # Python dependencies
├── .gitignore          # Local secrets and dataset exclusions
└── README.md
```

## Running locally

```bash
git clone https://github.com/sanaIITM/dhwani-label.git
cd dhwani-label
python -m venv .venv
```

Activate the virtual environment and install dependencies:

```bash
pip install -r requirements.txt
```

Configure the following environment variables through the shell or hosting environment:

| Variable | Purpose |
| --- | --- |
| `MONGODB_URI` | MongoDB connection URI (required) |
| `MONGODB_DB` | Database name; defaults to `dhwani` |
| `SECRET_KEY` | Random session-signing secret, minimum 32 characters |
| `ADMIN_USERNAME` | Administrator username; defaults to `admin` |
| `ADMIN_PASSWORD` | Unique administrator password, minimum 12 characters |

```bash
python app.py
```

The development server runs on `http://localhost:8000`. A reachable MongoDB instance with appropriate database permissions is required.

### Deployment

The application is compatible with Render Python web services.

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn --workers 1 --threads 4 --timeout 60 wsgi:app`
- Database connectivity endpoint (configured application): `/health`

Environment secrets belong in the hosting platform, not in source control. Database network access must permit the hosting service's outbound connections.

## Security and research integrity

The application includes password hashing for annotator accounts, session-based authentication, CSRF protection, login rate limiting, restricted administration routes and private dataset exports. Public account registration is disabled.

Data collection must respect source licensing, platform policies and privacy requirements. Automated redaction is supplementary to manual privacy review. Near-duplicate grouping and leakage-safe dataset splitting remain research responsibilities. Synthetic records must be separated from real-data evaluation.

## Project status

DHWANI Annotation Studio is an academic research MVP intended for authorized, small-team collaboration. Agreement statistics are calculated externally from raw exports. Concurrent submissions may exceed the two-annotation target. Password recovery and invitation automation are not currently implemented.

The platform supports dataset preparation and annotation; NLP model training and inference are outside this repository's scope.
