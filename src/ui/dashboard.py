"""Interactive dashboard for clinical trial immune cell analysis.

Provides a multi-tab Dash application displaying:
    - Tab 1: Cell population frequency summary table
    - Tab 2: Responder vs non-responder boxplots with interactive filters
    - Tab 3: Statistical test results
    - Tab 4: Baseline subset analysis

Launch with:
    python -m src.ui.dashboard
"""

import os
import sys
import math

import dash
from dash import dash_table, dcc, html
from dash.dependencies import Input, Output
import pandas as pd
import plotly.express as px

# Ensure the project root is on the path for imports.
PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.utils.db import get_connection

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output")

POPULATION_LABELS = {
    "b_cell": "B Cell",
    "cd4_t_cell": "CD4 T Cell",
    "cd8_t_cell": "CD8 T Cell",
    "monocyte": "Monocyte",
    "nk_cell": "NK Cell",
}

COLORS = {
    "bg": "#f4f7f3",
    "paper": "#fbfcf8",
    "card": "#ffffff",
    "card_alt": "#edf3ea",
    "border": "#cbd8cc",
    "text": "#10221d",
    "muted": "#5d6c65",
    "accent": "#0f5f4c",
    "accent2": "#d78a35",
    "success": "#16835f",
    "danger": "#c84d3f",
    "responder": "#0f5f4c",
    "non_responder": "#c84d3f",
    "grid": "#dfe7dc",
}

FONT_BODY = "'Aptos', 'Segoe UI', sans-serif"
FONT_DISPLAY = "'Georgia', 'Times New Roman', serif"

CHART_LAYOUT = {
    "template": "plotly_white",
    "paper_bgcolor": COLORS["card"],
    "plot_bgcolor": COLORS["paper"],
    "font": {"family": "Aptos, Segoe UI, sans-serif", "color": COLORS["text"]},
    "title_font": {"family": "Georgia, Times New Roman, serif", "size": 18},
    "xaxis": {"gridcolor": COLORS["grid"], "zerolinecolor": COLORS["grid"]},
    "yaxis": {"gridcolor": COLORS["grid"], "zerolinecolor": COLORS["grid"]},
    "legend": {"orientation": "h", "y": 1.12, "x": 0},
}


def _load_summary_table():
    """Load the pre-computed summary table from CSV."""
    path = os.path.join(OUTPUT_DIR, "summary_table.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()


def _load_statistics_report():
    """Load the pre-computed statistics report from CSV."""
    path = os.path.join(OUTPUT_DIR, "statistics_report.csv")
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()


def _load_boxplot_data():
    """Query melanoma/miraclib/PBMC data directly from the database."""
    try:
        conn = get_connection()
        query = """
            SELECT
                s.sample_id   AS sample,
                s.response,
                cc.population,
                cc.count,
                sample_totals.total_count,
                ROUND(CAST(cc.count AS REAL) / sample_totals.total_count * 100, 2)
                    AS percentage
            FROM samples s
            JOIN subjects sub ON s.subject_id = sub.subject_id
            JOIN cell_counts cc ON s.sample_id = cc.sample_id
            JOIN (
                SELECT sample_id, SUM(count) AS total_count
                FROM cell_counts
                GROUP BY sample_id
            ) sample_totals ON s.sample_id = sample_totals.sample_id
            WHERE sub.condition = 'melanoma'
              AND s.treatment   = 'miraclib'
              AND s.sample_type = 'PBMC'
              AND s.response IN ('yes', 'no')
            ORDER BY s.sample_id, cc.population
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    except Exception:
        return pd.DataFrame()


def _load_subset_data():
    """Query baseline subset data directly from the database."""
    try:
        conn = get_connection()
        query = """
            SELECT
                s.sample_id,
                s.project,
                s.subject_id,
                sub.condition,
                sub.sex,
                s.treatment,
                s.response,
                s.sample_type,
                s.time_from_treatment_start
            FROM samples s
            JOIN subjects sub ON s.subject_id = sub.subject_id
            WHERE sub.condition = 'melanoma'
              AND s.sample_type = 'PBMC'
              AND s.time_from_treatment_start = 0
              AND s.treatment = 'miraclib'
            ORDER BY s.project, s.sample_id
        """
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    except Exception:
        return pd.DataFrame()


def _card_style():
    return {
        "backgroundColor": COLORS["card"],
        "borderRadius": "8px",
        "border": f"1px solid {COLORS['border']}",
        "boxShadow": "0 18px 45px rgba(20, 53, 43, 0.08)",
        "padding": "22px",
        "marginBottom": "20px",
    }


def _eyebrow(text):
    return html.Div(text, style={
        "fontSize": "11px",
        "fontWeight": "800",
        "letterSpacing": "1.6px",
        "textTransform": "uppercase",
        "color": COLORS["accent"],
        "marginBottom": "8px",
    })


def _build_tab1(summary_df):
    """Build the frequency summary tab."""
    if summary_df.empty:
        return html.Div(
            "No summary data available. Run the pipeline first.",
            style={"color": COLORS["danger"], "padding": "40px", "textAlign": "center"},
        )

    samples = sorted(summary_df["sample"].unique())
    populations = sorted(summary_df["population"].unique())

    return html.Div([
        html.Div([
            _eyebrow("Part 2 / Data Overview"),
            html.H2(
                "Cell Population Frequencies",
                style={
                    "color": COLORS["text"],
                    "fontFamily": FONT_DISPLAY,
                    "fontSize": "34px",
                    "fontWeight": "600",
                    "margin": "0 0 8px",
                },
            ),
            html.P(
                "Relative frequency of each immune cell population per sample. "
                "Use the filters below to narrow the view.",
                style={"color": COLORS["muted"], "marginBottom": "20px"},
            ),
        ]),
        html.Div([
            html.Div([
                html.Label("Filter by Population", style={"color": COLORS["muted"], "fontSize": "13px"}),
                dcc.Dropdown(
                    id="tab1-population-filter",
                    options=[{"label": POPULATION_LABELS.get(p, p), "value": p} for p in populations],
                    multi=True,
                    placeholder="All populations",
                    className="dash-dropdown",
                    style={"backgroundColor": COLORS["card"]},
                ),
            ], style={"flex": "1", "marginRight": "16px"}),
            html.Div([
                html.Label("Search Sample ID", style={"color": COLORS["muted"], "fontSize": "13px"}),
                dcc.Input(
                    id="tab1-sample-search",
                    type="text",
                    placeholder="e.g. sample00001",
                    style={
                        "width": "100%",
                        "padding": "8px 12px",
                        "backgroundColor": COLORS["bg"],
                        "border": f"1px solid {COLORS['border']}",
                        "borderRadius": "6px",
                        "color": COLORS["text"],
                    },
                ),
            ], style={"flex": "1"}),
        ], className="filter-row", style={"display": "flex", "marginBottom": "20px", "gap": "16px"}),
        html.Div(
            id="tab1-table-container",
            style=_card_style(),
        ),
    ])


def _build_tab2():
    """Build the boxplot comparison tab."""
    return html.Div([
        html.Div([
            _eyebrow("Part 3 / Response Signal"),
            html.H2(
                "Responders vs Non-responders",
                style={
                    "color": COLORS["text"],
                    "fontFamily": FONT_DISPLAY,
                    "fontSize": "34px",
                    "fontWeight": "600",
                    "margin": "0 0 8px",
                },
            ),
            html.P(
                "Cell population frequency distributions for melanoma patients "
                "treated with miraclib (PBMC samples). Compare responding and "
                "non-responding subjects across each immune cell type.",
                style={"color": COLORS["muted"], "marginBottom": "20px"},
            ),
        ]),
        html.Div([
            html.Label("Select Populations", style={"color": COLORS["muted"], "fontSize": "13px"}),
            dcc.Checklist(
                id="tab2-population-checklist",
                options=[
                    {"label": f"  {POPULATION_LABELS[p]}", "value": p}
                    for p in POPULATION_LABELS
                ],
                value=list(POPULATION_LABELS.keys()),
                inline=True,
                style={"color": COLORS["text"]},
                inputStyle={"marginRight": "4px"},
                labelStyle={"marginRight": "20px"},
            ),
        ], style={"marginBottom": "20px"}),
        html.Div(
            id="tab2-boxplot-container",
            style=_card_style(),
        ),
    ])


def _build_tab3(stats_df):
    """Build the statistical results tab."""
    if stats_df.empty:
        return html.Div(
            "No statistics data available. Run the pipeline first.",
            style={"color": COLORS["danger"], "padding": "40px", "textAlign": "center"},
        )

    display_df = stats_df.copy()
    display_df["population"] = display_df["population"].map(
        lambda x: POPULATION_LABELS.get(x, x)
    )
    display_df.columns = [
        "Population", "N Responders", "N Non-responders",
        "Median Responders (%)", "Median Non-responders (%)",
        "U Statistic", "P-value", "Significant (p<0.05)",
    ]

    return html.Div([
        html.Div([
            _eyebrow("Part 3 / Evidence"),
            html.H2(
                "Statistical Test Results",
                style={
                    "color": COLORS["text"],
                    "fontFamily": FONT_DISPLAY,
                    "fontSize": "34px",
                    "fontWeight": "600",
                    "margin": "0 0 8px",
                },
            ),
            html.P(
                "Mann-Whitney U test results comparing cell population relative "
                "frequencies between responders and non-responders. A two-sided "
                "test is applied at alpha = 0.05.",
                style={"color": COLORS["muted"], "marginBottom": "20px"},
            ),
        ]),
        html.Div([
            dash_table.DataTable(
                data=display_df.to_dict("records"),
                columns=[{"name": c, "id": c} for c in display_df.columns],
                style_table={"overflowX": "auto"},
                style_header={
                    "backgroundColor": COLORS["accent"],
                    "color": COLORS["card"],
                    "fontWeight": "600",
                    "borderBottom": f"2px solid {COLORS['accent']}",
                    "textAlign": "center",
                    "padding": "12px",
                },
                style_cell={
                    "backgroundColor": COLORS["card"],
                    "color": COLORS["text"],
                    "border": f"1px solid {COLORS['border']}",
                    "textAlign": "center",
                    "padding": "10px 14px",
                    "fontSize": "14px",
                },
                style_data_conditional=[
                    {
                        "if": {
                        "filter_query": '{Significant (p<0.05)} = "yes"',
                    },
                        "backgroundColor": "rgba(22, 131, 95, 0.12)",
                        "color": COLORS["success"],
                        "fontWeight": "600",
                    },
                    {
                        "if": {"state": "active"},
                        "backgroundColor": "rgba(99, 102, 241, 0.1)",
                        "border": f"1px solid {COLORS['accent']}",
                    },
                ],
            ),
        ], style=_card_style()),
        html.Div(id="tab3-pvalue-chart", style=_card_style()),
    ])


def _build_tab4():
    """Build the subset analysis tab."""
    return html.Div([
        html.Div([
            _eyebrow("Part 4 / Baseline Cohort"),
            html.H2(
                "Baseline Subset Analysis",
                style={
                    "color": COLORS["text"],
                    "fontFamily": FONT_DISPLAY,
                    "fontSize": "34px",
                    "fontWeight": "600",
                    "margin": "0 0 8px",
                },
            ),
            html.P(
                "Melanoma PBMC samples at baseline (day 0) from patients treated "
                "with miraclib. Breakdown by project, treatment response, and gender.",
                style={"color": COLORS["muted"], "marginBottom": "20px"},
            ),
        ]),
        html.Div(id="tab4-content"),
    ])


def create_app():
    """Construct and configure the Dash application."""
    app = dash.Dash(
        __name__,
        title="Teiko Clinical Trial Dashboard",
        suppress_callback_exceptions=True,
    )

    summary_df = _load_summary_table()
    stats_df = _load_statistics_report()
    sample_count = summary_df["sample"].nunique() if not summary_df.empty else 0
    significant_count = (
        int((stats_df["significant"] == "yes").sum())
        if not stats_df.empty and "significant" in stats_df
        else 0
    )

    app.index_string = """
    <!DOCTYPE html>
    <html>
        <head>
            {%metas%}
            <title>{%title%}</title>
            {%favicon%}
            {%css%}
            <style>
                * { box-sizing: border-box; }
                body {
                    margin: 0;
                    background:
                        linear-gradient(115deg, rgba(15,95,76,.08), transparent 28%),
                        radial-gradient(circle at 86% 6%, rgba(215,138,53,.18), transparent 26%),
                        #f4f7f3;
                    color: #10221d;
                }
                .dash-dropdown .Select-control,
                .dash-dropdown .Select-menu-outer,
                .dash-dropdown .Select-value,
                .dash-dropdown .Select-placeholder {
                    background: #fbfcf8 !important;
                    color: #10221d !important;
                    border-color: #cbd8cc !important;
                    border-radius: 6px !important;
                }
                .dash-dropdown .Select-value-label,
                .dash-dropdown .Select-option {
                    color: #10221d !important;
                }
                .dash-dropdown .Select-option.is-focused {
                    background: #edf3ea !important;
                }
                .tab {
                    border: 0 !important;
                    background: transparent !important;
                    color: #5d6c65 !important;
                    font-family: Aptos, Segoe UI, sans-serif !important;
                    font-weight: 700 !important;
                    padding: 14px 18px !important;
                }
                .tab--selected {
                    color: #10221d !important;
                    border-bottom: 3px solid #0f5f4c !important;
                }
                @media (max-width: 760px) {
                    .filter-row { flex-direction: column; }
                    .metric-grid { flex-direction: column; }
                    .header-stats { justify-content: flex-start !important; }
                }
            </style>
        </head>
        <body>
            {%app_entry%}
            <footer>
                {%config%}
                {%scripts%}
                {%renderer%}
            </footer>
        </body>
    </html>
    """

    app.layout = html.Div([
        # Header
        html.Div([
            html.Div([
                html.H1(
                    "Teiko Clinical Trial Analysis",
                    style={
                        "margin": "0",
                        "fontFamily": FONT_DISPLAY,
                        "fontSize": "42px",
                        "fontWeight": "600",
                        "color": COLORS["text"],
                        "lineHeight": "1.04",
                    },
                ),
                html.P(
                    "Immune cell population analysis for miraclib drug candidate",
                    style={
                        "margin": "4px 0 0 0",
                        "fontSize": "14px",
                        "color": COLORS["muted"],
                    },
                ),
            ], style={"flex": "1"}),
            html.Div([
                _header_stat("Samples", sample_count),
                _header_stat("Populations", len(POPULATION_LABELS)),
                _header_stat("Signals", significant_count),
            ], className="header-stats", style={
                "display": "flex",
                "gap": "10px",
                "flexWrap": "wrap",
                "justifyContent": "flex-end",
            }),
        ], style={
            "display": "flex",
            "alignItems": "center",
            "gap": "24px",
            "padding": "34px 36px 26px",
            "backgroundColor": "rgba(251, 252, 248, 0.82)",
            "borderBottom": f"1px solid {COLORS['border']}",
            "backdropFilter": "blur(10px)",
        }),

        # Tabs
        dcc.Tabs(
            id="main-tabs",
            value="tab-1",
            children=[
                dcc.Tab(label="Data Overview", value="tab-1"),
                dcc.Tab(label="Response Comparison", value="tab-2"),
                dcc.Tab(label="Statistical Tests", value="tab-3"),
                dcc.Tab(label="Subset Analysis", value="tab-4"),
            ],
            style={"padding": "0 32px", "marginTop": "10px", "background": "transparent"},
            colors={
                "border": COLORS["border"],
                "primary": COLORS["accent"],
                "background": COLORS["bg"],
            },
        ),

        # Tab content
        html.Div(id="tab-content", style={"padding": "24px 32px"}),

    ], style={
        "backgroundColor": COLORS["bg"],
        "minHeight": "100vh",
        "fontFamily": FONT_BODY,
    })

    # --- Callbacks ---

    @app.callback(
        Output("tab-content", "children"),
        Input("main-tabs", "value"),
    )
    def render_tab(tab):
        if tab == "tab-1":
            return _build_tab1(summary_df)
        elif tab == "tab-2":
            return _build_tab2()
        elif tab == "tab-3":
            return _build_tab3(stats_df)
        elif tab == "tab-4":
            return _build_tab4()

    @app.callback(
        Output("tab1-table-container", "children"),
        Input("tab1-population-filter", "value"),
        Input("tab1-sample-search", "value"),
    )
    def update_summary_table(populations, search_text):
        df = summary_df.copy()
        if not df.empty:
            if populations:
                df = df[df["population"].isin(populations)]
            if search_text:
                df = df[df["sample"].str.contains(search_text, case=False, na=False)]

        if df.empty:
            return html.P(
                "No matching records.",
                style={"color": COLORS["muted"], "textAlign": "center"},
            )

        display = df.head(500).copy()
        display["population"] = display["population"].map(
            lambda x: POPULATION_LABELS.get(x, x)
        )
        display.columns = ["Sample", "Total Count", "Population", "Count", "Percentage (%)"]

        return dash_table.DataTable(
            data=display.to_dict("records"),
            columns=[{"name": c, "id": c} for c in display.columns],
            page_size=20,
            sort_action="native",
            filter_action="native",
            style_table={"overflowX": "auto"},
            style_header={
                "backgroundColor": COLORS["accent"],
                "color": COLORS["card"],
                "fontWeight": "600",
                "borderBottom": f"2px solid {COLORS['accent']}",
                "textAlign": "center",
                "padding": "12px",
            },
            style_cell={
                "backgroundColor": COLORS["card"],
                "color": COLORS["text"],
                "border": f"1px solid {COLORS['border']}",
                "textAlign": "center",
                "padding": "10px 14px",
                "fontSize": "14px",
            },
            style_data_conditional=[
                {
                    "if": {"state": "active"},
                    "backgroundColor": "rgba(15, 95, 76, 0.08)",
                    "border": f"1px solid {COLORS['accent']}",
                },
            ],
        )

    @app.callback(
        Output("tab2-boxplot-container", "children"),
        Input("tab2-population-checklist", "value"),
    )
    def update_boxplot(selected_populations):
        df = _load_boxplot_data()
        if df.empty:
            return html.P(
                "No data available. Run the pipeline first.",
                style={"color": COLORS["danger"], "textAlign": "center"},
            )

        if selected_populations:
            df = df[df["population"].isin(selected_populations)]

        df["population_label"] = df["population"].map(POPULATION_LABELS)
        df["response_label"] = df["response"].map(
            {"yes": "Responder", "no": "Non-responder"}
        )

        fig = px.box(
            df,
            x="population_label",
            y="percentage",
            color="response_label",
            color_discrete_map={
                "Responder": COLORS["responder"],
                "Non-responder": COLORS["non_responder"],
            },
            labels={
                "population_label": "Cell Population",
                "percentage": "Relative Frequency (%)",
                "response_label": "Response",
            },
            title="Cell Population Frequencies by Treatment Response",
        )
        fig.update_layout(
            **CHART_LAYOUT,
            legend_title_text="Response",
            margin=dict(t=60, b=40),
        )
        return dcc.Graph(figure=fig, config={"displayModeBar": True})

    @app.callback(
        Output("tab3-pvalue-chart", "children"),
        Input("main-tabs", "value"),
    )
    def update_pvalue_chart(tab):
        if tab != "tab-3" or stats_df.empty:
            return html.Div()

        chart_df = stats_df.copy()
        chart_df["population_label"] = chart_df["population"].map(POPULATION_LABELS)
        chart_df = chart_df.dropna(subset=["p_value"])
        chart_df["neg_log_p"] = -1 * chart_df["p_value"].apply(
            lambda x: math.log10(max(x, 1e-300))
        )
        chart_df["color"] = chart_df["significant"].map(
            {"yes": COLORS["success"], "no": COLORS["muted"]}
        )

        fig = px.bar(
            chart_df,
            x="population_label",
            y="neg_log_p",
            color="significant",
            color_discrete_map={"yes": COLORS["success"], "no": COLORS["muted"]},
            labels={
                "population_label": "Cell Population",
                "neg_log_p": "-log10(p-value)",
                "significant": "Significant",
            },
            title="Statistical Significance (-log10 p-value)",
        )
        fig.add_hline(
            y=-1 * math.log10(0.05),
            line_dash="dash",
            line_color=COLORS["danger"],
            annotation_text="p = 0.05",
            annotation_position="top right",
            annotation_font_color=COLORS["danger"],
        )
        fig.update_layout(
            **CHART_LAYOUT,
            margin=dict(t=60, b=40),
            showlegend=True,
        )
        return dcc.Graph(figure=fig)

    @app.callback(
        Output("tab4-content", "children"),
        Input("main-tabs", "value"),
    )
    def update_subset_tab(tab):
        if tab != "tab-4":
            return html.Div()

        df = _load_subset_data()
        if df.empty:
            return html.P(
                "No data available. Run the pipeline first.",
                style={"color": COLORS["danger"], "textAlign": "center"},
            )

        total_samples = len(df)
        subjects = df.drop_duplicates(subset=["subject_id"])
        total_subjects = len(subjects)

        # Summary cards
        cards = html.Div([
            _metric_card("Total Samples", str(total_samples), COLORS["accent"]),
            _metric_card("Unique Subjects", str(total_subjects), COLORS["accent2"]),
            _metric_card(
                "Responders",
                str(len(subjects[subjects["response"] == "yes"])),
                COLORS["success"],
            ),
            _metric_card(
                "Non-responders",
                str(len(subjects[subjects["response"] == "no"])),
                COLORS["danger"],
            ),
        ], className="metric-grid", style={"display": "flex", "gap": "16px", "marginBottom": "24px"})

        # Project breakdown chart
        proj_counts = df.groupby("project")["sample_id"].count().reset_index()
        proj_counts.columns = ["Project", "Sample Count"]
        proj_fig = px.bar(
            proj_counts,
            x="Project",
            y="Sample Count",
            color="Project",
            color_discrete_sequence=[COLORS["accent"], COLORS["accent2"], COLORS["success"]],
            title="Samples per Project",
        )
        proj_fig.update_layout(
            **CHART_LAYOUT,
            showlegend=False,
            margin=dict(t=50, b=40),
        )

        # Response breakdown
        resp_counts = subjects.groupby("response")["subject_id"].count().reset_index()
        resp_counts.columns = ["Response", "Count"]
        resp_counts["Response"] = resp_counts["Response"].map(
            {"yes": "Responder", "no": "Non-responder"}
        )
        resp_fig = px.pie(
            resp_counts,
            values="Count",
            names="Response",
            color="Response",
            color_discrete_map={
                "Responder": COLORS["success"],
                "Non-responder": COLORS["danger"],
            },
            title="Response Distribution",
            hole=0.45,
        )
        resp_fig.update_layout(
            **CHART_LAYOUT,
            margin=dict(t=50, b=40),
        )

        # Gender breakdown
        gender_counts = subjects.groupby("sex")["subject_id"].count().reset_index()
        gender_counts.columns = ["Gender", "Count"]
        gender_counts["Gender"] = gender_counts["Gender"].map({"M": "Male", "F": "Female"})
        gender_fig = px.pie(
            gender_counts,
            values="Count",
            names="Gender",
            color="Gender",
            color_discrete_map={"Male": COLORS["accent"], "Female": COLORS["accent2"]},
            title="Gender Distribution",
            hole=0.45,
        )
        gender_fig.update_layout(
            **CHART_LAYOUT,
            margin=dict(t=50, b=40),
        )

        return html.Div([
            cards,
            html.Div([
                html.Div(
                    dcc.Graph(figure=proj_fig),
                    style={**_card_style(), "flex": "1"},
                ),
            ], style={"marginBottom": "20px"}),
            html.Div([
                html.Div(
                    dcc.Graph(figure=resp_fig),
                    style={**_card_style(), "flex": "1", "marginRight": "16px"},
                ),
                html.Div(
                    dcc.Graph(figure=gender_fig),
                    style={**_card_style(), "flex": "1"},
                ),
            ], style={"display": "flex"}),
        ])

    return app


def _metric_card(title, value, color):
    """Create a small metric display card."""
    return html.Div([
        html.Div(value, style={
            "fontSize": "32px",
            "fontWeight": "700",
            "color": color,
            "lineHeight": "1",
        }),
        html.Div(title, style={
            "fontSize": "13px",
            "color": COLORS["muted"],
            "marginTop": "6px",
        }),
    ], style={
        **_card_style(),
        "flex": "1",
        "textAlign": "center",
        "padding": "20px",
        "marginBottom": "0",
    })


def _header_stat(title, value):
    """Create a compact header metric."""
    return html.Div([
        html.Div(str(value), style={
            "fontFamily": FONT_DISPLAY,
            "fontSize": "26px",
            "lineHeight": "1",
            "color": COLORS["accent"],
        }),
        html.Div(title, style={
            "fontSize": "11px",
            "fontWeight": "800",
            "letterSpacing": "1.2px",
            "textTransform": "uppercase",
            "color": COLORS["muted"],
            "marginTop": "6px",
        }),
    ], style={
        "minWidth": "104px",
        "padding": "14px 16px",
        "backgroundColor": COLORS["card"],
        "border": f"1px solid {COLORS['border']}",
        "borderRadius": "8px",
        "boxShadow": "0 12px 32px rgba(20, 53, 43, 0.07)",
    })


def main():
    """Launch the dashboard server."""
    app = create_app()
    print("Starting dashboard at http://localhost:8050")
    app.run(debug=False, host="0.0.0.0", port=8050)


if __name__ == "__main__":
    main()
