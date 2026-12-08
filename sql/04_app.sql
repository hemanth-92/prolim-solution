-- Phase 4: Streamlit in Snowflake dashboard. Idempotent.
-- The app itself is created by `ci-scraper sf-deploy-app`, which uploads apps/ci_dashboard/
-- to the stage below and runs CREATE OR REPLACE STREAMLIT.

CREATE SCHEMA IF NOT EXISTS APP
  COMMENT = 'Dashboards and other user-facing apps';

CREATE STAGE IF NOT EXISTS APP.STREAMLIT_SRC
  DIRECTORY = (ENABLE = TRUE)
  COMMENT = 'Source files for Streamlit apps: <app_name>/streamlit_app.py, ...';
