"""Trial summaries (D16): a Quarto book describing the cleaned trial data, one chapter per crop system.

    uv run --group summaries python -m pipeline.summaries

`data` computes the tables from the ingested per-trial tables (pipeline/build/<crop>/trials.csv) and the
export in pipeline/data/; `figures` draws them; `book` writes the chapters into
pipeline/build/summaries/src/ (with the static sources from reports/trial-summaries/) and renders the
book to pipeline/build/summaries/book/. Descriptive only: nothing here is the model fit.
"""
